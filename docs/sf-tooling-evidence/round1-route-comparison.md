
### arm v0: headless (claude -p) vs raw API

| task | pass head | pass api | model calls head | model calls api | tool calls head | tool calls api | errors head | errors api | writes head | writes api | parallel turns head | parallel turns api |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| R2 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| R3 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| R4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| R5 | PASS | PASS | 2 | 2 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 1 |
| R6 | PASS | PASS | 3 | 3 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| R7 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| W1 | PASS | PASS | 3 | 3 | 3 | 3 | 0 | 0 | 1 | 1 | 1 | 1 |
| W2 | PASS | PASS | 3 | 3 | 2 | 2 | 0 | 0 | 1 | 1 | 0 | 0 |
| W3 | PASS | PASS | 4 | 3 | 4 | 2 | 0 | 0 | 1 | 1 | 1 | 0 |
| W4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| W5 | PASS | PASS | 3 | 4 | 2 | 3 | 0 | 0 | 1 | 1 | 0 | 0 |
| W6 | PASS | PASS | 3 | 3 | 3 | 4 | 0 | 0 | 1 | 1 | 1 | 1 |
| total | 13/13 | 13/13 | 33 | 33 | 23 | 24 | 0 | 0 | 5 | 5 | 3 | 3 |

### arm baseline: headless (claude -p) vs raw API

| task | pass head | pass api | model calls head | model calls api | tool calls head | tool calls api | errors head | errors api | writes head | writes api | parallel turns head | parallel turns api |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | PASS | PASS | 2 | 3 | 1 | 3 | 0 | 1 | 0 | 0 | 0 | 1 |
| R2 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| R3 | PASS | PASS | 2 | 2 | 2 | 2 | 1 | 1 | 0 | 0 | 1 | 1 |
| R4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| R5 | PASS | PASS | 2 | 3 | 1 | 3 | 0 | 0 | 0 | 0 | 0 | 1 |
| R6 | PASS | PASS | 3 | 3 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| R7 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| W1 | PASS | PASS | 4 | 4 | 7 | 6 | 0 | 0 | 4 | 4 | 2 | 2 |
| W2 | PASS | PASS | 3 | 4 | 6 | 7 | 0 | 0 | 5 | 5 | 1 | 1 |
| W3 | PASS | PASS | 4 | 4 | 5 | 6 | 0 | 0 | 2 | 2 | 2 | 3 |
| W4 | PASS | PASS | 2 | 2 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| W5 | PASS | PASS | 4 | 4 | 10 | 10 | 0 | 0 | 8 | 8 | 1 | 1 |
| W6 | PASS | PASS | 5 | 4 | 8 | 4 | 0 | 0 | 1 | 1 | 2 | 1 |
| total | 13/13 | 13/13 | 37 | 39 | 46 | 47 | 1 | 2 | 20 | 20 | 9 | 11 |
