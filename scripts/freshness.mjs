#!/usr/bin/env node
// freshness: reports facts that are past their review date.
//
//   node scripts/freshness.mjs [--root <dir>] [--today YYYY-MM-DD]
//
// Reads the fact frontmatter of every page in company-wiki/ and departments/
// and compares verified_on plus review_every against today.
//
// Exit codes:
//   0  nothing is both expired and marked `status: current`
//   1  at least one page is EXPIRED and still says `status: current`. That page
//      is telling every agent that reads it something nobody has checked.
//   2  usage error
//
// A page that is expired but marked `stale` or `draft` is reported and does not
// fail the check: it is already telling the truth about itself.
//
// Zero dependencies. Uses nothing newer than the Node 18 standard library.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const args = process.argv.slice(2);
let root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
let today = new Date();

for (let i = 0; i < args.length; i++) {
  if (args[i] === '--root' && args[i + 1]) root = path.resolve(args[++i]);
  else if (args[i] === '--today' && /^\d{4}-\d{2}-\d{2}$/.test(args[i + 1] || '')) {
    today = new Date(`${args[++i]}T00:00:00Z`);
  } else if (args[i] === '--help' || args[i] === '-h') {
    console.log('usage: node scripts/freshness.mjs [--root <dir>] [--today YYYY-MM-DD]');
    process.exit(0);
  } else {
    console.error(`freshness: unknown or incomplete argument ${args[i]}`);
    console.error('usage: node scripts/freshness.mjs [--root <dir>] [--today YYYY-MM-DD]');
    process.exit(2);
  }
}

// Only these two roots carry fact frontmatter. decisions/ is append-only and
// never expires; raw/ and archive/ are not facts; everything else is tooling.
const FACT_ROOTS = ['company-wiki', 'departments'];

// Belt and braces for --root pointed at an unusual tree: never descend into these.
const SKIP_DIRS = new Set([
  '_template', 'node_modules', '.git', '.venv', '.brain',
  'decisions', 'raw', 'archive', 'tests', 'docs', 'engine',
]);

// Folder furniture, not facts.
const SKIP_FILES = new Set(['guide.md', 'README.md', '_template.md']);

function walk(dir, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) {
      if (!SKIP_DIRS.has(e.name)) walk(p, out);
    } else if (e.name.endsWith('.md') && !SKIP_FILES.has(e.name)) {
      out.push(p);
    }
  }
  return out;
}

function frontmatter(text) {
  const m = text.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return null;
  const fm = {};
  for (const line of m[1].split(/\r?\n/)) {
    const kv = line.match(/^([A-Za-z_]\w*):\s*(.*?)\s*$/);
    if (!kv) continue;
    let value = kv[2].replace(/\s+#.*$/, '').trim();          // trailing comment
    value = value.replace(/^(['"])(.*)\1$/, '$2').trim();       // surrounding quotes
    fm[kv[1]] = value;
  }
  return fm;
}

// A value that starts with `[` or `{{` has not been filled in yet.
const isPlaceholder = (v) => /^(\[|\{\{)/.test(String(v || ''));

const DAYS = { d: 1, w: 7, m: 30, y: 365 };
function toDays(s) {
  const m = String(s || '').match(/^(\d+)([dwmy])$/);
  return m ? Number(m[1]) * DAYS[m[2]] : null;
}

const rows = [];
let failing = 0;
let checked = 0;
let unfilled = 0;

const files = FACT_ROOTS.flatMap((r) => walk(path.join(root, r))).sort();

for (const file of files) {
  const rel = path.relative(root, file).split(path.sep).join('/');
  const fm = frontmatter(fs.readFileSync(file, 'utf8'));

  if (!fm || !fm.verified_on) {
    rows.push(['NO DATE', rel, 'no verified_on in the frontmatter']);
    continue;
  }
  // A page still full of placeholders is not an expired fact.
  if (isPlaceholder(fm.verified_on)) {
    unfilled++;
    continue;
  }

  const verified = new Date(`${fm.verified_on}T00:00:00Z`);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(fm.verified_on) || Number.isNaN(verified.getTime())) {
    rows.push(['BAD DATE', rel, `verified_on is "${fm.verified_on}", expected YYYY-MM-DD`]);
    continue;
  }

  checked++;
  const status = isPlaceholder(fm.status) || !fm.status ? 'draft' : fm.status;
  const limit = toDays(fm.review_every) ?? 90;
  const age = Math.floor((today - verified) / 86400000);
  const expired = age > limit;

  if (expired && status === 'current') {
    rows.push(['EXPIRED', rel, `${age}d old, review_every ${limit}d, status: current`]);
    failing++;
  } else if (expired) {
    rows.push(['EXPIRED', rel, `${age}d old, review_every ${limit}d, status: ${status} (reported, not failing)`]);
  } else if (status === 'stale') {
    rows.push(['STALE', rel, `marked stale, ${age}d old`]);
  }
}

for (const [state, file, note] of rows) console.log(`${state.padEnd(9)} ${file}  ${note}`);
if (rows.length) console.log('');

console.log(
  `freshness: ${checked} page(s) checked, ${unfilled} unfilled template page(s) skipped, ` +
    `${failing} expired and still marked current`,
);
if (failing > 0) {
  console.error(
    'FAIL: re-verify each EXPIRED page and update verified_on, or set its status to stale.',
  );
}
process.exit(failing > 0 ? 1 : 0);
