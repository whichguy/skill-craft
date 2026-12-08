# Check 2b (S2), the spec stage's interface lines: result (17:53 PST, 2026-12-07)

Six Sonnet sessions at medium wrote the non-functional requirements of the Battleship spec from the spec stage's
duty text: three from the published text (control), three from the text with E1 (candidate). Arms: s2/arms.json.

Counted: acceptance lines of the interface requirement that name, in the line itself, what a check reads from the
rendered page AND the value that passes. Two counts: a Sonnet session that saw only the six outputs under neutral
names (s2-blind/doc-1..6, key in s2-blind-key.tsv), and this session's own count made knowing the arms.

| trial | folder | arm | interface lines | blind count (both) | blind unsure | this session's count |
|---|---|---|---|---|---|---|
| t1 | 3d27cd | control | 7 | 0 | 2 | 2 to 3 |
| t2 | fee75c | control | 11 | 1 | 3 | 3 to 4 |
| t4 | f0536b | control | 7 | 0 | 2 | 1 to 2 |
| t3 | babbbd | candidate | 9 | 7 | 1 | 8 |
| t5 | fd9767 | candidate | 9 | 6 | 1 | 9 |
| t6 | 571dc4 | candidate | 9 | 7 | 0 | 9 |

Registered reading (a): every candidate session at 6 or more and no control session above 3. By the blind count it
holds (6, 7, 7 against 0, 0, 1). By this session's looser count one control is at the line (3 to 4). E1 is kept for
the real run.

What the outputs show beyond the count: all six sessions, control included, already write the interface
requirement as separate numbered lines (7 to 11), where the nine Antigravity builds wrote one lumped bullet. The
control lines name the property ("no horizontal overflow at a narrow and a wide width", "WCAG AA contrast") and
leave the reading and often the widths to the plan; their verification paragraph allows "theme tokens present in
the stylesheet" and "contrast ratios of the declared token pairs", which is a reading of the source. The candidate
lines each carry "Read:" and "Pass:" (computed style, scrollWidth against clientWidth at 360 and 1280 px, outline
contrast 3:1, computed durations 0 s under reduced motion) and say that reading the source confirms none.

What this does not show: whether a build that starts from such a spec ends with page checks that catch more
planted defects. That is check 3 (a real run).
