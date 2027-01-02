// Given the freshly built package's assets/annotator.html, exercise it with Playwright offline.
// PLAYWRIGHT_MODULE and CHROMIUM_PATH can point to existing local installations.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { delimiter, dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
if (process.argv.length !== 3) throw new Error("Pass the built package's assets/annotator.html path.");
const url = pathToFileURL(resolve(process.argv[2])).href;
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
const context = await browser.newContext({ offline: true, acceptDownloads: true });
context.setDefaultTimeout(8000);
const svg = (id, x = 80) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 260">
  <g id="${id}" data-label="${id}"><rect x="${x}" y="75" width="120" height="70" fill="#e0f2fe"/>
  <text x="${x + 8}" y="100">${id}</text></g>
</svg>`;
const doc = {
  roundId: "roundtrip", revision: 1, title: "Decision storyboard", frames: [
    { id: "draft", label: "Author", svg: svg("node-author") },
    { id: "gate", label: "Decision", svg: svg("node-gate") },
    { id: "publish", label: "Publish", svg: svg("node-publish") },
  ],
};
const revised = { ...doc, revision: 2, resolvePins: [2], frames: [
  { ...doc.frames[0], svg: svg("node-replacement", 160) }, doc.frames[2],
] };
const errors = [];
const remoteRequests = [];
function watchContext(ctx, { checkRemote = true } = {}) {
  ctx.on("page", page => page.on("pageerror", error => errors.push(error.message)));
  if (checkRemote) {
    ctx.on("request", request => {
      if (/^https?:/.test(request.url())) remoteRequests.push(request.url());
    });
  }
}
watchContext(context);
const status = (page, hasText) => page.locator("#statusBar, #draftNotice, #undoBanner").filter({ hasText }).first().waitFor();
const row = (page, id) => page.locator(`#pinList [data-pin-id="${id}"]`);
const allFrames = page => page.getByRole("button", { name: "All frames", exact: true });

async function openLocal(page, name, value, useChooser = false) {
  const file = { name, mimeType: name.endsWith(".svg") ? "image/svg+xml" : "application/json",
    buffer: Buffer.isBuffer(value) ? value : Buffer.from(typeof value === "string" ? value : JSON.stringify(value)) };
  if (!useChooser) return page.locator("#reviewFile").setInputFiles(file);
  const pending = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Open local review file" }).click();
  await (await pending).setFiles(file);
}

async function pin(page, target, comment) {
  const rect = page.locator(`#svgStage #${target} rect`);
  await rect.waitFor();
  const box = await rect.boundingBox();
  assert.ok(box && box.width > 4 && box.height > 4, `Expected visible rect for ${target}`);
  await rect.click({ position: { x: Math.round(box.width * 0.5), y: Math.round(box.height * 0.78) } });
  await page.locator("#popInput").fill(comment);
  await page.locator("#popInput").press("Enter");
  await status(page, "Added pin");
}

async function packet(page, trigger) {
  if (trigger) {
    const old = await page.locator("#downloadReview").getAttribute("href");
    await trigger();
    await page.waitForFunction(oldUrl => {
      const next = document.querySelector("#downloadReview").getAttribute("href");
      return next && next !== oldUrl;
    }, old);
  }
  return downloadJSON(page, "#downloadReview");
}

async function readQueuedPacket(page) {
  assert.equal(await page.locator("#exportBox.open").count(), 0, "Expected #exportBox to stay closed on successful relay send");
  return page.evaluate(async () => {
    const href = document.querySelector("#downloadReview")?.getAttribute("href");
    if (!href) throw new Error("Missing #downloadReview href");
    return JSON.parse(await (await fetch(href)).text());
  });
}

async function downloadJSON(page, selector) {
  const [download] = await Promise.all([page.waitForEvent("download"), page.locator(selector).click()]);
  return JSON.parse(await readFile(await download.path()));
}

async function draw(page, kind, points, comment) {
  await page.locator(`#toolSeg button[data-tool="${kind}"]`).click();
  await page.evaluate(input => {
    const svgRoot = document.querySelector("#svgStage > svg");
    const topChrome = document.querySelector(".tool-dock")?.getBoundingClientRect();
    const bottomFooter = document.querySelector(".review-footer")?.getBoundingClientRect();
    const minY = topChrome ? Math.max(8, topChrome.bottom + 8) : 8;
    const maxY = bottomFooter ? Math.min(window.innerHeight - 8, bottomFooter.top - 8) : window.innerHeight - 8;
    const ys = input.map(([x, y]) => new DOMPoint(x, y).matrixTransform(svgRoot.getScreenCTM()).y);
    if (Math.min(...ys) < minY) window.scrollBy(0, Math.min(...ys) - minY);
    else if (Math.max(...ys) > maxY) window.scrollBy(0, Math.max(...ys) - maxY);
  }, points);
  const coords = await page.locator("#svgStage > svg").evaluate((svgRoot, input) =>
    input.map(([x, y]) => {
      const point = new DOMPoint(x, y).matrixTransform(svgRoot.getScreenCTM());
      return [point.x, point.y];
    }), points);
  await page.mouse.move(...coords[0]);
  await page.mouse.down();
  for (const [x, y] of coords.slice(1)) await page.mouse.move(x, y, { steps: 5 });
  await page.mouse.up();
  await page.locator("#popInput").fill(comment);
  await page.locator("#popInput").press("Enter");
  await status(page, `Added ${kind}`);
}

async function openExportPanel(page) {
  await page.locator("#saveMenuBtn").click();
  await page.locator("#inspectExportMenuItem").click();
}

async function chooseChallenge(page, trigger, choice = "With our context") {
  await trigger.click();
  await page.locator("#challengeMenu.open").waitFor();
  await page.locator("#challengeMenu").getByRole("menuitem", { name: new RegExp(choice) }).click();
}

async function readPixelPatch(page, url, coordinates) {
  return page.evaluate(async ({ url, coordinates: [x, y] }) => {
    const image = new Image();
    image.src = url;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(image, 0, 0);
    return Array.from(ctx.getImageData(x - 5, y - 5, 11, 11).data);
  }, { url, coordinates });
}

async function checkCodexRelay() {
  const runtime = await mkdtemp(resolve(tmpdir(), "storyboard-review-relay-"));
  const source = resolve(runtime, "storyboard.json");
  const state = resolve(runtime, "state");
  const queueLog = resolve(runtime, "queue-attempts.jsonl");
  const fixture = fileURLToPath(new URL("./fixtures/codex-review-relay/", import.meta.url));
  const relay = resolve(dirname(fileURLToPath(url)), "../scripts/serve_codex_review.py");
  const thread = "01234567-8901-4321-8123-012345678901";
  const relayContext = await browser.newContext({ acceptDownloads: true });
  relayContext.setDefaultTimeout(8000);
  const observedOrigins = new Set();
  const relayOrigins = new Set();
  relayContext.on("request", request => observedOrigins.add(new URL(request.url()).origin));
  relayContext.on("page", page => page.on("pageerror", error => errors.push(error.message)));
  const attempts = async () => (await readFile(queueLog, "utf8")).trim().split("\n").map(line => JSON.parse(line));

  async function withRelay(check) {
    const child = spawn(process.env.PYTHON || "python3", ["-B", relay, source, "--state-dir", state], {
      cwd: runtime,
      env: { ...process.env, PATH: `${fixture}${delimiter}${process.env.PATH}`, CODEX_THREAD_ID: thread,
        REVIEW_QUEUE_LOG: queueLog, REVIEW_QUEUE_UNKNOWN: "" },
      stdio: ["ignore", "pipe", "pipe"],
    });
    const closed = once(child, "close");
    let stderr = "";
    child.stderr.on("data", data => { stderr += data; });
    try {
      const ready = await Promise.race([
        once(child.stdout, "data", { signal: AbortSignal.timeout(5000) }).then(([data]) => data.toString().trim()),
        closed.then(([code]) => { throw new Error(`Relay exited before ready (${code}): ${stderr}`); }),
      ]);
      assert.match(ready, /^http:\/\/127\.0\.0\.1:\d+\/resume\/[A-Za-z0-9_-]+$/);
      relayOrigins.add(new URL(ready).origin);
      const page = await relayContext.newPage();
      try {
        await page.goto(ready);
        await check(page);
      } finally {
        await page.close();
      }
    } finally {
      child.kill();
      await closed;
    }
  }

  try {
    await writeFile(source, JSON.stringify({ ...doc, sourceRevision: "a".repeat(40) }));
    await withRelay(async page => {
      await page.getByRole("heading", { name: /Decision storyboard/ }).waitFor();
      const finish = page.getByRole("button", { name: /Finish & send to chat/ });
      assert.equal(await finish.isDisabled(), true);
      await pin(page, "node-author", "Carry this distinction into the next draft.");
      await assert.rejects(readFile(queueLog), { code: "ENOENT" });
      await finish.click();
      await status(page, "Queued for the originating Codex chat");
      const exported = await readQueuedPacket(page);
      assert.deepEqual(exported.framePngs.map(frame => frame.frameId), ["draft", "gate", "publish"]);
      assert.ok(exported.framePngs.every(frame => frame.pngDataUrl.startsWith("data:image/png;base64,")));
      const [first] = await attempts();
      assert.deepEqual(first.slice(0, 4), ["queue", "--thread", thread, "--message"]);
      assert.equal(first[5], "--resume");
    });
    await withRelay(async page => {
      await status(page, /Resumed.*review/);
      await row(page, 1).getByText("Carry this distinction into the next draft.").waitFor();
      const finish = page.getByRole("button", { name: /Finish & send to chat/ });
      await finish.click();
      await status(page, "Queued for the originating Codex chat");
      assert.equal((await attempts()).length, 1);
      await page.locator('#filmstrip .thumb[data-frame-id="gate"]').click();
      await pin(page, "node-gate", "Clarify the decision in the next draft.");
      await finish.click();
      await status(page, "Queued for the originating Codex chat");
      assert.equal((await attempts()).length, 2);
    });
    // Legacy region migration: when reconciliation updates enclosedIds on resume, Finish must send a fresh packet.
    let legacyPacketId = "";
    const sourceBytes = await readFile(source);
    const sourceHash = createHash("sha256").update(sourceBytes).digest("hex").slice(0, 24);
    await withRelay(async page => {
      await status(page, /Resumed.*review/);
      await page.locator('#filmstrip .thumb[data-frame-id="draft"]').click();
      await draw(page, "region", [[104, 50], [220, 160]], "Legacy partial region.");
      const finish = page.getByRole("button", { name: /Finish & send to chat/ });
      await finish.click();
      await status(page, "Queued for the originating Codex chat");
      legacyPacketId = (await readQueuedPacket(page)).packetId;
      assert.equal((await attempts()).length, 3);
    });
    const legacyPath = resolve(state, `${thread}-${sourceHash}`, legacyPacketId, "review.json");
    const legacyJson = JSON.parse(await readFile(legacyPath, "utf8"));
    const legacyRegion = legacyJson.annotations.find(a => a.kind === "region");
    legacyRegion.targetLabel = "Region";
    legacyRegion.region.enclosedIds = [];
    legacyRegion.region.enclosedLabels = [];
    await writeFile(legacyPath, JSON.stringify(legacyJson));
    await withRelay(async page => {
      await status(page, /Resumed.*review/);
      await page.locator('#filmstrip .thumb[data-frame-id="draft"]').click();
      await row(page, legacyRegion.id).getByText("Region: node-author").waitFor();
      const finish = page.getByRole("button", { name: /Finish & send to chat/ });
      await finish.click();
      await status(page, "Queued for the originating Codex chat");
      const migrated = await readQueuedPacket(page);
      assert.notEqual(migrated.packetId, legacyPacketId);
      assert.deepEqual(migrated.annotations.find(a => a.id === legacyRegion.id).region.enclosedIds, ["node-author"]);
      assert.equal((await attempts()).length, 4);
      // Repeating Finish with unchanged reconciled annotations must stay idempotent.
      await finish.click();
      await status(page, "Queued for the originating Codex chat");
      assert.equal((await attempts()).length, 4);
      // B2: Relay Challenge must reveal #exportBox with the immutable challenge packet without posting to queue.
      await chooseChallenge(page, page.locator("#challengeDiagBtn"), "Fresh eyes");
      await page.locator("#exportBox.open").waitFor();
      const relayChallenge = JSON.parse(await page.evaluate(async () =>
        await (await fetch(document.querySelector("#downloadReview").href)).text()));
      assert.equal(relayChallenge.action, "challenge_diagram");
      assert.equal(relayChallenge.route, "independent");
      assert.equal(relayChallenge.focusFrameId, "draft");
      assert.equal((await attempts()).length, 4);
      await page.evaluate(() => document.getElementById("exportBox").classList.remove("open"));
      await chooseChallenge(page, row(page, legacyRegion.id).getByRole("button", { name: "Challenge" }), "With our context");
      await page.locator("#exportBox.open").waitFor();
      const relayPinChallenge = JSON.parse(await page.evaluate(async () =>
        await (await fetch(document.querySelector("#downloadReview").href)).text()));
      assert.equal(relayPinChallenge.action, "challenge_pin");
      assert.equal(relayPinChallenge.route, "forked");
      assert.equal(relayPinChallenge.focusPinId, legacyRegion.id);
      assert.equal((await attempts()).length, 4);
    });
    // Mobile 360px coarse-pointer check on active relay Finish button (must stay >= 44x44 with visible badge).
    const mobileRelayCtx = await browser.newContext({ viewport: { width: 360, height: 640 }, hasTouch: true, isMobile: true });
    watchContext(mobileRelayCtx, { checkRemote: false });
    const child = spawn(process.env.PYTHON || "python3", ["-B", relay, source, "--state-dir", state], {
      cwd: runtime,
      env: { ...process.env, PATH: `${fixture}${delimiter}${process.env.PATH}`, CODEX_THREAD_ID: thread,
        REVIEW_QUEUE_LOG: queueLog, REVIEW_QUEUE_UNKNOWN: "" },
      stdio: ["ignore", "pipe", "pipe"],
    });
    const closed = once(child, "close");
    try {
      const ready = await Promise.race([
        once(child.stdout, "data", { signal: AbortSignal.timeout(5000) }).then(([d]) => d.toString().trim()),
        closed.then(([code]) => { throw new Error(`Relay exited (${code})`); }),
      ]);
      const mp = await mobileRelayCtx.newPage();
      await mp.goto(ready);
      await status(mp, /Resumed.*review/);
      const relayBox = await mp.evaluate(() => {
        const btn = document.getElementById("finishBtn");
        const r = btn.getBoundingClientRect();
        const badge = document.getElementById("finishBtnBadge");
        return { w: r.width, h: r.height, badgeVisible: getComputedStyle(badge).display !== "none" && !badge.classList.contains("hidden"), badgeText: badge.textContent };
      });
      assert.ok(relayBox.w >= 44 && relayBox.h >= 44, `Expected >=44x44 mobile relay Finish button: ${JSON.stringify(relayBox)}`);
      assert.equal(relayBox.badgeVisible, true, `Expected relay saved-count badge visible at 360px: ${JSON.stringify(relayBox)}`);
      assert.ok(Number(relayBox.badgeText) >= 1, `Expected positive relay badge count: ${JSON.stringify(relayBox)}`);
    } finally {
      child.kill();
      await closed;
      await mobileRelayCtx.close();
    }
    assert.deepEqual(observedOrigins, relayOrigins);
  } finally {
    await relayContext.close();
    await rm(runtime, { recursive: true, force: true });
  }
}

try {
  const page = await context.newPage();
  await page.goto(url);
  await openLocal(page, "sample.svg", svg("sample").replace("</svg>", "<metadata/><foreignObject/></svg>"), true);
  await status(page, "Click a node");
  assert.equal(await page.locator("#svgStage #sample").count(), 1);
  assert.equal(await page.locator("#svgStage metadata, #svgStage foreignObject").count(), 0);

  const sourceContext = {
    roundId: "source-context", revision: 1, title: "Source context",
    frames: [{
      id: "gate", label: "Gate", caption: "Review this gate",
      svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 260"><g transform="translate(100 40) scale(2)"><g id="ask-first" data-label="Ask First (BEH-816)"><rect x="10" y="20" width="40" height="20" fill="#e0f2fe"/></g></g><title id="duplicate-target">SVG title</title><g id="duplicate-target" data-label="Ambiguous node"><rect x="240" y="20" width="50" height="20"/></g></svg>',
      sourceRefs: [
        {
          id: "beh-816-source", label: "BEH-816", nodeId: "ask-first",
          path: "docs/foundations/behavior.md", startLine: 18, endLine: 22,
          excerpt: "Ask First requires the exact question and an owner confirmation.",
          relevance: "This is the approval boundary for the node before the routed action.",
          href: "https://example.invalid/behavior#L18-L22",
        },
        {
          id: "ambiguous", label: "Ambiguous first", nodeId: "ask-first",
          path: "docs/old.md", startLine: 2, endLine: 3,
          excerpt: "Do not resolve this duplicate ID.", relevance: "Ambiguous context.",
        },
        {
          id: "ambiguous", label: "Ambiguous second", nodeId: "ask-first",
          path: "docs/other.md", startLine: 4, endLine: 5,
          excerpt: "Do not bind to the first duplicate.", relevance: "Ambiguous context.",
        },
        {
          id: "ambiguous-target-source", label: "Ambiguous SVG ID", nodeId: "duplicate-target",
          path: "docs/old.md", startLine: 6, endLine: 8,
          excerpt: "A title and group share this SVG ID.", relevance: "The target is ambiguous.",
        },
      ],
    }],
  };
  await openLocal(page, "source-context.json", sourceContext);
  const sourceControl = page.getByRole("button", { name: "Show source context for Ask First (BEH-816)" });
  await sourceControl.waitFor();
  assert.equal(await sourceControl.count(), 1);
  await sourceControl.press("Enter");
  const sourceDialog = page.getByRole("dialog", { name: /Source context/ });
  await sourceDialog.waitFor();
  assert.match(await sourceDialog.innerText(), /docs\/foundations\/behavior\.md:18–22/);
  assert.match(await sourceDialog.innerText(), /exact question and an owner confirmation/);
  assert.match(await sourceDialog.innerText(), /approval boundary for the node/);
  assert.match(await sourceDialog.innerText(), /ambiguous:duplicate-id/);
  assert.match(await sourceDialog.innerText(), /ambiguous-target-source:ambiguous-node/);
  assert.equal(await page.locator('#svgStage [data-source-context-node="duplicate-target"]').count(), 0);
  const markerTransform = await page.locator('#svgStage [data-source-context-node="ask-first"]').getAttribute("transform");
  const markerCoordinates = markerTransform.match(/^translate\(([-\d.]+), ([-\d.]+)\)$/)?.slice(1).map(Number);
  assert.ok(markerCoordinates);
  assert.ok(Math.abs(markerCoordinates[0] - 188) < 0.01);
  assert.ok(Math.abs(markerCoordinates[1] - 92) < 0.01);
  assert.equal(await page.locator("#pinList [data-pin-id]").count(), 0);
  await sourceDialog.getByRole("button", { name: "Close source context" }).click();
  const firstSourcePacket = await packet(page, () => openExportPanel(page));
  assert.deepEqual(firstSourcePacket.document.frames[0].sourceRefsWarnings, ["ambiguous:duplicate-id", "ambiguous-target-source:ambiguous-node"]);
  assert.equal(firstSourcePacket.document.frames[0].sourceRefs.length, 1);
  await openLocal(page, "source-context-roundtrip.json", firstSourcePacket);
  await page.getByRole("button", { name: "Show source context for Ask First (BEH-816)" }).waitFor();
  const reopenedSourcePacket = await packet(page, () => openExportPanel(page));
  assert.deepEqual(reopenedSourcePacket.document.frames[0].sourceRefsWarnings, ["ambiguous:duplicate-id", "ambiguous-target-source:ambiguous-node"]);
  assert.equal(await page.getByRole("button", { name: "Show source context for Ask First (BEH-816)" }).count(), 1);

  await openLocal(page, "story.json", doc);
  await status(page, "Click a node");
  await pin(page, "node-author", "Keep the author intervention explicit.");
  await page.getByRole("button", { name: /Decision/ }).click();
  await pin(page, "node-gate", "Check the outcome before publication.");
  await pin(page, "node-gate", "Keep the reason visible.");
  const initial = await packet(page, () => openExportPanel(page));
  assert.equal(initial.schema, "diagram-annotator-review/v1");
  assert.deepEqual(initial.framePngs.map(f => f.frameId), ["draft", "gate", "publish"]);
  assert.equal(new Set(initial.framePngs.map(f => f.pngDataUrl)).size, 3);
  assert.deepEqual(initial.annotations.map(p => p.status), ["open", "open", "open"]);

  const seed = structuredClone(initial);
  seed.annotations[2].status = "reviewing";
  seed.heldPinIds = [3];
  const fresh = await context.newPage();
  await fresh.goto(url);
  await openLocal(fresh, "packet.json", seed, true);
  await status(fresh, "Opened review snapshot");
  assert.equal(await fresh.locator("#svgStage #node-gate").count(), 1);
  assert.deepEqual(await packet(fresh), seed);
  await allFrames(fresh).click();

  await openLocal(fresh, "revision.json", revised);
  await status(fresh, "including 3 orphaned");
  await row(fresh, 1).press("Enter");
  assert.equal(await fresh.locator("#popover").isVisible(), true);
  await fresh.locator("#popInput").press("Escape");
  const marker = fresh.locator("#svgStage .pin-group.orphan[data-pin-id='1']");
  assert.match(await marker.getAttribute("aria-label"), /target removed/);
  assert.equal(await marker.locator("circle").getAttribute("stroke-dasharray"), "3 2");
  assert.match(await row(fresh, 2).getAttribute("aria-label"), /resolved/i);

  const removed = await packet(fresh, () => chooseChallenge(fresh, row(fresh, 3).getByRole("button", { name: "Challenge" }), "With our context"));
  assert.equal(removed.route, "forked");
  assert.equal(removed.focusFrameId, "gate");
  assert.equal(removed.focusPinId, 3);
  assert.equal(removed.annotations[2].orphanReason, "missing-frame");
  assert.deepEqual(removed.heldPinIds, [1]);
  assert.deepEqual(removed.framePngs.map(f => f.frameId), ["draft", "publish"]);
  assert.equal(removed.historicalEvidence.packetId, initial.packetId);
  assert.equal(await fresh.locator("#downloadPng").isVisible(), false);
  assert.match(await fresh.locator("#missingEvidence").textContent(), new RegExp(initial.packetId));

  const orphan = await packet(fresh, () => chooseChallenge(fresh, row(fresh, 1).getByRole("button", { name: "Challenge" }), "Fresh eyes"));
  assert.equal(orphan.route, "independent");
  assert.equal(orphan.annotations[0].orphanReason, "missing-target");
  assert.equal(orphan.focusFrameId, "draft");
  assert.deepEqual(orphan.heldPinIds, [3]);
  assert.equal(await fresh.locator("#downloadPng").isVisible(), true);

  await openLocal(fresh, "bad.svg", "<svg>");
  await status(fresh, "Could not open bad.svg");
  await openLocal(fresh, "too-large.svg", Buffer.alloc(400_001, "x"));
  await status(fresh, "400,000 bytes");
  assert.match(await row(fresh, 1).getAttribute("aria-label"), /orphan/i);
  await openLocal(fresh, "restored.json", { ...doc, revision: 3, frames: [
    { ...doc.frames[0], svg: svg("node-author", 200) }, ...doc.frames.slice(1),
  ] });
  await status(fresh, "Loaded 3 pin(s)");
  const feedback = await packet(fresh, () => fresh.locator("#finishBtn").click());
  assert.equal(feedback.action, "feedback");
  assert.deepEqual(feedback.annotations.map(p => p.status), ["open", "resolved", "reviewing"]);
  assert.ok(feedback.annotations.every(p => !p.orphan));
  assert.ok(feedback.annotations[0].pinX > initial.annotations[0].pinX);
  assert.notEqual(feedback.packetId, initial.packetId);
  // Test switching frames closes an open Challenge menu so Frame 4's menu cannot challenge Frame 3.
  await fresh.locator("#challengeDiagBtn").click();
  await fresh.locator("#challengeMenu.open").waitFor();
  await fresh.locator("#nextFrameBtn").click();
  assert.equal(await fresh.locator("#challengeMenu.open").count(), 0);
  const challenge = await packet(fresh, () => chooseChallenge(fresh, fresh.locator("#challengeDiagBtn"), "With our context"));
  assert.equal(challenge.action, "challenge_diagram");
  assert.equal(challenge.route, "forked");
  assert.equal(challenge.focusFrameId, "gate");
  assert.deepEqual(challenge.heldPinIds, [1, 3]);
  // Verify direct PNG download does not open #exportBox (starting from closed state).
  await fresh.evaluate(() => document.getElementById("exportBox").classList.remove("open"));
  await fresh.locator("#saveMenuBtn").click();
  await fresh.locator("#saveMenu.open").waitFor();
  await fresh.keyboard.press("Escape");
  const [pngDownload] = await Promise.all([fresh.waitForEvent("download"), fresh.locator("#saveFramePngBtn").click()]);
  assert.match(pngDownload.suggestedFilename(), /\.png$/);
  assert.equal(await fresh.locator("#exportBox.open").count(), 0, "Direct PNG download must keep #exportBox closed");

  const layout = await context.newPage();
  await layout.goto(url);
  await openLocal(layout, "layout-review.json", seed);
  await status(layout, "Opened review snapshot");
  const gate = layout.locator("#filmstrip").getByRole("button", { name: /Decision/ });
  const counts = layout.locator("#queueCounts");
  assert.equal(await counts.innerText(), "2 open · 1 reviewing · 0 resolved");
  assert.equal(await row(layout, 1).count(), 0);
  assert.match(await gate.innerText(), /2 active/);
  await allFrames(layout).click();
  await row(layout, 1).press("Enter");
  assert.equal(await layout.locator("#svgStage #node-author").count(), 1);
  assert.equal(await layout.locator("#popover").isVisible(), true);
  await layout.locator("#popInput").press("Escape");
  await layout.locator("#viewMenuBtn").click();
  await layout.locator("#viewRailItem").click();
  assert.equal(await layout.locator("#splitRail").isVisible(), false);
  await layout.locator("#viewMenuBtn").click();
  await layout.locator("#viewRailItem").click();
  assert.equal(await layout.locator("#splitRail").isVisible(), true);

  await gate.click();
  await layout.getByRole("button", { name: "Clear open (1)", exact: true }).click();
  assert.equal(await row(layout, 2).count(), 0);
  assert.equal(await row(layout, 3).isVisible(), true);
  assert.match(await row(layout, 3).getAttribute("aria-label"), /reviewing/i);
  assert.equal(await counts.innerText(), "1 open · 1 reviewing · 0 resolved");
  await pin(layout, "node-gate", "Added after the clear.");
  await row(layout, 1).press("Enter");
  await layout.locator("#popToggleStatus").click();
  await layout.getByRole("button", { name: "Undo", exact: true }).click();
  assert.equal(await counts.innerText(), "2 open · 1 reviewing · 1 resolved");
  const mergedUndo = await packet(layout, () => openExportPanel(layout));
  assert.deepEqual(mergedUndo.annotations.map(pin => [pin.id, pin.status]), [
    [1, "resolved"], [2, "open"], [3, "reviewing"], [4, "open"],
  ]);
  assert.equal(mergedUndo.annotations[3].comment, "Added after the clear.");
  await gate.click();
  await row(layout, 2).press("Enter");
  await layout.locator("#popReattach").click();
  const relocate = await layout.locator("#svgStage > svg").evaluate(svgRoot => {
    const point = new DOMPoint(330, 180).matrixTransform(svgRoot.getScreenCTM());
    return [point.x, point.y];
  });
  await layout.mouse.click(...relocate);
  const moved = await packet(layout, () => openExportPanel(layout));
  const originalPin = mergedUndo.annotations.find(pin => pin.id === 2);
  const movedPin = moved.annotations.find(pin => pin.id === 2);
  assert.deepEqual([movedPin.origX, movedPin.origY], [originalPin.x, originalPin.y]);
  assert.notDeepEqual([movedPin.x, movedPin.y], [originalPin.x, originalPin.y]);
  await layout.getByRole("button", { name: "Clear open (2)", exact: true }).click();
  await layout.getByRole("button", { name: "Undo", exact: true }).waitFor();
  await openLocal(layout, "other-round.json", { ...doc, roundId: "other-round" });
  await status(layout, "Click a node");
  assert.equal(await layout.getByRole("button", { name: "Undo", exact: true }).isVisible(), false);
  const newRound = await packet(layout, () => openExportPanel(layout));
  assert.equal(newRound.document.roundId, "other-round");
  assert.deepEqual(newRound.annotations, []);
  await layout.setViewportSize({ width: 480, height: 900 });
  await layout.getByRole("combobox", { name: "Select storyboard frame" }).selectOption({ label: "Publish" });
  assert.equal(await layout.locator("#svgStage #node-publish").count(), 1);

  const marking = await context.newPage();
  await marking.goto(url);
  const markupFrame = {
    id: "markup", label: "Markup",
    svg: svg("source").replace("</svg>",
      '<g id="destination" data-label="Destination"><rect x="255" y="75" width="120" height="70" fill="#e0f2fe"/></g></svg>'),
  };
  const markupDoc = { ...doc, roundId: "geometry", frames: [markupFrame, doc.frames[2]] };
  await openLocal(marking, "geometry.json", markupDoc);
  await status(marking, "Click a node");
  const clean = await packet(marking, () => openExportPanel(marking));
  await draw(marking, "region", [[55, 50], [280, 160]], "This area contains the complete source node.");
  await draw(marking, "arrow", [[135, 100], [305, 100]], "Connect these nodes in this direction.");
  await draw(marking, "ink", [[45, 190], [110, 210], [165, 216]], "Highlight the lower path.");
  const marked = await packet(marking, () => marking.locator("#finishBtn").click());
  const [region, arrow, ink] = marked.annotations;
  const compact = await downloadJSON(marking, "#downloadJson");
  assert.deepEqual(compact.annotations, marked.annotations);
  assert.equal(compact.roundId, markupDoc.roundId);
  assert.equal(compact.activeFrame, markupFrame.id);
  assert.equal(compact.document, undefined);
  assert.equal(compact.framePngs, undefined);
  assert.deepEqual(marked.annotations.map(mark => mark.kind), ["region", "arrow", "ink"]);
  assert.deepEqual(region.region.enclosedIds, ["source"]);
  assert.deepEqual([arrow.arrow.fromId, arrow.arrow.toId], ["source", "destination"]);
  assert.ok(ink.points.length >= 3);
  assert.deepEqual(marked.framePngs.map(png => png.frameId), ["markup", "publish"]);
  assert.equal(marked.framePngs[1].pngDataUrl, clean.framePngs[1].pngDataUrl);
  for (const [x, y] of [[55, 100], [205, 100], [110, 210]]) {
    const pixels = [2 * (10 + x), 2 * y];
    const before = await readPixelPatch(marking, clean.framePngs[0].pngDataUrl, pixels);
    const after = await readPixelPatch(marking, marked.framePngs[0].pngDataUrl, pixels);
    assert.notDeepEqual(after, before, `Expected visible geometry near ${x},${y}`);
  }

  const markupFresh = await context.newPage();
  await markupFresh.goto(url);
  await openLocal(markupFresh, "markup-review.json", marked, true);
  await status(markupFresh, "Opened review snapshot");
  assert.deepEqual(await packet(markupFresh), marked);
  for (const [id, selector] of [[1, "rect"], [2, "line:not([stroke-dasharray])"], [3, "polyline"]]) {
    assert.equal(await markupFresh.locator(`#svgStage .pin-group[data-pin-id="${id}"] ${selector}`).count(), 1);
  }
  await row(markupFresh, 2).press("Enter");
  assert.equal(await markupFresh.locator("#popover").isVisible(), true);
  assert.equal(await markupFresh.locator("#popSave").textContent(), "Save arrow");
  await markupFresh.locator("#popInput").press("Escape");

  const malformed = structuredClone(marked);
  malformed.annotations[2].points = [[1, 2]];
  await openLocal(markupFresh, "bad-geometry.json", malformed);
  await status(markupFresh, "invalid markup geometry");
  assert.deepEqual(await packet(markupFresh), marked);
  const markupRevision = {
    ...markupDoc, revision: 2, resolvePins: [1], frames: [
      { ...markupFrame, svg: svg("source", 320).replace("</svg>",
        '<g id="replacement" data-label="Replacement"><rect x="95" y="75" width="120" height="70" fill="#fef9c3"/></g></svg>') },
      doc.frames[2],
    ],
  };
  await openLocal(markupFresh, "geometry-revision.json", markupRevision);
  await status(markupFresh, "including 1 orphaned");
  const shifted = await packet(markupFresh, () => chooseChallenge(markupFresh, row(markupFresh, 2).getByRole("button", { name: "Challenge" }), "With our context"));
  assert.equal(shifted.focusFrameId, "markup");
  assert.equal(shifted.focusPinId, 2);
  assert.deepEqual(shifted.heldPinIds, [3]);
  assert.equal(shifted.annotations[0].status, "resolved");
  assert.deepEqual(shifted.annotations[0].region.enclosedIds, ["replacement"]);
  assert.deepEqual(shifted.annotations[1].arrow, arrow.arrow);
  assert.equal(shifted.annotations[1].orphanReason, "missing-target");
  assert.deepEqual(shifted.annotations[2].points, ink.points);
  assert.match(await markupFresh.locator("#svgStage .pin-group[data-pin-id='2']").getAttribute("aria-label"), /Arrow.*target removed/);
  await openLocal(markupFresh, "geometry-no-frame.json", { ...markupRevision, revision: 3, frames: [doc.frames[2]] });
  await status(markupFresh, "including 3 orphaned");
  const historical = await packet(markupFresh, () => chooseChallenge(markupFresh, row(markupFresh, 3).getByRole("button", { name: "Challenge" }), "With our context"));
  assert.equal(historical.historicalEvidence.packetId, shifted.packetId);
  assert.deepEqual(historical.framePngs.map(frame => frame.frameId), ["publish"]);
  assert.equal(await markupFresh.locator("#downloadPng").isVisible(), false);

  // Replace only the bridge. Browser editing, writes, errors, and retries use the real UI.
  const hosted = await context.newPage();
  await hosted.addInitScript(() => {
    const host = { stored: [], revision: 1, generation: 0, loadFailure: true, writeFailure: false, writes: [], packets: [], messages: [], attachments: [] };
    window.fixture = host;
    async function pauseHandoff(stage) {
      if (host.pauseStage !== stage) return;
      host.pauseStage = null;
      await new Promise(resume => { host.resumeHandoff = resume; });
    }
    const nativeDecode = HTMLImageElement.prototype.decode;
    HTMLImageElement.prototype.decode = async function () {
      await nativeDecode.call(this);
      if (this.src.startsWith("blob:")) await pauseHandoff("raster");
    };
    window.__daHostBridge = {
      onDiagram(callback) { host.open = callback; },
      onError() {},
      canSend: () => !host.contextOnly,
      canContext: () => true,
      async sendMessage(message) {
        host.messages.push(message);
        await pauseHandoff("ack");
        return host.rejectMessage ? { isError: true } : {};
      },
      async attachContext(attachment) {
        host.attachments.push(attachment);
        if (host.rejectContext) throw new Error("fixture context denied");
        return {};
      },
      async loadAnnotations(roundId) {
        if (host.loadFailure) throw new Error("fixture read failed");
        return { roundId, revision: host.revision, draftGeneration: host.generation, found: host.generation > 0, annotations: structuredClone(host.stored) };
      },
      async saveAnnotations(payload) {
        if (payload.updateLatest === false) {
          host.packets.push(structuredClone(payload));
          await pauseHandoff("save");
          return { ok: true, packetId: payload.packetId };
        }
        host.writes.push(structuredClone(payload));
        if (host.pauseWrite) await new Promise(resume => { host.resume = resume; });
        if (host.writeFailure) throw new Error("fixture write failed");
        if (payload.revision !== host.revision || payload.draftGeneration !== host.generation) {
          throw Object.assign(new Error("fixture CAS conflict"), { code: "DRAFT_CONFLICT" });
        }
        host.stored = structuredClone(payload.annotations);
        return { ok: true, draftGeneration: ++host.generation };
      },
    };
  });
  await hosted.goto(url);
  await hosted.evaluate(doc => window.fixture.open(doc), doc);
  await status(hosted, "Could not load saved draft");
  assert.equal(await hosted.locator('#toolSeg button[data-tool="pin"]').isDisabled(), true);
  assert.equal(await hosted.evaluate(() => window.fixture.writes.length), 0);
  await hosted.evaluate(() => { window.fixture.loadFailure = false; });
  await hosted.getByRole("button", { name: "Retry loading draft" }).click();
  await status(hosted, "Click a node");
  await hosted.evaluate(() => { window.fixture.writeFailure = true; });
  await pin(hosted, "node-author", "Keep local changes when saving fails.");
  await status(hosted, "Draft save failed");
  assert.equal(await row(hosted, 1).isVisible(), true);
  await hosted.evaluate(() => { window.fixture.writeFailure = false; });
  await hosted.getByRole("button", { name: "Retry saving draft" }).click();
  await hosted.waitForFunction(() => window.fixture.generation === 1);

  await hosted.evaluate(() => { window.fixture.pauseWrite = true; });
  await hosted.locator("#clearBtn").click();
  await hosted.waitForFunction(() => Boolean(window.fixture.resume));
  await hosted.getByRole("button", { name: "Undo", exact: true }).click();
  await hosted.evaluate(() => { window.fixture.pauseWrite = false; window.fixture.resume(); });
  await hosted.waitForFunction(() => window.fixture.generation === 3);
  assert.deepEqual(await hosted.evaluate(() => window.fixture.writes.slice(-2).map(p => [p.draftGeneration, p.annotations.length])), [[1, 0], [2, 1]]);

  await hosted.evaluate(() => { window.fixture.generation += 1; });
  await hosted.getByRole("button", { name: /Decision/ }).click();
  await pin(hosted, "node-gate", "Retained pin during a draft conflict.");
  await status(hosted, "Local edits are still here");
  const conflicted = await packet(hosted, () => hosted.locator("#finishBtn").click());
  assert.equal(conflicted.annotations.length, 2);
  await status(hosted, "retry saving before sending");
  assert.equal(await hosted.evaluate(() => window.fixture.writes.length), 5);
  assert.equal(await hosted.evaluate(() => window.fixture.packets.length), 0);
  assert.equal(await hosted.evaluate(() => window.fixture.messages.length), 0);
  await hosted.evaluate(doc => { window.fixture.revision = 2; return window.fixture.open(doc); }, revised);
  assert.equal(await row(hosted, 2).isVisible(), true);
  await hosted.getByRole("button", { name: "Reload and discard local edits" }).click();
  await status(hosted, "Loaded 1 pin(s), including 1 orphaned");
  assert.equal(await row(hosted, 2).count(), 0);
  // Loading the revised scene persists the reconciled orphan once (6.26.1).
  await hosted.waitForFunction(() => window.fixture.stored.some(pin => pin.orphan));
  const writesAfterReconcile = await hosted.evaluate(() => window.fixture.writes.length);
  assert.equal(writesAfterReconcile, 6);
  const hostedChallenge = row(hosted, 1).getByRole("button", { name: "Challenge" });
  await hosted.evaluate(() => { window.fixture.rejectMessage = true; });
  const refused = await packet(hosted, () => chooseChallenge(hosted, hostedChallenge, "With our context"));
  await status(hosted, "Host handoff failed");
  assert.equal(refused.annotations[0].status, "open");
  assert.deepEqual(await hosted.evaluate(() => ({
    status: window.fixture.stored[0].status,
    writes: window.fixture.writes.length,
    attachments: window.fixture.attachments.length,
  })), { status: "open", writes: writesAfterReconcile, attachments: 0 });
  assert.match(await row(hosted, 1).innerText(), /open/i);

  await hosted.evaluate(() => {
    window.fixture.contextOnly = true;
    window.fixture.rejectContext = true;
  });
  const contextRefused = await packet(hosted, () => chooseChallenge(hosted, hostedChallenge, "With our context"));
  await status(hosted, "fixture context denied");
  assert.equal(contextRefused.annotations[0].status, "open");
  assert.equal(await hosted.evaluate(() => window.fixture.writes.length), writesAfterReconcile);
  assert.equal(await hosted.evaluate(() => window.fixture.attachments.length), 1);

  await hosted.evaluate(() => { window.fixture.rejectContext = false; });
  await hosted.getByRole("button", { name: /Author/ }).first().click();
  await pin(hosted, "node-replacement", "Keep this second concern on hold during the first challenge.");
  await hosted.waitForFunction(() => window.fixture.stored.length === 2);
  const heldId = await hosted.evaluate(() => window.fixture.stored[1].id);
  await chooseChallenge(hosted, hostedChallenge, "Fresh eyes");
  await status(hosted, "Attached challenge pin #1");
  await hosted.waitForFunction(() => window.fixture.stored[0]?.status === "reviewing");
  const savedChallenge = await hosted.evaluate(() => window.fixture.packets.at(-1));
  assert.equal(savedChallenge.action, "challenge_pin");
  assert.equal(savedChallenge.route, "independent");
  assert.equal(savedChallenge.focusFrameId, "draft");
  assert.equal(savedChallenge.focusPinId, 1);
  assert.deepEqual(savedChallenge.heldPinIds, [heldId]);
  assert.equal(savedChallenge.historicalEvidence, null);
  assert.ok(!("frameIds" in savedChallenge), "the server derives the frame inventory");
  assert.deepEqual(savedChallenge.framePngs.map(frame => frame.frameId).sort(),
    revised.frames.map(frame => frame.id).sort());
  assert.ok(savedChallenge.framePngs.every(frame => !("pngDataUrl" in frame) || frame.pngDataUrl.startsWith("data:image/png;base64,")));

  await draw(hosted, "ink", [[45, 185], [110, 207], [166, 213]], "Persist this freehand trace.");
  await hosted.waitForFunction(() => window.fixture.stored.some(mark => mark.kind === "ink"));
  const hostedMark = await hosted.evaluate(() => window.fixture.stored.find(mark => mark.kind === "ink"));
  assert.ok(hostedMark.points.length >= 3);
  const hostedExport = await packet(hosted, () => openExportPanel(hosted));
  assert.deepEqual(hostedExport.annotations.find(mark => mark.kind === "ink").points, hostedMark.points);

  // Pause each async stage of a hosted export while a different packet takes over the workbench.
  const oldReview = { ...doc, roundId: "stale-source", title: "Old hosted source", frames: [doc.frames[0]] };
  const retainedPng = initial.framePngs.find(frame => frame.frameId === initial.focusFrameId).pngDataUrl;
  for (const stage of ["raster", "save", "ack"]) {
    const before = await hosted.evaluate(async ({ stage, oldReview }) => {
      const host = window.fixture;
      host.contextOnly = false;
      host.rejectMessage = false;
      host.revision = oldReview.revision;
      host.pauseStage = stage;
      await host.open(oldReview);
      return { packets: host.packets.length, messages: host.messages.length, writes: host.writes.length };
    }, { stage, oldReview });
    await hosted.getByRole("heading", { name: /Old hosted source/ }).waitFor();
    await hosted.locator("#finishBtn").click();
    await hosted.waitForFunction(() => Boolean(window.fixture.resumeHandoff));
    await openLocal(hosted, "other-review.json", initial);
    await status(hosted, `Opened review snapshot ${initial.packetId}`);
    const retainedText = await hosted.locator("#exportPacket").textContent();
    await hosted.evaluate(async () => {
      const host = window.fixture;
      const resume = host.resumeHandoff;
      host.resumeHandoff = null;
      resume();
      // The native decode has completed. Let the released continuation and its bridge promises settle.
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    });
    assert.equal(await hosted.locator("#docTitle").textContent(), `${initial.document.title} (rev 1)`);
    assert.deepEqual(await packet(hosted), initial, `Retain the new portable packet after old ${stage}`);
    assert.equal((await downloadJSON(hosted, "#downloadJson")).packetId, initial.packetId);
    assert.equal(await hosted.locator("#downloadPng").getAttribute("href"), retainedPng);
    assert.equal(await hosted.locator("#exportPacket").textContent(), retainedText);
    await status(hosted, `Opened review snapshot ${initial.packetId}`);
    assert.deepEqual(await hosted.evaluate(() => ({
      packets: window.fixture.packets.length,
      messages: window.fixture.messages.length,
      writes: window.fixture.writes.length,
    })), {
      packets: before.packets + Number(stage !== "raster"),
      messages: before.messages + Number(stage === "ack"),
      writes: before.writes,
    }, `Old ${stage} completion cannot start a new handoff or change the draft`);
  }

  // Parity checks: focus preservation, Escape containment, filtered delete, canceled send, nested parsererror, and coarse-pointer popover layout.
  const parity = await context.newPage();
  await parity.goto(url);
  await openLocal(parity, "parity.json", doc);
  // 1. Filmstrip aria-pressed + keyboard focus preservation across frame switch.
  const gateThumb = parity.locator('#filmstrip .thumb[data-frame-id="gate"]');
  const draftThumb = parity.locator('#filmstrip .thumb[data-frame-id="draft"]');
  assert.equal(await draftThumb.getAttribute("aria-pressed"), "true");
  assert.equal(await gateThumb.getAttribute("aria-pressed"), "false");
  await gateThumb.focus();
  await gateThumb.press("Enter");
  assert.equal(await parity.locator('#filmstrip .thumb[data-frame-id="gate"]').getAttribute("aria-pressed"), "true");
  assert.equal(await parity.evaluate(() => document.activeElement?.dataset?.frameId), "gate");

  // 2. Filtered-frame popDelete moves focus to #annotateBtn (not body) when another frame still has pins.
  await pin(parity, "node-gate", "Gate pin to delete.");
  await parity.locator('#filmstrip .thumb[data-frame-id="draft"]').click();
  await pin(parity, "node-author", "Draft pin stays.");
  await parity.locator('#filmstrip .thumb[data-frame-id="gate"]').click();
  await row(parity, 1).press("Enter");
  await parity.evaluate(() => {
    window.__winEscCount = 0;
    window.__winEscSpy = (ev) => { if (ev.key === "Escape") window.__winEscCount += 1; };
    window.addEventListener("keydown", window.__winEscSpy);
  });
  await parity.locator("#popCancel").focus();
  await parity.locator("#popCancel").press("Escape");
  assert.equal(await parity.locator("#popover").isVisible(), false);
  assert.equal(await parity.evaluate(() => {
    window.removeEventListener("keydown", window.__winEscSpy);
    return window.__winEscCount;
  }), 0, "Escape inside #popover must not bubble to window");
  assert.equal(await parity.evaluate(() => document.activeElement?.getAttribute("data-pin-id")), "1");
  // Delete the only pin on gate while draft still has pin #2.
  await row(parity, 1).press("Enter");
  await parity.locator("#popDelete").click();
  assert.equal(await parity.evaluate(() => document.activeElement?.dataset?.tool), "pin");

  // 3. Clear open focuses #undoRestoreBtn; Undo restores pins and moves focus cleanly; Dismiss also restores focus.
  await parity.locator('#filmstrip .thumb[data-frame-id="draft"]').click();
  await parity.locator("#clearBtn").click();
  assert.equal(await parity.evaluate(() => document.activeElement?.id), "undoRestoreBtn");
  await parity.locator("#undoRestoreBtn").click();
  assert.equal(await parity.evaluate(() => document.activeElement?.dataset?.tool), "pin");
  await parity.locator("#clearBtn").click();
  assert.equal(await parity.evaluate(() => document.activeElement?.id), "undoRestoreBtn");
  await parity.locator("#undoDismissBtn").click();
  assert.equal(await parity.evaluate(() => document.activeElement?.dataset?.tool), "pin");

  // 4. External focus outside .wrap is never stolen by renderPins / closePopover.
  await pin(parity, "node-author", "External focus check.");
  await parity.evaluate(() => {
    const ext = document.createElement("input");
    ext.id = "ext-host-input";
    document.body.appendChild(ext);
    ext.focus();
  });
  await parity.locator("#viewResolvedItem").dispatchEvent("click");
  assert.equal(await parity.evaluate(() => document.activeElement?.id), "ext-host-input");

  // 5. Nested <parsererror> inside malformed SVG is rejected rather than silently truncated.
  await openLocal(parity, "malformed.svg", '<svg xmlns="http://www.w3.org/2000/svg"><rect x="1" y="1" width="10" height="10"><unclosed></svg>');
  await status(parity, "Could not open malformed.svg");

  // 6. Canceled host send leaves challenged pin "open" (not "reviewing").
  await hosted.evaluate(() => {
    window.fixture.contextOnly = false;
    window.fixture.rejectMessage = false;
    window.fixture.cancelMessage = true;
    const origSend = window.__daHostBridge.sendMessage;
    window.__daHostBridge.sendMessage = async (msg) => {
      if (window.fixture.cancelMessage) return { cancelled: true };
      return origSend(msg);
    };
  });
  await hosted.evaluate(d => { window.fixture.revision = 1; window.fixture.generation = 0; window.fixture.stored = []; return window.fixture.open(d); }, doc);
  await status(hosted, "Click a node");
  await hosted.getByRole("button", { name: "Pin", exact: true }).click();
  await pin(hosted, "node-author", "Canceled challenge must stay open.");
  await hosted.waitForFunction(() => window.fixture.generation === 1);
  await chooseChallenge(hosted, row(hosted, 1).getByRole("button", { name: "Challenge" }), "With our context");
  await status(hosted, "Host handoff failed");
  assert.equal(await hosted.evaluate(() => window.fixture.stored[0]?.status), "open");

  // 7. Coarse-pointer 360x480 viewport: popover actions and Frame Card controls are >=44x44 with zero page overflow.
  const mobileCtx = await browser.newContext({ offline: true, viewport: { width: 360, height: 480 }, hasTouch: true, isMobile: true });
  watchContext(mobileCtx);
  const mobilePage = await mobileCtx.newPage();
  await mobilePage.goto(url);
  await openLocal(mobilePage, "mobile-coarse.json", doc);
  await pin(mobilePage, "node-author", "Touch popover layout check.");
  const coarseBar = await mobilePage.evaluate(() => {
    const ids = ["prevFrameBtn", "nextFrameBtn", "challengeDiagBtn", "saveFramePngBtn", "viewMenuBtn", "saveMenuBtn", "finishBtn"];
    const buttons = [
      ...ids.map(id => document.getElementById(id)),
      ...document.querySelectorAll("#toolSeg button"),
    ].filter(Boolean);
    const rects = buttons.map(btn => {
      const r = btn.getBoundingClientRect();
      return { id: btn.id || btn.dataset.tool, w: r.width, h: r.height, hasSvg: Boolean(btn.querySelector("svg")) };
    });
    return {
      docOverflow: document.documentElement.scrollWidth - window.innerWidth,
      rects,
    };
  });
  assert.ok(coarseBar.docOverflow <= 1, `Coarse page overflowed horizontally: ${JSON.stringify(coarseBar)}`);
  for (const r of coarseBar.rects) {
    assert.ok(r.w >= 44 && r.h >= 44, `Expected >=44x44 touch target for ${r.id}: ${JSON.stringify(r)}`);
  }
  await mobilePage.locator("#challengeDiagBtn").click();
  const menuHeights = await mobilePage.evaluate(() =>
    [...document.querySelectorAll("#challengeMenu button")].map(b => b.getBoundingClientRect().height));
  assert.ok(menuHeights.every(h => h >= 44), `Expected >=44px Challenge menu items: ${JSON.stringify(menuHeights)}`);
  await mobilePage.keyboard.press("Escape");
  await row(mobilePage, 1).getByText("Touch popover layout check.").click();
  await mobilePage.locator("#popover.open").waitFor();
  const popBox = await mobilePage.evaluate(() => {
    const p = document.getElementById("popover");
    const r = p.getBoundingClientRect();
    const saveBtn = document.getElementById("popSave");
    const sr = saveBtn.getBoundingClientRect();
    const coarse = window.matchMedia("(pointer: coarse)").matches;
    const minH = parseFloat(getComputedStyle(saveBtn).minHeight);
    return { scrollWidth: p.scrollWidth, clientWidth: p.clientWidth, bottom: r.bottom, top: r.top, saveBottom: sr.bottom, coarse, minH };
  });
  assert.ok(popBox.scrollWidth <= popBox.clientWidth + 1, `Popover overflowed horizontally: ${JSON.stringify(popBox)}`);
  assert.ok(popBox.bottom <= 480 + 1 && popBox.top >= 0, `Popover clipped vertically: ${JSON.stringify(popBox)}`);
  assert.ok(popBox.saveBottom <= 480 + 1, `Save button clipped below viewport fold: ${JSON.stringify(popBox)}`);
  assert.equal(popBox.coarse, true, `Expected (pointer: coarse) media match in mobile touch context: ${JSON.stringify(popBox)}`);
  assert.ok(popBox.minH >= 44, `Expected >=44px min-height on coarse pointer: ${JSON.stringify(popBox)}`);
  await mobileCtx.close();

  // 8. Frame Card layout: 5-icon Browse+markup dock, View menu options, single footer Send button, and tall-diagram reachability.
  const uxPage = await context.newPage();
  await uxPage.setViewportSize({ width: 640, height: 900 });
  await uxPage.goto(url);
  await openLocal(uxPage, "toolbar-ux.json", doc);
  await status(uxPage, "Click a node");

  // Exercise Browse mode + View menu options (default Fit width, Snap, Resolved).
  await uxPage.locator('#toolSeg button[data-tool="select"]').click();
  assert.match(await uxPage.locator("#toolHint").innerText(), /Browse/);
  await uxPage.locator('#toolSeg button[data-tool="pin"]').click();
  assert.match(await uxPage.locator("#toolHint").innerText(), /numbered note/);
  await uxPage.locator("#viewMenuBtn").click();
  assert.equal(await uxPage.locator("#viewFitItem").getAttribute("aria-checked"), "true");
  await uxPage.locator("#viewFitItem").click();
  await status(uxPage, "Larger diagram");
  await uxPage.locator("#viewMenuBtn").click();
  await uxPage.locator("#viewFitItem").click();
  await status(uxPage, "Fit diagram to width");
  await uxPage.locator("#viewMenuBtn").click();
  await uxPage.locator("#viewSnapItem").click();
  await status(uxPage, "Drop where clicked");
  await uxPage.locator("#viewMenuBtn").click();
  await uxPage.locator("#viewSnapItem").click();
  await status(uxPage, "Snap to node corners");
  await uxPage.locator("#viewMenuBtn").click();
  await uxPage.locator("#viewResolvedItem").click();
  await status(uxPage, "Showing resolved marks");
  await uxPage.locator("#viewMenuBtn").click();
  await uxPage.locator("#viewResolvedItem").click();
  await status(uxPage, "Resolved marks hidden");

  await pin(uxPage, "node-author", "Frame Card persistence check.");
  await uxPage.locator("#clearBtn").click();
  await uxPage.locator("#undoRestoreBtn").click();
  const iconState = await uxPage.evaluate(() => {
    const check = (sel) => {
      const el = document.querySelector(sel);
      return el ? { hasSvg: Boolean(el.querySelector("svg")), label: el.getAttribute("aria-label") || el.textContent.trim(), pressed: el.getAttribute("aria-pressed") } : null;
    };
    return {
      select: check('#toolSeg button[data-tool="select"]'),
      pin: check('#toolSeg button[data-tool="pin"]'),
      region: check('#toolSeg button[data-tool="region"]'),
      arrow: check('#toolSeg button[data-tool="arrow"]'),
      ink: check('#toolSeg button[data-tool="ink"]'),
      challenge: check("#challengeDiagBtn"),
      png: check("#saveFramePngBtn"),
      view: check("#viewMenuBtn"),
      save: check("#saveMenuBtn"),
      finish: check("#finishBtn"),
      sendButtons: document.querySelectorAll("#finishBtn, #statusSendBtn").length,
    };
  });
  for (const [key, val] of Object.entries(iconState)) {
    if (key === "sendButtons") continue;
    assert.ok(val && val.hasSvg, `Lost SVG icon for ${key}: ${JSON.stringify(val)}`);
    assert.ok(val.label, `Missing accessible label for ${key}`);
  }
  assert.equal(iconState.sendButtons, 1, "Expected exactly one Send/Prepare button in the Frame Card UI");
  // B4: Frame PNG icon and footer Save a copy icon must be visually distinct SVGs.
  const distinctIcons = await uxPage.evaluate(() => {
    const a = document.querySelector("#saveFramePngBtn svg")?.innerHTML.trim();
    const b = document.querySelector("#saveMenuBtn svg")?.innerHTML.trim();
    return Boolean(a && b && a !== b);
  });
  assert.equal(distinctIcons, true, "Frame PNG and Save a copy buttons must use distinct SVG icons");
  assert.equal(await uxPage.locator("#clearBtn").getAttribute("aria-label"), "Clear open (1)");

  // B1 + B5: Non-sticky review footer sits directly below .frame-card and above .split-rail at <= 960px.
  const multiFrameOrder = await uxPage.evaluate(() => {
    const fc = document.querySelector(".frame-card").getBoundingClientRect();
    const rf = document.querySelector(".review-footer");
    const rfr = rf.getBoundingClientRect();
    const rail = document.querySelector(".split-rail").getBoundingClientRect();
    return { pos: getComputedStyle(rf).position, belowCard: rfr.top >= fc.bottom - 1, aboveRail: rfr.bottom <= rail.top + 1 };
  });
  assert.notEqual(multiFrameOrder.pos, "sticky", "Review footer must not be sticky");
  assert.equal(multiFrameOrder.belowCard, true, `Footer must sit below .frame-card: ${JSON.stringify(multiFrameOrder)}`);
  assert.equal(multiFrameOrder.aboveRail, true, `Footer must sit above .split-rail on narrow/inline view: ${JSON.stringify(multiFrameOrder)}`);

  for (const width of [640, 520]) {
    await uxPage.setViewportSize({ width, height: 900 });
    const metrics = await uxPage.evaluate(() => ({
      docOverflow: document.documentElement.scrollWidth - window.innerWidth,
      dockSpread: (() => {
        const btns = [...document.querySelectorAll("#toolSeg button")];
        const cs = btns.map(b => { const r = b.getBoundingClientRect(); return r.top + r.height / 2; });
        return Math.max(...cs) - Math.min(...cs);
      })(),
    }));
    assert.ok(metrics.docOverflow <= 1, `Horizontal page overflow at ${width}px: ${JSON.stringify(metrics)}`);
    assert.ok(metrics.dockSpread <= 4, `Tool dock wrapped at ${width}px: ${JSON.stringify(metrics)}`);
  }

  // Tall diagram: bottom sticky .review-footer keeps the single #finishBtn reachable and unobstructed.
  const tallDoc = {
    roundId: "tall-reach", revision: 1, title: "Tall diagram",
    frames: [{
      id: "tall", label: "Tall",
      svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 720">
        <g id="top-node" data-label="Top"><rect x="80" y="30" width="140" height="60" fill="#e0f2fe"/></g>
        <g id="bottom-node" data-label="Bottom"><rect x="80" y="610" width="140" height="60" fill="#fef3c7"/></g>
      </svg>`,
    }],
  };
  await uxPage.setViewportSize({ width: 640, height: 480 });
  await openLocal(uxPage, "tall.json", tallDoc);
  await status(uxPage, "Click a node");
  await uxPage.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  const bottomRect = uxPage.locator("#svgStage #bottom-node rect");
  await bottomRect.waitFor();
  const bottomBox = await bottomRect.boundingBox();
  assert.ok(bottomBox && bottomBox.width > 4 && bottomBox.height > 4, "Expected visible rect for bottom-node");
  await bottomRect.click({ position: { x: Math.round(bottomBox.width * 0.5), y: Math.round(bottomBox.height * 0.72) } });
  await uxPage.locator("#popInput").fill("Bottom pin check.");
  await uxPage.locator("#popInput").press("Enter");
  await status(uxPage, "Added pin");
  const footerReachable = await uxPage.locator("#finishBtn").evaluate(btn => {
    const r = btn.getBoundingClientRect();
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return { inViewport: r.top >= 0 && r.bottom <= window.innerHeight && r.left >= 0 && r.right <= window.innerWidth, hitOk: Boolean(hit && btn.contains(hit)), disabled: btn.disabled };
  });
  assert.equal(footerReachable.disabled, false);
  assert.equal(footerReachable.inViewport, true, `Expected footer #finishBtn in viewport: ${JSON.stringify(footerReachable)}`);
  assert.equal(footerReachable.hitOk, true, `Expected footer #finishBtn unobstructed: ${JSON.stringify(footerReachable)}`);
  const footerPacket = await packet(uxPage, () => uxPage.locator("#finishBtn").click());
  assert.equal(footerPacket.action, "feedback");
  assert.equal(footerPacket.annotations.length, 1);

  // 9. Majority-overlap (>= 50%) region tagging + zero-area horizontal edge preservation.
  const overlapPage = await context.newPage();
  await overlapPage.goto(url);
  const overlapDoc = {
    roundId: "overlap-bounds", revision: 1, title: "Overlap boundaries",
    frames: [{
      id: "bounds", label: "Bounds",
      svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 260">
        <g id="source" data-label="Source"><rect x="80" y="75" width="120" height="70" fill="#e0f2fe"/></g>
        <g id="destination" data-label="Destination"><rect x="255" y="75" width="120" height="70" fill="#e0f2fe"/></g>
        <g id="edge-h" data-label="Horizontal Edge"><path d="M 100 200 H 190" stroke="#334155" stroke-width="2"/></g>
      </svg>`,
    }],
  };
  await openLocal(overlapPage, "overlap.json", overlapDoc);
  await status(overlapPage, "Click a node");
  // 80% of source (x=104..200 of 80..200) and 20.8% graze of destination (x=255..280 of 255..375)
  await draw(overlapPage, "region", [[104, 42], [280, 152]], "80% overlap matches source only.");
  // Exactly 50% of source (x=140..200 of 80..200)
  await draw(overlapPage, "region", [[140, 52], [280, 162]], "Exact 50% overlap matches source.");
  // 48.3% of source (x=142..200 of 80..200)
  await draw(overlapPage, "region", [[142, 62], [280, 172]], "48.3% overlap matches nothing.");
  // Zero-area horizontal edge enclosed completely
  await draw(overlapPage, "region", [[85, 185], [210, 215]], "Zero-area horizontal edge preserved.");
  await overlapPage.locator("#finishBtn").click();
  const overlapPacket = await packet(overlapPage);
  assert.deepEqual(overlapPacket.annotations[0].region.enclosedIds, ["source"]);
  assert.deepEqual(overlapPacket.annotations[1].region.enclosedIds, ["source"]);
  assert.deepEqual(overlapPacket.annotations[2].region.enclosedIds, []);
  assert.deepEqual(overlapPacket.annotations[3].region.enclosedIds, ["edge-h"]);

  // 10. Astra repair regressions: B1/M1/M2/B2/M3/M4/M5/M6/m2.
  // B1 + M1: quick-Save stays closed on success, and failed export never reuses prior packet A.
  const b1Page = await context.newPage();
  await b1Page.goto(url);
  await openLocal(b1Page, "doc-a.json", doc);
  await status(b1Page, "Click a node");
  await b1Page.locator("#saveMenuBtn").click();
  const [quickDl] = await Promise.all([b1Page.waitForEvent("download"), b1Page.locator("#saveReviewMenuItem").click()]);
  assert.match(quickDl.suggestedFilename(), /^roundtrip-pkt-.*\.json$/);
  assert.equal(await b1Page.locator("#exportBox.open").count(), 0, "Quick Save JSON must not open #exportBox");
  const docB = { roundId: "doc-b", revision: 1, title: "Doc B", frames: [{ id: "fb", label: "FB", svg: svg("node-b") }] };
  await openLocal(b1Page, "doc-b.json", docB);
  await status(b1Page, "Click a node");
  assert.equal(await b1Page.locator("#downloadReview").getAttribute("href"), null, "Document mount must clear previous #downloadReview href");
  await b1Page.evaluate(() => {
    window.__b1Dl = 0;
    window.__b1Clip = 0;
    const origClick = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () {
      if (this.id === "downloadReview" || this.id === "downloadJson" || /\.png$/i.test(this.download || "")) window.__b1Dl += 1;
      return origClick.call(this);
    };
    const origClip = navigator.clipboard?.writeText;
    if (navigator.clipboard) navigator.clipboard.writeText = async () => { window.__b1Clip += 1; };
    const origCreate = document.createElement.bind(document);
    document.createElement = (tag, opts) => {
      const el = origCreate(tag, opts);
      if (tag === "canvas") el.toDataURL = () => { throw new Error("forced-raster-fail"); };
      return el;
    };
    window.__restoreB1 = () => { HTMLAnchorElement.prototype.click = origClick; if (origClip) navigator.clipboard.writeText = origClip; document.createElement = origCreate; };
  });
  await b1Page.locator("#saveMenuBtn").click();
  await b1Page.locator("#saveReviewMenuItem").click();
  await status(b1Page, "Could not export review. forced-raster-fail");
  assert.deepEqual(await b1Page.evaluate(() => ({ dl: window.__b1Dl, clip: window.__b1Clip })), { dl: 0, clip: 0 });
  // B2: Copy feedback prompt works WITHOUT rasterizing even when canvas.toDataURL throws,
  // and copies a real action=feedback prompt with instructions and pins.
  await pin(b1Page, "node-b", "Verify feedback prompt text.");
  await b1Page.evaluate(() => {
    window.__b1Copied = "";
    if (navigator.clipboard) navigator.clipboard.writeText = async (t) => { window.__b1Clip += 1; window.__b1Copied = t; };
  });
  await b1Page.locator("#saveMenuBtn").click();
  await b1Page.locator("#copyPromptMenuItem").click();
  await status(b1Page, "Copied feedback prompt to clipboard.");
  const copied = await b1Page.evaluate(() => { const r = { dl: window.__b1Dl, clip: window.__b1Clip, text: window.__b1Copied }; window.__restoreB1(); return r; });
  assert.equal(copied.dl, 0);
  assert.equal(copied.clip, 1);
  assert.match(copied.text, /action=feedback/);
  assert.doesNotMatch(copied.text, /packetId=/);
  assert.match(copied.text, /Verify feedback prompt text\./);
  assert.match(copied.text, /Inspect the frame-specific evidence and respond to the open pins/);
  await b1Page.close();

  // M1 (clipboard fallback isolation): denied clipboard opens #promptCopyBox without mutating #exportBox.
  const clipFailPage = await context.newPage();
  await clipFailPage.goto(url);
  await openLocal(clipFailPage, "m1-clip.json", { ...doc, roundId: "m1-clip" });
  await status(clipFailPage, "Click a node");
  await pin(clipFailPage, "node-author", "Pin A.");
  await clipFailPage.evaluate(() => {
    window.__origClipWrite = navigator.clipboard?.writeText;
    if (navigator.clipboard) navigator.clipboard.writeText = async () => { throw new Error("denied"); };
  });
  await clipFailPage.locator("#saveMenuBtn").click();
  await clipFailPage.locator("#copyPromptMenuItem").click();
  await clipFailPage.locator("#promptCopyBox.open").waitFor();
  assert.equal(await clipFailPage.locator("#exportBox.open").count(), 0, "Clipboard fallback must not open #exportBox");
  assert.match(await clipFailPage.locator("#promptCopyText").inputValue(), /Pin A\./);
  assert.doesNotMatch(await clipFailPage.locator("#promptCopyText").inputValue(), /packetId=/);
  await clipFailPage.locator("#promptCopyCloseBtn").click();
  assert.equal(await clipFailPage.locator("#promptCopyBox.open").count(), 0);
  // Create snapshot with Pin A, then add Pin B and trigger denied copy — old snapshot text must stay untouched.
  await openExportPanel(clipFailPage);
  await clipFailPage.locator("#exportBox.open").waitFor();
  const snapBefore = await clipFailPage.locator("#exportPacket").innerText();
  await pin(clipFailPage, "node-author", "Pin B.");
  await clipFailPage.locator("#saveMenuBtn").click();
  await clipFailPage.locator("#copyPromptMenuItem").click();
  await clipFailPage.locator("#promptCopyBox.open").waitFor();
  assert.equal(await clipFailPage.locator("#exportPacket").innerText(), snapBefore, "Clipboard fallback must preserve existing #exportPacket");
  assert.match(await clipFailPage.locator("#promptCopyText").inputValue(), /Pin B\./);
  await clipFailPage.close();

  // M2 (keyboard focus restoration across temporary exporting disable).
  const focusPage = await context.newPage();
  await focusPage.goto(url);
  await openLocal(focusPage, "m2-focus.json", { ...doc, roundId: "m2-focus" });
  await status(focusPage, "Click a node");
  await focusPage.locator("#saveFramePngBtn").focus();
  await focusPage.locator("#saveFramePngBtn").press("Enter");
  await status(focusPage, "Triggered PNG download");
  assert.equal(await focusPage.evaluate(() => document.activeElement?.id), "saveFramePngBtn", "Focus must return to PNG trigger after export completes");
  await focusPage.close();

  // M2: Delayed PNG save interrupted by document replacement downloads 0 files and preserves new doc status.
  const m2Page = await context.newPage();
  await m2Page.goto(url);
  await openLocal(m2Page, "m2-a.json", doc);
  await status(m2Page, "Click a node");
  await m2Page.evaluate(() => {
    window.__m2Dl = 0;
    const origClick = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () {
      if (/\.png$/i.test(this.download || "")) window.__m2Dl += 1;
      return origClick.call(this);
    };
    window.__OrigImage = window.Image;
    window.Image = class DelayedImage extends window.__OrigImage {
      set src(v) {
        this.__src = v;
        setTimeout(() => { super.src = v; }, 120);
      }
      get src() { return this.__src; }
    };
    window.__restoreM2 = () => { HTMLAnchorElement.prototype.click = origClick; window.Image = window.__OrigImage; };
  });
  await m2Page.locator("#saveFramePngBtn").click();
  await openLocal(m2Page, "m2-b.json", docB);
  await status(m2Page, "Click a node");
  await m2Page.waitForTimeout(220);
  assert.equal(await m2Page.evaluate(() => { const n = window.__m2Dl; window.__restoreM2(); return n; }), 0);
  await m2Page.close();

  // B2: Hosted bridge with neither canSend nor canContext reveals #exportBox with challenge packet.
  const noSendCtx = await browser.newContext({ offline: true });
  watchContext(noSendCtx);
  const noSendPage = await noSendCtx.newPage();
  await noSendPage.addInitScript(() => {
    window.__daHostBridge = {
      onDiagram: () => {},
      onError: () => {},
      canSend: () => false,
      canContext: () => false,
      canDownloadFile: () => false,
      saveAnnotations: async (args) => ({ ok: true, packetId: args.packetId }),
      loadDraft: async () => null,
      openDiagram: () => {},
    };
  });
  await noSendPage.goto(url);
  await openLocal(noSendPage, "nosend.json", doc);
  await status(noSendPage, "Click a node");
  await chooseChallenge(noSendPage, noSendPage.locator("#challengeDiagBtn"), "Fresh eyes");
  await noSendPage.locator("#exportBox.open").waitFor();
  const noSendPkt = JSON.parse(await noSendPage.evaluate(async () =>
    await (await fetch(document.querySelector("#downloadReview").href)).text()));
  assert.equal(noSendPkt.action, "challenge_diagram");
  assert.equal(noSendPkt.route, "independent");
  await noSendCtx.close();

  // B3: Host ui/download-file bridge path reports "Saved PNG" when host supports it; browser fallback says "Triggered".
  const dlHostCtx = await browser.newContext({ offline: true });
  watchContext(dlHostCtx);
  const dlHostPage = await dlHostCtx.newPage();
  await dlHostPage.addInitScript(() => {
    window.__hostDownloads = [];
    window.__daHostBridge = {
      onDiagram: () => {},
      onError: () => {},
      canSend: () => true,
      canContext: () => false,
      canDownloadFile: () => true,
      downloadFile: async (payload) => { window.__hostDownloads.push(payload); return { ok: true }; },
      saveAnnotations: async (args) => ({ ok: true, packetId: args.packetId }),
      sendMessage: async () => ({ ok: true }),
      loadAnnotations: async () => ({ roundId: "roundtrip", found: false, annotations: [], revision: 1, draftGeneration: 0 }),
    };
  });
  await dlHostPage.goto(url);
  await dlHostPage.evaluate(d => window.__daMountDiagram(d), doc);
  await status(dlHostPage, "Click a node");
  await dlHostPage.locator("#saveFramePngBtn").click();
  await status(dlHostPage, "Saved PNG for Author");
  await dlHostPage.locator("#saveMenuBtn").click();
  await dlHostPage.locator("#saveReviewMenuItem").click();
  await status(dlHostPage, "Downloaded review JSON.");
  const hdl = await dlHostPage.evaluate(() => window.__hostDownloads);
  assert.equal(hdl.length, 2);
  assert.equal(hdl[0].mimeType, "image/png");
  assert.ok(typeof hdl[0].blob === "string" && hdl[0].blob.length > 20);
  assert.equal(hdl[1].mimeType, "application/json");
  assert.ok(typeof hdl[1].text === "string" && hdl[1].text.includes("framePngs"));
  await dlHostCtx.close();

  // M3: Collapsing desktop sidebar recovers cleanly below 960px and restores above 960px.
  const m3Page = await context.newPage();
  await m3Page.setViewportSize({ width: 1280, height: 800 });
  await m3Page.goto(url);
  await openLocal(m3Page, "m3.json", doc);
  await pin(m3Page, "node-author", "Must stay visible on narrow.");
  await m3Page.locator("#viewMenuBtn").click();
  await m3Page.locator("#viewRailItem").click();
  assert.equal(await m3Page.locator(".split-rail").isVisible(), false);
  await m3Page.setViewportSize({ width: 640, height: 700 });
  assert.equal(await m3Page.locator(".split-rail").isVisible(), true, "Rail must be visible <=960px even when desktop collapsed");
  assert.equal(await m3Page.locator("#clearBtn").isVisible(), true);
  await m3Page.setViewportSize({ width: 1280, height: 800 });
  assert.equal(await m3Page.locator(".split-rail").isVisible(), false, "Desktop collapsed preference must resume >960px");
  await m3Page.close();

  // M4 + M5: Menu Arrow/Home/End/Tab keyboard nav, per-pin aria-haspopup, popover Challenge trigger restore, capture click close, and 360x340 short viewport clamp.
  const m4Page = await context.newPage();
  await m4Page.setViewportSize({ width: 640, height: 700 });
  await m4Page.goto(url);
  await openLocal(m4Page, "m4.json", doc);
  await pin(m4Page, "node-author", "Menu keyboard test.");
  const pinChallengeBtn = row(m4Page, 1).getByRole("button", { name: "Challenge" });
  assert.equal(await pinChallengeBtn.getAttribute("aria-haspopup"), "menu");
  await m4Page.locator("#viewMenuBtn").click();
  await m4Page.waitForSelector("#viewMenu.open");
  assert.equal(await m4Page.evaluate(() => document.activeElement?.id), "viewFitItem");
  await m4Page.keyboard.press("ArrowDown");
  assert.equal(await m4Page.evaluate(() => document.activeElement?.id), "viewSnapItem");
  await m4Page.keyboard.press("End");
  assert.equal(await m4Page.evaluate(() => document.activeElement?.id), "viewResolvedItem");
  await m4Page.keyboard.press("Home");
  assert.equal(await m4Page.evaluate(() => document.activeElement?.id), "viewFitItem");
  await m4Page.keyboard.press("Tab");
  assert.equal(await m4Page.locator("#viewMenu.open").count(), 0, "Tab must close menu");
  // Capture-phase outside click on SVG pin closes menu
  await m4Page.locator("#challengeDiagBtn").click();
  await m4Page.waitForSelector("#challengeMenu.open");
  await m4Page.locator('#svgStage .pin-group[data-pin-id="1"]').click({ force: true });
  assert.equal(await m4Page.locator("#challengeMenu.open").count(), 0, "Clicking SVG pin must dismiss open menu");
  // Popover Challenge Escape restores focus to the pin's Challenge button, not frame Challenge
  await m4Page.locator("#popover #popCancel").click();
  await row(m4Page, 1).getByText("Menu keyboard test.").click();
  await m4Page.locator("#popChallenge").click();
  await m4Page.waitForSelector("#challengeMenu.open");
  await m4Page.keyboard.press("Escape");
  assert.equal(await m4Page.evaluate(() => document.activeElement?.textContent), "Challenge");
  assert.equal(await m4Page.evaluate(() => Boolean(document.activeElement?.closest(".pin-item[data-pin-id=\"1\"]"))), true);
  // R1: Canvas-originated Challenge stays open when the queue row is offscreen / rail collapsed,
  // and Escape restores focus to the visible canvas pin.
  await m4Page.setViewportSize({ width: 640, height: 500 });
  await m4Page.evaluate(() => window.scrollTo(0, 0));
  const queueOffscreen = await m4Page.locator('#pinList .pin-item[data-pin-id="1"]').evaluate(el => el.getBoundingClientRect().top > window.innerHeight);
  assert.equal(queueOffscreen, true, "Setup: pin queue row must be below the viewport");
  await m4Page.locator('#svgStage .pin-group[data-pin-id="1"]').click({ force: true });
  await m4Page.locator("#popChallenge").click();
  await m4Page.locator("#challengeMenu.open").waitFor();
  await m4Page.keyboard.press("Escape");
  assert.equal(await m4Page.locator("#challengeMenu.open").count(), 0);
  assert.equal(await m4Page.evaluate(() => document.activeElement?.getAttribute("data-pin-id")), "1");

  // M5 + R3: Short viewport clamp + scrollability + End/Home keep focused item visible inside scrollport.
  await m4Page.setViewportSize({ width: 360, height: 140 });
  await m4Page.locator("#saveMenuBtn").scrollIntoViewIfNeeded();
  await m4Page.locator("#saveMenuBtn").click();
  await m4Page.waitForSelector("#saveMenu.open");
  const saveMenuRect = await m4Page.locator("#saveMenu").evaluate(el => {
    const r = el.getBoundingClientRect();
    return { top: r.top, bottom: r.bottom, overflowY: getComputedStyle(el).overflowY, items: el.querySelectorAll("button").length };
  });
  assert.ok(saveMenuRect.top >= 7 && saveMenuRect.bottom <= 141, `Save menu clipped on short viewport: ${JSON.stringify(saveMenuRect)}`);
  assert.equal(saveMenuRect.overflowY, "auto");
  assert.equal(saveMenuRect.items, 3);
  await m4Page.keyboard.press("End");
  const endVis = await m4Page.evaluate(() => {
    const m = document.getElementById("saveMenu").getBoundingClientRect();
    const b = document.activeElement.getBoundingClientRect();
    return { id: document.activeElement?.id, top: b.top, bottom: b.bottom, mTop: m.top, mBottom: m.bottom };
  });
  assert.equal(endVis.id, "inspectExportMenuItem");
  assert.ok(endVis.top >= endVis.mTop - 1 && endVis.bottom <= endVis.mBottom + 1, `Focused End item not visible in menu scrollport: ${JSON.stringify(endVis)}`);
  await m4Page.keyboard.press("Home");
  const homeVis = await m4Page.evaluate(() => {
    const m = document.getElementById("saveMenu").getBoundingClientRect();
    const b = document.activeElement.getBoundingClientRect();
    return { id: document.activeElement?.id, top: b.top, bottom: b.bottom, mTop: m.top, mBottom: m.bottom };
  });
  assert.equal(homeVis.id, "saveReviewMenuItem");
  assert.ok(homeVis.top >= homeVis.mTop - 1 && homeVis.bottom <= homeVis.mBottom + 1, `Focused Home item not visible in menu scrollport: ${JSON.stringify(homeVis)}`);
  await m4Page.keyboard.press("Escape");

  // R5 boundary: ultra-narrow/ultra-short viewport (210x90) clamps below previous 220px/80px floors.
  await m4Page.setViewportSize({ width: 210, height: 90 });
  await m4Page.locator("#saveMenuBtn").scrollIntoViewIfNeeded();
  await m4Page.locator("#saveMenuBtn").click();
  await m4Page.waitForSelector("#saveMenu.open");
  const tinyRect = await m4Page.locator("#saveMenu").evaluate(el => {
    const r = el.getBoundingClientRect();
    return { width: r.width, height: r.height };
  });
  assert.ok(tinyRect.width <= 210 - 15 && tinyRect.height <= 90 - 15, `Menu exceeded 210x90 viewport clamp: ${JSON.stringify(tinyRect)}`);
  await m4Page.keyboard.press("Escape");

  // M6 + R4: Real application alert via setStatus wraps unclipped on narrow viewports.
  await m4Page.setViewportSize({ width: 360, height: 640 });
  await m4Page.locator('#toolSeg button[data-tool="arrow"]').click();
  const shortPts = await m4Page.evaluate(() => {
    const svg = document.querySelector("#svgStage > svg");
    svg.scrollIntoView({ block: "center" });
    const ctm = svg.getScreenCTM();
    const a = new DOMPoint(100, 100).matrixTransform(ctm);
    const b = new DOMPoint(104, 102).matrixTransform(ctm);
    return { ax: a.x, ay: a.y, bx: b.x, by: b.y };
  });
  await m4Page.mouse.move(shortPts.ax, shortPts.ay);
  await m4Page.mouse.down();
  await m4Page.mouse.move(shortPts.bx, shortPts.by);
  await m4Page.mouse.up();
  await status(m4Page, "Arrow too short");
  const alertFit = await m4Page.evaluate(() => {
    const rf = document.querySelector(".review-footer");
    const sb = document.getElementById("statusBar");
    return { hasAlert: rf.classList.contains("has-alert"), sw: sb.scrollWidth, cw: sb.clientWidth, ws: getComputedStyle(sb).whiteSpace };
  });
  assert.equal(alertFit.hasAlert, true, "Real recovery guidance must trigger .has-alert");
  assert.equal(alertFit.ws, "normal");
  assert.ok(alertFit.sw <= alertFit.cw + 1, `Alert status clipped horizontally: ${JSON.stringify(alertFit)}`);

  // R2: Deferred clipboard resolution/rejection after doc replacement must not clobber doc B.
  await openLocal(m4Page, "r2-a.json", { ...doc, roundId: "r2-a" });
  await status(m4Page, "Click a node");
  await m4Page.evaluate(() => {
    window.__r2Resolvers = [];
    const orig = navigator.clipboard?.writeText;
    if (navigator.clipboard) {
      navigator.clipboard.writeText = () => new Promise((res, rej) => window.__r2Resolvers.push({ res, rej }));
    }
    window.__restoreR2 = () => { if (orig && navigator.clipboard) navigator.clipboard.writeText = orig; };
  });
  await m4Page.locator("#saveMenuBtn").click();
  await m4Page.locator("#copyPromptMenuItem").click();
  await m4Page.waitForFunction(() => window.__r2Resolvers.length === 1);
  await openLocal(m4Page, "r2-b.json", { ...docB, roundId: "r2-b" });
  await status(m4Page, "Click a node");
  await m4Page.evaluate(() => { window.__r2Resolvers[0].rej(new Error("late-clip-fail")); });
  await m4Page.waitForTimeout(80);
  assert.equal(await m4Page.locator("#exportBox.open").count(), 0, "Late clipboard failure must not open doc B exportBox");
  assert.equal(await m4Page.locator("#promptCopyBox.open").count(), 0, "Late clipboard failure must not open doc B promptCopyBox");
  assert.match(await m4Page.locator("#statusBar").innerText(), /Click a node/);
  await m4Page.locator("#saveMenuBtn").click();
  await m4Page.locator("#copyPromptMenuItem").click();
  await m4Page.waitForFunction(() => window.__r2Resolvers.length === 2);
  await openLocal(m4Page, "r2-c.json", { ...doc, roundId: "r2-c" });
  await status(m4Page, "Click a node");
  await m4Page.evaluate(() => { window.__r2Resolvers[1].res(); });
  await m4Page.waitForTimeout(80);
  assert.match(await m4Page.locator("#statusBar").innerText(), /Click a node/);
  await m4Page.evaluate(() => window.__restoreR2());
  await m4Page.close();

  // m2: Dark appearance keeps opaque backing on transparent SVG and dark body surface.
  const darkCtx = await browser.newContext({ offline: true, colorScheme: "dark", viewport: { width: 640, height: 700 } });
  watchContext(darkCtx);
  const darkPage = await darkCtx.newPage();
  await darkPage.goto(url);
  await openLocal(darkPage, "dark.json", doc);
  await status(darkPage, "Click a node");
  const darkColors = await darkPage.evaluate(() => ({
    bodyBg: getComputedStyle(document.body).backgroundColor,
    svgBg: getComputedStyle(document.querySelector("#svgStage > svg")).backgroundColor,
  }));
  assert.equal(darkColors.svgBg, "rgb(255, 255, 255)");
  assert.notEqual(darkColors.bodyBg, "rgb(248, 250, 252)", `Expected dark body background in dark colorScheme, got ${darkColors.bodyBg}`);
  await darkCtx.close();

  await checkCodexRelay();
  assert.deepEqual(errors, []);
  assert.deepEqual(remoteRequests, []);
  process.stdout.write("Passed portable markup, PNG geometry, keyboard, layout filters, scoped Undo, reattachment, mobile frame selection, simulated hosted draft recovery, document isolation during delayed exports, compact icon toolbar, tall-diagram Send reachability, overlap boundaries, and parity focus/cancellation/touch checks.\n");
  process.stdout.write("Passed loopback Codex storyboard mount, explicit send, marked frame PNGs, restart and idempotent return, and continued editing with a fixture queue.\n");
} finally {
  await browser.close();
}
