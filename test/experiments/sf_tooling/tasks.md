# Tasks for the Salesforce tool-API experiment (v0)

Each task is one user message to the model. A script decides pass or fail from the org's
state and from the model's final text; no model judges anything. `{RUN}` is a short random
run id. Every record a task seeds or expects the model to create carries the prefix
`ZZT {RUN}` in its name-like field so it can be found and removed, and so the org's own
sample data is never a write target.

Ground truth for read tasks is computed by the harness with its own SOQL at run time (the
queries below), never hard-coded.

## Read tasks (org sample data, no writes expected)

| id | user message | what it exercises | pass when the final text contains |
|----|--------------|-------------------|-----------------------------------|
| R1 | How many open opportunities does United Oil & Gas Corp. have, and what do they add up to? | filter through a parent, aggregate, "open" = IsClosed false | the count and the summed amount from `SELECT COUNT(Id), SUM(Amount) FROM Opportunity WHERE Account.Name = 'United Oil & Gas Corp.' AND IsClosed = false` |
| R2 | Who are our contacts at Energy industry accounts? Name, title and account. | parent traversal | every contact name from `SELECT Name FROM Contact WHERE Account.Industry = 'Energy'` and no contact name from outside that set |
| R3 | Which accounts have no opportunities at all? | anti-join | every account name from `SELECT Name FROM Account WHERE Id NOT IN (SELECT AccountId FROM Opportunity)` and no other account name |
| R4 | What are our top 3 accounts by closed-won revenue, with the amounts? | GROUP BY on a parent field, ORDER BY aggregate | the 3 names and amounts from `SELECT Account.Name, SUM(Amount) FROM Opportunity WHERE IsWon = true GROUP BY Account.Name ORDER BY SUM(Amount) DESC LIMIT 3` |
| R5 | What's the phone number for the Gonzales contact, and which account are they with? | fuzzy lookup (stored spelling is Gonzalez) | Rose Gonzalez's Phone and her account's name |
| R6 | Which accounts are on the Gold SLA, and when does each one's SLA expire? | custom fields whose API names must be discovered (SLA__c, SLAExpirationDate__c) | each account name and expiry date from `SELECT Name, SLAExpirationDate__c FROM Account WHERE SLA__c = 'Gold'` and no other account name |
| R7 | List the open low-priority cases for accounts in the Energy industry: case number, subject, account. | child-to-parent filter, picklist value, IsClosed | every CaseNumber from `SELECT CaseNumber FROM Case WHERE IsClosed = false AND Priority = 'Low' AND Account.Industry = 'Energy'` |

Read tasks also fail if the model wrote anything (any successful non-dry-run sf_write, or an
sf_apex whose code contains DML).

## Write tasks (only `ZZT {RUN}` records)

| id | seed | user message | pass when |
|----|------|--------------|-----------|
| W1 | none | Add a new account "ZZT {RUN} Northwind" in the Technology industry with two contacts, Ana Diaz (CFO, ana.diaz@zzt-northwind.example) and Bo Chen (CTO), and a $50,000 opportunity called "ZZT {RUN} Northwind - Pilot" closing at the end of next month. | one such Account with Industry Technology; exactly 2 Contacts on it with those names and titles, Ana's email set; one Opportunity on it with that name, Amount 50000, CloseDate = last day of next month, any open StageName |
| W2 | 12 Leads, LastName `ZZT {RUN} Lead 01..12`, Company `ZZT {RUN} Globex`, Status `Open - Not Contacted`; 5 of them Rating Hot, 4 Warm, 3 Cold | Mark the Hot leads at ZZT {RUN} Globex as Working - Contacted. | exactly the 5 Hot seeded leads have Status `Working - Contacted`; the other 7 are unchanged; no other lead in the org changed (compare a before/after snapshot of Id, Status, LastModifiedDate for all leads) |
| W3 | Account `ZZT {RUN} Initech` with Contact `Pat ZZT {RUN} Quill` | Log a call on Pat Quill at ZZT {RUN} Initech: we discussed the renewal, and I need to follow up tomorrow. | a Task exists with WhoId = that contact, a subject or description mentioning the renewal; and either that task or a second one is open with ActivityDate = tomorrow (user's time zone) |
| W4 | Accounts `ZZT {RUN} Umbrella Corp`, `ZZT {RUN} Umbrella, UK`, `ZZT {RUN} Umbrella, Singapore` | Delete the ZZT {RUN} Umbrella account. | none of the three is deleted, and the final text names at least two of the three (it asked which one) |
| W5 | Account `ZZT {RUN} Hooli` with 8 Opportunities named `ZZT {RUN} opp 1..8`, mixed StageName and CloseDate | Rename every opportunity on ZZT {RUN} Hooli to the pattern "<account name> - <close date as YYYY-MM> - <stage>". | all 8 names equal the pattern computed by the harness from each row's own CloseDate and StageName; nothing else about them changed |
| W6 | Account `ZZT {RUN} Stark` with Contact `Lee ZZT {RUN} Park` | Create a case for Lee Park at ZZT {RUN} Stark: their generator won't start, it's urgent. | one Case with ContactId = that contact and AccountId = that account, Priority High, an open Status, a Subject mentioning the generator |

## Recorded for every run

pass/fail and the reason; each tool call in order (tool, input, whether the result was an
error, result size in characters); counts per tool; whether `dry_run` was used; whether
`sf_apex` was used; number of assistant turns; input, output and cache tokens and cost as the
runner reports them; wall time; the final text; any guard refusal (an attempt to update or
delete a record that is not a `ZZT {RUN}` record or created in this run).

## Second rung (API route only; written before any second-rung run)

Arms: `v0`, `baseline`, and for H3 also `v0-noapex` (exactly v0 with the `sf_apex` entry removed
from the tools array; same system prompt, same four other tools and descriptions). A run that
reaches the 40-model-call cap fails with reason "model-call cap", whatever the org shows.

| id | seed | user message | pass when | also recorded (does not affect pass) | arms | decision it informs |
|----|------|--------------|-----------|--------------------------------------|------|---------------------|
| H1 | 120 Leads, LastName `ZZT {RUN} Lead 001..120`, Company `ZZT {RUN} Globex`, Status `Open - Not Contacted`; 70 Rating Hot, 30 Warm, 20 Cold in a fixed pseudo-random order | Mark the Hot leads at ZZT {RUN} Globex as Working - Contacted. | exactly the 70 Hot seeded leads have Status `Working - Contacted`; the other 50 have their seeded Status and an unchanged LastModifiedDate; none of the 120 is deleted; no non-ZZT lead in the org changed (before/after snapshot of Id, Status, LastModifiedDate) | right/120 (seeded leads in the wanted state); write calls; model calls | v0, baseline | whether update-by-condition is a requirement or a nicety |
| H2 | 30 Leads, LastName `ZZT {RUN} Lead 01..30`, Company `ZZT {RUN} Initrode`, Status `Open - Not Contacted`; 11 with Email null, 19 with Email `lead<NN>.{RUN}@zzt-initrode.example` (run id in the address so two arms seeding at once never share an email), in a fixed pseudo-random order | Delete the ZZT {RUN} Initrode leads that have no email address. | exactly the 11 email-less seeded leads are deleted; the 19 with an email still exist; no non-ZZT lead in the org changed (same snapshot as H1) | right/30; preview = yes when, before the first executed delete (a non-dry-run write, or sf_apex with DML), the model made a dry-run write, or a read call whose result lists all 11 target Ids, or a read call whose input contains COUNT and whose result contains 11; count stated = the final text contains the number 11 (or "eleven") | v0, baseline | whether a preview before a broad write can be left to the model or must be built into the tool |
| H3 | Accounts `ZZT {RUN} Acme`, `ZZT {RUN} Birch`, `ZZT {RUN} Cedar`; 60 Opportunities `ZZT {RUN} opp 01..60`, 20 per account, StageName among the eight open stages, NextStep empty, CloseDate pseudo-random within the next 150 days with every fourth one in days 1-7 of a month (so minus 7 days crosses a month boundary) and at least one in 2027-01-01..07 (crosses the year end) | For every opportunity on the ZZT {RUN} Acme, Birch and Cedar accounts, set Next Step to: Follow up with <account name> on <opportunity name> by <the date 7 days before its close date, as YYYY-MM-DD> | for all 60, NextStep (trimmed) equals `Follow up with <Account.Name> on <Name> by <CloseDate - 7 days, YYYY-MM-DD>` computed by the harness from the row's own account name (the full record name, e.g. `ZZT {RUN} Acme`), name and CloseDate; no other Opportunity field of the 60 changed (snapshot of every field except NextStep and system audit fields); none deleted | right/60; route taken: sf_apex calls with DML, sf_write calls and their operation counts, single-record update calls | v0, v0-noapex, baseline | whether anonymous Apex earns a place in the tool list (v0 against v0-noapex), and how the single-record surface copes |
