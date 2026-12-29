#!/usr/bin/env node
/**
 * Reproducibly builds the vendored SEP-1865 browser bridge for diagram-annotator
 * using pinned @modelcontextprotocol/ext-apps@2.2.0 + bun build.
 */
import { execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const PKG = "@modelcontextprotocol/ext-apps";
const VERSION = "2.2.0";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const OUT_JS = path.join(ROOT, "skills", "illustrated-authoring", "assets", "diagram-annotator-ext-apps-bridge.min.js");
const OUT_META = path.join(ROOT, "skills", "illustrated-authoring", "assets", "diagram-annotator-ext-apps-bridge.meta.json");

const ENTRY_SOURCE = `
import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps/app-with-deps";

const app = new App({ name: "Diagram Annotator", version: "0.1.0" }, {});
let diagramListener = null;
let errorListener = null;
let lastPending = null;
let lastError = null;
let connected = false;

function sanitizeError(msg) {
  return String(msg || "Could not connect to Diagram Annotator host.")
    .replace(/\\s+/g, " ")
    .trim()
    .slice(0, 240);
}

function reportError(msg) {
  const clean = sanitizeError(msg);
  if (errorListener) errorListener(clean);
  else lastError = clean;
}

function deliverDiagram(result) {
  if (result && result.isError === true) {
    const errText =
      Array.isArray(result.content) && result.content[0] && typeof result.content[0].text === "string"
        ? result.content[0].text
        : "Could not load diagram.";
    reportError(errText);
    return;
  }
  const sc = result && result.structuredContent;
  if (!sc || typeof sc !== "object" || !Array.isArray(sc.frames)) return;
  lastError = null;
  if (connected && diagramListener) {
    diagramListener(sc);
  } else {
    lastPending = sc;
  }
}

function applyContext(ctx) {
  if (!ctx) return;
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles && ctx.styles.variables) applyHostStyleVariables(ctx.styles.variables);
}

window.__daHostBridge = {
  onDiagram(fn) {
    diagramListener = fn;
    if (connected && lastPending) {
      const pending = lastPending;
      lastPending = null;
      fn(pending);
    }
  },
  onError(fn) {
    errorListener = fn;
    if (lastError) {
      const err = lastError;
      lastError = null;
      fn(err);
    }
  },
  canSend() {
    if (!connected) return false;
    const caps = app.getHostCapabilities();
    return Boolean(caps && caps.message);
  },
  canContext() {
    if (!connected) return false;
    const caps = app.getHostCapabilities();
    return Boolean(caps && caps.updateModelContext);
  },
  async sendMessage({ text }) {
    return await app.sendMessage({
      role: "user",
      content: [{ type: "text", text }],
    });
  },
  async attachContext({ text, label }) {
    return await app.updateModelContext({
      content: [{
        type: "text",
        text,
        _meta: { "com.google.antigravity/ui": { label: label || "Diagram annotations" } },
      }],
    });
  },
  async saveAnnotations(payload) {
    const res = await app.callServerTool({
      name: "save_annotations",
      arguments: payload,
    });
    if (res && res.isError === true) {
      const msg = Array.isArray(res.content) && res.content[0] ? res.content[0].text : "save_annotations failed";
      throw new Error(msg);
    }
    return (res && res.structuredContent) || { ok: true };
  },
  async loadAnnotations(roundId) {
    const res = await app.callServerTool({
      name: "load_annotations",
      arguments: { roundId },
    });
    if (res && res.isError === true) return { found: false, annotations: [] };
    return (res && res.structuredContent) || { found: false, annotations: [] };
  },
};

app.ontoolresult = deliverDiagram;
app.onhostcontextchanged = applyContext;

(async () => {
  try {
    await app.connect();
    connected = true;
    applyContext(app.getHostContext());
    if (diagramListener && lastPending) {
      const pending = lastPending;
      lastPending = null;
      diagramListener(pending);
    }
  } catch (err) {
    console.error("diagram-annotator ext-apps connect failed:", err);
    reportError("Could not connect to Diagram Annotator host.");
  }
})();
`;

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "da-bridge-"));
try {
  execFileSync("npm", ["init", "-y"], { cwd: tmp, stdio: "ignore" });
  execFileSync("npm", ["install", `${PKG}@${VERSION}`, "--no-audit", "--no-fund"], { cwd: tmp, stdio: "inherit" });
  const entryPath = path.join(tmp, "entry.js");
  const bundlePath = path.join(tmp, "bridge.min.js");
  fs.writeFileSync(entryPath, ENTRY_SOURCE, "utf8");
  execFileSync(
    "bun",
    ["build", entryPath, "--bundle", "--minify", "--target=browser", "--format=iife", "--outfile", bundlePath],
    { cwd: tmp, stdio: "inherit" }
  );
  const code = fs.readFileSync(bundlePath, "utf8");
  new vm.Script(code, { filename: "diagram-annotator-ext-apps-bridge.min.js" });
  if (/<\/script/i.test(code) || /<!--/.test(code)) {
    throw new Error("bundled bridge contains unsafe HTML/script terminator");
  }
  const sha256 = crypto.createHash("sha256").update(code, "utf8").digest("hex");
  fs.mkdirSync(path.dirname(OUT_JS), { recursive: true });
  fs.writeFileSync(OUT_JS, code, "utf8");
  fs.writeFileSync(
    OUT_META,
    JSON.stringify({ package: PKG, version: VERSION, bytes: Buffer.byteLength(code, "utf8"), sha256 }, null, 2) + "\n",
    "utf8"
  );
  console.log(`wrote ${path.relative(ROOT, OUT_JS)} (${Buffer.byteLength(code, "utf8")} bytes, sha256=${sha256})`);
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
