#!/usr/bin/env bash
# Native host catalogs (Claude, Codex) and plugin adapters are generated from skill frontmatter.
# Exercise drift failures in an isolated checkout so this test never mutates
# the caller's materialized plugin views.
#
# Marketplace catalogs list plugin bundles. Only Codex lists the hooks-only
# ShipLoop companion.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
tmp="$(mktemp -d "${TMPDIR:-/tmp}/skill-craft-native-marketplace.XXXXXX")"
repo="$tmp/repo"

cleanup() {
  rm -rf "$tmp"
}
trap cleanup EXIT

fail() {
  printf 'native-marketplace-adapters.test.sh: FAIL %s\n' "$*" >&2
  exit 1
}

expect_failure() {
  local label="$1"
  local needle="$2"
  shift 2
  local out rc
  set +e
  out="$("$@" 2>&1)"
  rc=$?
  set -e
  [[ "$rc" -ne 0 ]] || fail "$label should fail: $out"
  printf '%s\n' "$out" | grep -Fq -- "$needle" \
    || fail "$label did not report '$needle': $out"
}

mkdir -p "$repo"
# Preserve source files and generated views while excluding the active git
# checkout plus ignored caches/worktrees that do not belong in a fixture.
(cd "$root" && tar \
  --exclude='.git' \
  --exclude='.claude/worktrees' \
  --exclude='.ruff_cache' \
  --exclude='node_modules' \
  --exclude='.results' \
  --exclude='results' \
  --exclude='tasks' \
  --exclude='dist' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  -cf - .) | (cd "$repo" && tar -xf -)
cd "$repo"

PLUGIN="skill-craft"
MARKETPLACE="whichguy"

[[ -x scripts/sync-plugin-views.sh ]] || fail "sync script is not executable"
node --check scripts/skill-frontmatter-to-plugin-json.js \
  || fail "generator syntax check"
# Committed plugins/ is release output and may lag the source; regenerate the
# copy so the checks below test the generator, not release freshness.
bash scripts/sync-plugin-views.sh >/dev/null || fail "baseline adapter sync"
bash scripts/sync-plugin-views.sh --check || fail "baseline adapter check"

# Generator command line: each misuse fails with its own message and writes
# nothing; an unknown option is refused rather than silently dropped.
gen="scripts/skill-frontmatter-to-plugin-json.js"
generated_digest() {
  (find plugins .antigravity-plugin .claude-plugin .agents .grok-plugin .cursor-plugin gemini-extension.json README.md -type f | LC_ALL=C sort | xargs shasum) 2>/dev/null
}
generated_digest > "$tmp/generated-before-cli"
expect_failure "unknown option" "unknown argument --bogus" node "$gen" --package --check --bogus
expect_failure "both --package and --marketplaces" "choose exactly one of --package or --marketplaces" \
  node "$gen" --package --marketplaces --check
expect_failure "neither --package nor --marketplaces" "choose exactly one of --package or --marketplaces" \
  node "$gen" --check
expect_failure "--write with --check" "mutually exclusive" node "$gen" --package --write --check
node "$gen" --package --check >/dev/null || fail "--package --check must still pass"
node "$gen" --marketplaces --check >/dev/null || fail "--marketplaces --check must still pass"
node "$gen" --codex-hooks-out "$tmp/companion" >/dev/null || fail "targeted Codex companion generation"
diff -r plugins/shiploop-hooks "$tmp/companion" || fail "targeted companion differs from full build"
expect_failure "existing companion output" "directory already exists" node "$gen" --codex-hooks-out "$tmp/companion"
node "$gen" --antigravity-qc-out "$tmp/qc-companion" >/dev/null || fail "targeted Antigravity companion generation"
diff -r plugins/question-cards-ui "$tmp/qc-companion" || fail "targeted Antigravity companion differs from full build"
expect_failure "existing Antigravity companion output" "directory already exists" node "$gen" --antigravity-qc-out "$tmp/qc-companion"
expect_failure "both companion flags" "must be used on its own" node "$gen" --codex-hooks-out "$tmp/a" --antigravity-qc-out "$tmp/b"
generated_digest | cmp -s - "$tmp/generated-before-cli" || fail "generator command-line checks changed generated files"

# Every plugin in catalog/plugins.json carries its assigned skills cleanly,
# internalSkills stay excluded from plugins/, and each native catalog lists the
# configured plugins (never one per skill).
node - <<NODE || exit 1
const fs = require("fs");
const catalogSpec = JSON.parse(fs.readFileSync("catalog/plugins.json", "utf8"));
const marketplace = catalogSpec.marketplace.name;
const allLeaves = fs
  .readdirSync("skills", { withFileTypes: true })
  .filter((entry) => entry.isDirectory() && fs.existsSync(\`skills/\${entry.name}/SKILL.md\`))
  .map((entry) => entry.name)
  .sort();
if (allLeaves.length === 0) {
  throw new Error("expected at least one source skill");
}

const internalSet = new Set(catalogSpec.internalSkills || []);
const assignedUnion = [...internalSet];

for (const pSpec of catalogSpec.plugins) {
  const plugin = pSpec.name;
  const leaves = [...pSpec.skills].sort();
  assignedUnion.push(...leaves);
  const base = \`plugins/\${plugin}\`;
  const claude = JSON.parse(fs.readFileSync(\`\${base}/.claude-plugin/plugin.json\`, "utf8"));
  const agy = JSON.parse(fs.readFileSync(\`\${base}/.antigravity-plugin/plugin.json\`, "utf8"));
  const cursor = JSON.parse(fs.readFileSync(\`\${base}/.cursor-plugin/plugin.json\`, "utf8"));
  const codex = JSON.parse(fs.readFileSync(\`\${base}/.codex-plugin/plugin.json\`, "utf8"));

  if (claude.icon !== "./assets/icon.png") {
    throw new Error(\`\${plugin} Claude plugin icon invalid: \${claude.icon}\`);
  }
  if (!fs.existsSync(\`\${base}/assets/icon.png\`)) {
    throw new Error(\`\${plugin} missing assets/icon.png\`);
  }
  if (agy.displayName !== pSpec.displayName || agy.logo !== "assets/icon.png" ||
      !Array.isArray(agy.suggestedPrompts) || agy.suggestedPrompts.length === 0) {
    throw new Error(\`\${plugin} Antigravity manifest schema invalid\`);
  }
  if ("license" in agy || "keywords" in agy) {
    throw new Error(\`\${plugin} Antigravity manifest must omit license and keywords\`);
  }
  if (cursor.name !== plugin || cursor.version !== pSpec.version) {
    throw new Error(\`\${plugin} Cursor manifest identity drift\`);
  }
  for (const [hostLabel, manifest] of [["Claude", claude], ["Codex", codex], ["Cursor", cursor]]) {
    if (!Array.isArray(manifest.keywords) || new Set(manifest.keywords).size !== manifest.keywords.length) {
      throw new Error(\`\${plugin} \${hostLabel} manifest keywords must not contain duplicates\`);
    }
  }

  for (const key of ["name", "version", "description", "author", "repository", "license"]) {
    if (JSON.stringify(codex[key]) !== JSON.stringify(claude[key])) {
      throw new Error(\`\${plugin} Codex identity drift: \${key}\`);
    }
  }
  if (codex.skills !== "./skills/") {
    throw new Error(\`\${plugin} Codex skill path invalid\`);
  }
  if ("mcpServers" in codex || "apps" in codex) {
    throw new Error(\`\${plugin} Codex manifest must not invent components\`);
  }
  const declaresHooks = leaves.some((leaf) => fs.existsSync(\`skills/\${leaf}/host-hooks.json\`));
  if (("hooks" in codex) !== declaresHooks || (declaresHooks && codex.hooks !== "./hooks/codex.json")) {
    throw new Error(\`\${plugin} Codex hooks must match skills/<leaf>/host-hooks.json declarations\`);
  }
  const requiredInterface = ["displayName", "shortDescription", "longDescription", "developerName", "category"];
  for (const key of requiredInterface) {
    if (typeof codex.interface?.[key] !== "string" || !codex.interface[key].trim()) {
      throw new Error(\`\${plugin} Codex interface \${key} missing\`);
    }
  }
  if (!Array.isArray(codex.interface?.capabilities) || codex.interface.capabilities.length === 0 ||
      !Array.isArray(codex.interface?.defaultPrompt) || codex.interface.defaultPrompt.length === 0) {
    throw new Error(\`\${plugin} Codex interface actions missing\`);
  }
  const expectedCodexPrompt = pSpec.featuredSkills.map((leaf) => \`Use $\${plugin}:\${leaf} for this task.\`);
  if (JSON.stringify(codex.interface.defaultPrompt) !== JSON.stringify(expectedCodexPrompt)) {
    throw new Error(\`\${plugin} Codex default prompt mismatch\`);
  }
  if (!fs.existsSync(\`\${base}/LICENSE\`) || fs.readFileSync(\`\${base}/LICENSE\`, "utf8") !== fs.readFileSync("LICENSE", "utf8")) {
    throw new Error(\`\${plugin} package root LICENSE missing or drifted\`);
  }
  const readme = fs.existsSync(\`\${base}/README.md\`) ? fs.readFileSync(\`\${base}/README.md\`, "utf8") : "";
  if (!readme.trim() || !readme.includes(\`\\\`$\${plugin}:<skill>\\\`\`) || !readme.includes(\`\\\`/\${plugin}:<skill>\\\`\`)) {
    throw new Error(\`\${plugin} package README missing or lacks host invocation pattern\`);
  }
  if (!readme.includes(\`claude plugin install \${plugin}@\${marketplace}\`) ||
      !readme.includes(\`codex plugin add \${plugin}@\${marketplace}\`) ||
      !readme.includes(\`agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/\${plugin}\`) ||
      !readme.includes(\`grok plugin install \${plugin} --trust\`)) {
    throw new Error(\`\${plugin} package README missing real host install commands\`);
  }
  if (plugin === "shiploop" && !readme.includes(\`codex plugin add shiploop-hooks@\${marketplace}\`)) {
    throw new Error("ShipLoop README must document installing the Codex companion");
  }
  if (plugin === "skill-craft" && !readme.includes(\`agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/question-cards-ui\`)) {
    throw new Error("skill-craft README must document installing the Antigravity question-cards-ui companion");
  }
  for (const leaf of leaves) {
    if (!readme.includes(\`\\\`/\${plugin}:\${leaf}\\\`\`)) {
      throw new Error(\`\${plugin} package README missing qualified Claude command for \${leaf}\`);
    }
  }
  const cards = [];
  const visit = (dir) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = \`\${dir}/\${entry.name}\`;
      if (entry.isDirectory()) visit(full);
      else if (entry.isFile() && entry.name === "SKILL.md") cards.push(full);
    }
  };
  visit(\`\${base}/skills\`);
  const expectedCards = leaves.map((leaf) => \`\${base}/skills/\${leaf}/SKILL.md\`).sort();
  if (JSON.stringify(cards.sort()) !== JSON.stringify(expectedCards)) {
    throw new Error(\`\${plugin} unexpected skill cards: \${cards.join(", ")}\`);
  }
}

if (JSON.stringify([...assignedUnion].sort()) !== JSON.stringify(allLeaves)) {
  throw new Error("catalog/plugins.json must exhaustively partition all skills");
}

const geminiExt = JSON.parse(fs.readFileSync("gemini-extension.json", "utf8"));
if (JSON.stringify(geminiExt) !== JSON.stringify(catalogSpec.geminiExtension)) {
  throw new Error("root gemini-extension.json does not match catalog/plugins.json geminiExtension");
}
NODE

# Claude, Codex, Antigravity, Cursor, and Grok catalogs use the "whichguy"
# marketplace name, list all catalog plugins, and carry each external entry verbatim.
node - <<NODE || exit 1
const fs = require("fs");
const { isDeepStrictEqual } = require("util");
const marketplace = "$MARKETPLACE";
const catalogSpec = JSON.parse(fs.readFileSync("catalog/plugins.json", "utf8"));
const localSpecs = new Map(catalogSpec.plugins.map((p) => [p.name, p]));
const external = JSON.parse(fs.readFileSync("catalog/external-plugins.json", "utf8")).plugins;
const externalNames = new Set(external.map((p) => p.name));
const companion = "shiploop-hooks";
const { version: companionVersion } = JSON.parse(fs.readFileSync("catalog/shiploop-hooks.json", "utf8"));
const qcCompanion = "question-cards-ui";
const { version: qcCompanionVersion } = JSON.parse(fs.readFileSync("catalog/question-cards-ui.json", "utf8"));
const claude = JSON.parse(fs.readFileSync(".claude-plugin/marketplace.json", "utf8"));
const codex = JSON.parse(fs.readFileSync(".agents/plugins/marketplace.json", "utf8"));
const antigravity = JSON.parse(fs.readFileSync(".antigravity-plugin/marketplace.json", "utf8"));
const cursor = JSON.parse(fs.readFileSync(".cursor-plugin/marketplace.json", "utf8"));
const grok = JSON.parse(fs.readFileSync(".grok-plugin/marketplace.json", "utf8"));
const localSource = {
  Claude: (plugin) => \`./plugins/\${plugin}\`,
  Codex: (plugin) => ({ source: "local", path: \`./plugins/\${plugin}\` }),
};

if (antigravity.name !== marketplace || !Array.isArray(antigravity.plugins) ||
    antigravity.plugins.length !== catalogSpec.plugins.length + 1) {
  throw new Error(\`Antigravity catalog must use \${marketplace} with \${catalogSpec.plugins.length + 1} plugin entries\`);
}
for (const pSpec of [...catalogSpec.plugins, { name: qcCompanion, version: qcCompanionVersion }]) {
  const agEntry = antigravity.plugins.find((p) => p.name === pSpec.name);
  const zipSha = require("child_process").execFileSync(
    process.env.PYTHON || "python3",
    ["-B", "scripts/antigravity-zip.py", "--source", \`plugins/\${pSpec.name}\`, "--sha256"],
    { encoding: "utf8" }
  ).trim();
  const expectedAgUrl = \`https://github.com/whichguy/skill-craft/releases/download/\${pSpec.name}-v\${pSpec.version}/\${pSpec.name}-\${pSpec.version}.zip\`;
  if (
    !agEntry ||
    agEntry.version !== pSpec.version ||
    agEntry.source?.type !== "archive" ||
    agEntry.source?.url !== expectedAgUrl ||
    agEntry.source?.sha256 !== zipSha
  ) {
    throw new Error(\`Antigravity catalog entry invalid or zip sha256 mismatch for \${pSpec.name}\`);
  }
}

for (const [host, catalog] of [["Claude", claude], ["Codex", codex]]) {
  if (catalog.name !== marketplace) {
    throw new Error(\`\${host} catalog must use the \${marketplace} marketplace name\`);
  }
  const local = catalog.plugins.filter((p) => !externalNames.has(p.name));
  const expectedNames = [...localSpecs.keys()];
  if (host === "Codex") expectedNames.push(companion);
  expectedNames.sort();
  if (JSON.stringify(local.map((p) => p.name).sort()) !== JSON.stringify(expectedNames)) {
    throw new Error(\`\${host} local entries mismatch: got \${local.map((p) => p.name)}\`);
  }
  for (const entry of local) {
    if (!isDeepStrictEqual(entry.source, localSource[host](entry.name))) {
      throw new Error(\`\${host} local source invalid for \${entry.name}\`);
    }
    if (entry.name === companion && entry.version !== companionVersion) {
      throw new Error("Codex companion marketplace entry must use its own version");
    }
    if (host === "Claude" && ("interface" in entry || "policy" in entry)) {
      throw new Error(\`Claude marketplace entry \${entry.name} must omit Codex interface/policy keys\`);
    }
  }
  for (const want of external) {
    const got = catalog.plugins.filter((p) => p.name === want.name);
    const wantEntry = host === "Claude" ? (({ policy, ...rest }) => rest)(want) : want;
    if (got.length !== 1 || !isDeepStrictEqual(got[0], wantEntry)) {
      throw new Error(\`\${host} catalog must carry external \${want.name} cleanly\`);
    }
  }
}

for (const [host, catalog] of [["Cursor", cursor], ["Grok", grok]]) {
  const names = catalog.plugins.map((p) => p.name).sort();
  if (JSON.stringify(names) !== JSON.stringify([...localSpecs.keys()].sort())) {
    throw new Error(\`\${host} catalog local plugins mismatch: \${names}\`);
  }
}
NODE

# Each invalid external entry is refused before any catalog is compared.
external="catalog/external-plugins.json"
cp "$external" "$tmp/external-before"
expect_external_failure() {
  local label="$1" needle="$2" edit="$3"
  EDIT="$edit" node - <<'NODE'
const fs = require("fs");
const path = "catalog/external-plugins.json";
const data = JSON.parse(fs.readFileSync(path, "utf8"));
const plugins = data.plugins;
new Function("plugins", process.env.EDIT)(plugins);
fs.writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
NODE
  expect_failure "$label" "$needle" node "$gen" --marketplaces --check
  cp "$tmp/external-before" "$external"
}
expect_external_failure "external local-name collision" "also published from this repository" \
  'plugins[0].name = "c-plan";'
expect_external_failure "external short sha" "full 40-character sha pin" \
  'plugins[0].source.sha = plugins[0].source.sha.slice(0, 12);'
expect_external_failure "external two-part version" "needs a semantic version" \
  'plugins[0].version = "1.0";'
expect_external_failure "external pinned entry without version" "needs a semantic version" \
  'delete plugins.find((p) => "sha" in p.source).version;'
expect_external_failure "external followed branch without ref" "must name the ref it follows" \
  'delete plugins.find((p) => !("sha" in p.source)).source.ref;'
expect_external_failure "external followed branch with version" "follows a branch takes no version" \
  'plugins.find((p) => !("sha" in p.source)).version = "1.0.0";'
expect_external_failure "duplicate external entry" "listed more than once" \
  'plugins.push(JSON.parse(JSON.stringify(plugins.find((p) => p.name === "lennox-s40") || plugins[0])));'
expect_external_failure "external local source" "source.source must be url or git-subdir" \
  'plugins[0].source = { source: "local", path: "./plugins/x" };'
expect_external_failure "external non-GitHub URL" "source.url must be https://github.com/<owner>/<repo>" \
  'plugins[0].source.url = "https://gitlab.com/whichguy/x.git";'
expect_external_failure "external escaping path" "relative path inside the repository" \
  'Object.assign(plugins[0].source, { source: "git-subdir", path: "../x" });'
expect_external_failure "external extra component" "unexpected key mcpServers" \
  'plugins[0].mcpServers = { x: { command: "x" } };'
cmp -s "$external" "$tmp/external-before" || fail "external catalog not restored"
node "$gen" --marketplaces --check >/dev/null || fail "restored external catalog must pass"

# A hand edit to a generated Claude/Codex catalog is drift.
node - <<'NODE'
const fs = require("fs");
const path = ".agents/plugins/marketplace.json";
const catalog = JSON.parse(fs.readFileSync(path, "utf8"));
catalog.name = "hand-edited";
fs.writeFileSync(path, JSON.stringify(catalog, null, 2) + "\n");
NODE
expect_failure "hand-edited Codex catalog" "Codex marketplace index" \
  node "$gen" --marketplaces --check
bash scripts/sync-plugin-views.sh || fail "restore hand-edited Codex catalog"

# The package check (plugins/skill-craft's own manifests) does not reach into
# the root marketplace indexes, while the marketplaces check does.
node - <<'NODE'
const fs = require("fs");
const path = ".claude-plugin/marketplace.json";
const catalog = JSON.parse(fs.readFileSync(path, "utf8"));
catalog.description = "stale test value";
fs.writeFileSync(path, JSON.stringify(catalog, null, 2) + "\n");
NODE
node "$gen" --package --check >/dev/null \
  || fail "package check should not inspect root marketplace indexes"
expect_failure "stale Claude index" "Claude marketplace index" \
  node "$gen" --marketplaces --check
bash scripts/sync-plugin-views.sh || fail "restore stale Claude index"

# Deterministic Antigravity archive digest must be immune to mtime changes, and
# hand-editing .antigravity-plugin/marketplace.json fails --marketplaces --check.
sha_before="$(python3 -B scripts/antigravity-zip.py --source "plugins/$PLUGIN" --sha256)"
touch "plugins/$PLUGIN/README.md"
sha_after="$(python3 -B scripts/antigravity-zip.py --source "plugins/$PLUGIN" --sha256)"
[[ "$sha_before" == "$sha_after" ]] || fail "antigravity-zip.py digest changed after mtime touch"
node - <<'NODE'
const fs = require("fs");
const p = ".antigravity-plugin/marketplace.json";
const catalog = JSON.parse(fs.readFileSync(p, "utf8"));
catalog.plugins[0].source.sha256 = "0".repeat(64);
fs.writeFileSync(p, JSON.stringify(catalog, null, 2) + "\n");
NODE
expect_failure "hand-edited Antigravity index" "Antigravity marketplace index" \
  node "$gen" --marketplaces --check
bash scripts/sync-plugin-views.sh || fail "restore Antigravity index"

# Codex is a generated peer adapter, not a hand-maintained special case.
rm -f "plugins/$PLUGIN/.codex-plugin/plugin.json"
expect_failure "missing Codex manifest" "missing" \
  node "$gen" --package --check
node "$gen" --package --write >/dev/null || fail "restore missing Codex manifest"
node "$gen" --package --check >/dev/null || fail "restored Codex manifest"

codex_manifest="plugins/$PLUGIN/.codex-plugin/plugin.json"
cp "$codex_manifest" "$codex_manifest.bak-native-test"
node - <<NODE
const fs = require("fs");
const path = "$codex_manifest";
const manifest = JSON.parse(fs.readFileSync(path, "utf8"));
manifest.interface.defaultPrompt = ["stale fixture"];
fs.writeFileSync(path, JSON.stringify(manifest, null, 2) + "\n");
NODE
expect_failure "drifted Codex manifest" "Codex plugin manifest" \
  node "$gen" --package --check
mv "$codex_manifest.bak-native-test" "$codex_manifest"
node "$gen" --package --check >/dev/null || fail "restored Codex manifest after drift"

# Adding a real source leaf without cataloging it fails closed; once assigned in
# catalog/plugins.json, syncing materializes it in that plugin and updates the
# README inventory while preserving outside prose and removing cleanly afterward.
printf '\n<!-- outside-inventory-sentinel -->\n' >> README.md
cp catalog/plugins.json "$tmp/plugins-before-fixture"
mkdir -p skills/catalog-fixture
cat > skills/catalog-fixture/SKILL.md <<'SKILL'
---
name: catalog-fixture
version: 1.2.3
description: Test | automatic catalog inventory.
license: MIT
---
Fixture only.
SKILL
expect_failure "uncataloged source leaf" "is not assigned" \
  node "$gen" --marketplaces --check
python3 -B - <<'PY'
import json
from pathlib import Path
p = Path("catalog/plugins.json")
d = json.loads(p.read_text(encoding="utf-8"))
sc = next(x for x in d["plugins"] if x["name"] == "skill-craft")
sc["skills"] = sorted(sc["skills"] + ["catalog-fixture"])
p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
PY
bash scripts/sync-plugin-views.sh || fail "new source leaf sync"
node - <<NODE
const fs = require("fs");
const plugin = "$PLUGIN";
const readme = fs.readFileSync("README.md", "utf8");
if (!readme.includes("[catalog-fixture](skills/catalog-fixture/SKILL.md) | 1.2.3 | Test \\\\| automatic")) {
  throw new Error("new skill/version/escaped description missing from README inventory");
}
if (!readme.includes("<!-- outside-inventory-sentinel -->")) throw new Error("outside prose lost");
for (const [host, path] of [["claude", ".claude-plugin/marketplace.json"], ["codex", ".agents/plugins/marketplace.json"], ["cursor", ".cursor-plugin/marketplace.json"], ["grok", ".grok-plugin/marketplace.json"]]) {
  const catalog = JSON.parse(fs.readFileSync(path, "utf8"));
  const local = catalog.plugins.filter((p) => typeof p.source === "string" || p.source?.source === "local" || p.source?.type === "local");
  const localNames = local.map((p) => p.name).sort();
  const expected = host === "codex" ? ["shiploop", "shiploop-hooks", "skill-craft"] : ["shiploop", "skill-craft"];
  if (JSON.stringify(localNames) !== JSON.stringify(expected)) {
    throw new Error(\`\${host} catalog local plugin inventory changed after adding a skill: \${localNames}\`);
  }
}
if (!fs.existsSync(\`plugins/\${plugin}/skills/catalog-fixture/SKILL.md\`)) {
  throw new Error("new leaf missing from the materialized plugin");
}
NODE

cp README.md "$tmp/readme-before-drift"
python3 - <<'PY'
from pathlib import Path
p = Path("README.md")
text = p.read_text()
row = next(line for line in text.splitlines(True) if line.startswith("| [catalog-fixture]"))
p.write_text(text.replace(row, row + row))
PY
node "$gen" --package --check >/dev/null || fail "package check must ignore root inventory"
expect_failure "duplicate README row" "README inventory out of sync" \
  node scripts/skill-frontmatter-to-plugin-json.js --marketplaces --check
bash scripts/sync-plugin-views.sh || fail "restore generated inventory"
cmp -s README.md "$tmp/readme-before-drift" || fail "inventory repair changed unrelated prose"

python3 - <<'PY'
from pathlib import Path
p = Path("README.md")
p.write_text(p.read_text().replace("<!-- skill-craft:inventory:end -->", ""))
PY
expect_failure "missing inventory marker" "exactly one ordered" \
  node scripts/skill-frontmatter-to-plugin-json.js --marketplaces --write
cp "$tmp/readme-before-drift" README.md
printf '\n<!-- skill-craft:inventory:start -->\n' >> README.md
expect_failure "duplicate inventory marker" "exactly one ordered" \
  node scripts/skill-frontmatter-to-plugin-json.js --marketplaces --write
cp "$tmp/readme-before-drift" README.md
cp "$tmp/plugins-before-fixture" catalog/plugins.json
rm -rf skills/catalog-fixture
bash scripts/sync-plugin-views.sh || fail "removed source leaf sync"
grep -q 'catalog-fixture' README.md && fail "removed leaf remains in README inventory"
[[ ! -e "plugins/$PLUGIN/skills/catalog-fixture" ]] || fail "removed leaf remains in the materialized plugin"

# An empty/incomplete checkout must not turn stale catalogs into a green check
# or overwrite a previously good inventory/catalog with an empty release.
plugins_digest() { (find plugins -type f | LC_ALL=C sort | xargs shasum) 2>/dev/null; }
cp README.md "$tmp/readme-before-empty"
cp .claude-plugin/marketplace.json "$tmp/claude-before-empty"
plugins_digest > "$tmp/plugins-before-empty"
mv skills "$tmp/held-skills"
mkdir skills
expect_failure "empty full check" "no source skills" bash scripts/sync-plugin-views.sh --check
expect_failure "empty full sync" "no source skills" bash scripts/sync-plugin-views.sh
expect_failure "empty direct generation" "no source skills" \
  node scripts/skill-frontmatter-to-plugin-json.js --marketplaces --write
cmp -s README.md "$tmp/readme-before-empty" || fail "empty source changed README"
cmp -s .claude-plugin/marketplace.json "$tmp/claude-before-empty" || fail "empty source changed Claude index"
plugins_digest | cmp -s - "$tmp/plugins-before-empty" || fail "empty source changed plugins/"
rmdir skills
mv "$tmp/held-skills" skills

# A stray plugins/<name> directory other than the one true bundle is always
# rejected by a full check, packaged or not: this repo publishes exactly one
# plugin (plugins/skill-craft), so any other entry is a leftover, not noise.
mkdir -p "skills/_zz-empty"
mkdir -p "plugins/_zz-orphan/.claude-plugin"
printf '%s\n' '{"name":"_zz-orphan","version":"0.0.0"}' \
  >"plugins/_zz-orphan/.claude-plugin/plugin.json"
expect_failure "stray plugins/<name> directory" "is not generated" \
  bash scripts/sync-plugin-views.sh --check
bash scripts/sync-plugin-views.sh || fail "restore stray plugins directory"
[[ ! -e "plugins/_zz-orphan" ]] || fail "full sync should have removed the stray plugins directory"
rm -rf "skills/_zz-empty"

printf 'native-marketplace-adapters.test.sh: PASS (generated host catalog and adapter drift checks)\n'
