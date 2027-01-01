// Source-reference affordances are part of the inline Codex reviewer.
// Usage: node test/codex-source-context-browser.mjs <evidence-directory>
import assert from "node:assert/strict";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { dirname, extname, resolve, sep } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
if (process.argv.length !== 3) throw new Error("Pass an evidence directory.");
const repo = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const work = await mkdtemp(resolve(tmpdir(), "codex-source-context-"));
const evidence = resolve(process.argv[2]);
await mkdir(evidence, { recursive: true });
const served = resolve(work, "visuals");
await mkdir(served);
const source = resolve(work, "storyboard.json");
const binding = resolve(work, "binding.json");
const threadId = "codex-browser-test";
const sourceRevision = "a".repeat(40);
const original = "Show the warning beside Publish.\nRequire publishing permission.";
const acceptanceCase = "PUBLISH-01 / Show the warning above Publish and preserve the permission check.";
const replacement = original.replace("beside", "above");
await writeFile(source, JSON.stringify({
  roundId: "source-check", revision: 1, sourceRevision, goal: "Preserve pin review",
  frames: [{ id: "editor", label: "Editor", story: { what: "Review a gate" },
    svg: '<svg viewBox="0 0 420 180"><g id="gate" data-label="Gate"><rect width="250" height="110" rx="14" fill="#e9f3ff" stroke="#296ba3"/><text x="20" y="60" fill="#10283d">Gate (BEH-816)</text></g><g id="publish" data-label="Publish"><rect x="310" y="135" width="90" height="30" rx="4" fill="#e9f3ff" stroke="#296ba3"/><text x="326" y="156" fill="#10283d">Publish</text></g></svg>',
    promptTargets: [{targetId: "gate", original, acceptanceCase}],
    sourceRefs: [
      { id: "beh-816", label: "BEH-816", nodeId: "gate", path: "docs/BEH-816.md", startLine: 12, endLine: 14,
        excerpt: "Require the exact question and an OK click.", relevance: "This gate owns the explicit permission check.", href: "https://example.invalid/BEH-816#L12-L14" },
      { id: "dup", label: "BEH-999", nodeId: "gate", path: "docs/BEH-999.md", startLine: 3, endLine: 4,
        excerpt: "Duplicate source reference.", relevance: "This one is ambiguous." },
      { id: "dup", label: "BEH-998", nodeId: "gate", path: "docs/BEH-998.md", startLine: 8, endLine: 9,
        excerpt: "Duplicate source reference too.", relevance: "This one is ambiguous too." },
    ] }],
}), "utf8");
const rendered = spawnSync(process.env.PYTHON || "python3", [resolve(repo, "skills/illustrated-authoring/scripts/render_codex_review.py"),
  "--thread-dir", served, "--name", "review", "--thread-id", threadId, "--binding-out", binding, source], { encoding: "utf8" });
if (rendered.status !== 0) throw new Error(rendered.stderr);
if (process.env.VISUALIZE_RENDERER) {
  const checked = spawnSync(process.env.PYTHON || "python3", [
    process.env.VISUALIZE_RENDERER, "--check", resolve(served, "review.html"),
  ], { encoding: "utf8" });
  assert.equal(checked.status, 0, checked.stderr);
}
const server = createServer(async (request, response) => {
  try {
    const path = resolve(served, `.${new URL(request.url, "http://localhost").pathname}`);
    if (!path.startsWith(`${served}${sep}`)) throw new Error("invalid path");
    const data = await readFile(path);
    response.writeHead(200, { "Content-Type": extname(path) === ".html" ? "text/html; charset=utf-8" : "text/plain" });
    response.end(data);
  } catch { response.writeHead(404).end(); }
});
await new Promise(done => server.listen(0, "127.0.0.1", done));
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
const context = await browser.newContext({ permissions: ["clipboard-read", "clipboard-write"] });
await context.addInitScript(() => {
  window.bridgeCalls = [];
  window.openai = {
    async sendFollowUpMessage(message) {
      window.bridgeCalls.push(message);
      return window.bridgeCalls.length === 1 ? {cancelled: true} : {sent: true};
    },
  };
});
const page = await context.newPage();
const errors = [];
const requests = [];
page.on("pageerror", error => errors.push(error.message));
page.on("request", request => requests.push(request.url()));
try {
  await page.goto(`http://127.0.0.1:${server.address().port}/review.html`);
  const popup = page.locator("[data-source-context]");
  const marker = page.getByRole("button", { name: "Show source context for BEH-816 on Gate" });
  await popup.waitFor({ state: "visible" });
  assert.match(await popup.innerText(), /dup:duplicate-id/);
  await marker.waitFor({ state: "visible" });
  const target = page.locator('[data-target-id="gate"]');
  await target.evaluate(element => element.setAttribute("transform", "translate(80 25)"));
  await page.waitForFunction(() => {
    const targetElement = document.querySelector('[data-target-id="gate"]');
    const markerElement = document.querySelector(".source-marker");
    if (!targetElement || !markerElement) return false;
    const targetBounds = targetElement.getBoundingClientRect();
    const markerBounds = markerElement.getBoundingClientRect();
    return Math.abs(markerBounds.left - (targetBounds.right - 50)) < 2
      && Math.abs(markerBounds.top - (targetBounds.top - 13)) < 2;
  });
  await marker.focus();
  assert.equal(await marker.evaluate(element => document.activeElement === element), true);
  await marker.press("Enter");
  await popup.waitFor({ state: "visible" });
  assert.match(await popup.innerText(), /Require the exact question and an OK click/);
  assert.match(await popup.innerText(), /explicit permission check/);
  assert.equal(await popup.locator("details").first().evaluate(element => element.open), true);
  assert.equal(await popup.locator("a").getAttribute("href"), "https://example.invalid/BEH-816#L12-L14");
  assert.equal(await popup.locator("blockquote script").count(), 0);
  await popup.getByRole("button", { name: "Copy source location" }).click();
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), "docs/BEH-816.md:12–14");
  await page.keyboard.press("Escape");
  assert.equal(await popup.isVisible(), false);
  await marker.click();
  await popup.getByRole("button", { name: "Close source context" }).click();
  assert.equal(await popup.isVisible(), false);
  await page.locator('[data-target-id="gate"]').click();
  const editor = page.getByRole("region", {name: "Prompt clause editor"});
  const proposedField = editor.getByRole("textbox", {name: "Proposed replacement"});
  const send = page.getByRole("button", {name: "Send feedback to Codex"});
  const save = page.getByRole("button", {name: "Save pin"});
  const originalSource = await readFile(source, "utf8");
  assert.equal(await proposedField.inputValue(), original);
  assert.equal(await editor.locator("[data-original]").textContent(), original);
  assert.equal(await editor.locator("[data-acceptance]").textContent(), acceptanceCase);
  assert.equal(await save.isEnabled(), false);
  await page.locator("[data-comment]").fill("The Ask First pin still works.");
  await save.click();
  assert.match(await page.locator("[data-pins]").innerText(), /The Ask First pin still works/);
  assert.equal(await page.evaluate(() => window.bridgeCalls.length), 0);

  await send.click();
  await page.getByText("Feedback was not sent. Your pins are still here.").waitFor();
  assert.match(await page.locator("[data-pins]").innerText(), /The Ask First pin still works/);
  await send.click();
  await page.getByText("Feedback sent. Your pins are still here.").waitFor();
  assert.equal(await send.isEnabled(), false);

  await proposedField.fill(replacement);
  await page.locator("[data-target-select]").selectOption("publish");
  assert.equal(await editor.isVisible(), false);
  await page.locator("[data-target-select]").selectOption("gate");
  assert.equal(await proposedField.inputValue(), replacement);
  assert.equal(await page.evaluate(() => window.bridgeCalls.length), 2);
  await page.screenshot({path: resolve(evidence, "codex-prompt-review-editing.png"), fullPage: true});
  await save.click();
  assert.equal(await proposedField.inputValue(), original);
  assert.equal(await page.evaluate(() => window.bridgeCalls.length), 2);
  assert.match(await page.locator("[data-pins]").innerText(), /Show the warning above Publish/);
  await send.click();
  await page.getByText("Feedback sent. Your pins are still here.").waitFor();
  await page.getByRole("button", {name: "Copy feedback"}).click();
  const calls = await page.evaluate(() => window.bridgeCalls);
  assert.equal(calls.length, 3);
  const [cancelled, first, cumulative] = calls;
  assert.equal(cancelled.prompt, first.prompt);
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), cumulative.prompt);
  assert.equal(await readFile(source, "utf8"), originalSource);

  const firstMessage = resolve(work, "first.txt");
  const nextMessage = resolve(work, "next.txt");
  await writeFile(firstMessage, first.prompt);
  await writeFile(nextMessage, cumulative.prompt);
  assert.equal(await (await context.request.get(`http://127.0.0.1:${server.address().port}/binding.json`)).status(), 404);
  assert.equal(errors.length, 0, errors.join("\n"));
  assert.equal(requests.some(url => url.includes("example.invalid")), false);
  await page.screenshot({path: resolve(evidence, "codex-source-context.png"), fullPage: true});
  await page.setViewportSize({width: 390, height: 844});
  // Let both ResizeObservers reposition the pin and source markers before measuring.
  await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done()))));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
  assert.equal(await editor.isVisible(), true);
  await page.screenshot({path: resolve(evidence, "codex-prompt-review-narrow.png"), fullPage: true});
  const reopened = resolve(work, "reopened.txt");
  await page.reload();
  await page.locator("[data-target-select]").selectOption("gate");
  await page.locator("[data-comment]").fill("A second observation after reload.");
  await save.click();
  assert.match(await page.locator("[data-pins]").innerText(), /Pin 1:/);
  await send.click();
  await page.getByText("Feedback was not sent. Your pins are still here.").waitFor();
  await send.click();
  await page.getByText("Feedback sent. Your pins are still here.").waitFor();
  await writeFile(reopened, await page.evaluate(() => window.bridgeCalls[1].prompt));
  const validated = spawnSync(process.env.PYTHON || "python3", [
    resolve(repo, "skills/illustrated-authoring/scripts/validate_codex_feedback.py"),
    "--binding", binding, "--thread-id", threadId, "--source", source, "--source-revision", sourceRevision,
    firstMessage, nextMessage, reopened,
  ], {encoding: "utf8"});
  assert.equal(validated.status, 0, validated.stderr);
  const feedback = JSON.parse(validated.stdout);
  assert.equal(feedback.observations.length, 2);
  assert.deepEqual(feedback.proposals, [
    {id: JSON.parse(cumulative.prompt.split("\n\n")[1]).pins[1].id, frameId: "editor", targetId: "gate", original, acceptanceCase, replacement},
  ]);
  console.log("PASS source context, keyboard, explicit dismissal, copy location, pinning and no remote fetch");
  console.log("PASS task-specific edit, two-node scoping, canceled send, stable retry, second cumulative send, copy parity, reopened receipt validation and narrow layout");
  console.log("Capability measure: 1 task-specific replacement submitted and validated, versus 0 supported by the observation-only baseline. Simulated bridge, no human timing.");
} finally {
  await context.close();
  await browser.close();
  await new Promise(done => server.close(done));
  await rm(work, { recursive: true, force: true });
}
