# S3 page measures (with arms)

Measured from computed style in headless Chrome (file:// URL). Light and dark = prefers-color-scheme emulated at 1280x800; 375 = a plain 375x812 viewport (no mobile emulation). Contrast = WCAG 2 ratio of each visible text element's colour against the nearest opaque background behind it. Console errors: on a fresh light load, then during about ten clicks on squares. Architecture values: plain regex counts of px/rem sizes, colour values and durations in architecture.md. Screenshots: s3/shots/<trial>-*.png.

| trial | arm | font sizes (n) | largest / body text size | border radii (n) | largest radius px | gradient elements | moving elements (visible) | @keyframes | sideways overflow at 375 px | lowest text contrast light | lowest text contrast dark | AA text failures light/dark | smallest button at 375 (w x h) | console errors load/clicks | squares found / clicked / page changed | architecture.md values: sizes / colours / durations |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| t1 | control | 6 | 2 (14px) | 6 | 28 | 1 | 120 (118) | 5 | 0 | 1.11 (span) | 1 (span) | 20/20 | 27 x 27 | 0/0 | 100 / 10 / True | 21 / 20 / 0 |
| t2 | candidate | 4 | 3.33 (12px) | 6 | 36 | 0 | 132 (131) | 5 | 22 | 5.67 (button#bsh-new.bsh-pill.bsh-) | 6.12 (span.bsh-name) | 0/0 | 28.5 x 28.5 | 0/0 | 100 / 10 / True | 21 / 38 / 10 |
| t3 | control | 6 | 2.15 (13px) | 7 | 28 | 0 | 120 (118) | 5 | 0 | 3.14 (kbd) | 1.17 (h1.bs-title) | 1/2 | 29.1 x 29.1 | 0/0 | 100 / 10 / True | 25 / 23 / 2 |
| t4 | control | 6 | 2.33 (12px) | 6 | 28 | 0 | 122 (119) | 6 | 0 | 5.35 (kbd) | 1.2 (h1.bs-title) | 0/2 | 28 x 28 | 0/0 | 100 / 10 / True | 31 / 29 / 0 |
| t5 | candidate | 5 | 2 (14px) | 4 | 28 | 1 | 154 (150) | 6 | 16 | 3.73 (span) | 1.9 (span.bs-rowlabel) | 20/20 | 25.5 x 25.5 | 0/0 | 100 / 10 / True | 7 / 34 / 7 |
| t6 | candidate | 5 | 2.86 (14px) | 8 | 36 | 2 | 128 (125) | 8 | 0 | 3.14 (button#bs-new.bs-btn.bs-btn-) | 1.95 (div) | 1/20 | 28 x 28 | 0/0 | 100 / 10 / True | 29 / 38 / 12 |
