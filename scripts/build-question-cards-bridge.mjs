#!/usr/bin/env node
/**
 * Reproducibly build the pinned vendored SEP-1865 browser bridge for
 * skills/question-cards without leaving node_modules in the checkout.
 *
 * Installs @modelcontextprotocol/ext-apps inside a temporary directory,
 * bundles with `bun build --format=iife --minify --target=browser`, verifies
 * classic-script parsing via Node `vm.Script` and zero `</script` / `<!--`
 * substrings, and writes:
 *   - skills/question-cards/assets/question-cards-ext-apps-bridge.min.js
 *   - skills/question-cards/assets/question-cards-ext-apps-bridge.meta.json
 */
import { buildBridge } from "./build-ext-apps-bridge.mjs";

const ENTRY_SOURCE = `
import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps/app-with-deps";

const app = new App({ name: "Question Cards", version: "1.0.0" }, {});
let roundListener = null;
let errorListener = null;
let lastPendingRound = null;
let lastError = null;
let hasMountedRound = false;
let connected = false;

function sanitizeError(msg) {
  const text = String(msg || "Could not connect to Antigravity Question Cards host.").replace(/\s+/g, " ").trim();
  return text.slice(0, 240) || "Could not connect to Antigravity Question Cards host.";
}

function reportError(msg) {
  const clean = sanitizeError(msg);
  if (errorListener) errorListener(clean);
  else lastError = clean;
}

function deliverRound(result) {
  if (result && result.isError === true) {
    if (!hasMountedRound) {
      const errText =
        Array.isArray(result.content) && result.content[0] && typeof result.content[0].text === "string"
          ? result.content[0].text
          : "Could not load Question Cards round.";
      reportError(errText);
    }
    return;
  }
  const sc = result && result.structuredContent;
  if (!sc || typeof sc !== "object" || !Array.isArray(sc.questions)) return;
  lastError = null;
  if (connected && roundListener) {
    hasMountedRound = true;
    roundListener(sc);
  } else {
    lastPendingRound = sc;
  }
}

function applyContext(ctx) {
  if (!ctx) return;
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles && ctx.styles.variables) applyHostStyleVariables(ctx.styles.variables);
}

// Assign synchronously before any async connect() so cards.html always detects it.
window.__qcHostBridge = {
  onRound(fn) {
    roundListener = fn;
    if (connected && lastPendingRound) {
      const pending = lastPendingRound;
      lastPendingRound = null;
      hasMountedRound = true;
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
  async sendMessage({ text, meta }) {
    const params = {
      role: "user",
      content: [{ type: "text", text }],
    };
    if (meta && typeof meta === "object") params._meta = meta;
    return await app.sendMessage(params);
  },
  async attachContext({ text, label }) {
    return await app.updateModelContext({
      content: [
        {
          type: "text",
          text,
          _meta: { "com.google.antigravity/ui": { label: label || "Question Cards draft" } },
        },
      ],
    });
  },
  async saveState(roundId, state, opts) {
    const args = { roundId, state };
    if (opts && Number.isSafeInteger(opts.unlockFromRevision)) {
      args.unlockFromRevision = opts.unlockFromRevision;
    }
    if (opts && typeof opts.unlockToken === "string" && opts.unlockToken.length > 0) {
      args.unlockToken = opts.unlockToken;
    }
    const res = await app.callServerTool({
      name: "save_card_state",
      arguments: args,
    });
    return (res && res.structuredContent) || { ok: !(res && res.isError) };
  },
  async loadState(roundId) {
    const res = await app.callServerTool({
      name: "load_card_state",
      arguments: { roundId },
    });
    if (res && res.isError === true) {
      return { found: false, state: null, error: true };
    }
    return (res && res.structuredContent) || { found: false, state: null };
  },
  async resetState(roundId) {
    const res = await app.callServerTool({
      name: "reset_card_state",
      arguments: { roundId },
    });
    return (res && res.structuredContent) || { ok: !(res && res.isError) };
  },
};

app.ontoolresult = deliverRound;
app.onhostcontextchanged = applyContext;

(async () => {
  try {
    await app.connect();
    connected = true;
    applyContext(app.getHostContext());
    if (roundListener && lastPendingRound) {
      const pending = lastPendingRound;
      lastPendingRound = null;
      hasMountedRound = true;
      roundListener(pending);
    }
  } catch (err) {
    console.error("question-cards ext-apps connect failed:", err);
    reportError("Could not connect to Antigravity Question Cards host.");
  }
})();
`;

buildBridge("question-cards", "question-cards", ENTRY_SOURCE);
