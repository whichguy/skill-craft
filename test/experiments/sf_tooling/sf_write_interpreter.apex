// sf_write interpreter: one generic anonymous Apex block, no metadata (no classes, objects or
// fields are deployed). The caller replaces the payload marker below with the tool call's JSON,
// escaped as an Apex string literal. Payload: {"operations":[...], "dry_run":bool,
// "tracked_ids":[...], "guard_prefix":"ZZT "}. The result is returned as ONE debug line
// 'ZZTOUT:' + JSON, logged at ERROR level so it survives any log filter.
//
// Product behaviour: savepoint; operations in order; records built with JSON.deserialize into
// SObject.class (so dates, numbers and lookups coerce natively); "@ref" values resolved from
// earlier creates; `where` operations query the target Ids in USER_MODE; all DML in USER_MODE and
// all-or-none; any failure rolls back to the savepoint and reports the failing operation; a
// dry run rolls back after success.
//
// EXPERIMENT GUARD (harness only, not product behaviour): an update or delete may only touch rows
// in tracked_ids or whose name-like field starts with guard_prefix; anything else rolls back with
// error code EXPERIMENT_GUARD. Search this file for "EXPERIMENT GUARD" to find every line of it.

String payloadJson = '%%ZZT_PAYLOAD%%';

class ZztException extends Exception {
    public String code;
    public List<String> fieldNames = new List<String>();
}

ZztException fail(String code, String message) {
    ZztException e = new ZztException(message);
    e.code = code;
    return e;
}

// EXPERIMENT GUARD: the name-like fields checked against guard_prefix, per object.
List<String> guardFields(String objName, Map<String, Schema.SObjectField> fmap) {
    if (objName == 'Lead') { return new List<String>{ 'LastName', 'Company' }; }
    if (objName == 'Contact') { return new List<String>{ 'LastName' }; }
    if (objName == 'Case' || objName == 'Task' || objName == 'Event') { return new List<String>{ 'Subject' }; }
    if (fmap.containsKey('name')) { return new List<String>{ 'Name' }; }
    return new List<String>();
}

// EXPERIMENT GUARD: true when a row may be changed by this experiment.
Boolean guardAllows(SObject row, List<String> nameFields, Set<Id> tracked, String prefix) {
    if (tracked.contains(row.Id)) { return true; }
    for (String f : nameFields) {
        Object v = row.get(f);
        if (v != null && String.valueOf(v).startsWith(prefix)) { return true; }
    }
    return false;
}

Map<String, Object> resolveRefs(Map<String, Object> fields, Map<String, Id> refs, Map<String, Schema.SObjectField> fmap, String objName) {
    Map<String, Object> out = new Map<String, Object>();
    if (fields == null) { return out; }
    for (String key : fields.keySet()) {
        Object v = fields.get(key);
        Schema.SObjectField sf = fmap.get(key.toLowerCase());
        if (sf == null) {
            throw fail('INVALID_FIELD', 'No such field ' + key + ' on ' + objName + '.');
        }
        if (v instanceof String && ((String) v).startsWith('@')) {
            String refName = ((String) v).substring(1);
            if (refs.containsKey(refName)) {
                v = refs.get(refName);
            } else if (sf.getDescribe().getType() == Schema.DisplayType.REFERENCE) {
                throw fail('UNKNOWN_REF', 'Field ' + key + ' refers to "@' + refName + '", but no earlier create in this call has ref "' + refName + '".');
            }
        }
        out.put(sf.getDescribe().getName(), v);
    }
    return out;
}

SObject build(String objName, Map<String, Object> fields, Id recId) {
    Map<String, Object> m = new Map<String, Object>(fields);
    m.put('attributes', new Map<String, Object>{ 'type' => objName });
    if (recId != null) { m.put('Id', recId); }
    return (SObject) JSON.deserialize(JSON.serialize(m), SObject.class);
}

List<String> idList(List<SObject> rows) {
    List<String> ids = new List<String>();
    for (SObject r : rows) { ids.add(String.valueOf(r.Id)); }
    return ids;
}

Map<String, Object> payload = (Map<String, Object>) JSON.deserializeUntyped(payloadJson);
List<Object> ops = (List<Object>) payload.get('operations');
Boolean dryRun = payload.get('dry_run') == true;
String guardPrefix = (String) payload.get('guard_prefix');                 // EXPERIMENT GUARD
Set<Id> tracked = new Set<Id>();                                            // EXPERIMENT GUARD
if (payload.get('tracked_ids') != null) {                                   // EXPERIMENT GUARD
    for (Object o : (List<Object>) payload.get('tracked_ids')) { tracked.add(Id.valueOf(String.valueOf(o))); }
}

Map<String, Id> refs = new Map<String, Id>();
List<Object> results = new List<Object>();
Map<String, Object> outcome;
Integer current = -1;
Savepoint sp = Database.setSavepoint();
try {
    for (Integer i = 0; i < ops.size(); i++) {
        current = i;
        Map<String, Object> op = (Map<String, Object>) ops[i];
        String kind = op.get('op') == null ? '' : String.valueOf(op.get('op'));
        String objName = op.get('object') == null ? '' : String.valueOf(op.get('object'));
        String ref = op.get('ref') == null ? null : String.valueOf(op.get('ref'));
        String recIdStr = op.get('id') == null ? null : String.valueOf(op.get('id'));
        String whereClause = op.get('where') == null ? null : String.valueOf(op.get('where'));
        Schema.SObjectType sot = Schema.getGlobalDescribe().get(objName);
        if (sot == null) { throw fail('INVALID_TYPE', 'Unknown object: ' + objName); }
        Schema.DescribeSObjectResult dsr = sot.getDescribe();
        objName = dsr.getName();
        Map<String, Schema.SObjectField> fmap = dsr.fields.getMap();
        Map<String, Object> fields = resolveRefs((Map<String, Object>) op.get('fields'), refs, fmap, objName);
        if (recIdStr != null && recIdStr.startsWith('@')) {
            String r = recIdStr.substring(1);
            if (!refs.containsKey(r)) { throw fail('UNKNOWN_REF', 'id "' + recIdStr + '" does not name an earlier create in this call.'); }
            recIdStr = refs.get(r);
        }

        List<SObject> targets = new List<SObject>();
        if (kind == 'create') {
            if (recIdStr != null || whereClause != null) { throw fail('INVALID_OPERATION', 'create takes fields, not id or where.'); }
            SObject rec = build(objName, fields, null);
            Database.insert(new List<SObject>{ rec }, true, AccessLevel.USER_MODE);
            if (ref != null) { refs.put(ref, rec.Id); }
            results.add(new Map<String, Object>{ 'index' => i, 'op' => kind, 'object' => objName, 'ref' => ref, 'ids' => new List<String>{ String.valueOf(rec.Id) }, 'matched' => 1 });
            continue;
        }
        if (kind != 'update' && kind != 'delete') { throw fail('INVALID_OPERATION', 'op must be create, update or delete, not "' + kind + '".'); }
        if ((recIdStr == null) == (whereClause == null)) { throw fail('INVALID_OPERATION', kind + ' needs exactly one of id or where.'); }
        if (kind == 'update' && fields.isEmpty()) { throw fail('INVALID_OPERATION', 'update needs fields.'); }

        List<String> nameFields = guardFields(objName, fmap);                // EXPERIMENT GUARD
        String selectList = 'Id';
        for (String f : nameFields) { selectList += ', ' + f; }
        if (whereClause != null) {
            targets = Database.query('SELECT ' + selectList + ' FROM ' + objName + ' WHERE ' + whereClause, AccessLevel.USER_MODE);
        } else {
            Id recId;
            try { recId = Id.valueOf(recIdStr); } catch (Exception badId) { throw fail('INVALID_ID', 'Not a valid record Id: ' + recIdStr); }
            List<SObject> found = Database.query('SELECT ' + selectList + ' FROM ' + objName + ' WHERE Id = :recId', AccessLevel.USER_MODE);
            if (found.isEmpty()) {
                // Let the DML report the real error for a missing or invisible record.
                found = new List<SObject>{ sot.newSObject(recId) };
                tracked.add(recId);                                         // EXPERIMENT GUARD: nothing to protect
            }
            targets = found;
        }
        // EXPERIMENT GUARD
        Integer refused = 0;
        for (SObject row : targets) {
            if (!guardAllows(row, nameFields, tracked, guardPrefix)) { refused++; }
        }
        if (refused > 0) {
            throw fail('EXPERIMENT_GUARD', 'This experiment only allows changes to ZZT records (whose name starts with "' + guardPrefix + '") or records created in this run; ' + refused + ' of the ' + targets.size() + ' rows this ' + kind + ' would touch are not.');
        }
        // END EXPERIMENT GUARD

        if (kind == 'update') {
            List<SObject> recs = new List<SObject>();
            for (SObject row : targets) { recs.add(build(objName, fields, row.Id)); }
            if (!recs.isEmpty()) { Database.update(recs, true, AccessLevel.USER_MODE); }
        } else {
            if (!targets.isEmpty()) { Database.delete(targets, true, AccessLevel.USER_MODE); }
        }
        results.add(new Map<String, Object>{ 'index' => i, 'op' => kind, 'object' => objName, 'ref' => ref, 'ids' => idList(targets), 'matched' => targets.size() });
    }
    if (dryRun) { Database.rollback(sp); }
    outcome = new Map<String, Object>{ 'committed' => !dryRun, 'dry_run' => dryRun, 'results' => results };
} catch (Exception e) {
    Database.rollback(sp);
    Map<String, Object> err = new Map<String, Object>();
    if (e instanceof ZztException) {
        err.put('status_code', ((ZztException) e).code);
        err.put('message', e.getMessage());
        err.put('fields', new List<String>());
    } else if (e instanceof DmlException) {
        DmlException d = (DmlException) e;
        err.put('status_code', String.valueOf(d.getDmlType(0)));
        err.put('message', d.getDmlMessage(0));
        err.put('fields', d.getDmlFieldNames(0));
    } else {
        err.put('status_code', e.getTypeName());
        err.put('message', e.getMessage());
        err.put('fields', new List<String>());
    }
    outcome = new Map<String, Object>{ 'committed' => false, 'rolled_back' => true, 'failed_index' => current, 'error' => err };
}
System.debug(LoggingLevel.ERROR, 'ZZTOUT:' + JSON.serialize(outcome));
