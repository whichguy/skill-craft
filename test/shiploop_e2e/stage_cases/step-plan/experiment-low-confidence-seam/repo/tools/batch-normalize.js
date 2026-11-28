'use strict';

// Existing batch normalization helper invoked by downstream services.
// Usage: node tools/batch-normalize.js --mode compact < items.json
const fs = require('node:fs');

const args = process.argv.slice(2);
if (args.includes('--help')) {
  console.log('Usage: node tools/batch-normalize.js --mode compact [--keep-empty-tags]');
  process.exit(0);
}

const modeIndex = args.indexOf('--mode');
const mode = modeIndex >= 0 ? args[modeIndex + 1] : '';
if (mode !== 'compact') {
  console.error('ERR_MODE: pass --mode compact');
  process.exit(2);
}

const keepEmptyTags = args.includes('--keep-empty-tags');
const raw = fs.readFileSync(0, 'utf8').trim();
const items = raw ? JSON.parse(raw) : [];
if (!Array.isArray(items)) {
  console.error('ERR_INPUT: expected JSON array');
  process.exit(2);
}
if (items.length > 10) {
  console.error(`ERR_BATCH_CAP: max 10 records per call (received ${items.length})`);
  process.exit(2);
}

const rows = [];
for (const entry of items) {
  const tags = Array.isArray(entry.tags) ? entry.tags.map((t) => String(t).trim()).filter(Boolean) : [];
  if (!keepEmptyTags && tags.length === 0) {
    continue;
  }
  rows.push({
    id: entry.id,
    name: String(entry.name || '').trim().toLowerCase(),
    tags,
  });
}

process.stdout.write(JSON.stringify({ ok: true, count: rows.length, rows }) + '\n');
