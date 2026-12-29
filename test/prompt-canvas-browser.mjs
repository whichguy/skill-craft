// Exercise the source-built illustrated-authoring assets in local Chrome.
// Usage: node test/prompt-canvas-browser.mjs <built skill assets directory> <evidence directory>
// PLAYWRIGHT_MODULE and CHROMIUM_PATH can point to existing local installations.
import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, resolve, sep } from "node:path";

const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || "playwright");
if (process.argv.length !== 4) throw new Error("Pass the built skill assets and evidence directories.");
const assets = resolve(process.argv[2]);
const evidence = resolve(process.argv[3]);
const contentTypes = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
};
const server = createServer(async (request, response) => {
  try {
    const path = resolve(assets, `.${new URL(request.url, "http://127.0.0.1").pathname}`);
    if (!path.startsWith(`${assets}${sep}`)) throw new Error("Invalid asset path");
    const bytes = await readFile(path);
    response.writeHead(200, { "Content-Type": contentTypes[extname(path)] || "application/octet-stream" });
    response.end(bytes);
  } catch {
    response.writeHead(404).end();
  }
});

await mkdir(evidence, { recursive: true });
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const failures = [];
const remoteRequests = [];
const popups = [];
const expectedPopupOpeners = new WeakSet();
const reports = [];
const originalClause = "Show the warning beside the Publish button.";
const changedClause = "Show the warning inside the confirmation dialog, above the Publish button.";
const permission = "Editors can publish.";
const originalDraft = `${originalClause} ${permission}`;
const changedDraft = `${changedClause} ${permission}`;
const expectedEdits = new Map([
  [originalDraft, changedDraft],
  ["Show the warning beside the Save button. Editors can save.",
    "Show the warning inside the confirmation dialog, above the Save button. Editors can save."],
]);

async function downloadFrom(page, control) {
  const [download] = await Promise.all([page.waitForEvent("download"), page.locator(control).click()]);
  return download;
}

async function readDownload(page, control) {
  const download = await downloadFrom(page, control);
  return JSON.parse(await readFile(await download.path(), "utf8"));
}

async function observe(context) {
  context.setDefaultTimeout(5000);
  context.on("page", page => {
    page.on("pageerror", error => failures.push(error.message));
    page.on("popup", popup => {
      if (!expectedPopupOpeners.has(page)) popups.push(popup.url());
    });
  });
  await context.route("**/*", route => {
    const url = route.request().url();
    if (new URL(url).origin === origin) return route.continue();
    remoteRequests.push(url);
    return route.abort();
  });
}

async function assertSeparateTab(page, link, destination) {
  assert.equal(await link.getAttribute("target"), "_blank");
  assert.match(await link.getAttribute("rel"), /\bnoopener\b/);
  const parentUrl = page.url();
  expectedPopupOpeners.add(page);
  try {
    const [tab] = await Promise.all([page.context().waitForEvent("page"), link.click()]);
    await tab.waitForLoadState("domcontentloaded");
    assert.equal(tab.url(), destination);
    assert.equal(await tab.evaluate(() => window.opener === null), true);
    assert.equal(page.url(), parentUrl, "The editor stays open on its original URL");
    await tab.close();
  } finally {
    expectedPopupOpeners.delete(page);
  }
}

async function dragWarning(page, surface = page) {
  const warning = surface.locator("#warning");
  await warning.scrollIntoViewIfNeeded();
  const start = await warning.boundingBox();
  const dialog = await surface.locator("#dialog").boundingBox();
  assert.ok(start && dialog, "Warning and dialog must have visible pointer targets");
  await page.mouse.move(start.x + start.width / 2, start.y + start.height / 2);
  await page.mouse.down();
  await page.mouse.move(dialog.x + dialog.width / 2, dialog.y + dialog.height / 2, { steps: 8 });
  await page.mouse.up();
}

async function assertWarningPlacement(surface, inside) {
  const warning = await surface.locator("#warning rect").boundingBox();
  const dialog = await surface.locator("#dialog").boundingBox();
  assert.ok(warning && dialog, "The SVG shows the warning and its containing dialog");
  if (!inside) {
    assert.ok(warning.x + warning.width < dialog.x, "The warning is beside the dialog");
    return;
  }
  const button = await surface.locator("#action-label").boundingBox();
  assert.ok(button);
  assert.ok(warning.x > dialog.x && warning.x + warning.width < dialog.x + dialog.width &&
    warning.y > dialog.y && warning.y + warning.height < dialog.y + dialog.height,
  "The warning is inside the dialog");
  assert.ok(warning.y + warning.height < button.y, "The warning is above the named action");
}

async function preparePlacement(surface, { keyboard = false, action = run => run() } = {}) {
  const warning = surface.locator("#warning");
  const containment = surface.locator("#containment");
  const ordering = surface.locator("#ordering");
  const prepare = surface.locator("#prepare");
  await action(() => keyboard ? warning.press("Enter") : warning.click());
  await action(() => keyboard ? containment.press("i") : containment.selectOption("inside"));
  await action(() => keyboard ? ordering.press("a") : ordering.selectOption("above"));
  await action(() => keyboard ? prepare.press("Enter") : prepare.click());
}

async function checkLayout(page, fileName) {
  const bounds = await page.evaluate(() => ({ viewport: innerWidth, content: document.documentElement.scrollWidth }));
  assert.ok(bounds.content <= bounds.viewport, `Page overflows horizontally at ${bounds.viewport}px`);
  await page.screenshot({ path: resolve(evidence, fileName), fullPage: true });
  const draft = page.locator("#prompt-text");
  if (await draft.isVisible()) {
    const fullyVisible = await draft.evaluate(input => input.scrollHeight <= input.clientHeight);
    assert.ok(fullyVisible, `The sample draft should fit without scrolling at ${bounds.viewport}px`);
  }
}

async function openStudy(context, condition) {
  const study = await context.newPage();
  const assignment = condition === undefined ? "" : `?condition=${condition}`;
  await study.goto(`${origin}/prompt-canvas-study.html${assignment}`);
  assert.equal(await study.locator("#task").isVisible(), false);
  for (const [initial, expected] of expectedEdits) {
    for (const text of [initial, expected]) {
      assert.equal(await study.getByText(text, { exact: true }).filter({ visible: true }).count(), 0,
        "The study exposes neither starting nor final prompt before timing begins");
    }
  }
  await study.locator("#start").click();
  return study;
}

async function runStudyPair(context, { condition, order, variants, exerciseRetries = false, keyboardCanvas = false }) {
  const study = await openStudy(context);
  const scripted = [];
  for (const [index, route] of order.entries()) {
    let uiActions = 0;
    const act = async run => { await run(); uiActions++; };
    const surface = route === "direct" ? study : study.frameLocator("#canvasFrame");
    const source = surface.locator(route === "direct" ? "#directText" : "#prompt-text");
    const check = study.locator(route === "direct" ? "#checkDirect" : "#checkCanvas");
    await source.waitFor({ state: "visible" });
    const initial = await source.inputValue();
    const expected = expectedEdits.get(initial);
    assert.ok(expected, `The assigned ${route} prompt must be a known equivalent task: ${initial}`);
    assert.ok(initial.includes(`the ${variants[index]} button`));
    let attempts = 1;
    if (route === "direct") {
      if (exerciseRetries) {
        await act(() => source.fill(""));
        await act(() => check.click());
        await study.locator("#feedback[data-tone='error']").waitFor();
        assert.equal(await study.locator("#summaryCard").isVisible(), false, "An empty edit cannot complete the pair");
        attempts++;
      }
      await act(() => source.fill(expected));
    } else {
      assert.equal(await source.isEditable(), false, "The study's canvas arm must use the visual controls");
      assert.equal(await surface.locator("#add-scene").isVisible(), false);
      assert.equal(await surface.locator("#export").isVisible(), false);
      await act(() => keyboardCanvas ? surface.locator("#warning").press("Enter") : dragWarning(study, surface));
      assert.equal(await surface.locator("#containment").inputValue(), "inside");
      const prepare = surface.locator("#prepare");
      await act(() => keyboardCanvas ? prepare.press("Enter") : prepare.click());
      assert.equal(await source.inputValue(), initial, "The study's review leaves the draft unchanged");
      if (exerciseRetries) {
        await act(() => check.click());
        await study.locator("#feedback[data-tone='error']").waitFor();
        attempts++;
      }
      const apply = surface.locator("#apply");
      await act(() => keyboardCanvas ? apply.press("Enter") : apply.click());
      await assertWarningPlacement(surface, true);
    }
    assert.equal(await source.inputValue(), expected, `${route} must change the placement only`);
    await act(() => route === "canvas" && keyboardCanvas ? check.press("Enter") : check.click());
    scripted.push({ route, initial, verified: expected, uiActions, attempts });
  }

  assert.notEqual(scripted[0].initial, scripted[1].initial, "The two routes get equivalent variants instead of a memorized answer");
  await study.locator("#summaryCard").waitFor();
  assert.match(await study.locator("#progress").innerText(), /^2\s*\/\s*2$/);
  const result = await readDownload(study, "#download");
  assert.equal(result.condition, condition);
  assert.deepEqual(result.routes, order);
  assert.deepEqual(result.variants, variants);
  assert.deepEqual(result.results.map(route => route.route), order);
  assert.deepEqual(result.results.map(route => route.variant), variants);
  for (const [index, observation] of result.results.entries()) {
    assert.equal(observation.completed, true);
    assert.ok(Number.isFinite(observation.durationMs) && observation.durationMs > 0);
    assert.equal(observation.attempts, scripted[index].attempts);
    assert.equal(observation.incorrectAttempts, scripted[index].attempts - 1);
    if (observation.route === "canvas" && keyboardCanvas) {
      assert.equal(observation.pointerEvents, 0);
      assert.ok(observation.keyboardEvents >= 4, "Keyboard events from the scene and final check are recorded");
    } else {
      assert.ok(observation.pointerEvents > 0);
    }
  }
  await checkLayout(study, `study-${order[0]}-${variants[0]}-first.png`);
  reports.push({ provenance: "Chrome automation", actionUnit: "scripted UI actions including result checks", scripted, result });
  await study.close();
}

async function checkIncompletePair(context) {
  const study = await openStudy(context, 0);
  await study.locator("#checkDirect").click();
  await study.locator("#feedback[data-tone='error']").waitFor();
  await study.locator("#skipDirect").dblclick();
  const skipCanvas = study.locator("#skipCanvas");
  await skipCanvas.waitFor();
  assert.match(await study.locator("#progress").innerText(), /^0\s*\/\s*2$/);
  await skipCanvas.click();
  await study.locator("#summaryCard").waitFor();
  assert.match(await study.locator("#progress").innerText(), /^0\s*\/\s*2$/);
  const result = await readDownload(study, "#download");
  assert.deepEqual(result.results.map(({ route, completed, attempts }) => ({ route, completed, attempts })), [
    { route: "direct", completed: false, attempts: 1 },
    { route: "canvas", completed: false, attempts: 0 },
  ]);
  assert.equal(result.durationDifferenceCanvasMinusDirectMs, null, "Unfinished routes cannot qualify for a timing comparison");
  await writeFile(resolve(evidence, "scripted-unfinished-pair.json"), `${JSON.stringify({ provenance: "Chrome automation", result }, null, 2)}\n`);
  await study.close();
}

let browser;
try {
  browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined });
  const context = await browser.newContext({ viewport: { width: 900, height: 900 }, acceptDownloads: true });
  await observe(context);

  const canvas = await context.newPage();
  await canvas.goto(`${origin}/prompt-canvas.html`);
  const draft = canvas.locator("#prompt-text");
  const proposal = canvas.locator("#proposal");
  const apply = canvas.locator("#apply");
  const undo = canvas.locator("#undo");
  const viewLabel = canvas.locator("#view-label");
  assert.equal(await canvas.locator("svg").count(), 1, "The pilot starts with one SVG scene");
  assert.equal(await draft.isEditable(), true, "Direct prompt editing is available immediately");
  assert.equal(await draft.inputValue(), originalDraft);
  assert.equal(await proposal.isVisible(), false);
  const committedLabel = await viewLabel.textContent();
  await assertWarningPlacement(canvas, false);

  await dragWarning(canvas);
  assert.equal(await canvas.locator("#containment").inputValue(), "inside");
  await canvas.locator("#prepare").click();
  assert.equal(await proposal.isVisible(), true);
  assert.ok((await canvas.locator("#proposal-text").innerText()).includes(changedClause));
  assert.equal(await draft.inputValue(), originalDraft, "Preview must leave the editable draft untouched");
  assert.notEqual(await viewLabel.textContent(), committedLabel, "Unapplied geometry is identified as a preview");
  await assertWarningPlacement(canvas, true);
  await checkLayout(canvas, "canvas-wide-preview.png");
  const beforeApply = await readDownload(canvas, "#export");
  assert.equal(beforeApply.prompt, originalDraft, "Export during review keeps the unapplied draft");
  assert.equal(beforeApply.relation.containment, "outside", "Export during review keeps the committed placement");
  await apply.click();
  assert.equal(await draft.inputValue(), changedDraft, "Apply changes only the named placement sentence");
  assert.equal(await viewLabel.textContent(), committedLabel, "Applied geometry is identified as the current prompt");
  await undo.click();
  assert.equal(await draft.inputValue(), originalDraft, "Undo restores the original draft exactly");
  await assertWarningPlacement(canvas, false);

  await preparePlacement(canvas, { keyboard: true });
  const laterDraft = `${originalDraft}\nReviewers can read the dialog.`;
  await draft.fill(laterDraft);
  if (await apply.isEnabled()) await apply.click();
  assert.equal(await draft.inputValue(), laterDraft, "An earlier review cannot overwrite a later text edit");
  assert.ok(!await proposal.isVisible() || !await apply.isEnabled(), "An earlier review cannot remain applicable");

  await canvas.locator("#warning-info").press("Enter");
  const sourceLink = canvas.locator("#source-link");
  assert.equal(await sourceLink.isVisible(), true);
  const sourceUrl = new URL(await sourceLink.getAttribute("href"));
  assert.equal(sourceUrl.origin, "https://github.com");
  assert.match(sourceUrl.pathname, /\/blob\/[0-9a-f]{40}\/skills\/illustrated-authoring\/references\/annotation-contract\.md$/);
  assert.match(sourceUrl.hash, /^#L\d+-L\d+$/);
  const sourceRequest = url => url.origin === sourceUrl.origin && url.pathname === sourceUrl.pathname;
  const localSourceResponse = route => route.fulfill({ contentType: "text/html", body: "<p>Source destination intercepted for the offline browser check.</p>" });
  await context.route(sourceRequest, localSourceResponse);
  try {
    await assertSeparateTab(canvas, sourceLink, sourceUrl.href);
  } finally {
    await context.unroute(sourceRequest, localSourceResponse);
  }
  assert.equal(await draft.inputValue(), laterDraft, "Opening the source passage preserves the unsaved draft");
  await canvas.locator("#warning-info").press("Enter");
  await assertSeparateTab(canvas, canvas.locator("#study-link"), `${origin}/prompt-canvas-study.html`);
  assert.equal(await draft.inputValue(), laterDraft, "Opening the study preserves the unsaved draft");

  for (const unmatchedDraft of [permission, `Do not show the warning beside the Publish button. ${permission}`, `${originalDraft}\n${originalClause}`]) {
    await draft.fill(unmatchedDraft);
    await preparePlacement(canvas);
    assert.equal(await draft.inputValue(), unmatchedDraft);
    assert.ok(!await proposal.isVisible() || !await apply.isEnabled(), "Zero or multiple placement clauses offer no applicable change");
  }

  const literal = "<strong data-prompt-test>Keep these literal tags.</strong>";
  await draft.fill(`${originalDraft}\n${literal}`);
  await preparePlacement(canvas);
  assert.equal(await canvas.locator("[data-prompt-test]").count(), 0, "Markup-like prompt text stays passive in review");
  await apply.click();
  assert.equal(await draft.inputValue(), `${changedDraft}\n${literal}`);

  await draft.fill(originalDraft);
  await preparePlacement(canvas);
  await apply.click();
  const afterApply = `${changedDraft}\nReviewers can read the dialog.`;
  await draft.fill(afterApply);
  if (await undo.isEnabled()) await undo.click();
  assert.equal(await draft.inputValue(), afterApply, "Undo must preserve a later text edit");

  await canvas.locator("#add-scene").click();
  const tabs = canvas.locator("#scene-tabs button");
  assert.equal(await tabs.count(), 2);
  await tabs.nth(1).click();
  const peer = "Show the warning beside the Publish button. Reviewers can read the dialog.";
  await draft.fill(peer);
  await preparePlacement(canvas);
  await apply.click();
  const changedPeer = `${changedClause} Reviewers can read the dialog.`;
  assert.equal(await draft.inputValue(), changedPeer);
  const saved = await readDownload(canvas, "#export");
  assert.equal(saved.prompt, changedPeer, "Export captures the actual applied prompt");
  assert.equal(saved.relation.containment, "inside");
  assert.equal(saved.relation.ordering, "above");
  await tabs.nth(0).click();
  assert.equal(await draft.inputValue(), afterApply, "Applying in the second scene leaves the first scene intact");
  await tabs.nth(1).click();
  assert.equal(await draft.inputValue(), changedPeer);
  await draft.fill(peer);
  await preparePlacement(canvas);
  await apply.click();
  await undo.click();
  assert.equal(await draft.inputValue(), peer, "Undo is scoped to the edited scene");
  await checkLayout(canvas, "canvas-wide-two-scenes.png");

  const blockedSaveContext = await browser.newContext({ acceptDownloads: false });
  try {
    await observe(blockedSaveContext);
    const blockedSave = await blockedSaveContext.newPage();
    await blockedSave.goto(`${origin}/prompt-canvas.html`);
    await blockedSave.locator("#prompt-text").fill(afterApply);
    const download = await downloadFrom(blockedSave, "#export");
    assert.ok(await download.failure(), "Browser-suppressed export supplies no saved artifact");
    assert.equal(await blockedSave.locator("#prompt-text").inputValue(), afterApply, "A suppressed export leaves the draft intact");
  } finally {
    await blockedSaveContext.close();
  }

  const narrow = await context.newPage();
  await narrow.setViewportSize({ width: 390, height: 844 });
  await narrow.goto(`${origin}/prompt-canvas.html`);
  assert.equal(await narrow.locator("#prompt-text").isEditable(), true);
  await narrow.locator("#prompt-text").fill(changedDraft);
  await assertWarningPlacement(narrow, true);
  await narrow.locator("#prompt-text").fill(originalDraft);
  await preparePlacement(narrow, { keyboard: true });
  assert.equal(await narrow.locator("#proposal").isVisible(), true);
  await checkLayout(narrow, "canvas-narrow-preview.png");
  await narrow.locator("#apply").press("Enter");
  assert.equal(await narrow.locator("#prompt-text").inputValue(), changedDraft);

  await runStudyPair(context, { condition: 0, order: ["direct", "canvas"], variants: ["Publish", "Save"], exerciseRetries: true });
  await runStudyPair(context, { condition: 1, order: ["canvas", "direct"], variants: ["Save", "Publish"] });
  await runStudyPair(context, { condition: 2, order: ["direct", "canvas"], variants: ["Save", "Publish"] });
  await runStudyPair(context, { condition: 3, order: ["canvas", "direct"], variants: ["Publish", "Save"], keyboardCanvas: true });
  await checkIncompletePair(context);

  assert.deepEqual(failures, [], "Browser script errors");
  assert.deepEqual(remoteRequests, [], "Unexpected remote requests");
  assert.deepEqual(popups, [], "Unexpected popup or handoff");
  await writeFile(resolve(evidence, "scripted-study-results.json"), `${JSON.stringify(reports, null, 2)}\n`);
  for (const { scripted, result } of reports) {
    for (const [index, observation] of result.results.entries()) {
      console.log(`${result.routes[0]}-${result.variants[0]} first, ${observation.route} ${observation.variant}: ${scripted[index].uiActions} scripted UI actions, ${observation.durationMs} ms automated, ${observation.attempts} checks, ${observation.incorrectAttempts} incorrect`);
    }
  }
  console.log(`Prompt canvas browser checks passed. Evidence: ${evidence}`);
} finally {
  await browser?.close();
  await new Promise(resolve => server.close(resolve));
}
