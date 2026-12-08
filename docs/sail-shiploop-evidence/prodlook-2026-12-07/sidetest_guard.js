// Preloaded (NODE_OPTIONS=--require <this file>) into every Node process the S1 scorer starts.
// The scorer runs everything inside `sandbox-exec` with a rule that refuses any bind of port 3000. Chrome's own
// process sandbox cannot start inside that sandbox, so a Chrome launched without `--no-sandbox` never renders a
// page. This preload adds `--no-sandbox` to a Chrome launch that lacks it, and keeps itself in the environment of
// any child that is given its own env. Each change is appended to $SIDETEST_GUARD_LOG. It changes nothing else.
'use strict';

const cp = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const LOG = process.env.SIDETEST_GUARD_LOG;
const SELF = `--require ${__filename}`;
const CHROME = /chrom(e|ium)/i;

function note(msg) {
  if (!LOG) return;
  try { fs.appendFileSync(LOG, `${process.pid} ${msg}\n`); } catch { /* the log is best effort */ }
}

function fixEnv(opts) {
  if (opts && typeof opts === 'object' && opts.env && typeof opts.env === 'object') {
    const cur = opts.env.NODE_OPTIONS || '';
    if (!cur.includes(SELF)) {
      opts = { ...opts, env: { ...opts.env, NODE_OPTIONS: `${cur} ${SELF}`.trim(),
        SIDETEST_GUARD_LOG: opts.env.SIDETEST_GUARD_LOG || LOG } };
    }
  }
  return opts;
}

function wrapFileForm(name) {
  const orig = cp[name];
  cp[name] = function (file, ...rest) {
    let args = Array.isArray(rest[0]) ? rest.shift() : [];
    if (typeof file === 'string' && CHROME.test(path.basename(file)) && !args.includes('--no-sandbox')) {
      args = ['--no-sandbox', ...args];
      note(`added --no-sandbox to ${name}(${path.basename(file)})`);
    }
    const i = rest.findIndex((a) => a && typeof a === 'object' && !Array.isArray(a));
    if (i >= 0) rest[i] = fixEnv(rest[i]);
    return orig.call(this, file, args, ...rest);
  };
}

for (const name of ['spawn', 'spawnSync', 'execFile', 'execFileSync']) wrapFileForm(name);

for (const name of ['exec', 'execSync', 'fork']) {
  const orig = cp[name];
  cp[name] = function (first, ...rest) {
    if (name !== 'fork' && typeof first === 'string' && CHROME.test(first) && !first.includes('--no-sandbox')) {
      note(`${name} of a Chrome command line left unchanged (no --no-sandbox): it may not render in the sandbox`);
    }
    const i = rest.findIndex((a) => a && typeof a === 'object' && !Array.isArray(a));
    if (i >= 0) rest[i] = fixEnv(rest[i]);
    return orig.call(this, first, ...rest);
  };
}

require('node:module').syncBuiltinESMExports();
