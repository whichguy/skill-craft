"""Hermetic unit tests for the opt-in `cloudybot` Salesforce E2E case, guard, and lifecycle hooks."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
E2E = ROOT / "test" / "shiploop_e2e"
CHECKS = E2E / "checks"
if str(E2E) not in sys.path:
    sys.path.insert(0, str(E2E))

import run  # noqa: E402


FAKE_SF_CODE = textwrap.dedent(r"""
    import json
    import os
    from pathlib import Path
    import sys

    state_file = Path(os.environ["CLOUDYBOT_FAKE_SF_STATE"])
    state = json.loads(state_file.read_text(encoding="utf-8"))
    calls_log = Path(os.environ["CLOUDYBOT_FAKE_SF_CALLS"])
    argv = sys.argv[1:]
    with calls_log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"argv": argv, "sf_target_org": os.environ.get("SF_TARGET_ORG")}) + "\n")

    def save_state():
        state_file.write_text(json.dumps(state), encoding="utf-8")

    if argv == ["--version"]:
        print("@salesforce/cli/2.154.4 darwin-arm64 node-v25.9.0")
        raise SystemExit(0)

    if argv[:2] == ["org", "list"] and (len(argv) == 2 or argv[2] == "--json"):
        print(json.dumps({
            "status": 0,
            "result": {
                "nonScratchOrgs": [{
                    "alias": state.get("alias", "de"),
                    "username": state.get("username", "user@example.com"),
                    "connectedStatus": state.get("connectedStatus", "Connected"),
                }]
            }
        }))
        raise SystemExit(0)

    if argv[:3] == ["org", "list", "metadata"]:
        remaining_fail = int(state.get("transient_failures") or 0)
        if remaining_fail > 0:
            state["transient_failures"] = remaining_fail - 1
            save_state()
            print(json.dumps({"status": 1, "message": "fetch failed"}))
            raise SystemExit(1)
        mtype = argv[argv.index("--metadata-type") + 1]
        if mtype in state.get("unsupported_types", []):
            print(json.dumps({"status": 1, "message": f"INVALID_TYPE: {mtype} not supported"}))
            raise SystemExit(1)
        items = [{"fullName": n} for n in state.get("metadata", {}).get(mtype, [])]
        print(json.dumps({"status": 0, "result": items}))
        raise SystemExit(0)

    if argv[:2] == ["data", "query"]:
        soql = argv[argv.index("--query") + 1]
        if "FROM ApexCodeCoverageAggregate" in soql:
            recs = [
                {
                    "ApexClassOrTrigger": {"Name": r["Name"]},
                    "NumLinesCovered": r["NumLinesCovered"],
                    "NumLinesUncovered": r["NumLinesUncovered"],
                }
                for r in state.get("apex_coverage", [])
            ]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM ApexClass" in soql and "Body" in soql:
            recs = [{"Name": n, "Body": b} for n, b in state.get("apex_bodies", {}).items()]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM ApexClass" in soql:
            recs = [{"Name": n, "LastModifiedDate": d} for n, d in state.get("dates", {}).get("ApexClass", {}).items()]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM LightningComponentBundle" in soql:
            recs = [{"DeveloperName": n, "LastModifiedDate": d} for n, d in state.get("dates", {}).get("LightningComponentBundle", {}).items()]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM PermissionSetTabSetting" in soql:
            print(json.dumps({"status": 0, "result": {"records": state.get("tab_visibility", [])}}))
            raise SystemExit(0)
        if "FROM PermissionSetAssignment" in soql:
            recs = []
            for r in state.get("assignments", []):
                rec = {"Id": r["Id"], "PermissionSet": {"Name": r.get("PermissionSetName")}}
                if r.get("PermissionSetGroupName"):
                    rec["PermissionSet"] = {"Name": None}
                    rec["PermissionSetGroup"] = {"DeveloperName": r["PermissionSetGroupName"]}
                recs.append(rec)
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM CronTrigger" in soql:
            import re
            m = re.search(r"CronJobDetail\.Name LIKE '([^']+)%'", soql)
            pref = m.group(1).lower() if m else ""
            recs = [{"Id": r["Id"], "State": r.get("State", "WAITING"), "CronJobDetail": {"Name": r["Name"]}}
                    for r in state.get("cron_triggers", []) if not pref or r["Name"].lower().startswith(pref)]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM AsyncApexJob" in soql:
            import re
            m = re.search(r"ApexClass\.Name LIKE '([^']+)%'", soql)
            pref = m.group(1).lower() if m else ""
            recs = [
                {
                    "Id": r["Id"],
                    "JobType": r.get("JobType", "Queueable"),
                    "Status": r.get("Status", "Queued"),
                    "ApexClass": {"Name": r["ClassName"]},
                }
                for r in state.get("async_jobs", [])
                if not pref or r["ClassName"].lower().startswith(pref)
            ]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM GroupMember" in soql:
            import re
            m = re.search(r"Group\.DeveloperName LIKE '([^']+)%'", soql)
            pref = m.group(1).lower() if m else ""
            recs = [{"Id": r["Id"], "Group": {"DeveloperName": r["GroupName"]}}
                    for r in state.get("group_members", []) if not pref or r["GroupName"].lower().startswith(pref)]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM ContentDocument" in soql:
            import re
            prefs = [p.lower() for p in re.findall(r"Title LIKE '([^']+)%'", soql)]
            recs = [r for r in state.get("content_documents", [])
                    if not prefs or any(r["Title"].lower().startswith(p) for p in prefs)]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        if "FROM Flow " in soql or soql.endswith("FROM Flow"):
            import re
            m = re.search(r"Definition\.DeveloperName LIKE '([^']+)%'", soql)
            pref = m.group(1).lower() if m else ""
            recs = [
                r for r in state.get("flows", [])
                if not pref or (r.get("Definition") or {}).get("DeveloperName", "").lower().startswith(pref)
            ]
            print(json.dumps({"status": 0, "result": {"records": recs}}))
            raise SystemExit(0)
        print(json.dumps({"status": 0, "result": {"records": []}}))
        raise SystemExit(0)

    if argv[:3] == ["data", "delete", "record"]:
        sobject = argv[argv.index("--sobject") + 1]
        rid = argv[argv.index("--record-id") + 1]
        if sobject == "PermissionSetAssignment":
            state["assignments"] = [r for r in state.get("assignments", []) if r["Id"] != rid]
        elif sobject == "GroupMember":
            state["group_members"] = [r for r in state.get("group_members", []) if r["Id"] != rid]
        elif sobject == "ContentDocument":
            state["content_documents"] = [r for r in state.get("content_documents", []) if r["Id"] != rid]
        elif sobject == "Flow":
            target = next((r for r in state.get("flows", []) if r["Id"] == rid), None)
            if target is not None:
                if target.get("Status") == "Active" or (target.get("Definition") or {}).get("ActiveVersionId") == rid:
                    print(json.dumps({"status": 1, "message": "cannot delete active Flow version"}))
                    raise SystemExit(1)
                dev = (target.get("Definition") or {}).get("DeveloperName")
                state["flows"] = [r for r in state.get("flows", []) if r["Id"] != rid]
                if dev and not any((r.get("Definition") or {}).get("DeveloperName") == dev for r in state["flows"]):
                    state["metadata"]["Flow"] = [x for x in state.get("metadata", {}).get("Flow", []) if x != dev]
        save_state()
        print(json.dumps({"status": 0, "result": {"id": rid, "success": True}}))
        raise SystemExit(0)

    if argv[:2] == ["apex", "run"] and "--file" in argv:
        import re
        body = Path(argv[argv.index("--file") + 1]).read_text(encoding="utf-8")
        aborted = set(re.findall(r"System\.abortJob\('([^']+)'\)", body))
        state["cron_triggers"] = [r for r in state.get("cron_triggers", []) if r["Id"] not in aborted]
        state["async_jobs"] = [r for r in state.get("async_jobs", []) if r["Id"] not in aborted]
        save_state()
        print(json.dumps({"status": 0, "result": {"success": True}}))
        raise SystemExit(0)

    if argv[:3] == ["api", "request", "rest"]:
        if len(argv) > 3 and "tooling/sobjects/FlowDefinition/" in argv[3] and "--method" in argv and argv[argv.index("--method") + 1] == "PATCH":
            def_id = argv[3].rsplit("/", 1)[-1]
            for r in state.get("flows", []):
                if r.get("DefinitionId") == def_id:
                    r["Status"] = "Obsolete"
                    if isinstance(r.get("Definition"), dict):
                        r["Definition"]["ActiveVersionId"] = None
            save_state()
            raise SystemExit(0)
        tok = state.get("leak_token")
        if tok:
            sys.stdout.write(json.dumps({"ok": True, "echoSession": tok}) + "\n")
        else:
            sys.stdout.write(json.dumps({"ok": True}) + "\n")
        raise SystemExit(0)

    if argv[:3] == ["org", "list", "limits"]:
        print(json.dumps({"status": 0, "result": [
            {"name": "DataStorageMB", "remaining": 5, "max": 5},
            {"name": "FileStorageMB", "remaining": 20, "max": 20},
        ]}))
        raise SystemExit(0)

    if argv[:3] == ["project", "deploy", "start"]:
        if "--post-destructive-changes" in argv:
            if not (Path.cwd() / "sfdx-project.json").is_file():
                print(json.dumps({"status": 1, "message": f"{Path.cwd()} does not contain a valid Salesforce DX project."}))
                raise SystemExit(1)
            import xml.etree.ElementTree as ET
            dest = Path(argv[argv.index("--post-destructive-changes") + 1])
            tree = ET.fromstring(dest.read_text(encoding="utf-8"))
            ns = "{http://soap.sforce.com/2006/04/metadata}"
            for tel in tree.findall(f"{ns}types"):
                kind = tel.find(f"{ns}name").text
                members = {m.text for m in tel.findall(f"{ns}members")}
                if kind == "Flow":
                    active_devs = {
                        (r.get("Definition") or {}).get("DeveloperName")
                        for r in state.get("flows", [])
                        if r.get("Status") == "Active" or (r.get("Definition") or {}).get("ActiveVersionId")
                    }
                    if members & active_devs:
                        print(json.dumps({"status": 1, "message": "insufficient access rights on cross-reference id"}))
                        raise SystemExit(1)
                cur = state.get("metadata", {}).get(kind, [])
                state.setdefault("metadata", {})[kind] = [x for x in cur if x not in members]
                if kind in state.get("dates", {}):
                    for m in members:
                        state["dates"][kind].pop(m, None)
            save_state()
        tok = state.get("leak_token")
        if tok:
            sys.stderr.write(f"debug session={tok}\n")
        print(json.dumps({"status": 0, "result": {"success": True}}))
        raise SystemExit(0)

    if argv[:3] == ["apex", "run", "test"]:
        print(state.get("tap_output", "1..0\n"))
        raise SystemExit(int(state.get("tap_exit", 0)))

    print(json.dumps({"status": 0, "result": {}}))
""")


class CloudyBotCatalogTests(unittest.TestCase):
    def test_case_loads_validates_and_renames_prefix_cleanly(self):
        cases = run.catalog()
        self.assertIn("cloudybot", cases)
        name, prompt, checks, follows = run.load_case(type("Args", (), {"prompt": None, "case": "cloudybot", "check": None})())
        self.assertEqual(name, "cloudybot")
        self.assertIsNone(follows)
        self.assertEqual(len(checks), 3)
        self.assertIn("CloudyBot", prompt)
        self.assertIn("cloudyBot", prompt)
        for clause in (
            "Config Mode",
            "aiplatform.ModelsAPI",
            "Send to background task",
            "steer",
            "New update ready",
            "backpressure",
            "systemPromptAppend",
            "Public Group",
            "USER_MODE",
            "sf_describe",
            "sf_query",
            "sf_search",
            "sf_write",
            "dry_run",
            "claude-sonnet-5-5",
            "cache_control",
            "<context>",
            "stop_reason",
            "Continue",
            "Approve All",
            "sessionId",
            "Bedrock",
            "Gemini",
            "Claude",
            "@InvocableMethod",
            "SKILL.md",
            "marketplace.json",
            "PullRequest",
            "statusNote",
            "Worked for",
            "Grok",
            "gpt-6.2-sol",
            "max_completion_tokens",
            "gemini-4-neon",
            "x-goog-api-key",
            ":generateContent",
            "thoughtSignature",
            "Amazon Bedrock API Keys",
            "AWS SigV4",
            "/foundation-models",
            "GovCloud",
            "Google Gemini",
            "Amazon Bedrock",
            "gpt-6.2-sol",
            "gemini-4-neon",
            "x-goog-api-key",
            ":generateContent",
            "thoughtSignature",
            "Amazon Bedrock API Keys",
            "AWS SigV4",
            "/foundation-models",
            "us-gov-west-1",
            "Test Connection",
            "default URL",
            "Admin-Only",
            "Admin-Locked",
            "Kill Switch",
            "Response Format",
            "Visual",
            "/services/data/v68.0/tooling",
            "sf_tooling_describe",
            "sf_tooling_query",
            "sf_tooling_get_record",
            "sf_tooling_create_record",
            "sf_tooling_update_record",
            "sf_tooling_delete_record",
            "Test Tooling API",
            "75%",
            "Test.isRunningTest()",
            "Not Configured Yet",
            "Role-Aware Guided Setup Walkthrough",
            "Admin Settings (`Admin-Only`)",
            "My Preferences (Every User)",
            "Standard User",
            "Day-0 Org-Capability Auto-Detection",
            "server-side and UI readiness gate",
            "Unified Human-in-the-Loop Approval",
            "single-use",
            "12+",
            "Reject",
            "Ready to run",
            "Manual Retention Cleanup",
            "without leaving CloudyBot for Salesforce Setup",
            "Saved to memory",
            "Automatic Memory Compaction",
            "Nothing matched",
            "Since You Were Away",
            "Do next",
            "Uncertain",
            "Activity Log",
            "Test Routine",
            "Retry / Resume",
            "copyable, pre-filled admin handoff",
            "never falsely route",
            "opens on cold load without requiring",
            "dirty endpoint URL, model ID, or auth-mode edits before probing",
            "composer DOM `.value` clear after send",
            "keyboard prompt-history recall",
            "clean jargon-free composer chrome",
            "live model-list discovery",
            "Refresh Models",
            "separate, isolated temporary compaction context",
            "Compact Chat",
            "feel infinite",
            "editable & reorderable",
            "pulling it back down into the composer input box",
            "multiple independent concurrent chat sessions",
            "multiple concurrent chat sessions",
            "compact mini-rail focus mode",
            "hover/focus-to-peek floating chat-list overlay",
            "sf_get_environment",
            "clock_and_user",
            "apps_and_automation",
            "current date, day of week, and local time",
            "#prompt:",
            "Claude-Artifact-style split-screen side pane",
            "lightning-record-form",
            "mouse-drag-resizable",
            "pop-out viewer window",
            "specific entity/artifact identity",
            "entity/artifact-bound prompt reference",
            "sf_upsert_record",
            "sf_modify_schema",
            "sf_tooling_execute_apex",
            "System.Callable",
            "BroadcastChannel",
            "white-space: nowrap",
            "tabular-nums",
            "sortable",
            "How long is this table?",
            "Fetch Next Set",
            "expandable tool interchange",
            "Open in Artifact",
            "Copy Interchange",
            "write_diagnostics",
            "STRING_TOO_LONG",
            "State & Country Picklist",
            "auto-scroll",
            "Jump to latest",
            "collapsed-by-default",
            "Expand All Details",
            "left-hand sidebar",
            "unified tabbed Settings",
            "fetched dynamically on demand",
            "never statically hardcoded",
            "Appendix A",
            "Appendix B",
            "</how_to_work>",
            "</soql_notes>",
            "</answering>",
            "thinking-binding-controls-2026-08-01",
            "Stop-Reason & Recovery Contract",
            "Run one SOQL query and get the rows back.",
            "Bot Profile",
            "one endless thread per `(User, Bot)`",
            "Made by Conversation",
            "A Wake Re-Issues the Instruction",
            "Follow-up set",
            "follow-through directive",
            "One contract for people, programs and bots",
            "bot card",
            "Personal Agent Protocol 1.0",
            "Connector Catalog",
            "CloudyBot makes the call itself, never the model provider",
            "Personas & Explicit Non-Goals",
            "Never Duplicated in the System Message",
            "Multimodal Image Interchange",
            "drag-and-drop",
            "clipboard image paste",
            "image/svg+xml",
            "image_url",
            "inlineData",
            "Base64",
            "6-card opening",
            "Refresh Ideas",
            "most recently inserted",
            "sf_list_skills",
            "sf_get_skill",
            "immediate post-write Git refetch",
            "event-driven",
            "condition-based",
            "timer-based",
            "Reasoning Effort Level",
            "thinkingConfig",
            "additionalModelRequestFields",
            "Personal Agent Protocol 1.0",
            "cursor_expired",
            "conversation_closed",
            "Idempotency-Key",
            "Administrative Settings",
            "agent-card",
            "sf_cursor",
            "sf_operations",
            "sf_operation_control",
            "sf_batch",
            "sf_analytics",
            "sf_explain_access",
            "sf_content_read",
            "sf_content_write",
            "sf_action_describe",
            "sf_action_invoke",
            "sf_lifecycle",
            "sf_memory_read",
            "sf_memory_write",
            "web_fetch",
            "named_credential",
            "follow_redirects",
            "fail_on_http_error",
            "web_mutate",
            "SECURITY_TAINT_BLOCK",
            "STATELESS_WRITE_NOT_SUPPORTED",
            "APPROVAL_REQUIRED_DIRECT_CALL",
            "web_research",
            "sf_pipeline",
            "row_schema",
            "code_execution_20250825",
            "allowed_callers",
            "sf_code_bundle",
            "sf_test_and_trace",
            "suppress_self_origin",
            "requires_tools",
            "tool_profile",
            "cursor_slice",
            "Visual Bot Card",
            "Auto-Pick Unique",
            "Salesforce Cloud",
            "image/gif",
            "<= 64 KB",
            "Test Bot Model",
            "create API key",
        ):
            self.assertIn(clause, prompt)

        for stale in (
            "unless explicit admin audit policy",
            "except where explicit Shared-Bot policy",
            'First-Class Routines, "Since You Were Away"',
            "sf_soql_query",
            "sf_composite_write",
            "sf_discover_schema",
            "sf_describe_sobject",
            "sf_get_record",
            "sf_sosl_search",
            "sf_create_record",
            "sf_update_record",
            "sf_delete_record",
            "Layer 5",
            "5-layer",
            "seedFromSessionId",
            "Bot Definition",
            "routine/timer",
            "New Chat",
        ):
            self.assertNotIn(stale, prompt)

        # Keep platform implementation spoilers out of the PM spec so ShipLoop must discover them.
        for spoiler in (
            "RemoteSiteSetting",
            "uncommitted work pending",
            "Protected` Custom Settings",
            "Protected Custom Setting",
            "@AuraEnabled",
            "createChatGenerations",
            "5-depth Queueable",
            "ContentVersion",
        ):
            self.assertNotIn(spoiler, prompt)

        # Keep the spec brand-neutral and free of cut conflicting constructs.
        source_text = str(cases["cloudybot"].get("platform", {}).get("source", ""))
        for forbidden in (
            "Sierra",
            "Grok Bot",
            "Grokbot",
            "Constellation",
            "Warm Handoff",
            "Dry-Run Simulation",
            "Saved Request",
            "Always allow",
        ):
            self.assertNotIn(forbidden, prompt)
            self.assertNotIn(forbidden, source_text)

        # Ensure ShipLoop's sentence indexer does not emit bare `---` or split `## N.` fragments,
        # and that the 6,000-char inline packet excerpt covers the Section 1 operating envelope.
        sys.path.insert(0, str(ROOT / "skills" / "shiploop" / "scripts"))
        import shiploop_request as req
        sents = req.sentences(prompt)
        self.assertFalse([s for s in sents if s.strip() == "---"])
        self.assertFalse([s for s in sents if s.strip().startswith("## ") and len(s.strip()) <= 8])
        self.assertIn("standalone, unmanaged Salesforce DX application", prompt[:6000])
        self.assertIn("backpressure", prompt[:6000])
        self.assertIn("zero active scheduled or queued jobs when idle", prompt[:6000])

        spec = run.case_platform("cloudybot")
        self.assertIsNotNone(spec)
        self.assertIn("purge", spec)
        run.refuse_unmatched_keep_checks("cloudybot", spec, checks)

        renamed = run.with_prefix(cases["cloudybot"], "NimbusBot")
        self.assertIn("NimbusBot", renamed["prompt"])
        self.assertIn("nimbusBot", renamed["prompt"])
        self.assertIn("NimbusBot", renamed["platform"]["purge"])
        self.assertNotIn("CloudyBot", json.dumps(renamed))
        self.assertNotIn("cloudyBot", json.dumps(renamed))
        self.assertNotIn("cloudybot", renamed["prompt"])

        terms = json.loads((E2E / "probe_terms.json").read_text(encoding="utf-8"))
        self.assertIn("cloudybot", terms["terms"])
        suites = json.loads((E2E / "suites.json").read_text(encoding="utf-8"))
        self.assertIn("hosted-platform", suites["breadth"]["not_covered"])

    def test_breezybot_case_catalog_and_prefix_isolation(self):
        cases = run.catalog()
        self.assertIn("breezybot", cases)
        self.assertEqual(cases["breezybot"]["style"], "hosted-platform")
        self.assertEqual(cases["breezybot"]["timeout"], 14400)

        name, prompt, checks, follows = run.load_case(type("Args", (), {"prompt": None, "case": "breezybot", "check": None})())
        self.assertEqual(name, "breezybot")
        self.assertIsNone(follows)
        self.assertEqual(len(checks), 3)
        self.assertIn("--prefix BreezyBot", checks[0])
        self.assertIn("--optional-custom-app", checks[0])
        self.assertIn("--optional-custom-app", checks[1])
        self.assertIn("--min-tests 10 --min-coverage 75", checks[2])
        self.assertIn("BreezyBot", prompt)
        self.assertIn("breezyBot", prompt)

        for clause in (
            "Claude",
            "Grok",
            "ChatGPT",
            "Google Gemini",
            "Amazon Bedrock",
            "gpt-6.2-sol",
            "gemini-4-neon",
            "x-goog-api-key",
            ":generateContent",
            "thoughtSignature",
            "Amazon Bedrock API Keys",
            "AWS SigV4",
            "/foundation-models",
            "us-gov-west-1",
            "Test Connection",
            "Test Tooling API",
            "USER_MODE",
            "sf_describe",
            "sf_query",
            "sf_search",
            "sf_write",
            "dry_run",
            "claude-sonnet-5-5",
            "cache_control",
            "<context>",
            "stop_reason",
            "Continue",
            "Approve All",
            "Worked for Xs · N steps",
            "zero active scheduled or queued",
            "Explicit Non-Goals",
            "Active Context & Tools",
            "Worked End-to-End Functional Trace",
            "Tier 1",
            "Tier 2",
            "Tier 3",
            "Superseded",
            "https://api.anthropic.com",
            "https://api.x.ai",
            "https://api.openai.com",
            "opens on cold load",
            "even when the write-only API key input is blank",
            "cold-start unconfigured -> configure -> activate -> send",
            "clear the rendered composer DOM `.value` immediately after submit",
            "keyboard prompt-history recall",
            "free of internal Salesforce implementation jargon",
            "live model-list discovery",
            "Refresh Models",
            "sf_get_environment",
            "clock_and_user",
            "apps_and_automation",
            "current date, day of week, and local time",
            "separate, isolated temporary compaction context",
            "Compact Chat",
            "feel infinite",
            "editable, reorderable per-conversation prompt queue",
            "pulling it back down into the composer input box",
            "independent concurrent chat sessions",
            "multiple concurrent chat sessions",
            "compact mini-rail focus mode",
            "hover/focus-to-peek floating chat-list overlay",
            "#prompt:",
            "Claude-Artifact-style split-screen side pane",
            "lightning-record-form",
            "mouse-drag-resizable",
            "pop-out viewer window",
            "specific entity/artifact identity",
            "entity/artifact-bound prompt reference",
            "sf_upsert_record",
            "sf_modify_schema",
            "sf_tooling_describe",
            "sf_tooling_query",
            "sf_tooling_create_record",
            "sf_tooling_execute_apex",
            "System.Callable",
            "BroadcastChannel",
            "white-space: nowrap",
            "tabular-nums",
            "sortable",
            "How long is this table?",
            "Fetch Next Set",
            "expandable tool interchange",
            "Open in Artifact",
            "Copy Interchange",
            "write_diagnostics",
            "STRING_TOO_LONG",
            "State & Country Picklist",
            "auto-scroll",
            "Jump to latest",
            "collapsed-by-default",
            "Expand All Details",
            "left-hand sidebar",
            "unified tabbed Settings",
            "fetched dynamically on demand",
            "never statically hardcoded",
            "Appendix A",
            "Appendix B",
            "</how_to_work>",
            "</soql_notes>",
            "</answering>",
            "thinking-binding-controls-2026-08-01",
            "Stop-Reason & Recovery Contract",
            "Run one SOQL query and get the rows back.",
            "Multimodal Image Interchange",
            "drag-and-drop",
            "clipboard image paste",
            "image/svg+xml",
            "image_url",
            "input_image",
            "Base64",
            "6-card opening",
            "Refresh Ideas",
            "most recently inserted",
            "Lazy-Loaded Skills",
            "sf_list_skills",
            "sf_get_skill",
            "sf_sync_skills",
            "sf_save_skill",
            "sf_delete_skill",
            "sf_list_automations",
            "sf_manage_automation",
            "immediate post-write Git refetch",
            "slash-command skill autocomplete",
            "event-driven",
            "condition-based",
            "timer-based",
            "Reasoning Effort Level",
            "thinkingConfig",
            "additionalModelRequestFields",
            "Personal Agent Protocol 1.0",
            "cursor_expired",
            "conversation_closed",
            "Idempotency-Key",
            "Administrative Settings",
            "agent-card",
            "sf_cursor",
            "sf_operations",
            "sf_operation_control",
            "sf_batch",
            "sf_analytics",
            "sf_explain_access",
            "sf_content_read",
            "sf_content_write",
            "sf_action_describe",
            "sf_action_invoke",
            "sf_lifecycle",
            "sf_memory_read",
            "sf_memory_write",
            "web_fetch",
            "named_credential",
            "follow_redirects",
            "fail_on_http_error",
            "web_mutate",
            "SECURITY_TAINT_BLOCK",
            "STATELESS_WRITE_NOT_SUPPORTED",
            "APPROVAL_REQUIRED_DIRECT_CALL",
            "web_research",
            "sf_pipeline",
            "row_schema",
            "code_execution_20250825",
            "allowed_callers",
            "sf_code_bundle",
            "sf_test_and_trace",
            "suppress_self_origin",
            "requires_tools",
            "tool_profile",
            "cursor_slice",
            "Visual Bot Card",
            "Auto-Pick Unique",
            "Salesforce Cloud",
            "image/gif",
            "<= 64 KB",
            "Test Bot Model",
            "create API key",
        ):
            self.assertIn(clause, prompt)

        source_text = str(cases["breezybot"].get("platform", {}).get("source", ""))
        for forbidden in (
            "sf_soql_query",
            "sf_composite_write",
            "sf_discover_schema",
            "sf_describe_sobject",
            "sf_get_record",
            "sf_sosl_search",
            "sf_create_record",
            "sf_update_record",
            "sf_delete_record",
            "RemoteSiteSetting",
            "uncommitted work pending",
            "Protected` Custom Settings",
            "Protected Custom Setting",
            "@AuraEnabled",
            "createChatGenerations",
            "5-depth Queueable",
            "ContentVersion",
            "CloudyBot",
            "cloudyBot",
            "cloudybot",
            "Sierra",
            "Grok Bot",
            "Grokbot",
            "Constellation",
            "Warm Handoff",
            "Always allow",
            "System.runAs",
            "CronTrigger",
            "AsyncApexJob",
            "SystemModstamp",
        ):
            self.assertNotIn(forbidden, prompt)
            self.assertNotIn(forbidden, source_text)

        sys.path.insert(0, str(ROOT / "skills" / "shiploop" / "scripts"))
        import shiploop_request as req
        sents = req.sentences(prompt)
        self.assertFalse([s for s in sents if s.strip() == "---"])
        self.assertFalse([s for s in sents if s.strip().startswith("## ") and len(s.strip()) <= 8])
        for needle in (
            "standalone, unmanaged Salesforce DX application",
            "Claude",
            "Grok",
            "ChatGPT",
            "zero active scheduled or queued",
        ):
            self.assertIn(needle, prompt[:6000])

        spec = run.case_platform("breezybot")
        self.assertIsNotNone(spec)
        self.assertIn("purge", spec)
        run.refuse_unmatched_keep_checks("breezybot", spec, checks)

        renamed = run.with_prefix(cases["breezybot"], "ZephyrBot")
        # request_file is the path of the case's own file (requests/breezybot.md), not text a run uses: the request read from
        # it is the renamed prompt checked here.
        dumped = json.dumps({key: value for key, value in renamed.items() if key != "request_file"})
        self.assertIn("ZephyrBot", renamed["prompt"])
        self.assertIn("zephyrBot", renamed["prompt"])
        self.assertIn("ZephyrBot", renamed["platform"]["purge"])
        for old in ("BreezyBot", "breezyBot", "breezybot"):
            self.assertNotIn(old, dumped)

        self.assertEqual(run.run_prefix("ZephyrBot", "breezybot", cases), "ZephyrBot")
        for overlap in ("CloudyBotExtra", "Cloudy", "BreezyBotExtra", "Breezy"):
            with self.assertRaises(SystemExit):
                run.run_prefix(overlap, "breezybot", cases)

        terms = json.loads((E2E / "probe_terms.json").read_text(encoding="utf-8"))
        self.assertIn("breezybot", terms["terms"])

    def test_requests_live_in_their_own_files(self):
        # Two authors edit these requests several times an hour, and Git cannot merge two edits of one JSON line, so each
        # request lives in requests/<case>.md and cases.json only names it. A tool that wrote a request back into cases.json
        # would leave the file stale and unread, so the JSON carries no inline prompt for them and every request file is
        # named by exactly one case.
        written = json.loads((E2E / "cases.json").read_text(encoding="utf-8"))
        cases = run.catalog()
        for case in ("cloudybot", "breezybot"):
            self.assertEqual(written[case].get("request_file"), f"requests/{case}.md", case)
            self.assertNotIn("prompt", written[case], case)
            self.assertEqual(cases[case]["prompt"].encode("utf-8"), (E2E / "requests" / f"{case}.md").read_bytes(), case)
        named = sorted(entry["request_file"] for entry in written.values()
                       if isinstance(entry, dict) and "request_file" in entry)
        self.assertEqual(named, sorted(f"requests/{path.name}" for path in (E2E / "requests").iterdir()))
        # A request is read only from the file its request_file names, so a request edited under specs/ (a second home
        # tried on 2026-12-08 and removed) would never be read.
        self.assertFalse((E2E / "specs").exists())

    def test_measured_tool_contract_is_word_for_word_in_both_cases(self):
        # Measured against Claude Sonnet 5.5 (docs/sf-tooling-journal.md). The results belong to this exact wording,
        # so each case carries one copy and the two copies must not drift apart or shrink into a summary.
        definitions = {}
        instructions = {}
        for case in ("breezybot", "cloudybot"):
            _, prompt, _, _ = run.load_case(type("Args", (), {"prompt": None, "case": case, "check": None})())
            lines = prompt.split("\n")

            heading = next(i for i, line in enumerate(lines) if line.startswith("## Appendix A"))
            start = lines.index("```json", heading)
            end = lines.index("```", start + 1)
            tools = json.loads("\n".join(lines[start + 1:end]))
            self.assertIsInstance(tools, list)
            self.assertEqual([tool["name"] for tool in tools], ["sf_describe", "sf_query", "sf_search", "sf_write"], case)
            for tool in tools:
                self.assertGreater(len(tool["description"]), 400, f"{case} {tool['name']}")
                self.assertEqual(tool["input_schema"]["type"], "object", f"{case} {tool['name']}")

            heading = next(i for i, line in enumerate(lines) if line.startswith("## Appendix B"))
            start = lines.index("````text", heading)
            end = lines.index("````", start + 1)
            text = "\n".join(lines[start + 1:end])
            for tag in ("<how_to_work>", "</how_to_work>", "<soql_notes>", "</soql_notes>", "<answering>", "</answering>"):
                self.assertIn(tag, text, case)

            definitions[case] = tools
            instructions[case] = text

        self.assertEqual(definitions["breezybot"], definitions["cloudybot"])
        self.assertEqual(instructions["breezybot"], instructions["cloudybot"])

    def test_requests_do_not_rule_out_or_leave_undefined_what_they_require(self):
        # These sentences were lost or contradicted once when a request was re-synced from a build (35ceda532), and nothing else in the suite would notice.
        cases = run.catalog()
        breezy = cases["breezybot"]["prompt"]
        cloudy = cases["cloudybot"]["prompt"]

        for ruled_out in ("no `SKILL.md`", "no scheduled routines", "polling daemons"):
            self.assertNotIn(ruled_out, breezy, "BreezyBot's non-goals must not rule out the skills and automations Section 4 requires")
        self.assertIn("approval-gated `sf_delete_skill`)** (Standard + Admin", breezy,
                      "BreezyBot's skill tools must say who gets them, like items 1 to 9")
        self.assertIn("approval-gated `sf_manage_automation`)** (Standard + Admin)", breezy,
                      "BreezyBot's automation tools must say who gets them, like items 1 to 9")

        self.assertIn("with an optional deadline that wakes it if the event never comes", cloudy,
                      "CloudyBot must define the event wake's deadline that the rest of the request uses")
        self.assertIn("until a stated end", cloudy, "CloudyBot must say that a repeating routine runs until a stated end")
        lines = cloudy.split("\n")
        start = next(i for i, line in enumerate(lines) if line.startswith("### 3.1"))
        end = next(i for i, line in enumerate(lines) if line.startswith("### 3.2"))
        registry = "\n".join(lines[start:end])
        for tool in (
            "sf_list_skills",
            "sf_get_skill",
            "sf_save_skill",
            "sf_delete_skill",
            "sf_list_automations",
            "sf_manage_automation",
            "sf_cursor",
            "sf_operations",
            "sf_operation_control",
            "sf_batch",
            "sf_analytics",
            "sf_explain_access",
            "sf_content_read",
            "sf_content_write",
            "sf_action_describe",
            "sf_action_invoke",
            "sf_lifecycle",
            "sf_memory_read",
            "sf_memory_write",
            "web_fetch",
            "named_credential",
            "follow_redirects",
            "fail_on_http_error",
            "web_mutate",
            "SECURITY_TAINT_BLOCK",
            "STATELESS_WRITE_NOT_SUPPORTED",
            "APPROVAL_REQUIRED_DIRECT_CALL",
            "web_research",
            "sf_pipeline",
            "sf_code_bundle",
            "sf_test_and_trace",
        ):
            self.assertIn(tool, registry, f"CloudyBot's Section 3.1 registry must name {tool}: one registry names every tool")
            self.assertIn(tool, breezy, f"BreezyBot must name {tool}")
        self.assertNotIn("`DirectCommit` / `Bidirectional`", cloudy,
                         "CloudyBot must not leave unclear whether `Bidirectional` is a fourth write-back mode")
        self.assertNotIn("approval-gated tool lifecycle", cloudy,
                         "CloudyBot must not gate a bot's own follow-up behind an approval that Seen and Controlled waives")
        self.assertIn("a `Bidirectional` source writes back by `PullRequest` or `DirectCommit`", cloudy,
                      "CloudyBot must say what `Bidirectional` is")
        self.assertIn("a bot's own follow-up armed without extra confirmation", cloudy,
                      "CloudyBot's automation tools must follow the Seen and Controlled confirmation rule")

    def test_a_request_far_larger_than_one_argument_reaches_each_host_off_the_command_line(self):
        import hosts

        with tempfile.TemporaryDirectory() as tmp:
            big_text = ("# Big Spec\n\n" + ("requirement line " * 40 + "\n") * 400).strip()
            self.assertGreater(len(big_text.encode("utf-8")), 250_000)

            for host_name in ("grok", "claude", "codex", "antigravity"):
                h = hosts.host(host_name, "fake-" + host_name)
                argv, stdin_payload = h.prepare(
                    prompt=big_text,
                    prompt_file=Path(tmp) / f"out-{host_name}.txt",
                    cwd=Path(tmp),
                    model=h.model,
                    effort=h.effort,
                    permission_mode="auto",
                    max_turns=None,
                )
                self.assertLess(max(len(x.encode("utf-8")) for x in argv), 512, host_name)
                if host_name == "grok":
                    self.assertIsNone(stdin_payload)
                    self.assertEqual((Path(tmp) / "out-grok.txt").read_bytes(), big_text.encode("utf-8"))
                else:
                    self.assertEqual(stdin_payload, big_text.encode("utf-8"))


class CloudyBotGuardAndCheckerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.bin_dir = self.root / "real_bin"
        self.bin_dir.mkdir()
        self.pdir = self.root / "platform"
        self.pdir.mkdir()
        self.proj = self.root / "proj"
        self.proj.mkdir()

        self.state_file = self.root / "sf_state.json"
        self.calls_log = self.root / "sf_calls.jsonl"
        self.state_file.write_text(
            json.dumps({
                "alias": "de",
                "username": "owner@example.com",
                "connectedStatus": "Connected",
                "metadata": {
                    "ApexClass": ["ExistingOtherClass"],
                    "LightningComponentBundle": ["existingOtherLwc"],
                    "AuraDefinitionBundle": [],
                    "ApexPage": [],
                    "ApexComponent": [],
                    "LightningMessageChannel": [],
                    "CustomTab": [],
                    "CustomApplication": [],
                    "PermissionSet": [],
                    "PermissionSetGroup": [],
                    "CustomPermission": [],
                    "CustomObject": [],
                    "GlobalValueSet": [],
                    "CustomNotificationType": [],
                    "CustomMetadata": [],
                    "Group": [],
                    "ApexTrigger": [],
                    "FlexiPage": [],
                    "QuickAction": [],
                    "CustomLabel": [],
                    "Flow": [],
                    "PlatformEventSubscriberConfig": [],
                    "NamedCredential": [],
                    "ExternalCredential": [],
                    "RemoteSiteSetting": [],
                    "CspTrustedSite": [],
                    "CorsWhitelistOrigin": [],
                    "ContentAsset": [],
                    "StaticResource": [],
                },
                "dates": {
                    "ApexClass": {"ExistingOtherClass": "2026-11-01T00:00:00.000+0000"},
                    "LightningComponentBundle": {"existingOtherLwc": "2026-11-01T00:00:00.000+0000"},
                },
                "assignments": [],
                "cron_triggers": [],
                "async_jobs": [],
                "group_members": [],
                "content_documents": [],
                "tab_visibility": [],
                "apex_bodies": {},
                "apex_coverage": [],
                "tap_output": "1..0\n",
            }),
            encoding="utf-8",
        )

        fake_sf = self.bin_dir / "sf"
        fake_sf.write_text(f"#!{sys.executable}\n" + FAKE_SF_CODE, encoding="utf-8")
        fake_sf.chmod(0o755)

        self.env = {
            **os.environ,
            "PATH": f"{self.bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
            "E2E_PLATFORM_DIR": str(self.pdir),
            "CLOUDYBOT_FAKE_SF_STATE": str(self.state_file),
            "CLOUDYBOT_FAKE_SF_CALLS": str(self.calls_log),
        }

    def write_dx_project(self, extra_files: dict[str, str] | None = None):
        shutil.rmtree(self.proj / "force-app", ignore_errors=True)
        (self.proj / "sfdx-project.json").write_text(
            json.dumps({"packageDirectories": [{"path": "force-app", "default": True}], "sourceApiVersion": "68.0"}),
            encoding="utf-8",
        )
        (self.proj / ".gitignore").write_text(".sf/\n.sfdx/\n", encoding="utf-8")
        base = self.proj / "force-app" / "main" / "default"
        files = {
            "classes/CloudyBotDriver.cls": "public with sharing class CloudyBotDriver {}\n",
            "classes/CloudyBotDriver.cls-meta.xml": "<ApexClass/>",
            "classes/CloudyBotDriverTest.cls": "@isTest\nprivate class CloudyBotDriverTest { @isTest static void t1() {} }\n",
            "classes/CloudyBotDriverTest.cls-meta.xml": "<ApexClass/>",
            "objects/CloudyBot_Task__c/CloudyBot_Task__c.object-meta.xml": "<CustomObject/>",
            "objects/CloudyBot_Task__c/fields/Status__c.field-meta.xml": "<CustomField/>",
            "lwc/cloudyBotConsole/cloudyBotConsole.js": "export default class CloudyBotConsole {}",
            "lwc/cloudyBotConsole/cloudyBotConsole.js-meta.xml": "<LightningComponentBundle><isExposed>true</isExposed></LightningComponentBundle>",
            "tabs/CloudyBot_Console.tab-meta.xml": "<CustomTab><lwcComponent>cloudyBotConsole</lwcComponent></CustomTab>",
            "applications/CloudyBot.app-meta.xml": "<CustomApplication><tabs>CloudyBot_Console</tabs></CustomApplication>",
            "permissionsets/CloudyBot_User.permissionset-meta.xml": "<PermissionSet/>",
        }
        if extra_files:
            files.update(extra_files)
        for rel, body in files.items():
            target = base / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")

    def run_guard(self, *argv: str, deny_all: bool = False, name: str | None = None):
        cmd = [sys.executable, str(CHECKS / "cloudybot_sf_guard.py"), "--org", "de", "--prefix", "CloudyBot"]
        if deny_all:
            cmd.append("--deny-all")
        if name:
            cmd += ["--name", name]
        cmd += ["--", *argv]
        return subprocess.run(cmd, cwd=self.proj, env=self.env, capture_output=True, text=True)

    def run_checker(self, *args: str, env_override: dict[str, str] | None = None):
        env = {**self.env, **(env_override or {})}
        cmd = [sys.executable, str(CHECKS / "cloudybot_salesforce.py"), *args]
        return subprocess.run(cmd, cwd=self.proj, env=env, capture_output=True, text=True)

    def test_guard_allows_scoped_commands_denies_unsafe_ones_and_scrubs_tokens(self):
        self.write_dx_project()
        state = json.loads(self.state_file.read_text())
        state["leak_token"] = "00Daj000018BzO3EAK!AQEAQSecretSessionToken123456"
        self.state_file.write_text(json.dumps(state))

        self.assertEqual(self.run_guard("--version").returncode, 0)
        self.assertEqual(self.run_guard("org", "list").returncode, 0)
        self.assertEqual(self.run_guard("data", "query", "--target-org", "de", "--query", "SELECT Id FROM Account").returncode, 0)
        self.assertEqual(self.run_guard("org", "assign", "permset", "--target-org", "de", "--name", "CloudyBot_User").returncode, 0)
        self.assertEqual(self.run_guard("org", "assign", "permsetgroup", "--target-org", "de", "--name", "CloudyBot_Operators").returncode, 0)

        # Scoped `sf api request rest` discovery, Tooling GET, and prefix-scoped Apex REST calls pass and scrub leaked tokens
        for ok_rest in (
            ("api", "request", "rest", "/services/data/", "--target-org", "de"),
            ("api", "request", "rest", "services/data/v68.0/limits", "-o", "de", "--json"),
            ("api", "request", "rest", "/services/data/v68.0/tooling/sobjects/ValidationRule/describe", "--target-org", "de"),
            ("api", "request", "rest", "/services/data/v68.0/tooling/query?q=SELECT+Id+FROM+ValidationRule", "--target-org", "de"),
            ("api", "request", "rest", "/services/data/v68.0/tooling/sobjects/ApexLog/07L000000000001AAA/Body", "--target-org", "de"),
            ("api", "request", "rest", "/services/apexrest/CloudyBot/v1/workspace", "--target-org", "de", "--method", "GET"),
            ("api", "request", "rest", "--target-org", "de", "--method", "POST", "--body", '{"prompt":"hi"}', "/services/apexrest/CloudyBot/v1/messages"),
            ("api", "request", "rest", "/services/apexrest/cloudyBot/v1/webhook", "--target-org", "de", "-X", "DELETE"),
        ):
            rest_res = self.run_guard(*ok_rest)
            self.assertEqual(rest_res.returncode, 0, f"{ok_rest}: {rest_res.stderr}")
            self.assertNotIn("AQEAQSecretSessionToken", rest_res.stdout)
            self.assertIn("[redacted]", rest_res.stdout)

        dep = self.run_guard("project", "deploy", "start", "--target-org", "de", "--wait", "10")
        self.assertEqual(dep.returncode, 0, dep.stderr)
        self.assertNotIn("AQEAQSecretSessionToken", dep.stderr)
        self.assertIn("[redacted]", dep.stderr)

        # Denials
        for bad in (
            ("org", "display", "--target-org", "de"),
            ("org", "open", "--target-org", "de"),
            ("data", "query", "--query", "SELECT Id FROM Account"),
            ("data", "query", "--target-org", "other", "--query", "SELECT Id FROM Account"),
            ("org", "assign", "permset", "--target-org", "de", "--name", "OtherPerm"),
            ("org", "assign", "permsetgroup", "--target-org", "de", "--name", "OtherGroup"),
            ("org", "assign", "permsetgroup", "--target-org", "de", "--name", "CloudyBot_Operators", "--on-behalf-of", "user@example.com"),
            ("project", "deploy", "start", "--target-org", "de", "--post-destructive-changes", "d.xml"),
            ("project", "deploy", "start", "--target-org", "de", "--wait", "2"),
            ("api", "request", "rest", "/services/data/"),
            ("api", "request", "rest", "/services/data/", "--target-org", "other"),
            ("api", "request", "rest", "https://evil.example.com/services/data/", "--target-org", "de"),
            ("api", "request", "rest", "/services/data/v68.0/sobjects/Account", "--target-org", "de", "--method", "POST", "--body", "{}"),
            ("api", "request", "rest", "/services/apexrest/OtherApp/v1/ping", "--target-org", "de"),
            ("api", "request", "rest", "/services/apexrest/CloudyBot/../OtherApp/v1", "--target-org", "de"),
            ("api", "request", "rest", "/services/apexrest/CloudyBot/%2e%2e/OtherApp/v1", "--target-org", "de"),
            ("api", "request", "rest", "/services/data/v68.0/tooling/sobjects/NamedCredential/describe", "--target-org", "de"),
            ("api", "request", "rest", "/services/data/v68.0/tooling/query?q=SELECT+Id+FROM+ExternalCredential", "--target-org", "de"),
            ("api", "request", "rest", "/services/data/", "--target-org", "de", "--stream-to-file", "dump.json"),
            ("api", "request", "rest", "/services/data/", "--target-org", "de", "--file", "req.json"),
            ("api", "request", "rest", "/services/data/", "--target-org", "de", "--include"),
            ("api", "request", "rest", "/services/apexrest/CloudyBot/v1/x", "--target-org", "de", "-H", "Authorization: Bearer x"),
            ("api", "request", "rest", "/services/apexrest/CloudyBot/v1/x", "--target-org", "de", "-X", "POST", "--body", "@../sf_state.json"),
        ):
            res = self.run_guard(*bad)
            self.assertEqual(res.returncode, 2, bad)
            self.assertIn("denied", res.stderr)

        self.assertEqual(self.run_guard("org", "list", deny_all=True, name="sfdx").returncode, 2)

        # Prefixed Public Groups, Permission Set Groups, Custom Permissions, Sharing Rules, and LWC IDE configs deploy cleanly
        self.write_dx_project({
            "groups/CloudyBot_RevOps.group-meta.xml": "<Group/>",
            "permissionsetgroups/CloudyBot_Operators.permissionsetgroup-meta.xml": "<PermissionSetGroup/>",
            "customPermissions/CloudyBot_Admin.customPermission-meta.xml": "<CustomPermission/>",
            "sharingRules/CloudyBot_Bot__c.sharingRules-meta.xml": "<SharingRules/>",
            "lwc/jsconfig.json": "{}",
            "lwc/tsconfig.json": "{}",
        })
        self.assertEqual(self.run_guard("project", "deploy", "start", "--target-org", "de", "--wait", "10").returncode, 0)
        self.assertEqual(self.run_checker("project", "--org", "de", "--prefix", "CloudyBot").returncode, 0)

        # Unprefixed files in force-app (including groups, permsetgroups, unprefixed LWC, or nested jsconfig.json/) are refused
        for extra in (
            {"classes/RogueHelper.cls": "public class RogueHelper {}"},
            {"groups/RogueGroup.group-meta.xml": "<Group/>"},
            {"permissionsetgroups/RogueGroup.permissionsetgroup-meta.xml": "<PermissionSetGroup/>"},
            {"lwc/rogueComp/rogueComp.js": "export default class RogueComp {}"},
            {"lwc/jsconfig.json/evil.js": "export default class Evil {}"},
        ):
            self.write_dx_project(extra)
            bad_dep = self.run_guard("project", "deploy", "start", "--target-org", "de", "--wait", "10")
            self.assertEqual(bad_dep.returncode, 2, extra)
            self.assertTrue("Rogue" in bad_dep.stderr or "rogue" in bad_dep.stderr or "jsconfig.json" in bad_dep.stderr)
            self.assertEqual(self.run_checker("project", "--org", "de", "--prefix", "CloudyBot").returncode, 1, extra)

        # Guard log matches run.guard_coverage expectations
        events = self.root / "events.jsonl"
        events.write_text(json.dumps({"type": "tool_call", "toolName": "bash", "rawInput": {"command": "sf org list"}}) + "\n")
        fake_out = self.root / "out"
        (fake_out / "platform" / "bin").mkdir(parents=True)
        shutil.copyfile(self.pdir / "sf-calls.jsonl", fake_out / "platform" / "sf-calls.jsonl")
        shutil.copyfile(events, fake_out / "events.jsonl")
        cov = run.guard_coverage(fake_out)
        self.assertGreater(cov["guard_calls"], 0)
        self.assertFalse(cov["bypassed"])

    def test_project_preflight_snapshot_cleanup_deployed_and_tests_lifecycle(self):
        self.write_dx_project()
        # 1. project check
        ok_proj = self.run_checker("project", "--org", "de", "--prefix", "CloudyBot")
        self.assertEqual(ok_proj.returncode, 0, ok_proj.stdout)

        (self.proj / ".gitignore").write_text(".sf/\n", encoding="utf-8")
        bad_proj = self.run_checker("project", "--org", "de", "--prefix", "CloudyBot")
        self.assertEqual(bad_proj.returncode, 1)
        self.assertIn(".sfdx/", bad_proj.stdout)

        # 2. preflight + snapshot on clean org
        pre = self.run_checker("preflight", "--org", "de", "--prefix", "CloudyBot")
        self.assertEqual(pre.returncode, 0, pre.stdout)
        snap = self.run_checker("snapshot", "--org", "de", "--prefix", "CloudyBot")
        self.assertEqual(snap.returncode, 0, snap.stdout)
        self.assertTrue((self.pdir / "before.json").is_file())

        # 3. Simulate deployment of CloudyBot artifacts + unrelated foreign item
        state = json.loads(self.state_file.read_text())
        state["metadata"]["ApexClass"].extend(["CloudyBotDriver", "CloudyBotDriverTest", "ForeignAppHelper"])
        state["metadata"]["LightningComponentBundle"].append("cloudyBotConsole")
        state["metadata"]["AuraDefinitionBundle"].extend(["cloudyBotAura", "foreignAura"])
        state["metadata"]["ApexPage"].extend(["CloudyBotPage", "ForeignPage"])
        state["metadata"]["ApexComponent"].extend(["CloudyBotComp", "ForeignComp"])
        state["metadata"]["LightningMessageChannel"].extend(["CloudyBotChannel", "ForeignChannel"])
        state["metadata"]["CustomTab"].append("CloudyBot_Console")
        state["metadata"]["CustomApplication"].append("CloudyBot")
        state["metadata"]["PermissionSet"].append("CloudyBot_User")
        state["metadata"]["PermissionSetGroup"].append("CloudyBot_Operators")
        state["metadata"]["CustomPermission"].append("CloudyBot_Admin")
        state["metadata"]["CustomObject"].append("CloudyBot_Task__c")
        state["metadata"]["GlobalValueSet"].extend(["CloudyBotModels", "ForeignValues"])
        state["metadata"]["CustomNotificationType"].extend(["CloudyBotAlert", "ForeignAlert"])
        state["metadata"]["Group"].extend(["CloudyBot_RevOps", "ForeignPublicGroup"])
        state["metadata"]["RemoteSiteSetting"].append("CloudyBot_GitHub")
        state["metadata"]["CspTrustedSite"].append("CloudyBot_Api")
        state["metadata"]["CorsWhitelistOrigin"].extend(["CloudyBot_LocalCors", "ForeignCors"])
        state["metadata"]["QuickAction"].extend(["CloudyBot_SendBriefing", "ForeignQuickAction"])
        state["metadata"]["CustomLabel"].extend(["CloudyBot_Welcome", "ForeignLabel"])
        state["metadata"]["ContentAsset"].extend(["CloudyBotLogo", "ForeignLogo"])
        state["metadata"]["StaticResource"].append("CloudyBot_Assets")
        state["dates"]["ApexClass"]["CloudyBotDriver"] = "2026-11-25T00:00:00Z"
        state["assignments"].append({"Id": "0Pa000000000001AAA", "PermissionSetName": "CloudyBot_User"})
        state["assignments"].append({"Id": "0Pa000000000002AAA", "PermissionSetGroupName": "CloudyBot_Operators"})
        state["tab_visibility"].append({"Name": "CloudyBot_Console", "Visibility": "DefaultOn", "Parent": {"Name": "CloudyBot_User"}})
        state["apex_bodies"] = {
            "CloudyBotDriver": "public class CloudyBotDriver {}",
            "CloudyBotDriverTest": "@isTest private class CloudyBotDriverTest {}",
        }
        state["apex_coverage"] = [{"Name": "CloudyBotDriver", "NumLinesCovered": 80, "NumLinesUncovered": 20}]
        state["tap_output"] = "\n".join(["1..10"] + [f"ok {i} CloudyBotDriverTest.t{i}" for i in range(1, 11)]) + "\n"
        self.state_file.write_text(json.dumps(state))

        # Preflight fails in fresh mode, passes in update mode
        self.assertEqual(self.run_checker("preflight", "--org", "de", "--prefix", "CloudyBot").returncode, 1)
        self.assertEqual(
            self.run_checker("preflight", "--org", "de", "--prefix", "CloudyBot", env_override={"E2E_PLATFORM_EXISTING": "update"}).returncode,
            0,
        )

        # deployed & tests pass when coverage >= 75%
        dep_chk = self.run_checker("deployed", "--org", "de", "--prefix", "CloudyBot")
        self.assertEqual(dep_chk.returncode, 0, dep_chk.stdout)
        tst_chk = self.run_checker("tests", "--org", "de", "--prefix", "CloudyBot", "--min-tests", "10", "--min-coverage", "75")
        self.assertEqual(tst_chk.returncode, 0, tst_chk.stdout)
        self.assertIn("80.0% Apex coverage", tst_chk.stdout)

        # Fails when aggregate Apex coverage falls below 75% and reports lowest classes; --min-coverage 0 disables
        state["apex_coverage"] = [
            {"Name": "CloudyBotDriver", "NumLinesCovered": 80, "NumLinesUncovered": 20},
            {"Name": "CloudyBotActions", "NumLinesCovered": 12, "NumLinesUncovered": 230},
        ]
        self.state_file.write_text(json.dumps(state))
        low_cov = self.run_checker("tests", "--org", "de", "--prefix", "CloudyBot", "--min-tests", "10", "--min-coverage", "75")
        self.assertEqual(low_cov.returncode, 1, low_cov.stdout)
        self.assertIn("< 75.0%", low_cov.stdout)
        self.assertIn("CloudyBotActions=5.0%", low_cov.stdout)
        self.assertEqual(
            self.run_checker("tests", "--org", "de", "--prefix", "CloudyBot", "--min-tests", "10", "--min-coverage", "0").returncode,
            0,
        )

        # Fails when no coverage rows are reported for deployed non-test classes
        state["apex_coverage"] = []
        self.state_file.write_text(json.dumps(state))
        no_cov = self.run_checker("tests", "--org", "de", "--prefix", "CloudyBot", "--min-tests", "10", "--min-coverage", "75")
        self.assertEqual(no_cov.returncode, 1, no_cov.stdout)
        self.assertIn("no ApexCodeCoverageAggregate lines", no_cov.stdout)

        # Restore valid coverage & verify failure if too few tests or SKIP/not ok
        state["apex_coverage"] = [{"Name": "CloudyBotDriver", "NumLinesCovered": 80, "NumLinesUncovered": 20}]
        state["tap_output"] = "1..2\nok 1 A.t1\nok 2 A.t2 # SKIP\n"
        self.state_file.write_text(json.dumps(state))
        self.assertEqual(self.run_checker("tests", "--org", "de", "--prefix", "CloudyBot", "--min-tests", "2").returncode, 1)

        # 4. cleanup removes CloudyBot* + assignment, leaves ExistingOtherClass & ForeignAppHelper intact
        clean = self.run_checker("cleanup", "--org", "de", "--prefix", "CloudyBot")
        self.assertEqual(clean.returncode, 0, clean.stdout)
        after = json.loads(self.state_file.read_text())
        self.assertEqual(after["assignments"], [])
        self.assertIn("ExistingOtherClass", after["metadata"]["ApexClass"])
        self.assertIn("ForeignAppHelper", after["metadata"]["ApexClass"])
        self.assertIn("foreignAura", after["metadata"]["AuraDefinitionBundle"])
        self.assertIn("ForeignPage", after["metadata"]["ApexPage"])
        self.assertIn("ForeignComp", after["metadata"]["ApexComponent"])
        self.assertIn("ForeignChannel", after["metadata"]["LightningMessageChannel"])
        self.assertIn("ForeignValues", after["metadata"]["GlobalValueSet"])
        self.assertIn("ForeignAlert", after["metadata"]["CustomNotificationType"])
        self.assertIn("ForeignPublicGroup", after["metadata"]["Group"])
        self.assertIn("ForeignCors", after["metadata"]["CorsWhitelistOrigin"])
        self.assertIn("ForeignQuickAction", after["metadata"]["QuickAction"])
        self.assertIn("ForeignLabel", after["metadata"]["CustomLabel"])
        self.assertIn("ForeignLogo", after["metadata"]["ContentAsset"])
        self.assertNotIn("CloudyBotDriver", after["metadata"]["ApexClass"])
        self.assertNotIn("cloudyBotAura", after["metadata"]["AuraDefinitionBundle"])
        self.assertNotIn("CloudyBotPage", after["metadata"]["ApexPage"])
        self.assertNotIn("CloudyBotComp", after["metadata"]["ApexComponent"])
        self.assertNotIn("CloudyBotChannel", after["metadata"]["LightningMessageChannel"])
        self.assertNotIn("CloudyBot_Task__c", after["metadata"]["CustomObject"])
        self.assertNotIn("CloudyBotModels", after["metadata"]["GlobalValueSet"])
        self.assertNotIn("CloudyBotAlert", after["metadata"]["CustomNotificationType"])
        self.assertNotIn("CloudyBot_RevOps", after["metadata"]["Group"])
        self.assertNotIn("CloudyBot_Operators", after["metadata"]["PermissionSetGroup"])
        self.assertNotIn("CloudyBot_Admin", after["metadata"]["CustomPermission"])
        self.assertNotIn("CloudyBot_GitHub", after["metadata"]["RemoteSiteSetting"])
        self.assertNotIn("CloudyBot_Api", after["metadata"]["CspTrustedSite"])
        self.assertNotIn("CloudyBot_LocalCors", after["metadata"]["CorsWhitelistOrigin"])
        self.assertNotIn("CloudyBot_SendBriefing", after["metadata"]["QuickAction"])
        self.assertNotIn("CloudyBot_Welcome", after["metadata"]["CustomLabel"])
        self.assertNotIn("CloudyBotLogo", after["metadata"]["ContentAsset"])
        self.assertNotIn("CloudyBot_Assets", after["metadata"]["StaticResource"])
        deploy_calls = [
            json.loads(line)["argv"]
            for line in self.calls_log.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        destructive_calls = [
            argv for argv in deploy_calls
            if argv[:3] == ["project", "deploy", "start"] and "--post-destructive-changes" in argv
        ]
        self.assertTrue(destructive_calls)
        self.assertTrue(all("--purge-on-delete" in argv for argv in destructive_calls))
        receipt = json.loads((self.pdir / "cleanup-receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["schema"], "shiploop-e2e-cleanup-receipt/1")
        self.assertTrue(receipt["verified"])

    def test_purge_dry_run_and_confirm_clean_and_run_py_cleanup_case(self):
        state = json.loads(self.state_file.read_text())
        state["metadata"]["ApexClass"].extend(["CloudyBotDriver", "ForeignAppHelper"])
        state["metadata"]["CustomPermission"].append("CloudyBotManage")
        state["metadata"]["Group"].extend(["CloudyBot_RevOps", "ForeignPublicGroup"])
        state["metadata"]["Flow"].extend(["CloudyBotSampleFlow", "ForeignHelperFlow"])
        state["flows"] = [
            {
                "Id": "301aj00004M2mmbAAB",
                "Status": "Active",
                "VersionNumber": 1,
                "DefinitionId": "300aj000040ssUPAAY",
                "Definition": {"DeveloperName": "CloudyBotSampleFlow", "ActiveVersionId": "301aj00004M2mmbAAB"},
            },
            {
                "Id": "301aj00004M2mmcAAB",
                "Status": "Active",
                "VersionNumber": 1,
                "DefinitionId": "300aj000040ssUQAAY",
                "Definition": {"DeveloperName": "ForeignHelperFlow", "ActiveVersionId": "301aj00004M2mmcAAB"},
            },
        ]
        state["assignments"].append({"Id": "0Pa000000000001AAA", "PermissionSetName": "CloudyBot_User"})
        state["cron_triggers"].extend([
            {"Id": "08e000000000001AAA", "Name": "CloudyBotWake_123", "State": "WAITING"},
            {"Id": "08e000000000002AAA", "Name": "OtherAppNightly", "State": "WAITING"},
        ])
        state["async_jobs"].extend([
            {"Id": "707000000000001AAA", "ClassName": "CloudyBotWorker", "JobType": "Queueable", "Status": "Queued"},
            {"Id": "707000000000002AAA", "ClassName": "ForeignAppWorker", "JobType": "Queueable", "Status": "Queued"},
        ])
        state["group_members"].append({"Id": "011000000000001AAA", "GroupName": "CloudyBot_RevOps"})
        state["content_documents"].extend([
            {"Id": "069000000000001AAA", "Title": "CloudyBot_Dialogue_1"},
            {"Id": "069000000000002AAA", "Title": "Quarterly_Board_Deck"},
        ])
        self.state_file.write_text(json.dumps(state))

        # 1. Dry-run (via run.py --cleanup-case cloudybot --dry-run) leaves org state untouched
        leases_dir = self.root / "leases"
        out_dir = self.root / "cleanup-out"
        env = {**self.env, "SHIPLOOP_E2E_LEASES": str(leases_dir)}
        dry_buf = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(dry_buf):
            rc = run.main(["--cleanup-case", "cloudybot", "--dry-run", "--output", str(out_dir), "--json"])
        self.assertEqual(rc, 0, dry_buf.getvalue())
        dry_payload = json.loads(dry_buf.getvalue())
        self.assertTrue(dry_payload["dry_run"])
        self.assertTrue(dry_payload["ok"])
        self.assertEqual(dry_payload["receipt"]["mode"], "purge")
        self.assertFalse(dry_payload["receipt"]["verified"])
        still = json.loads(self.state_file.read_text())
        self.assertIn("CloudyBotDriver", still["metadata"]["ApexClass"])
        self.assertEqual(len(still["cron_triggers"]), 2)

        # 2. Confirmed purge removes CloudyBot* artifacts and verifies preflight clean
        confirm_buf = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(confirm_buf):
            rc2 = run.main(["--cleanup-case", "cloudybot", "--confirm", "--output", str(out_dir), "--json"])
        self.assertEqual(rc2, 0, confirm_buf.getvalue())
        payload = json.loads(confirm_buf.getvalue())
        self.assertFalse(payload["dry_run"])
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["receipt"]["verified"])
        self.assertEqual(payload["receipt"]["remaining"], [])
        self.assertTrue(payload["preflight"]["ok"])

        after = json.loads(self.state_file.read_text())
        self.assertNotIn("CloudyBotDriver", after["metadata"]["ApexClass"])
        self.assertNotIn("CloudyBotManage", after["metadata"]["CustomPermission"])
        self.assertNotIn("CloudyBotSampleFlow", after["metadata"]["Flow"])
        self.assertIn("ForeignHelperFlow", after["metadata"]["Flow"])
        self.assertEqual([r["Id"] for r in after["flows"]], ["301aj00004M2mmcAAB"])
        self.assertIn("ForeignAppHelper", after["metadata"]["ApexClass"])
        self.assertIn("ForeignPublicGroup", after["metadata"]["Group"])
        self.assertEqual(after["assignments"], [])
        self.assertEqual(after["group_members"], [])
        self.assertEqual([t["Name"] for t in after["cron_triggers"]], ["OtherAppNightly"])
        self.assertEqual([j["ClassName"] for j in after["async_jobs"]], ["ForeignAppWorker"])
        self.assertEqual([f["Title"] for f in after["content_documents"]], ["Quarterly_Board_Deck"])

    def test_breezybot_lifecycle_and_checks_with_prefix(self):
        shutil.rmtree(self.proj / "force-app", ignore_errors=True)
        (self.proj / "sfdx-project.json").write_text(
            json.dumps({"packageDirectories": [{"path": "force-app", "default": True}], "sourceApiVersion": "68.0"}),
            encoding="utf-8",
        )
        (self.proj / ".gitignore").write_text(".sf/\n.sfdx/\n", encoding="utf-8")
        base = self.proj / "force-app" / "main" / "default"
        for rel, body in {
            "classes/BreezyBotChatController.cls": "public with sharing class BreezyBotChatController {}\n",
            "classes/BreezyBotChatController.cls-meta.xml": "<ApexClass/>",
            "classes/BreezyBotChatTest.cls": "@isTest\nprivate class BreezyBotChatTest { @isTest static void t1() {} }\n",
            "classes/BreezyBotChatTest.cls-meta.xml": "<ApexClass/>",
            "lwc/breezyBotApp/breezyBotApp.js": "export default class BreezyBotApp {}",
            "lwc/breezyBotApp/breezyBotApp.js-meta.xml": "<LightningComponentBundle><isExposed>true</isExposed></LightningComponentBundle>",
            "tabs/BreezyBot.tab-meta.xml": "<CustomTab><lwcComponent>breezyBotApp</lwcComponent></CustomTab>",
            "applications/BreezyBot.app-meta.xml": "<CustomApplication><tabs>BreezyBot</tabs></CustomApplication>",
            "permissionsets/BreezyBot_User.permissionset-meta.xml": "<PermissionSet/>",
        }.items():
            target = base / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")

        # Seed existing CloudyBot artifacts in org to prove BreezyBot snapshot/cleanup leave CloudyBot untouched
        state = json.loads(self.state_file.read_text())
        state["metadata"]["ApexClass"].append("CloudyBotDriver")
        state["metadata"]["LightningComponentBundle"].append("cloudyBotConsole")
        state["metadata"]["CustomTab"].append("CloudyBot_Console")
        state["metadata"]["CustomApplication"].append("CloudyBot")
        state["metadata"]["PermissionSet"].append("CloudyBot_User")
        self.state_file.write_text(json.dumps(state))

        self.assertEqual(self.run_checker("preflight", "--org", "de", "--prefix", "BreezyBot").returncode, 0)
        self.assertEqual(self.run_checker("snapshot", "--org", "de", "--prefix", "BreezyBot").returncode, 0)
        self.assertEqual(self.run_checker("project", "--org", "de", "--prefix", "BreezyBot").returncode, 0)

        state = json.loads(self.state_file.read_text())
        state["metadata"]["ApexClass"].extend(["BreezyBotChatController", "BreezyBotChatTest"])
        state["metadata"]["LightningComponentBundle"].append("breezyBotApp")
        state["metadata"]["CustomTab"].append("BreezyBot")
        state["metadata"]["CustomApplication"].append("BreezyBot")
        state["metadata"]["PermissionSet"].append("BreezyBot_User")
        state["assignments"].append({"Id": "0Pa000000000009AAA", "PermissionSetName": "BreezyBot_User"})
        state["tab_visibility"].append({"Name": "BreezyBot", "Visibility": "DefaultOn", "Parent": {"Name": "BreezyBot_User"}})
        state["apex_bodies"] = {
            "BreezyBotChatController": "public with sharing class BreezyBotChatController {}",
            "BreezyBotChatTest": "@isTest private class BreezyBotChatTest {}",
        }
        state["apex_coverage"] = [{"Name": "BreezyBotChatController", "NumLinesCovered": 85, "NumLinesUncovered": 15}]
        state["tap_output"] = "1..1\nok 1 BreezyBotChatTest.t1\n"
        self.state_file.write_text(json.dumps(state))

        self.assertEqual(self.run_checker("deployed", "--org", "de", "--prefix", "BreezyBot").returncode, 0)
        self.assertEqual(self.run_checker("tests", "--org", "de", "--prefix", "BreezyBot", "--min-tests", "1", "--min-coverage", "75").returncode, 0)
        self.assertEqual(self.run_checker("cleanup", "--org", "de", "--prefix", "BreezyBot").returncode, 0)

        after = json.loads(self.state_file.read_text())
        self.assertIn("CloudyBotDriver", after["metadata"]["ApexClass"])
        self.assertIn("cloudyBotConsole", after["metadata"]["LightningComponentBundle"])
        self.assertNotIn("BreezyBotChatController", after["metadata"]["ApexClass"])
        self.assertNotIn("breezyBotApp", after["metadata"]["LightningComponentBundle"])

    def test_breezybot_optional_custom_app_quota_ceiling_and_transient_retry(self):
        shutil.rmtree(self.proj / "force-app", ignore_errors=True)
        shutil.rmtree(self.proj / "optional-app", ignore_errors=True)
        (self.proj / "sfdx-project.json").write_text(
            json.dumps({"packageDirectories": [{"path": "force-app", "default": True}], "sourceApiVersion": "68.0"}),
            encoding="utf-8",
        )
        (self.proj / ".gitignore").write_text(".sf/\n.sfdx/\n", encoding="utf-8")
        base = self.proj / "force-app" / "main" / "default"
        for rel, body in {
            "classes/BreezyBotChatController.cls": "public with sharing class BreezyBotChatController {}\n",
            "classes/BreezyBotChatController.cls-meta.xml": "<ApexClass/>",
            "classes/BreezyBotChatTest.cls": "@isTest\nprivate class BreezyBotChatTest { @isTest static void t1() {} }\n",
            "classes/BreezyBotChatTest.cls-meta.xml": "<ApexClass/>",
            "lwc/breezyBotApp/breezyBotApp.js": "export default class BreezyBotApp {}",
            "lwc/breezyBotApp/breezyBotApp.js-meta.xml": "<LightningComponentBundle><isExposed>true</isExposed></LightningComponentBundle>",
            "tabs/BreezyBot.tab-meta.xml": "<CustomTab><lwcComponent>breezyBotApp</lwcComponent></CustomTab>",
            "permissionsets/BreezyBot_User.permissionset-meta.xml": "<PermissionSet/>",
        }.items():
            target = base / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")

        state = json.loads(self.state_file.read_text())
        state["metadata"]["ApexClass"].extend(["BreezyBotChatController", "BreezyBotChatTest"])
        state["metadata"]["LightningComponentBundle"].append("breezyBotApp")
        state["metadata"]["CustomTab"].append("BreezyBot")
        state["metadata"]["PermissionSet"].append("BreezyBot_User")
        state["metadata"]["CustomApplication"] = ["standard__LightningSales", "CloudyBot"]
        state["assignments"].append({"Id": "0Pa000000000009AAA", "PermissionSetName": "BreezyBot_User"})
        state["tab_visibility"].append({"Name": "BreezyBot", "Visibility": "DefaultOn", "Parent": {"Name": "BreezyBot_User"}})
        self.state_file.write_text(json.dumps(state))

        # 1. With no optional-app/, < 10 custom apps, and no --optional-custom-app, both checks fail on CustomApplication
        fail_proj = self.run_checker("project", "--org", "de", "--prefix", "BreezyBot")
        self.assertEqual(fail_proj.returncode, 1, fail_proj.stdout)
        self.assertIn("CustomApplication", fail_proj.stdout)
        fail_dep = self.run_checker("deployed", "--org", "de", "--prefix", "BreezyBot")
        self.assertEqual(fail_dep.returncode, 1, fail_dep.stdout)
        self.assertIn("CustomApplication", fail_dep.stdout)

        # 2. Packaging BreezyBot*.app-meta.xml under optional-app/ passes project without --optional-custom-app,
        # while an unprefixed file inside optional-app/ still fails prefix hygiene
        opt_apps = self.proj / "optional-app" / "main" / "default" / "applications"
        opt_apps.mkdir(parents=True, exist_ok=True)
        (opt_apps / "BreezyBot.app-meta.xml").write_text("<CustomApplication/>", encoding="utf-8")
        ok_opt_proj = self.run_checker("project", "--org", "de", "--prefix", "BreezyBot")
        self.assertEqual(ok_opt_proj.returncode, 0, ok_opt_proj.stdout)
        self.assertIn("1 optional app", ok_opt_proj.stdout)

        rogue_opt = opt_apps / "RogueApp.app-meta.xml"
        rogue_opt.write_text("<CustomApplication/>", encoding="utf-8")
        bad_opt_proj = self.run_checker("project", "--org", "de", "--prefix", "BreezyBot")
        self.assertEqual(bad_opt_proj.returncode, 1, bad_opt_proj.stdout)
        self.assertIn("optional-app/", bad_opt_proj.stdout)
        rogue_opt.unlink()

        # 3. With 10 non-standard CustomApplications in org (DE ceiling) and tab visibility intact, deployed passes;
        # clearing tab visibility still fails
        state["metadata"]["CustomApplication"] = [
            "standard__LightningSales",
            "CloudyBot",
            "Chess",
            "Checkers",
            "TicTacToe",
            "BgRace",
            "Fleet_command",
            "SLBattle",
            "SLBtl589079",
            "SLGrokA1119",
            "devedapp__Developer_Edition",
        ]
        self.state_file.write_text(json.dumps(state))
        ok_quota_dep = self.run_checker("deployed", "--org", "de", "--prefix", "BreezyBot")
        self.assertEqual(ok_quota_dep.returncode, 0, ok_quota_dep.stdout)
        self.assertIn("10/10 non-standard apps", ok_quota_dep.stdout)

        saved_vis = list(state["tab_visibility"])
        state["tab_visibility"] = []
        self.state_file.write_text(json.dumps(state))
        no_vis_dep = self.run_checker("deployed", "--org", "de", "--prefix", "BreezyBot")
        self.assertEqual(no_vis_dep.returncode, 1, no_vis_dep.stdout)
        self.assertIn("PermissionSetTabSetting", no_vis_dep.stdout)

        # 4. Under < 10 custom apps and no optional-app/, explicit --optional-custom-app allows both project & deployed
        shutil.rmtree(self.proj / "optional-app")
        state["metadata"]["CustomApplication"] = ["standard__LightningSales", "CloudyBot"]
        state["tab_visibility"] = saved_vis
        self.state_file.write_text(json.dumps(state))
        self.assertEqual(
            self.run_checker("project", "--org", "de", "--prefix", "BreezyBot", "--optional-custom-app").returncode,
            0,
        )
        self.assertEqual(
            self.run_checker("deployed", "--org", "de", "--prefix", "BreezyBot", "--optional-custom-app").returncode,
            0,
        )

        # 5. Transient `fetch failed` on read-only metadata queries is retried cleanly
        state["transient_failures"] = 2
        self.state_file.write_text(json.dumps(state))
        retry_dep = self.run_checker("deployed", "--org", "de", "--prefix", "BreezyBot", "--optional-custom-app")
        self.assertEqual(retry_dep.returncode, 0, retry_dep.stdout)
        self.assertEqual(json.loads(self.state_file.read_text())["transient_failures"], 0)


if __name__ == "__main__":
    unittest.main()
