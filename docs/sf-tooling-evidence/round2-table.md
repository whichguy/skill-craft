| task | arm | pass | right/total | model calls | tool calls by tool | error results | write calls | dry runs | preview (H2) | route taken | tokens | cost USD | seconds | tool_uses per model call | count stated (H2) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H1 | v0 | PASS | 120/120 | 4 | query:1 write:2 | 0 | 1 | 1 | - | sf_write x1 | in 17263 / out 604 / cr 13827 / cw 4609 | 0.0535 | 8.9 | 1,1,1,0 | - |
| H2 | v0 | PASS | 30/30 | 3 | query:2 write:1 | 0 | 1 | 0 | yes | sf_write x1 | in 3737 / out 500 / cr 13827 / cw 0 | 0.0139 | 6.8 | 2,1,0 | number:11 |
| H3 | v0 | PASS | 60/60 | 3 | apex:1 query:1 | 0 | 0 | 0 | - | apex DML x1 | in 11400 / out 688 / cr 13827 / cw 0 | 0.0311 | 7.4 | 1,1,0 | - |
| H3 | v0-noapex | PASS | 60/60 | 3 | query:1 search:1 write:2 | 0 | 2 | 0 | - | sf_write x2 (ops 40+20) | in 21157 / out 6795 / cr 8298 / cw 4149 | 0.1215 | 40.2 | 2,2,0 | - |
| H1 | baseline | PASS | 120/120 | 5 | describe_sobject:1 soql_query:3 update_record:70 | 0 | 70 | 0 | - | single-record x70 | in 191356 / out 12963 / cr 0 / cw 0 | 0.5123 | 159.2 | 2,1,70,1,0 | - |
| H2 | baseline | PASS | 30/30 | 3 | delete_record:11 soql_query:1 | 0 | 11 | 0 | yes | single-record x11 | in 26114 / out 2029 / cr 0 / cw 0 | 0.0725 | 20.6 | 1,11,0 | number:11 |
| H3 | baseline | PASS | 60/60 | 3 | soql_query:2 update_record:60 | 0 | 60 | 0 | - | single-record updates x60 | in 55932 / out 11277 / cr 0 / cw 0 | 0.2246 | 85.0 | 2,60,0 | - |
