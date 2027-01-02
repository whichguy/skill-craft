#!/usr/bin/env node
/**
 * Builds the vendored SEP-1865 browser bridge for diagram-annotator
 * using pinned @modelcontextprotocol/ext-apps@2.2.0 + bun build.
 */
import { buildBridge } from "./build-ext-apps-bridge.mjs";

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

function toolResult(res, name) {
  const sc = res && res.structuredContent;
  if (res && res.isError === true) {
    const err = new Error(res.content?.[0]?.text || name + " failed");
    if (sc?.code === "DRAFT_CONFLICT") {
      err.code = sc.code;
      err.revision = sc.revision;
      err.draftGeneration = sc.draftGeneration;
    }
    throw err;
  }
  if (!sc || typeof sc !== "object") throw new Error(name + " returned no confirmed result");
  return sc;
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
  canDownloadFile() {
    if (!connected) return false;
    const caps = app.getHostCapabilities();
    return Boolean(caps && caps.downloadFile);
  },
  async downloadFile({ filename, mimeType, text, blob }) {
    const safeName = String(filename || "download").replace(/[^A-Za-z0-9._-]+/g, "-").slice(0, 120) || "download";
    const resource = { uri: "file:///" + safeName, mimeType: mimeType || "application/octet-stream" };
    if (typeof blob === "string") resource.blob = blob;
    else resource.text = String(text ?? "");
    return await app.downloadFile({
      contents: [{ type: "resource", resource }],
    });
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
    const saved = toolResult(res, "save_annotations");
    const updatingDraft = payload.updateLatest ??
      !(payload.packetId || payload.pngDataUrl || payload.framePngs?.length);
    if (saved.ok !== true || saved.roundId !== payload.roundId || saved.revision !== (payload.revision ?? 1) ||
        (updatingDraft && (!Number.isSafeInteger(saved.draftGeneration) ||
          saved.draftGeneration !== payload.draftGeneration + 1)) ||
        (!updatingDraft && (typeof saved.packetId !== "string" || !saved.packetId ||
          typeof saved.jsonPath !== "string" || !saved.jsonPath ||
          (payload.packetId && saved.packetId !== payload.packetId))) ||
        (payload.pngDataUrl && (typeof saved.pngPath !== "string" || !saved.pngPath)) ||
        (payload.framePngs?.length && (!Array.isArray(saved.framePngPaths) ||
          payload.framePngs.some(frame => !saved.framePngPaths.some(path =>
            path?.frameId === frame.frameId && typeof path.path === "string" && path.path))))) {
      throw new Error("Could not confirm the annotation save");
    }
    return saved;
  },
  async loadAnnotations(roundId) {
    const res = await app.callServerTool({
      name: "load_annotations",
      arguments: { roundId },
    });
    const loaded = toolResult(res, "load_annotations");
    if (loaded.roundId !== roundId || typeof loaded.found !== "boolean" || !Array.isArray(loaded.annotations) ||
        !Number.isSafeInteger(loaded.revision) || loaded.revision < 1 ||
        !Number.isSafeInteger(loaded.draftGeneration) || loaded.draftGeneration < 0 ||
        (!loaded.found && (loaded.annotations.length || loaded.draftGeneration))) {
      throw new Error("Could not confirm the saved annotation state");
    }
    return loaded;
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

buildBridge("illustrated-authoring", "diagram-annotator", ENTRY_SOURCE);
