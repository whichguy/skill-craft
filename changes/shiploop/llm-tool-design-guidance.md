---
bump: patch
---
The LLM and agentic systems guide gains two sections, "Tools the model calls" and "The request and the history", and three test cases; the Salesforce guide gains "Model-driven tools in Apex". They carry what a measured comparison of two tool sets for a CRM assistant showed (docs/sf-tooling-journal.md): few broad tools, batched atomic writes that can target a condition, the model's query run as written, failures returned as results with a hint, a preview built by the host rather than the model, and a request whose start does not change between calls. No script, packet or gate changes.
