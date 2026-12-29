// Build-time only. Each host adapter supplies its own complete browser entry.
import { execFileSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const sdk = "@modelcontextprotocol/ext-apps";
const version = "2.2.0";
const root = fileURLToPath(new URL("../", import.meta.url));

export function buildBridge(skill, name, entrySource) {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), name + "-bridge-"));
  const assets = path.join(root, "skills", skill, "assets");
  const stem = name + "-ext-apps-bridge";
  const filename = stem + ".min.js";
  try {
    const options = { cwd: temp, stdio: "inherit" };
    execFileSync("npm", ["init", "-y"], { cwd: temp, stdio: "ignore" });
    execFileSync("npm", ["install", sdk + "@" + version, "--no-audit", "--no-fund"], options);
    const entry = path.join(temp, "entry.js");
    const bundle = path.join(temp, "bridge.min.js");
    fs.writeFileSync(entry, entrySource);
    execFileSync("bun", ["build", entry, "--bundle", "--minify", "--target=browser", "--format=iife", "--outfile", bundle], options);
    const code = fs.readFileSync(bundle, "utf8");
    new vm.Script(code, { filename });
    if (/<\/script|<!--/i.test(code)) throw new Error("bundled bridge contains unsafe HTML/script terminator");
    const bytes = Buffer.byteLength(code);
    const sha256 = crypto.createHash("sha256").update(code).digest("hex");
    fs.mkdirSync(assets, { recursive: true });
    fs.writeFileSync(path.join(assets, filename), code);
    fs.writeFileSync(path.join(assets, stem + ".meta.json"), JSON.stringify({ package: sdk, version, bytes, sha256 }, null, 2) + "\n");
    console.log(`wrote ${path.relative(root, path.join(assets, filename))} (${bytes} bytes, sha256=${sha256})`);
  } finally {
    fs.rmSync(temp, { recursive: true, force: true });
  }
}
