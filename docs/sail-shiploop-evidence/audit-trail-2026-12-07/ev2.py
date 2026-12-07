import json,sys,collections
p=sys.argv[1]
ends=collections.Counter(); wf=collections.Counter(); n=0
for i,line in enumerate(open(p)):
    o=json.loads(line)
    if o.get('type')=='tool_call' and o.get('toolName') in ('write_file','edit_file'):
        ri=o['rawInput']; wf[tuple(sorted(ri.keys()))]+=1
        for k,v in ri.items():
            if isinstance(v,str) and len(v)>=500: wf[(k,len(v))]+=1
    if o.get('type')=='tool_call_update':
        ro=o.get('rawOutput'); s=ro if isinstance(ro,str) else json.dumps(ro)
        if s and len(s)>10000: ends[s[-120:]]+=1; n+=1
        if n==1 and s and len(s)>10000: print('sample',type(ro), (list(ro.keys()) if isinstance(ro,dict) else ''), s[:300]); n+=1
print('write/edit keys',wf.most_common(12))
for k,v in ends.most_common(4): print(v,repr(k))
