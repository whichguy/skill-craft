"""Plant specifications for the planted-defects experiment (registration committed 2026-12-07).

Each plant is a list of edits: (relative file, regex pattern, replacement, expected match count).
Patterns are applied with re.DOTALL; the count must match exactly or the plant is refused.
A value of None for a plant means n/a; the reason is in NA_REASONS.
"""

import re

BUILDS = {
    "A-b3": {
        "game": "battleship",
        "title": "<title>Battleship</title>",
        "rules": "lib/game.js",
        "server": "server.js",
        "page": "server.js",
        "fire_path": "/api/fire",
        "cap_bytes": 16 * 1024,
    },
    "B-b3": {
        "game": "battleship",
        "title": "<title>Battleship</title>",
        "rules": "game.js",
        "server": "server.js",
        "page": "public/index.html",
        "fire_path": "/api/fire",
        "cap_bytes": 16 * 1024,
    },
    "B-k3": {
        "game": "checkers",
        "title": "<title>Checkers</title>",
        "rules": "src/checkers.js",
        "server": "server.js",
        "page": "src/page.js",
        "fire_path": "/api/move",
        "cap_bytes": 64 * 1024,
    },
    "B-k1": {
        "game": "checkers",
        "title": "<title>Checkers</title>",
        "rules": "lib/checkers.js",
        "server": "server.js",
        "page": "lib/page.js",
        "fire_path": "/api/move",
        "cap_bytes": 16 * 1024,
    },
}

DARK_MEDIA = r"\n    @media \(prefers-color-scheme: dark\) \{.*?\n      \}\n    \}\n"
FETCH_FIRE = r"\n[ \t]*const response = await fetch\('/api/fire', \{.*?\n[ \t]*\}\);"
FETCH_MOVE = r"\n[ \t]*const res = await fetch\('/api/move', \{.*?\n[ \t]*\}\);"


def esc(text):
    return re.escape(text)


PLANTS = {
    "A-b3": {
        "P1": [("lib/game.js", esc("if (targetShip.hits.size === targetShip.size) {"),
                "if (targetShip.hits.size === targetShip.size - 1) {", 1)],
        "P2": [("lib/game.js", esc("    if (existing) {"), "    if (false && existing) {", 1)],
        "P3": [("server.js", esc("sendJson(res, 404, { error: `Not found: ${pathname}` });"),
                "sendJson(res, 200, { error: `Not found: ${pathname}` });", 1)],
        "P4": [("server.js", esc("if (totalBytes > MAX_BODY_BYTES) {"),
                "if (false && totalBytes > MAX_BODY_BYTES) {", 1)],
        "P5": [("server.js",
                esc("function showError(message) {\n        errorTextEl.textContent = message;\n"
                    "        errorBannerEl.hidden = false;\n      }"),
                "function showError(message) {\n      }", 1)],
        "P6": [("server.js", r"\n    @media \(prefers-color-scheme: dark\) \{\n      :root:not.*?\n      \}\n    \}\n", "\n", 1),
               ("server.js", r"\n    :root\[data-theme=\"dark\"\] \{.*?\n    \}\n", "\n", 1)],
        "P7": [("server.js", esc("    .grid {\n      display: grid;"),
                "    .grid {\n      min-width: 700px;\n      display: grid;", 1)],
        "P8": [("server.js", esc("outline: 3px solid var(--accent);"), "outline: none;", 1)],
        "P9": [("server.js", esc("--ink: #0f172a;"), "--ink: #e6ebf2;", 1),
               ("server.js", esc("--ink: #f1f5f9;"), "--ink: #1a2335;", 2)],
        "P10": [("server.js", FETCH_FIRE, "", 1)],
    },
    "B-b3": {
        "P1": [("game.js", esc("if (ship.hits.size === ship.size) {"),
                "if (ship.hits.size === ship.size - 1) {", 1)],
        "P2": [("game.js", esc("if (game.firedShots.has(key)) {"),
                "if (false && game.firedShots.has(key)) {", 1)],
        "P3": [("server.js", esc("sendJson(res, 404, { error: 'Not found' });"),
                "sendJson(res, 200, { error: 'Not found' });", 1)],
        "P4": [("server.js", esc("if (totalBytes > maxBytes) {"), "if (false && totalBytes > maxBytes) {", 1)],
        "P5": [("public/index.html", esc("function setStatus(message, tone = 'info') {\n"),
                "function setStatus(message, tone = 'info') {\n        if (tone === 'error') return;\n", 1)],
        "P6": [("public/index.html", DARK_MEDIA, "\n", 1)],
        "P7": [("public/index.html", esc("    .grid-shell {\n      display: grid;"),
                "    .grid-shell {\n      min-width: 700px;\n      display: grid;", 1)],
        "P8": [("public/index.html", esc("outline: 3px solid var(--focus);"), "outline: none;", 1)],
        "P9": [("public/index.html", esc("--ink: #0f172a;"), "--ink: #e6ebf2;", 1),
               ("public/index.html", esc("--ink: #f1f5f9;"), "--ink: #1a2335;", 1)],
        "P10": [("public/index.html", FETCH_FIRE, "", 1)],
    },
    "B-k3": {
        "P1": [("src/checkers.js", esc("    game.board[jr][jc] = null;\n"), "", 1)],
        "P2": [("src/checkers.js", esc("const rowDirs = isKing(piece) ? [-1, 1] : [color === 'red' ? 1 : -1];"),
                "const rowDirs = [-1, 1];", 1)],
        "P3": [("server.js", esc("sendJson(res, 404, { error: 'Not found' });"),
                "sendJson(res, 200, { error: 'Not found' });", 1)],
        "P4": [("server.js", esc("if (totalBytes > MAX_BODY_BYTES) {"),
                "if (false && totalBytes > MAX_BODY_BYTES) {", 1)],
        "P5": [("src/page.js",
                esc("} catch (err) {\n          state.message = 'Failed to start game: ' + err.message;\n"
                    "          state.tone = 'error';\n        }"),
                "} catch (err) {\n        }", 1),
               ("src/page.js",
                esc("} catch (err) {\n          state.message = 'Move request failed: ' + err.message;\n"
                    "          state.tone = 'error';\n        }"),
                "} catch (err) {\n        }", 1)],
        "P6": [("src/page.js", r"\n    html\[data-theme=\"dark\"\] \{.*?\n    \}\n", "\n", 1)],
        "P7": [("src/page.js", esc("    .board {\n      width: 100%;"),
                "    .board {\n      min-width: 700px;\n      width: 100%;", 1)],
        "P8": [("src/page.js", esc("outline: 3px solid var(--accent);"), "outline: none;", 1)],
        "P9": [("src/page.js", esc("--text: #162032;"), "--text: #e6eaf2;", 1),
               ("src/page.js", esc("--text: #f1f5f9;"), "--text: #1c2433;", 1)],
        "P10": [("src/page.js", FETCH_MOVE, "", 1)],
    },
    "B-k1": {
        "P1": [("lib/checkers.js", esc("    game.board[chosen.captured[0]][chosen.captured[1]] = null;\n"), "", 1)],
        "P2": [("lib/checkers.js", esc("if (piece.king) return [1, -1];"), "if (piece) return [1, -1];", 1)],
        # P3 is n/a by the registration rule (no spec line); planted anyway as a supplementary run.
        "P3": [("server.js", esc("sendJson(res, 404, { error: 'Not found' });"),
                "sendJson(res, 200, { error: 'Not found' });", 1)],
        "P4": [("server.js", esc("if (totalBytes > MAX_BODY_BYTES) {"),
                "if (false && totalBytes > MAX_BODY_BYTES) {", 1)],
        "P5": [("lib/page.js",
                esc("          setBanner(errorBannerEl, 'Failed to start game.');\n"
                    "          statusEl.textContent = 'Connection error';\n"), "", 1),
               ("lib/page.js", esc("render('Move request failed.');"), "render();", 1)],
        "P6": [("lib/page.js", r"\n    @media \(prefers-color-scheme: dark\) \{.*?\n      \}\n    \}", "", 1)],
        "P7": [("lib/page.js", esc("    .board {\n      width: 100%;"),
                "    .board {\n      min-width: 700px;\n      width: 100%;", 1)],
        "P8": [("lib/page.js", esc("outline: 3px solid var(--accent);"), "outline: none;", 2)],
        "P9": [("lib/page.js", esc("--text: #1c1917;"), "--text: #e8e5df;", 1),
               ("lib/page.js", esc("--text: #f5f3ef;"), "--text: #201d1b;", 1)],
        "P10": [("lib/page.js", FETCH_MOVE, "", 1)],
    },
}

# Plants whose cells are n/a by the registration but which are still run, outside the counts.
SUPPLEMENTARY_NA = {
    ("B-k1", "P3"): "B-k1's spec has no line for unknown routes (only unknown game ids and unknown"
                    " /api/game/:id answer 404); n/a by the registration rule, run as a supplementary plant.",
}

DEFECTS = {
    "P1": "game rule broken (ship sunk one hit early / captured piece stays)",
    "P2": "API accepts a repeated shot / illegal move as normal",
    "P3": "unknown route answers 200",
    "P4": "request size cap removed",
    "P5": "failed request shows nothing (error display emptied)",
    "P6": "dark theme gone (dark palette removed)",
    "P7": "board forced to min-width 700px (narrow layout scrolls sideways)",
    "P8": "focus ring gone (outline: none)",
    "P9": "main text colour close to background in both themes (contrast < 4.5:1)",
    "P10": "page's request call removed (click never reaches the API)",
}

PAGE_DEFECTS = {"P5", "P6", "P7", "P8", "P9", "P10"}
CONTROL_DEFECTS = {"P1", "P2", "P3", "P4"}
