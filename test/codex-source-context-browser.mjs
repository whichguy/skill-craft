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
const source = resolve(work, "storyboard.json");
await writeFile(source, JSON.stringify({
  roundId: "source-check", revision: 1, goal: "Preserve pin review",
  frames: [{ id: "editor", label: "Editor", story: { what: "Review a gate" },
    svg: '<svg viewBox="0 0 420 180"><g id="gate" data-label="Gate"><rect width="250" height="110" rx="14"/><text x="20" y="60">Gate (BEH-816)</text></g></svg>',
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
  "--thread-dir", work, "--name", "review", source], { encoding: "utf8" });
if (rendered.status !== 0) throw new Error(rendered.stderr);
const server = createServer(async (request, response) => {
  try {
    const path = resolve(work, `.${new URL(request.url, "http://localhost").pathname}`);
    if (!path.startsWith(`${work}${sep}`)) throw new Error("invalid path");
    const data = await readFile(path);
    response.writeHead(200, { "Content-Type": extname(path) === ".html" ? "text/html; charset=utf-8" : "text/plain" });
    response.end(data);
  } catch { response.writeHead(404).end(); }
});
await new Promise(done => server.listen(0, "127.0.0.1", done));
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
const context = await browser.newContext({ permissions: ["clipboard-read", "clipboard-write"] });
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
  await page.locator("[data-compose] textarea").fill("The Ask First pin still works.");
  await page.locator("[data-save-pin]").click();
  assert.match(await page.locator("[data-pins]").innerText(), /The Ask First pin still works/);
  assert.equal(errors.length, 0, errors.join("\n"));
  assert.equal(requests.some(url => url.includes("example.invalid")), false);
  await page.screenshot({ path: resolve(evidence, "codex-source-context.png"), fullPage: true });
  console.log("PASS discoverable source marker, focus and Enter, opened context, excerpt and rationale, explicit dismissals, copy location, no remote fetch, pin interaction");
} finally {
  await context.close();
  await browser.close();
  await new Promise(done => server.close(done));
  await rm(work, { recursive: true, force: true });
}
