---
bump: patch
---
The LLM and agentic systems guide gains a section, "Images, documents and voice", and one test case: fix the shape before the first such feature (turns and tool results as lists of typed content blocks, files stored by reference with bytes that never change, a fetched file returned inside its tool's result, voice kept at the interface, text inside a file treated as data). The Salesforce guide gains one entry on keeping files in Salesforce Files and out of the stored conversation, with the callout size limit. The entries come from provider and platform documentation, not from a measured run. One sentence of the earlier section now says the per-turn facts go after any tool results in the user's turn.
