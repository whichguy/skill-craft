#!/usr/bin/env node
"use strict";

/**
 * Derive every public plugin package defined in catalog/plugins.json (Claude,
 * Codex, Cursor, Antigravity manifests, hooks, README), the 5 marketplace
 * indexes (Antigravity, Claude, Codex, Cursor, Grok), root gemini-extension.json,
 * the Codex-only ShipLoop hooks companion, and the README.md skill inventory.
 * Source inputs are skill frontmatter, host hooks, and catalog metadata.
 *
 * Usage:
 *   node scripts/skill-frontmatter-to-plugin-json.js --package [--write|--check|--list]
 *   node scripts/skill-frontmatter-to-plugin-json.js --marketplaces [--write|--check]
 *   node scripts/skill-frontmatter-to-plugin-json.js --codex-hooks-out <new-directory>
 *
 * Exit 0 on success / check match; exit 1 on error or --check mismatch.
 */
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const MAX_DESC = 1024;
const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$/;
const REPOSITORY = "https://github.com/whichguy/skill-craft";
const NAME_RE = /^[a-z0-9]([a-z0-9-]*[a-z0-9])?$/;
const CATALOG_SOURCE = path.join(root, "catalog", "plugins.json");
const CODEX_HOOK_COMPANION = "shiploop-hooks";
const CODEX_HOOK_VERSION_MARKER = ".codex-plugin/shiploop-hooks-version";
const ANTIGRAVITY_QC_COMPANION = "question-cards-ui";
const EXTERNAL_PLUGINS = path.join(root, "catalog", "external-plugins.json");
const EXTERNAL_KEYS = new Set(["name", "description", "version", "author", "source", "policy", "category"]);
const GITHUB_REPO_RE = /^https:\/\/github\.com\/([A-Za-z0-9-]+)\/([A-Za-z0-9._-]+?)(?:\.git)?$/;

function fail(msg) {
  console.error(`skill-frontmatter-to-plugin-json: ${msg}`);
  process.exit(1);
}

function parseFrontmatter(text) {
  if (!text.startsWith("---\n")) {
    fail("SKILL.md must start with --- frontmatter");
  }
  const close = text.indexOf("\n---\n", 3);
  if (close < 0) {
    fail("frontmatter close --- not found");
  }
  return text.slice(4, close);
}

function scalar(fm, key) {
  const m = fm.match(new RegExp(`^${key}:\\s*(.+?)\\s*$`, "m"));
  return m ? m[1].trim() : null;
}

function flattenDescription(fm) {
  const folded = fm.match(/^description:\s*>-?\s*\n((?:[ \t]+.*\n?)*)/m);
  const literal = fm.match(/^description:\s*\|\s*\n((?:[ \t]+.*\n?)*)/m);
  const plain = fm.match(/^description:\s*(.+)$/m);
  let raw = "";
  if (folded || literal) {
    raw = (folded || literal)[1]
      .split("\n")
      .map((l) => l.replace(/^[ \t]+/, "").trimEnd())
      .filter((l) => l.length > 0)
      .join(" ");
  } else if (plain && !/^[|>]/.test(plain[1])) {
    raw = plain[1].trim();
  }
  raw = raw.replace(/\s+/g, " ").trim();
  if (!raw) {
    fail("description empty");
  }
  if (raw.length <= MAX_DESC) {
    return raw;
  }
  let cut = raw.slice(0, MAX_DESC - 1);
  const sp = cut.lastIndexOf(" ");
  if (sp > MAX_DESC * 0.6) {
    cut = cut.slice(0, sp);
  }
  return cut.replace(/[.,;:]+$/, "") + "…";
}

function kindFromFm(fm) {
  const m = fm.match(/^\s+kind:\s*(\S+)\s*$/m);
  return m ? m[1] : null;
}

function metadataScalar(fm, key) {
  const m = fm.match(new RegExp(`^\\s+${key}:\\s*(.+?)\\s*$`, "m"));
  return m ? m[1].trim().replace(/^['"]|['"]$/g, "") : null;
}

function shortDescriptionFromText(description) {
  if (description.length <= 120) return description;
  const cut = description.slice(0, 119);
  const boundary = cut.lastIndexOf(" ");
  return (boundary > 60 ? cut.slice(0, boundary) : cut).replace(/[.,;:]+$/, "") + "…";
}

function shortDescriptionFromFm(fm, description) {
  const declared = metadataScalar(fm, "short-description");
  if (declared) return declared;
  return shortDescriptionFromText(description);
}

function buildSkillCard(leaf, fm) {
  const name = scalar(fm, "name") || leaf;
  if (name !== leaf) {
    fail(`frontmatter name ${name} != leaf ${leaf}`);
  }
  const version = scalar(fm, "version");
  if (!version) {
    fail(`${leaf}: missing version`);
  }
  if (!SEMVER_RE.test(version)) {
    fail(`${leaf}: version must be strict semver: ${version}`);
  }
  const license = scalar(fm, "license") || "MIT";
  const description = flattenDescription(fm);
  const authorLine = scalar(fm, "author");
  const authorName = authorLine
    ? authorLine.replace(/\s*\/.*$/, "").trim() || "whichguy"
    : "whichguy";
  const kind = kindFromFm(fm);
  const keywords = ["skill-craft", leaf, "portable-skills"];
  if (kind) {
    keywords.push(kind);
  }
  return {
    name: leaf,
    version,
    description,
    author: {
      name: authorName,
      url: "https://github.com/whichguy",
    },
    homepage: REPOSITORY,
    repository: REPOSITORY,
    license,
    keywords: [...new Set(keywords)],
  };
}

function listLeaves() {
  const skillsDir = path.join(root, "skills");
  return fs
    .readdirSync(skillsDir, { withFileTypes: true })
    .filter(
      (entry) =>
        entry.isDirectory() &&
        fs.existsSync(path.join(skillsDir, entry.name, "SKILL.md"))
    )
    .map((entry) => entry.name)
    .sort();
}

function listAgentLeaves() {
  const agentsDir = path.join(root, "agents");
  if (!fs.existsSync(agentsDir)) return [];
  return fs
    .readdirSync(agentsDir, { withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith(".md"))
    .map((entry) => entry.name.slice(0, -3))
    .sort();
}

function readSkillFrontmatter(leaf) {
  const skillPath = path.join(root, "skills", leaf, "SKILL.md");
  if (!fs.existsSync(skillPath)) {
    fail(`missing ${skillPath}`);
  }
  return parseFrontmatter(fs.readFileSync(skillPath, "utf8"));
}

function nonEmptyString(v) {
  return typeof v === "string" && v.trim() !== "";
}

function readCatalog(leaves) {
  let data;
  try {
    data = JSON.parse(fs.readFileSync(CATALOG_SOURCE, "utf8"));
  } catch (e) {
    fail(`catalog/plugins.json is missing or invalid: ${e.message}`);
  }
  const topKeys = Object.keys(data || {}).sort().join();
  if (topKeys !== "geminiExtension,internalSkills,marketplace,plugins") {
    fail("catalog/plugins.json must hold exactly marketplace, geminiExtension, plugins, and internalSkills");
  }
  const mp = data.marketplace;
  if (!mp || typeof mp !== "object" || !NAME_RE.test(mp.name || "") ||
      !nonEmptyString(mp.displayName) || !nonEmptyString(mp.description) ||
      !mp.owner || !nonEmptyString(mp.owner.name) || !nonEmptyString(mp.owner.url)) {
    fail("catalog/plugins.json marketplace metadata is incomplete");
  }
  const gem = data.geminiExtension;
  if (!gem || typeof gem !== "object" || !NAME_RE.test(gem.name || "") ||
      !SEMVER_RE.test(gem.version || "") || !nonEmptyString(gem.description)) {
    fail("catalog/plugins.json geminiExtension must hold valid name, semver version, and description");
  }
  if (!Array.isArray(data.plugins) || data.plugins.length === 0) {
    fail("catalog/plugins.json plugins must be a non-empty array");
  }
  if (!Array.isArray(data.internalSkills)) {
    fail("catalog/plugins.json internalSkills must be an array");
  }

  const diskSet = new Set(leaves);
  const assigned = new Map();
  const seenPlugins = new Set();

  for (const plugin of data.plugins) {
    const label = `catalog/plugins.json plugin ${plugin && plugin.name}`;
    if (!plugin || typeof plugin !== "object" || !NAME_RE.test(plugin.name || "")) {
      fail(`${label}: invalid plugin name`);
    }
    if (plugin.name === CODEX_HOOK_COMPANION) fail(`${label}: reserved Codex-only package name`);
    if (plugin.name === ANTIGRAVITY_QC_COMPANION) fail(`${label}: reserved Antigravity-only package name`);
    if (seenPlugins.has(plugin.name.toLowerCase())) {
      fail(`${label}: duplicate plugin name`);
    }
    seenPlugins.add(plugin.name.toLowerCase());
    if (!nonEmptyString(plugin.displayName)) fail(`${label}: missing displayName`);
    if (!SEMVER_RE.test(plugin.version || "")) fail(`${label}: version must be strict semver`);
    if (!nonEmptyString(plugin.description) || plugin.description.length > MAX_DESC) {
      fail(`${label}: description must be non-empty and at most 1024 characters`);
    }
    if (!nonEmptyString(plugin.icon) || plugin.icon.startsWith("/") || plugin.icon.includes("..") ||
        !plugin.icon.endsWith(".png")) {
      fail(`${label}: icon must be a confined relative .png path`);
    }
    const iconAbs = path.join(root, plugin.icon);
    let iconStat;
    try {
      iconStat = fs.lstatSync(iconAbs);
    } catch (e) {
      fail(`${label}: missing icon ${plugin.icon}`);
    }
    if (!iconStat.isFile()) fail(`${label}: icon ${plugin.icon} must be a regular file`);
    if (!Array.isArray(plugin.skills) || plugin.skills.length === 0) {
      fail(`${label}: skills must be a non-empty array`);
    }
    const localSkills = new Set();
    for (const s of plugin.skills) {
      if (!nonEmptyString(s) || !diskSet.has(s)) fail(`${label}: unknown skill ${s}`);
      if (localSkills.has(s)) fail(`${label}: duplicate skill ${s}`);
      if (assigned.has(s)) {
        fail(`${label}: skill ${s} already assigned to ${assigned.get(s)} (flat-namespace collision)`);
      }
      localSkills.add(s);
      assigned.set(s, `plugin:${plugin.name}`);
    }
    if (!Array.isArray(plugin.featuredSkills) || plugin.featuredSkills.length === 0 || plugin.featuredSkills.length > 3 ||
        !plugin.featuredSkills.every((s) => localSkills.has(s))) {
      fail(`${label}: featuredSkills must name 1..3 skills in this plugin`);
    }
    if (!Array.isArray(plugin.suggestedPrompts) || plugin.suggestedPrompts.length === 0 ||
        plugin.suggestedPrompts.length > 3 || !plugin.suggestedPrompts.every(nonEmptyString)) {
      fail(`${label}: suggestedPrompts must contain 1..3 non-empty strings`);
    }
  }

  for (const s of data.internalSkills) {
    if (!nonEmptyString(s) || !diskSet.has(s)) {
      fail(`catalog/plugins.json internalSkills: unknown skill ${s}`);
    }
    if (assigned.has(s)) {
      fail(`catalog/plugins.json internalSkills: ${s} also assigned to ${assigned.get(s)}`);
    }
    assigned.set(s, "internal");
  }

  for (const leaf of leaves) {
    if (!assigned.has(leaf)) {
      fail(`skills/${leaf}/SKILL.md is not assigned to any plugin or internalSkills in catalog/plugins.json`);
    }
    buildSkillCard(leaf, readSkillFrontmatter(leaf));
  }

  for (const agentLeaf of listAgentLeaves()) {
    const owner = assigned.get(agentLeaf);
    if (!owner || !owner.startsWith("plugin:")) {
      fail(`agents/${agentLeaf}.md must correspond to a public plugin skill (found owner=${owner || "none"})`);
    }
  }

  return data;
}

function buildClaudePlugin(plugin, owner) {
  return {
    name: plugin.name,
    version: plugin.version,
    description: plugin.description,
    author: owner,
    homepage: REPOSITORY,
    repository: REPOSITORY,
    license: "MIT",
    icon: "./assets/icon.png",
    keywords: [...new Set([plugin.name, "portable-skills", ...plugin.skills])],
  };
}

function buildAntigravityPlugin(plugin, owner) {
  return {
    name: plugin.name,
    displayName: plugin.displayName,
    version: plugin.version,
    description: plugin.description,
    author: owner,
    homepage: REPOSITORY,
    repository: REPOSITORY,
    logo: "assets/icon.png",
    suggestedPrompts: plugin.suggestedPrompts,
  };
}

function buildCursorPlugin(plugin, owner, hookFiles = {}) {
  const cursor = {
    name: plugin.name,
    version: plugin.version,
    description: plugin.description,
    author: { name: owner.name },
    homepage: REPOSITORY,
    repository: REPOSITORY,
    license: "MIT",
    keywords: [...new Set([plugin.name, "portable-skills", ...plugin.skills])],
    skills: "skills",
  };
  if (hookFiles[HOOK_FILES.cursor]) cursor.hooks = `./${HOOK_FILES.cursor}`;
  return cursor;
}

function buildCodexPlugin(plugin, owner, hookFiles = {}) {
  const promptOnly = plugin.skills.every((leaf) => kindFromFm(readSkillFrontmatter(leaf)) === "prompt-only");
  return {
    name: plugin.name,
    version: plugin.version,
    description: plugin.description,
    author: owner,
    homepage: REPOSITORY,
    repository: REPOSITORY,
    license: "MIT",
    keywords: [...new Set([plugin.name, "portable-skills", ...plugin.skills])],
    skills: "./skills/",
    ...(hookFiles[HOOK_FILES.codex] ? { hooks: `./${HOOK_FILES.codex}` } : {}),
    interface: {
      displayName: plugin.displayName,
      shortDescription: shortDescriptionFromText(plugin.description),
      longDescription: plugin.description,
      developerName: owner.name,
      category: "Productivity",
      capabilities: promptOnly ? ["Read"] : ["Read", "Write"],
      defaultPrompt: plugin.featuredSkills.map((leaf) => `Use $${plugin.name}:${leaf} for this task.`),
    },
  };
}

// Host hooks: an optional skills/<leaf>/host-hooks.json declares host-neutral hooks.
const HOOK_HOSTS = ["antigravity", "claude", "codex", "cursor", "grok"];
const HOOK_EVENTS = new Set(["after-shell", "turn-end", "after-skill", "session-end"]);
const AFTER_SKILL_HOSTS = ["claude"];
const CURSOR_TURN_END_LOOP_LIMIT = 50;
const HOOK_ID_RE = /^[a-z0-9]([a-z0-9-]*[a-z0-9])?$/;
const HOOK_SCRIPT_RE = /^scripts\/[A-Za-z0-9._-]+$/;
const HOOK_FILES = {
  antigravity: "hooks.json",
  claude: "hooks/hooks.json",
  codex: "hooks/codex.json",
  cursor: "hooks/cursor.json",
};

function readHostHooks(leaf) {
  const declPath = path.join(root, "skills", leaf, "host-hooks.json");
  if (!fs.existsSync(declPath)) return null;
  let decl;
  try {
    decl = JSON.parse(fs.readFileSync(declPath, "utf8"));
  } catch (e) {
    fail(`invalid JSON ${declPath}: ${e.message}`);
  }
  const label = `skills/${leaf}/host-hooks.json`;
  if (!decl || typeof decl !== "object" || Array.isArray(decl) ||
      Object.keys(decl).join() !== "hooks" || !Array.isArray(decl.hooks) || decl.hooks.length === 0) {
    fail(`${label}: must be {"hooks": [ ... ]} with at least one hook`);
  }
  const ids = new Set();
  for (const hook of decl.hooks) {
    const keys = Object.keys(hook || {}).sort().join();
    if (keys !== "event,hosts,id,script,timeout") {
      fail(`${label}: each hook has exactly id, event, script, timeout and hosts`);
    }
    if (!HOOK_ID_RE.test(hook.id) || ids.has(hook.id)) fail(`${label}: invalid or duplicate id ${hook.id}`);
    ids.add(hook.id);
    if (!HOOK_EVENTS.has(hook.event)) fail(`${label}: ${hook.id}: unsupported event ${hook.event}`);
    if (hook.event === "after-skill" && Array.isArray(hook.hosts) &&
        !hook.hosts.every((h) => AFTER_SKILL_HOSTS.includes(h))) {
      fail(`${label}: ${hook.id}: after-skill hooks name only ${AFTER_SKILL_HOSTS.join(", ")}`);
    }
    if (!HOOK_SCRIPT_RE.test(hook.script)) fail(`${label}: ${hook.id}: script must be scripts/<file>`);
    const script = path.join(root, "skills", leaf, hook.script);
    let stat;
    try {
      stat = fs.lstatSync(script);
    } catch (e) {
      fail(`${label}: ${hook.id}: missing script ${hook.script}`);
    }
    if (!stat.isFile() || (stat.mode & 0o111) === 0) {
      fail(`${label}: ${hook.id}: script ${hook.script} must be an executable regular file`);
    }
    if (!Number.isInteger(hook.timeout) || hook.timeout < 1 || hook.timeout > 60) {
      fail(`${label}: ${hook.id}: timeout must be an integer from 1 to 60`);
    }
    if (!Array.isArray(hook.hosts) || hook.hosts.length === 0 ||
        new Set(hook.hosts).size !== hook.hosts.length || !hook.hosts.every((h) => HOOK_HOSTS.includes(h))) {
      fail(`${label}: ${hook.id}: hosts must be distinct values from ${HOOK_HOSTS.join(", ")}`);
    }
  }
  return decl;
}

function buildHostHooks(pluginLeaves, splitCodex = false) {
  const all = [];
  for (const leaf of pluginLeaves) {
    const decl = readHostHooks(leaf);
    if (decl) all.push(...decl.hooks.map((hook) => ({ ...hook, leaf })));
  }
  if (all.length === 0) return {};
  const files = {};
  const decl = { hooks: all };
  // Unquoted: Grok does not strip quotes and would read the quoted path as a file
  // name relative to the hooks folder. Plugin roots contain no spaces.
  const command = (variable, hook) => `${variable}/skills/${hook.leaf}/${hook.script}`;
  const entry = (variable, hook) => ({ type: "command", command: command(variable, hook), timeout: hook.timeout });
  const claudeShaped = (variable, hooks) => {
    const shell = hooks.filter((hook) => hook.event === "after-shell");
    const skill = hooks.filter((hook) => hook.event === "after-skill");
    const turnEnd = hooks.filter((hook) => hook.event === "turn-end");
    const sessionEnd = hooks.filter((hook) => hook.event === "session-end");
    const events = {};
    const afterTool = [];
    if (shell.length) afterTool.push({ matcher: "Bash", hooks: shell.map((hook) => entry(variable, hook)) });
    if (skill.length) afterTool.push({ matcher: "Skill", hooks: skill.map((hook) => entry(variable, hook)) });
    if (afterTool.length) events.PostToolUse = afterTool;
    if (turnEnd.length) events.Stop = [{ hooks: turnEnd.map((hook) => entry(variable, hook)) }];
    if (sessionEnd.length) events.SessionEnd = [{ hooks: sessionEnd.map((hook) => entry(variable, hook)) }];
    return { hooks: events };
  };
  const forHost = (...hosts) => decl.hooks.filter((hook) => hosts.some((h) => hook.hosts.includes(h)));
  const claude = forHost("claude", "grok");
  if (claude.length) files[HOOK_FILES.claude] = claudeShaped("${CLAUDE_PLUGIN_ROOT}", claude);
  const codex = forHost("codex").filter((hook) => !splitCodex || hook.leaf !== "shiploop");
  if (splitCodex && codex.length) fail("main ShipLoop package must be free of Codex hook registrations");
  // Codex otherwise falls back to hooks/hooks.json in the shared ShipLoop package.
  if (splitCodex || codex.length) files[HOOK_FILES.codex] = claudeShaped("$PLUGIN_ROOT", codex);
  const cursor = forHost("cursor");
  if (cursor.length) {
    const events = {};
    const shell = cursor.filter((hook) => hook.event === "after-shell");
    const turnEnd = cursor.filter((hook) => hook.event === "turn-end");
    const sessionEnd = cursor.filter((hook) => hook.event === "session-end");
    if (shell.length) {
      events.afterShellExecution = shell.map((hook) => ({
        command: command("${CURSOR_PLUGIN_ROOT}", hook), timeout: hook.timeout,
      }));
    }
    if (turnEnd.length) {
      events.stop = turnEnd.map((hook) => ({
        command: command("${CURSOR_PLUGIN_ROOT}", hook), timeout: hook.timeout,
        loop_limit: CURSOR_TURN_END_LOOP_LIMIT,
      }));
    }
    if (sessionEnd.length) {
      events.sessionEnd = sessionEnd.map((hook) => ({
        command: command("${CURSOR_PLUGIN_ROOT}", hook), timeout: hook.timeout,
      }));
    }
    files[HOOK_FILES.cursor] = { version: 1, hooks: events };
  }
  const antigravity = forHost("antigravity");
  if (antigravity.length) {
    const grouped = {};
    const leavesUsed = [...new Set(antigravity.map((hook) => hook.leaf))];
    for (const leaf of leavesUsed) {
      const leafHooks = antigravity.filter((hook) => hook.leaf === leaf);
      const shell = leafHooks.filter((hook) => hook.event === "after-shell");
      const turnEnd = leafHooks.filter((hook) => hook.event === "turn-end");
      const spec = {};
      if (shell.length) {
        spec.PostToolUse = [{
          matcher: "run_command",
          hooks: shell.map((hook) => ({
            type: "command",
            command: `./skills/${hook.leaf}/${hook.script}`,
            timeout: hook.timeout,
          })),
        }];
      }
      if (turnEnd.length) {
        spec.Stop = turnEnd.map((hook) => ({
          type: "command",
          command: `./skills/${hook.leaf}/${hook.script}`,
          timeout: hook.timeout,
        }));
      }
      if (Object.keys(spec).length) grouped[leaf] = spec;
    }
    if (Object.keys(grouped).length) files[HOOK_FILES.antigravity] = grouped;
  }
  return files;
}

function readCodexHookCompanion(catalog) {
  const main = catalog.plugins.find((plugin) => plugin.name === "shiploop");
  if (!main || !main.skills.includes("shiploop")) return null;
  const hooks = buildHostHooks(["shiploop"])[HOOK_FILES.codex];
  if (!hooks) return null;

  const versionPath = path.join(root, "catalog", "shiploop-hooks.json");
  let source;
  try {
    source = JSON.parse(fs.readFileSync(versionPath, "utf8"));
  } catch (error) {
    fail(`catalog/shiploop-hooks.json is missing or invalid: ${error.message}`);
  }
  if (!source || Object.keys(source).join() !== "version" ||
      typeof source.version !== "string" || !SEMVER_RE.test(source.version)) {
    fail("catalog/shiploop-hooks.json must hold exactly a strict semver version");
  }

  const description = "ShipLoop status and session lifecycle hooks for Codex.";
  const owner = catalog.marketplace.owner;
  return {
    manifest: {
      name: CODEX_HOOK_COMPANION,
      version: source.version,
      description,
      author: owner,
      homepage: REPOSITORY,
      repository: REPOSITORY,
      license: "MIT",
      hooks: `./${HOOK_FILES.codex}`,
      interface: {
        displayName: "ShipLoop Hooks",
        shortDescription: description,
        longDescription: description,
        developerName: owner.name,
        category: "Productivity",
        capabilities: ["Read", "Write"],
      },
    },
    hooks,
  };
}

function readAntigravityQcCompanion(catalog) {
  const main = catalog.plugins.find((plugin) => plugin.name === "skill-craft");
  if (!main || !main.skills.includes("question-cards")) return null;
  const versionPath = path.join(root, "catalog", "question-cards-ui.json");
  if (!fs.existsSync(versionPath)) return null;
  let source;
  try {
    source = JSON.parse(fs.readFileSync(versionPath, "utf8"));
  } catch (error) {
    fail(`catalog/question-cards-ui.json is missing or invalid: ${error.message}`);
  }
  if (!source || Object.keys(source).join() !== "version" ||
      typeof source.version !== "string" || !SEMVER_RE.test(source.version)) {
    fail("catalog/question-cards-ui.json must hold exactly a strict semver version");
  }
  const owner = catalog.marketplace.owner;
  const description = "Interactive Question Cards MCP App UI companion for Antigravity.";
  const manifest = {
    name: ANTIGRAVITY_QC_COMPANION,
    displayName: "Question Cards UI",
    version: source.version,
    description,
    logo: "assets/icon.png",
    author: owner,
    homepage: REPOSITORY,
    repository: REPOSITORY,
  };
  const mcpConfig = {
    mcpServers: {
      cards: {
        command: "python3",
        args: ["-I", "-B", "${PLUGIN_ROOT}/bin/question-cards-mcp.py", "--data-dir=${PLUGIN_DATA}"],
      },
    },
  };
  const readme = [
    "# Question Cards UI",
    "",
    description,
    "",
    "## Install",
    "",
    "```sh",
    `agy plugin install ${REPOSITORY}/tree/main/plugins/${ANTIGRAVITY_QC_COMPANION}`,
    "```",
    "",
    "## Support",
    "",
    `[Skill Craft source and issue tracker](${REPOSITORY})`,
    "",
  ].join("\n");
  return {
    manifest,
    mcpConfig,
    readme,
    iconSource: path.join(root, "catalog", "assets", "skill-craft-icon.png"),
  };
}

function byName(a, b) {
  return a.name < b.name ? -1 : a.name > b.name ? 1 : 0;
}

function loadExternalPlugins(localNames) {
  if (!fs.existsSync(EXTERNAL_PLUGINS)) return [];
  let data;
  try {
    data = JSON.parse(fs.readFileSync(EXTERNAL_PLUGINS, "utf8"));
  } catch (e) {
    fail(`catalog/external-plugins.json is invalid: ${e.message}`);
  }
  const plugins = Array.isArray(data.plugins) ? data.plugins : fail("catalog/external-plugins.json needs a plugins array");
  const seen = new Set();
  for (const plugin of plugins) {
    const label = `catalog/external-plugins.json ${plugin && plugin.name}`;
    if (!plugin || typeof plugin !== "object" || !NAME_RE.test(plugin.name || "")) fail(`${label}: invalid name`);
    if (localNames.has(plugin.name)) fail(`${label}: also published from this repository`);
    if (seen.has(plugin.name.toLowerCase())) fail(`${label}: listed more than once`);
    seen.add(plugin.name.toLowerCase());
    for (const key of Object.keys(plugin)) {
      if (!EXTERNAL_KEYS.has(key)) fail(`${label}: unexpected key ${key}`);
    }
    if (!nonEmptyString(plugin.description)) fail(`${label}: needs a description`);
    if (!nonEmptyString(plugin.category)) fail(`${label}: needs a category`);
    const policy = plugin.policy || {};
    if (policy.installation !== "AVAILABLE" || policy.authentication !== "ON_INSTALL" || Object.keys(policy).length !== 2) {
      fail(`${label}: policy must be {installation: AVAILABLE, authentication: ON_INSTALL}`);
    }
    const source = plugin.source;
    if (!source || typeof source !== "object" || !["url", "git-subdir"].includes(source.source)) {
      fail(`${label}: source.source must be url or git-subdir`);
    }
    const repo = GITHUB_REPO_RE.exec(typeof source.url === "string" ? source.url : "");
    if (!repo) fail(`${label}: source.url must be https://github.com/<owner>/<repo>`);
    if (`${repo[1]}/${repo[2]}`.toLowerCase() === "whichguy/skill-craft") {
      fail(`${label}: source.url points at this repository`);
    }
    if (source.source === "git-subdir") {
      const sub = source.path;
      if (!nonEmptyString(sub) || sub.startsWith("/") || sub.includes("\\") ||
          sub.split("/").some((part) => part === "" || part === "." || part === "..")) {
        fail(`${label}: git-subdir needs a relative path inside the repository`);
      }
    } else if ("path" in source) {
      fail(`${label}: a url source takes no path`);
    }
    if ("ref" in source && !nonEmptyString(source.ref)) fail(`${label}: source.ref must be a non-empty string`);
    // An entry pins a full commit sha and states that commit's version, or it
    // follows a branch: no sha, a ref, and no version, because a fixed version
    // in the catalog would stop hosts from taking the branch's later releases
    // (Claude moves an installed copy only when the plugin's version changes;
    // the plugin's own manifest supplies it). Owner, 2026-12-12: until-loop
    // follows main ("I don't want to pin to a specific version").
    const follows = !("sha" in source);
    if (follows) {
      if (!nonEmptyString(source.ref)) fail(`${label}: an entry without a sha pin must name the ref it follows`);
      if ("version" in plugin) fail(`${label}: an entry that follows a branch takes no version`);
    } else {
      if (!/^[0-9a-f]{40}$/.test(source.sha || "")) fail(`${label}: an external source needs a full 40-character sha pin`);
      if (!SEMVER_RE.test(plugin.version || "")) fail(`${label}: needs a semantic version`);
    }
  }
  return plugins;
}

function reservedNames(catalog) {
  const names = new Set([CODEX_HOOK_COMPANION, ANTIGRAVITY_QC_COMPANION]);
  for (const p of catalog.plugins) {
    names.add(p.name);
    for (const s of p.skills) names.add(s);
  }
  return names;
}

function buildCursorMarketplace(catalog) {
  const mp = catalog.marketplace;
  return {
    name: mp.name,
    owner: { name: mp.owner.name },
    metadata: { description: mp.description },
    plugins: catalog.plugins
      .map((p) => ({ name: p.name, source: `./plugins/${p.name}`, description: p.description }))
      .sort(byName),
  };
}

function buildGrokMarketplace(catalog) {
  const mp = catalog.marketplace;
  return {
    name: mp.name,
    description: mp.description,
    owner: { name: mp.owner.name },
    plugins: catalog.plugins
      .map((p) => ({
        name: p.name,
        version: p.version,
        description: p.description,
        category: "productivity",
        source: { type: "local", path: `./plugins/${p.name}` },
      }))
      .sort(byName),
  };
}

function buildClaudeMarketplace(catalog) {
  const mp = catalog.marketplace;
  const local = catalog.plugins.map((p) => ({
    name: p.name,
    description: p.description,
    version: p.version,
    author: mp.owner,
    source: `./plugins/${p.name}`,
    category: "Productivity",
  }));
  const external = loadExternalPlugins(reservedNames(catalog)).map(({ policy, ...rest }) => rest);
  return {
    name: mp.name,
    owner: mp.owner,
    description: mp.description,
    plugins: [...local, ...external].sort(byName),
  };
}

function computeAntigravityZipSha256(pluginName) {
  const pluginDir = path.join(root, "plugins", pluginName);
  if (!fs.existsSync(pluginDir)) {
    fail(`missing plugins/${pluginName}; sync package before building marketplaces`);
  }
  const helper = path.join(root, "scripts", "antigravity-zip.py");
  let sha256;
  try {
    sha256 = execFileSync(
      process.env.PYTHON || "python3",
      ["-B", helper, "--source", pluginDir, "--sha256"],
      { cwd: root, encoding: "utf8" }
    ).trim();
  } catch (e) {
    fail(`antigravity-zip failed for ${pluginName}: ${e.message}`);
  }
  if (!/^[0-9a-f]{64}$/.test(sha256)) {
    fail(`antigravity-zip returned invalid sha256: ${JSON.stringify(sha256)}`);
  }
  return sha256;
}

function buildAntigravityMarketplace(catalog) {
  const mp = catalog.marketplace;
  const qcCompanion = readAntigravityQcCompanion(catalog);
  const plugins = [...catalog.plugins];
  if (qcCompanion) {
    plugins.push({
      name: qcCompanion.manifest.name,
      description: qcCompanion.manifest.description,
      version: qcCompanion.manifest.version,
    });
  }
  return {
    name: mp.name,
    description: mp.description,
    owner: mp.owner,
    plugins: plugins
      .map((p) => ({
        name: p.name,
        description: p.description,
        version: p.version,
        author: mp.owner,
        category: "Productivity",
        source: {
          type: "archive",
          url: `${REPOSITORY}/releases/download/${p.name}-v${p.version}/${p.name}-${p.version}.zip`,
          sha256: computeAntigravityZipSha256(p.name),
        },
      }))
      .sort(byName),
  };
}

function buildCodexMarketplace(catalog) {
  const mp = catalog.marketplace;
  const companion = readCodexHookCompanion(catalog);
  const plugins = [...catalog.plugins];
  if (companion) plugins.push(companion.manifest);
  const local = plugins.map((p) => ({
    name: p.name,
    description: p.description,
    version: p.version,
    author: mp.owner,
    source: { source: "local", path: `./plugins/${p.name}` },
    policy: { installation: "AVAILABLE", authentication: "ON_INSTALL" },
    category: "Productivity",
  }));
  return {
    name: mp.name,
    interface: { displayName: mp.displayName },
    plugins: [...local, ...loadExternalPlugins(reservedNames(catalog))].sort(byName),
  };
}

function buildGeminiExtension(catalog) {
  const gem = catalog.geminiExtension;
  return {
    name: gem.name,
    version: gem.version,
    description: gem.description,
  };
}

function jsonText(value) {
  return JSON.stringify(value, null, 2) + "\n";
}

function writeGeneratedJson(outPath, value) {
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, jsonText(value));
}

function checkGeneratedJson(outPath, value, label) {
  if (!fs.existsSync(outPath)) {
    fail(`missing ${outPath}`);
  }
  const existing = fs.readFileSync(outPath, "utf8");
  try {
    JSON.parse(existing);
  } catch (e) {
    fail(`invalid JSON ${outPath}: ${e.message}`);
  }
  if (existing !== jsonText(value)) {
    fail(`${label} out of sync with SKILL.md derivation`);
  }
}

function checkClaudePlugin(outPath, plugin, name) {
  if (!fs.existsSync(outPath)) {
    fail(`missing ${outPath}`);
  }
  const existing = fs.readFileSync(outPath, "utf8");
  let parsed;
  try {
    parsed = JSON.parse(existing);
  } catch (e) {
    fail(`invalid JSON ${outPath}: ${e.message}`);
  }
  const keys = ["name", "version", "description", "license", "icon"];
  for (const k of keys) {
    if (parsed[k] !== plugin[k]) {
      fail(
        `${name} plugin.json ${k} mismatch\n  want: ${JSON.stringify(plugin[k])}\n  got:  ${JSON.stringify(parsed[k])}`
      );
    }
  }
  if (!parsed.author || parsed.author.name !== plugin.author.name) {
    fail(`${name} plugin.json author.name mismatch`);
  }
}

function buildPackageReadme(plugin, marketplaceName, splitCodex) {
  const cell = (text) => text.replace(/\|/g, "\\|").replace(/[\r\n]+/g, " ");
  const sortedSkills = [...plugin.skills].sort();
  const rows = sortedSkills.map((leaf) => {
    const fm = readSkillFrontmatter(leaf);
    const card = buildSkillCard(leaf, fm);
    return `| [${leaf}](skills/${leaf}/SKILL.md) | \`/${plugin.name}:${leaf}\` | ${cell(card.version)} | ${cell(shortDescriptionFromFm(fm, card.description))} |`;
  });
  return [
    `# ${plugin.displayName}`,
    "",
    plugin.description,
    "",
    "## Install",
    "",
    `Add the \`${marketplaceName}\` marketplace and install \`${plugin.name}@${marketplaceName}\`, then start a fresh host session so it loads the packaged skills:`,
    "",
    "```sh",
    "# Claude Code",
    "claude plugin marketplace add whichguy/skill-craft",
    `claude plugin install ${plugin.name}@${marketplaceName}`,
    "",
    "# Codex",
    "codex plugin marketplace add whichguy/skill-craft",
    `codex plugin add ${plugin.name}@${marketplaceName}`,
    ...(splitCodex ? [`codex plugin add ${CODEX_HOOK_COMPANION}@${marketplaceName}`] : []),
    "",
    "# Antigravity",
    `agy plugin install ${REPOSITORY}/tree/main/plugins/${plugin.name}`,
    ...(plugin.name === "skill-craft" && readAntigravityQcCompanion({ plugins: [plugin], marketplace: { owner: {} } })
      ? [`agy plugin install ${REPOSITORY}/tree/main/plugins/${ANTIGRAVITY_QC_COMPANION}`]
      : []),
    "",
    "# Grok",
    "grok plugin marketplace add whichguy/skill-craft",
    `grok plugin install ${plugin.name} --trust`,
    "```",
    "",
    "## Use",
    "",
    `Every skill is namespaced by this plugin: in Claude, invoke \`/${plugin.name}:<skill>\` (for example \`/${plugin.name}:${plugin.featuredSkills[0]}\`); in Codex, ask for \`$${plugin.name}:<skill>\`; in Antigravity and other hosts, select the installed plugin skill. Read each skill's SKILL.md before execution; it defines the workflow and any task-specific limits. When a skill invokes a bundled helper, resolve it from the loaded skill directory (for example, \`skills/<skill>/scripts/...\`), never from the consumer project's current directory.`,
    "",
    "## Skills",
    "",
    "| Skill | Claude command | Version | Purpose |",
    "|-------|----------------|---------|---------|",
    ...rows,
    "",
    "## Support",
    "",
    `[Skill Craft source and issue tracker](${REPOSITORY})`,
    "",
  ].join("\n");
}

function writeGeneratedText(outPath, value) {
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, value);
}

function checkGeneratedText(outPath, value, label) {
  if (!fs.existsSync(outPath)) {
    fail(`missing ${outPath}`);
  }
  if (fs.readFileSync(outPath, "utf8") !== value) {
    fail(`${label} out of sync with SKILL.md derivation`);
  }
}

function readmeInventory(catalog, leaves) {
  const outPath = path.join(root, "README.md");
  const current = fs.readFileSync(outPath, "utf8");
  const start = "<!-- skill-craft:inventory:start -->";
  const end = "<!-- skill-craft:inventory:end -->";
  if (current.split(start).length !== 2 || current.split(end).length !== 2 ||
      current.indexOf(end) < current.indexOf(start)) {
    fail("README inventory requires exactly one ordered start/end marker pair");
  }
  const cell = (text) => text.replace(/\|/g, "\\|").replace(/[\r\n]+/g, " ");
  const summary = (text) => {
    if (text.length <= 180) return cell(text);
    const prefix = text.slice(0, 179);
    return cell(prefix.slice(0, prefix.lastIndexOf(" ")) + "…");
  };
  const renderRows = (skillNames) =>
    [...skillNames].sort().map((leaf) => {
      const card = buildSkillCard(leaf, readSkillFrontmatter(leaf));
      return `| [${leaf}](skills/${leaf}/SKILL.md) | ${cell(card.version)} | ${summary(card.description)} |`;
    });

  const sections = [];
  for (const p of catalog.plugins) {
    sections.push(
      `### \`${p.name}\` plugin (${p.skills.length} skills)`,
      "",
      "| Skill | Version | Purpose |",
      "|-------|---------|---------|",
      ...renderRows(p.skills),
      ""
    );
  }
  if (catalog.internalSkills.length > 0) {
    sections.push(
      `### Internal / repo-local skills (${catalog.internalSkills.length} skills, not published in marketplace plugins)`,
      "",
      "| Skill | Version | Purpose |",
      "|-------|---------|---------|",
      ...renderRows(catalog.internalSkills),
      ""
    );
  }

  const publicCount = catalog.plugins.reduce((acc, p) => acc + p.skills.length, 0);
  const inventory = [
    start,
    "",
    `**${leaves.length} skills (${publicCount} published across ${catalog.plugins.length} plugins, ${catalog.internalSkills.length} repo-local).** Generated from skill frontmatter and \`catalog/plugins.json\` by \`scripts/sync-plugin-views.sh\`.`,
    "",
    ...sections,
    end,
  ].join("\n");
  const wanted = current.slice(0, current.indexOf(start)) + inventory +
    current.slice(current.indexOf(end) + end.length);
  return { outPath, current, wanted };
}

function runMarketplaces(doWrite, doCheck) {
  const leaves = listLeaves();
  if (leaves.length === 0) {
    fail("no source skills; refusing empty distribution");
  }
  const catalog = readCatalog(leaves);
  const inventory = doWrite || doCheck ? readmeInventory(catalog, leaves) : null;
  const targets = [
    {
      outPath: path.join(root, ".antigravity-plugin", "marketplace.json"),
      value: buildAntigravityMarketplace(catalog),
      label: "Antigravity marketplace index",
    },
    {
      outPath: path.join(root, ".cursor-plugin", "marketplace.json"),
      value: buildCursorMarketplace(catalog),
      label: "Cursor marketplace index",
    },
    {
      outPath: path.join(root, ".grok-plugin", "marketplace.json"),
      value: buildGrokMarketplace(catalog),
      label: "Grok marketplace index",
    },
    {
      outPath: path.join(root, ".claude-plugin", "marketplace.json"),
      value: buildClaudeMarketplace(catalog),
      label: "Claude marketplace index",
    },
    {
      outPath: path.join(root, ".agents", "plugins", "marketplace.json"),
      value: buildCodexMarketplace(catalog),
      label: "Codex marketplace index",
    },
    {
      outPath: path.join(root, "gemini-extension.json"),
      value: buildGeminiExtension(catalog),
      label: "Gemini CLI extension manifest",
    },
  ];

  if (doCheck) {
    for (const target of targets) {
      checkGeneratedJson(target.outPath, target.value, target.label);
    }
    if (inventory.current !== inventory.wanted) {
      fail("README inventory out of sync with SKILL.md derivation");
    }
    process.stdout.write(
      `skill-frontmatter-to-plugin-json: CHECK OK marketplaces (${catalog.plugins.length} plugins, ${leaves.length} skills)\n`
    );
    return;
  }

  if (doWrite) {
    for (const target of targets) {
      writeGeneratedJson(target.outPath, target.value);
      process.stdout.write(
        `skill-frontmatter-to-plugin-json: wrote ${path.relative(root, target.outPath)}\n`
      );
    }
    fs.writeFileSync(inventory.outPath, inventory.wanted);
    process.stdout.write("skill-frontmatter-to-plugin-json: updated README inventory\n");
    return;
  }

  process.stdout.write(
    jsonText({
      antigravity: targets[0].value,
      cursor: targets[1].value,
      grok: targets[2].value,
      claude: targets[3].value,
      codex: targets[4].value,
      gemini: targets[5].value,
    })
  );
}

function parseArgs(args) {
  const options = { write: false, check: false, marketplaces: false, package: false, list: false, codexHooksOut: null, antigravityQcOut: null };
  const pending = args.values();
  for (const arg of pending) {
    if (arg === "--write") options.write = true;
    else if (arg === "--check") options.check = true;
    else if (arg === "--marketplaces") options.marketplaces = true;
    else if (arg === "--package") options.package = true;
    else if (arg === "--list") options.list = true;
    else if (arg === "--codex-hooks-out") {
      const out = pending.next().value;
      if (!out || out.startsWith("-") || options.codexHooksOut) {
        fail("--codex-hooks-out takes one new directory");
      }
      options.codexHooksOut = path.resolve(out);
    } else if (arg === "--antigravity-qc-out") {
      const out = pending.next().value;
      if (!out || out.startsWith("-") || options.antigravityQcOut) {
        fail("--antigravity-qc-out takes one new directory");
      }
      options.antigravityQcOut = path.resolve(out);
    } else fail(`unknown argument ${arg}`);
  }
  if (options.write && options.check) {
    fail("--write and --check are mutually exclusive");
  }
  if (options.list && (!options.package || options.write || options.check)) {
    fail("--list requires --package and takes neither --write nor --check");
  }
  if (options.codexHooksOut && (options.antigravityQcOut || options.package || options.marketplaces || options.write || options.check)) {
    fail("--codex-hooks-out must be used on its own");
  }
  if (options.antigravityQcOut && (options.codexHooksOut || options.package || options.marketplaces || options.write || options.check)) {
    fail("--antigravity-qc-out must be used on its own");
  }
  if (!options.codexHooksOut && !options.antigravityQcOut && options.marketplaces === options.package) {
    fail("choose exactly one of --package or --marketplaces");
  }
  return options;
}

function writeOrCheckPackage(name, generated, doWrite, doCheck) {
  const base = path.join(root, "plugins", name);
  const antigravityPath = path.join(base, ".antigravity-plugin", "plugin.json");
  const claudePath = path.join(base, ".claude-plugin", "plugin.json");
  const cursorPath = path.join(base, ".cursor-plugin", "plugin.json");
  const codexPath = path.join(base, ".codex-plugin", "plugin.json");
  const readmePath = path.join(base, "README.md");
  const markerPath = path.join(base, CODEX_HOOK_VERSION_MARKER);

  const hookPaths = Object.keys(generated.hooks || {});
  const dirHookPaths = hookPaths.filter((rel) => rel.startsWith("hooks/"));
  const hasRootHooks = hookPaths.includes("hooks.json");
  if (doCheck) {
    checkGeneratedJson(antigravityPath, generated.antigravity, `${name} Antigravity plugin manifest`);
    checkClaudePlugin(claudePath, generated.claude, name);
    checkGeneratedJson(cursorPath, generated.cursor, `${name} Cursor plugin manifest`);
    checkGeneratedJson(codexPath, generated.codex, `${name} Codex plugin manifest`);
    checkGeneratedText(readmePath, generated.readme, `${name} package README`);
    if (generated.codexHookVersion) {
      if (!fs.lstatSync(markerPath, { throwIfNoEntry: false })?.isFile()) {
        fail(`${name} ${CODEX_HOOK_VERSION_MARKER} must be a regular file`);
      }
      checkGeneratedText(markerPath, generated.codexHookVersion, `${name} ${CODEX_HOOK_VERSION_MARKER}`);
    } else if (name === "shiploop" && fs.lstatSync(markerPath, { throwIfNoEntry: false })) {
      fail(`${name} ${CODEX_HOOK_VERSION_MARKER} exists without a Codex hooks companion`);
    }
    for (const rel of hookPaths) {
      checkGeneratedJson(path.join(base, rel), generated.hooks[rel], `${name} ${rel}`);
    }
    const hookDir = path.join(base, "hooks");
    const present = fs.existsSync(hookDir) ? fs.readdirSync(hookDir).map((f) => `hooks/${f}`).sort() : [];
    if (present.join() !== [...dirHookPaths].sort().join()) {
      fail(`${name} hooks/ holds ${present.join(", ") || "nothing"}; host-hooks.json generates ${dirHookPaths.join(", ") || "nothing"}`);
    }
    if (!hasRootHooks && fs.existsSync(path.join(base, "hooks.json"))) {
      fail(`${name} hooks.json exists; host-hooks.json generates no root hooks.json`);
    }
    process.stdout.write(`skill-frontmatter-to-plugin-json: CHECK OK ${name}\n`);
    return;
  }

  if (doWrite) {
    writeGeneratedJson(antigravityPath, generated.antigravity);
    writeGeneratedJson(claudePath, generated.claude);
    writeGeneratedJson(cursorPath, generated.cursor);
    writeGeneratedJson(codexPath, generated.codex);
    writeGeneratedText(readmePath, generated.readme);
    if (name === "shiploop") {
      fs.rmSync(markerPath, { force: true });
      if (generated.codexHookVersion) writeGeneratedText(markerPath, generated.codexHookVersion);
    }
    const hookDir = path.join(base, "hooks");
    fs.rmSync(hookDir, { recursive: true, force: true });
    fs.rmSync(path.join(base, "hooks.json"), { force: true });
    for (const rel of hookPaths) writeGeneratedJson(path.join(base, rel), generated.hooks[rel]);
    process.stdout.write(
      `skill-frontmatter-to-plugin-json: wrote plugins/${name} host manifests and README.md\n`
    );
    return;
  }
}

function writeOrCheckCodexHookCompanion(companion, doCheck, outPath = null) {
  const name = companion.manifest.name;
  const pluginsDir = path.join(root, "plugins");
  const base = outPath || path.join(pluginsDir, name);
  const manifestPath = path.join(base, ".codex-plugin", "plugin.json");
  const hooksPath = path.join(base, HOOK_FILES.codex);
  const licensePath = path.join(base, "LICENSE");
  const sourceLicense = path.join(root, "LICENSE");
  const helperDir = path.join(root, "scripts");
  const helper = path.join(helperDir, "shiploop_hook_runtime.py");
  if (!fs.lstatSync(helperDir, { throwIfNoEntry: false })?.isDirectory() ||
      !fs.lstatSync(helper, { throwIfNoEntry: false })?.isFile()) {
    fail("missing or linked ShipLoop hooks runtime generator");
  }
  if (!fs.lstatSync(sourceLicense, { throwIfNoEntry: false })?.isFile()) {
    fail("source LICENSE must be a regular file");
  }

  const pluginsStat = fs.lstatSync(pluginsDir, { throwIfNoEntry: false });
  if (!outPath && pluginsStat && !pluginsStat.isDirectory()) fail("plugins must be a real directory");

  if (doCheck) {
    for (const [dir, entries] of [
      [base, [".codex-plugin", "LICENSE", "hooks", "skills"]],
      [path.dirname(manifestPath), ["plugin.json"]],
      [path.dirname(hooksPath), [path.basename(hooksPath)]],
      [path.join(base, "skills"), ["shiploop"]],
      [path.join(base, "skills", "shiploop"), ["scripts"]],
    ]) {
      if (!fs.lstatSync(dir, { throwIfNoEntry: false })?.isDirectory()) {
        fail(`${dir} must be a real directory`);
      }
      const present = fs.readdirSync(dir).sort();
      if (present.length !== entries.length || present.some((entry, i) => entry !== entries[i])) {
        fail(`${dir} holds entries that are not generated`);
      }
    }
    for (const file of [manifestPath, hooksPath, licensePath]) {
      if (!fs.lstatSync(file)?.isFile()) fail(`${file} must be a regular file`);
    }
    checkGeneratedJson(manifestPath, companion.manifest, `${name} Codex plugin manifest`);
    checkGeneratedJson(hooksPath, companion.hooks, `${name} ${HOOK_FILES.codex}`);
    if (!fs.readFileSync(licensePath).equals(fs.readFileSync(sourceLicense))) {
      fail(`${name} LICENSE differs from source root LICENSE`);
    }
  } else {
    if (outPath) fs.mkdirSync(base);
    else fs.rmSync(base, { recursive: true, force: true });
    writeGeneratedJson(manifestPath, companion.manifest);
    writeGeneratedJson(hooksPath, companion.hooks);
    fs.copyFileSync(sourceLicense, licensePath);
  }

  try {
    execFileSync(process.env.PYTHON || "python3", ["-B", helper, base, ...(doCheck ? ["--check"] : [])],
      { cwd: root, stdio: "inherit" });
  } catch (error) {
    fail(`${name} runtime could not be ${doCheck ? "verified" : "generated"}: ${error.message}`);
  }
  process.stdout.write(`skill-frontmatter-to-plugin-json: ${doCheck ? "CHECK OK" : "wrote"} ${name}\n`);
}

function writeOrCheckAntigravityQcCompanion(qcCompanion, doCheck, outPath = null) {
  const name = qcCompanion.manifest.name;
  const pluginsDir = path.join(root, "plugins");
  const base = outPath || path.join(pluginsDir, name);
  const manifestPath = path.join(base, ".antigravity-plugin", "plugin.json");
  const mcpPath = path.join(base, "mcp_config.json");
  const iconPath = path.join(base, "assets", "icon.png");
  const licensePath = path.join(base, "LICENSE");
  const readmePath = path.join(base, "README.md");
  const sourceLicense = path.join(root, "LICENSE");
  const helper = path.join(root, "scripts", "question_cards_ui_runtime.py");
  if (!fs.lstatSync(helper, { throwIfNoEntry: false })?.isFile()) {
    fail("missing or linked question-cards-ui runtime generator");
  }
  if (!fs.lstatSync(sourceLicense, { throwIfNoEntry: false })?.isFile()) {
    fail("source LICENSE must be a regular file");
  }
  if (!fs.lstatSync(qcCompanion.iconSource, { throwIfNoEntry: false })?.isFile()) {
    fail("question-cards-ui icon source must be a regular file");
  }
  const pluginsStat = fs.lstatSync(pluginsDir, { throwIfNoEntry: false });
  if (!outPath && pluginsStat && !pluginsStat.isDirectory()) fail("plugins must be a real directory");

  if (doCheck) {
    for (const [dir, entries] of [
      [base, [".antigravity-plugin", "LICENSE", "README.md", "assets", "bin", "mcp_config.json"]],
      [path.dirname(manifestPath), ["plugin.json"]],
      [path.dirname(iconPath), ["icon.png"]],
    ]) {
      if (!fs.lstatSync(dir, { throwIfNoEntry: false })?.isDirectory()) {
        fail(`${dir} must be a real directory`);
      }
      const present = fs.readdirSync(dir).sort();
      if (present.length !== entries.length || present.some((entry, i) => entry !== entries[i])) {
        fail(`${dir} holds entries that are not generated`);
      }
    }
    for (const file of [manifestPath, mcpPath, iconPath, licensePath, readmePath]) {
      if (!fs.lstatSync(file)?.isFile()) fail(`${file} must be a regular file`);
    }
    checkGeneratedJson(manifestPath, qcCompanion.manifest, `${name} Antigravity plugin manifest`);
    checkGeneratedJson(mcpPath, qcCompanion.mcpConfig, `${name} mcp_config.json`);
    checkGeneratedText(readmePath, qcCompanion.readme, `${name} package README`);
    if (!fs.readFileSync(iconPath).equals(fs.readFileSync(qcCompanion.iconSource))) {
      fail(`${name} assets/icon.png differs from catalog/assets/skill-craft-icon.png`);
    }
    if (!fs.readFileSync(licensePath).equals(fs.readFileSync(sourceLicense))) {
      fail(`${name} LICENSE differs from source root LICENSE`);
    }
  } else {
    if (outPath) fs.mkdirSync(base);
    else fs.rmSync(base, { recursive: true, force: true });
    writeGeneratedJson(manifestPath, qcCompanion.manifest);
    writeGeneratedJson(mcpPath, qcCompanion.mcpConfig);
    writeGeneratedText(readmePath, qcCompanion.readme);
    fs.mkdirSync(path.dirname(iconPath), { recursive: true });
    fs.copyFileSync(qcCompanion.iconSource, iconPath);
    fs.copyFileSync(sourceLicense, licensePath);
  }

  try {
    execFileSync(process.env.PYTHON || "python3", ["-B", helper, base, ...(doCheck ? ["--check"] : [])],
      { cwd: root, stdio: "inherit" });
  } catch (error) {
    fail(`${name} runtime could not be ${doCheck ? "verified" : "generated"}: ${error.message}`);
  }
  process.stdout.write(`skill-frontmatter-to-plugin-json: ${doCheck ? "CHECK OK" : "wrote"} ${name}\n`);
}

function main() {
  const args = process.argv.slice(2);
  if (args.length === 0 || args.includes("-h") || args.includes("--help")) {
    console.log(
      "Usage: skill-frontmatter-to-plugin-json.js --package [--write|--check|--list]\n" +
        "       skill-frontmatter-to-plugin-json.js --marketplaces [--write|--check]\n" +
        "       skill-frontmatter-to-plugin-json.js --codex-hooks-out <new-directory>\n" +
        "       skill-frontmatter-to-plugin-json.js --antigravity-qc-out <new-directory>"
    );
    process.exit(args.length === 0 ? 1 : 0);
  }
  const options = parseArgs(args);

  if (options.marketplaces) {
    runMarketplaces(options.write, options.check);
    return;
  }

  const leaves = listLeaves();
  if (leaves.length === 0) {
    fail("no source skills; refusing empty distribution");
  }
  const catalog = readCatalog(leaves);
  const companion = readCodexHookCompanion(catalog);
  const qcCompanion = readAntigravityQcCompanion(catalog);
  if (options.codexHooksOut) {
    if (fs.lstatSync(options.codexHooksOut, { throwIfNoEntry: false })) {
      fail("--codex-hooks-out directory already exists");
    }
    if (companion) writeOrCheckCodexHookCompanion(companion, false, options.codexHooksOut);
    return;
  }
  if (options.antigravityQcOut) {
    if (fs.lstatSync(options.antigravityQcOut, { throwIfNoEntry: false })) {
      fail("--antigravity-qc-out directory already exists");
    }
    if (qcCompanion) writeOrCheckAntigravityQcCompanion(qcCompanion, false, options.antigravityQcOut);
    return;
  }
  if (options.list) {
    const names = catalog.plugins.map((plugin) => plugin.name);
    if (companion) names.push(companion.manifest.name);
    if (qcCompanion) names.push(qcCompanion.manifest.name);
    process.stdout.write(names.join("\n") + "\n");
    return;
  }

  const owner = catalog.marketplace.owner;
  const preview = {};
  for (const plugin of catalog.plugins) {
    const splitCodex = companion && plugin.name === "shiploop";
    const hooks = buildHostHooks(plugin.skills, splitCodex);
    const generated = {
      claude: buildClaudePlugin(plugin, owner),
      antigravity: buildAntigravityPlugin(plugin, owner),
      cursor: buildCursorPlugin(plugin, owner, hooks),
      codex: buildCodexPlugin(plugin, owner, hooks),
      readme: buildPackageReadme(plugin, catalog.marketplace.name, splitCodex),
      ...(splitCodex ? { codexHookVersion: companion.manifest.version + "\n" } : {}),
      hooks,
    };
    if (options.write || options.check) {
      writeOrCheckPackage(plugin.name, generated, options.write, options.check);
    } else {
      preview[plugin.name] = generated;
    }
  }
  if (companion) {
    if (options.write || options.check) {
      writeOrCheckCodexHookCompanion(companion, options.check);
    } else {
      preview[companion.manifest.name] = {
        codex: companion.manifest,
        hooks: { [HOOK_FILES.codex]: companion.hooks },
      };
    }
  }
  if (qcCompanion) {
    if (options.write || options.check) {
      writeOrCheckAntigravityQcCompanion(qcCompanion, options.check);
    } else {
      preview[qcCompanion.manifest.name] = {
        antigravity: qcCompanion.manifest,
        mcpConfig: qcCompanion.mcpConfig,
      };
    }
  }
  if (!options.write && !options.check) {
    process.stdout.write(jsonText(preview));
  }
}

main();
