#!/usr/bin/env node
/**
 * refresh-counts.mjs - the counts refresher for this Company Brain.
 *
 * Zero dependencies and no install step. Uses nothing newer than the Node 18
 * standard library. Run it from anywhere: it resolves the repo root from its own
 * location and prints the root it resolved.
 *
 *   node scripts/refresh-counts.mjs            print what this script owns and what it does not
 *   node scripts/refresh-counts.mjs --write    measure disk, rewrite the numbers inside anchors
 *   node scripts/refresh-counts.mjs --check    read only, fail loudly and name every problem
 *
 *
 * WHY THIS EXISTS
 *
 * A number typed by hand into a context file is true on the day it is written and
 * wrong within a month, and nothing about it looks wrong in the meantime. Every
 * agent reading the file works from a confident wrong number, and people stop
 * opening a catalog that has been wrong once.
 *
 *
 * THE OWNERSHIP LINE
 *
 * COUNTS ARE MECHANICAL, so this script owns them and rewrites them silently.
 * CATEGORISATION IS JUDGMENT, so this script never performs it. When it finds a
 * file on disk that the catalog does not mention, it reports the orphan, names the
 * headings it could be filed under, and fails. A script that guessed a category
 * would file things wrong quietly, which is worse than a loud failure.
 *
 *
 * ANCHORS ARE THE OWNERSHIP CONTRACT
 *
 * This script rewrites a number by matching a named anchor, so the anchor is the
 * only thing that makes a number owned:
 *
 *     <!-- counts:skills -->5<!-- /counts:skills -->
 *
 * The rule for a new number is: name the anchor, or do not write the number.
 * The digit goes inside the anchor and the noun stays outside it, because the
 * anchor body is replaced wholesale on every run.
 *
 *
 * THE ANCHOR-COVERAGE SCAN
 *
 * The script scans the root context files for a bare digit in front of a noun it
 * owns, and fails when it finds one outside an anchor. The escape hatch is
 * explicit, never implicit:
 *
 *     <!-- counts:ignore -->3 rules<!-- /counts:ignore -->  (and say why, in the text)
 *
 *
 * TEMPLATES ARE NOT COUNTED
 *
 * Any folder named `_template` and any file named `_template.md` is scaffolding.
 * It is never counted, never needs a catalog entry, and is skipped by the
 * invariants below. The same rule holds in the freshness check and in ingest.
 *
 *
 * WHAT THIS SCRIPT STRUCTURALLY CANNOT CATCH
 *
 * - Spelled-out numbers. "five skills" evades the coverage scan. Write counts as
 *   digits, inside anchors.
 * - A wrong description, a wrong routing phrase or a miscategorised file.
 * - Numbers in files below the repo root. Only the root context files are scanned.
 * - Drift arriving through a path the review gate never sees. That is what a push
 *   trigger on the check in .github/workflows/ is for.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

// The five content roots. Counted so that a sixth root shows up as a changed
// number in a diff instead of a thing nobody noticed.
const CONTENT_ROOTS = ['company-wiki', 'departments', 'decisions', 'raw', 'archive'];

// The catalog. One file, so there is one list in the repo.
const CATALOG = 'INDEX.md';

// Scaffolding, by name. See TEMPLATES ARE NOT COUNTED above.
const TEMPLATE = '_template';
const isTemplatePath = (rel) =>
  rel.split('/').some((seg) => seg === TEMPLATE || seg === `${TEMPLATE}.md`);

// Named exemptions. Furniture, not content: none is counted as an item and none
// needs a catalog entry. Listed by exact path so every entry shows up in a diff.
//   <root>/guide.md                     every content root carries a guide describing itself
//   .claude/hooks/safety-guard-test.sh  the guard's own test harness. It sits beside the
//                                       hook on purpose and is never wired to an event
const EXEMPT = [
  'company-wiki/guide.md',
  'departments/guide.md',
  'decisions/guide.md',
  'raw/guide.md',
  'archive/guide.md',
  '.claude/hooks/safety-guard-test.sh',
];

// Paths cited in prose that are deliberately absent from a fresh clone.
//   .claude/safety-roster   gitignored. Who is trusted is a per-machine decision,
//                           so the example ships and the real file does not.
//   engine/.env             gitignored. It holds the API key; only the example ships.
const ABSENT_BY_DESIGN = ['.claude/safety-roster', 'engine/.env'];

// Root files left out of the path-integrity scan, by exact name.
//   THIRD_PARTY_NOTICES.md  cites paths inside the upstream projects it credits,
//                           which by design do not exist in this repo.
const PATH_SCAN_SKIP = ['THIRD_PARTY_NOTICES.md'];

// Nouns whose bare digits must live inside an anchor. Every entry is a phrase this
// script can measure from disk. One optional word is allowed between the digit and
// the noun, so "5 starter skills" is caught. Use counts:ignore for a false positive.
const OWNED_NOUNS = [
  [/\b\d+\s+(?:[a-z]+\s+)?skills?\b/gi, 'skills'],
  [/\b\d+\s+(?:[a-z]+\s+)?rules?\b/gi, 'rules'],
  [/\b\d+\s+(?:[a-z]+\s+)?hooks?\b/gi, 'hooks'],
  [/\b\d+\s+(?:[a-z]+\s+)?content\s+roots?\b/gi, 'roots'],
  [/\b\d+\s+(?:[a-z]+\s+)?departments?\b/gi, 'departments'],
  [/\b\d+\s+(?:[a-z]+\s+)?wiki\s+pages?\b/gi, 'wiki'],
  [/\b\d+\s+(?:[a-z]+\s+)?raw\s+buckets?\b/gi, 'raw-buckets'],
];

const ANCHOR_RE =
  /(<!--\s*counts:([a-z0-9][a-z0-9:_-]*)\s*-->)([\s\S]*?)(<!--\s*\/counts:\2\s*-->)/g;

const SLUG_RE = /^[a-z0-9][a-z0-9-]*$/;
const DECISION_RE = /^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*\.md$/;

// ---------------------------------------------------------------------------
// Disk readers. Every one of them returns an empty list for a path that does not
// exist yet, so the script runs on a half-built tree and counts what is there.
// ---------------------------------------------------------------------------

const abs = (rel) => path.join(ROOT, rel);
const exists = (rel) => fs.existsSync(abs(rel));
const isDir = (rel) => exists(rel) && fs.statSync(abs(rel)).isDirectory();

function entries(rel) {
  if (!isDir(rel)) return [];
  return fs
    .readdirSync(abs(rel), { withFileTypes: true })
    .filter((e) => !e.name.startsWith('.'))
    .sort((a, b) => a.name.localeCompare(b.name));
}

const subdirs = (rel) =>
  entries(rel).filter((e) => e.isDirectory() && e.name !== TEMPLATE).map((e) => e.name);

const filesIn = (rel, exts) =>
  entries(rel)
    .filter((e) => e.isFile() && exts.includes(path.extname(e.name)))
    .map((e) => `${rel}/${e.name}`);

function walk(rel, ext, out = []) {
  for (const e of entries(rel)) {
    const child = `${rel}/${e.name}`;
    if (e.isDirectory()) {
      if (e.name !== TEMPLATE) walk(child, ext, out);
    } else if (path.extname(e.name) === ext) out.push(child);
  }
  return out;
}

const counted = (paths) => paths.filter((p) => !EXEMPT.includes(p) && !isTemplatePath(p));

/**
 * Measure everything mechanical. Every key here becomes a valid anchor name, and
 * an anchor name that is not a key here is an orphan.
 */
function measure() {
  const skills = subdirs('.claude/skills').filter((n) => exists(`.claude/skills/${n}/SKILL.md`));
  const wikiFolders = subdirs('company-wiki');
  const departments = subdirs('departments');

  // Items that must each appear in the catalog. Departments, decisions and raw
  // input are deliberately not itemised: they turn over, and forcing a catalog
  // edit per decision is how a catalog stops being maintained.
  const items = {
    skills: skills.map((n) => `.claude/skills/${n}/SKILL.md`),
    rules: counted(filesIn('.claude/rules', ['.md'])),
    hooks: counted(filesIn('.claude/hooks', ['.sh'])),
    wiki: counted(walk('company-wiki', '.md')),
  };

  const decisions = counted(filesIn('decisions', ['.md']));

  const owned = {
    roots: {
      value: CONTENT_ROOTS.filter((r) => isDir(r)).length,
      source: `top-level roots present, of ${CONTENT_ROOTS.join(', ')}`,
    },
    skills: { value: items.skills.length, source: '.claude/skills/*/SKILL.md' },
    rules: { value: items.rules.length, source: '.claude/rules/*.md' },
    hooks: { value: items.hooks.length, source: '.claude/hooks/*.sh, minus the test harness' },
    departments: { value: departments.length, source: 'departments/*/, minus _template' },
    wiki: { value: items.wiki.length, source: 'company-wiki/**/*.md, minus guide.md and templates' },
    decisions: { value: decisions.length, source: 'decisions/*.md, minus guide.md and _template.md' },
    'raw-buckets': { value: subdirs('raw').length, source: 'raw/*/' },
    'ci-workflows': {
      value: filesIn('.github/workflows', ['.yml', '.yaml']).length,
      source: '.github/workflows/*.yml',
    },
  };

  for (const folder of wikiFolders) {
    owned[`wiki:${folder}`] = {
      value: counted(walk(`company-wiki/${folder}`, '.md')).length,
      source: `company-wiki/${folder}/**/*.md, minus templates`,
    };
  }

  return { owned, items, wikiFolders, departments, decisions };
}

// The root context files describe the repo, so they are the ones whose numbers
// have to be owned. Discovered, not listed, so a new root file is covered the day
// it lands.
const targetFiles = () =>
  entries('.')
    .filter((e) => e.isFile() && path.extname(e.name) === '.md')
    .map((e) => e.name);

// ---------------------------------------------------------------------------
// Anchors
// ---------------------------------------------------------------------------

const lineOf = (text, index) => text.slice(0, index).split('\n').length;

function readAnchors(text) {
  const found = [];
  ANCHOR_RE.lastIndex = 0;
  let m;
  while ((m = ANCHOR_RE.exec(text)) !== null) {
    found.push({ key: m[2], body: m[3], line: lineOf(text, m.index), at: m.index });
  }
  return found;
}

/**
 * Where every HTML comment in the file starts, paired left to right. HTML comments
 * do not nest: an anchor inside an explanatory comment block ends the block early
 * and the rest of the explanation renders as body text.
 */
function commentStarts(text) {
  const starts = new Set();
  let i = 0;
  while (i < text.length) {
    const open = text.indexOf('<!--', i);
    if (open === -1) break;
    starts.add(open);
    const close = text.indexOf('-->', open + 4);
    if (close === -1) break;
    i = close + 3;
  }
  return starts;
}

/** Blank out every anchored span so the coverage scan only sees unowned text. */
function maskAnchors(text) {
  ANCHOR_RE.lastIndex = 0;
  return text.replace(ANCHOR_RE, (full) => full.replace(/[^\n]/g, ' '));
}

/**
 * Blank out fenced code blocks, line count preserved. A fenced block is where the
 * examples live, so an example that points nowhere belongs inside a fence and is
 * exempt by construction.
 */
function stripFences(text) {
  let inFence = false;
  return text
    .split('\n')
    .map((line) => {
      if (/^\s*(```|~~~)/.test(line)) {
        inFence = !inFence;
        return '';
      }
      return inFence ? '' : line;
    })
    .join('\n');
}

// Every repo path a root file cites, minus the trailing punctuation of the
// sentence it sits in. A match that runs into `<`, `*`, `{` or `[` is a pattern
// such as departments/<dept-slug>/department.md, not a path, and is skipped.
const CITED_PATH_RE =
  /(?<![A-Za-z0-9_/-])(?:\.claude|\.github|company-wiki|departments|decisions|raw|archive|scripts|engine)\/[A-Za-z0-9._/-]+/g;

function citedPaths(text) {
  const out = new Set();
  const prose = stripFences(text);
  CITED_PATH_RE.lastIndex = 0;
  let m;
  while ((m = CITED_PATH_RE.exec(prose)) !== null) {
    const next = prose[m.index + m[0].length] || '';
    if ('<*{['.includes(next) && next !== '') continue;
    const p = m[0].replace(/[.,;:!?)]+$/, '');
    if (p.endsWith('/') || p.endsWith('-')) continue;
    out.add(p);
  }
  return out;
}

function rewriteAnchors(text, owned) {
  const changes = [];
  ANCHOR_RE.lastIndex = 0;
  const next = text.replace(ANCHOR_RE, (full, open, key, body, close, offset) => {
    if (key === 'ignore' || !(key in owned)) return full;
    const want = String(owned[key].value);
    if (body !== want) {
      changes.push({ key, from: body.trim() || '(empty)', to: want, line: lineOf(text, offset) });
    }
    return open + want + close;
  });
  return { next, changes };
}

// ---------------------------------------------------------------------------
// Problem classes
// ---------------------------------------------------------------------------

function collectProblems({ owned, items, wikiFolders, departments, decisions }, files) {
  const problems = [];
  const add = (kind, where, message, fix) => problems.push({ kind, where, message, fix });

  const citedEverywhere = new Set();

  for (const file of files) {
    const text = fs.readFileSync(abs(file), 'utf8');

    // A misspelled anchor is worse than a missing one: it looks owned in the
    // diff, and no run will ever rewrite it.
    const MALFORMED_RE = /<!--\s*\/?count:([a-z0-9][a-z0-9:_-]*)\s*-->/g;
    let bad;
    while ((bad = MALFORMED_RE.exec(text)) !== null) {
      add(
        'MALFORMED ANCHOR',
        `${file}:${lineOf(text, bad.index)}`,
        `${bad[0]} uses count: where this script matches counts: only.`,
        `Write it as <!-- counts:${bad[1]} -->N<!-- /counts:${bad[1]} -->.`,
      );
    }

    const starts = commentStarts(text);
    for (const a of readAnchors(text)) {
      if (!starts.has(a.at)) {
        add(
          'NESTED ANCHOR',
          `${file}:${a.line}`,
          `counts:${a.key} sits inside another HTML comment.`,
          'HTML comments do not nest, so the enclosing block ends at this anchor and everything after it renders as body text. Move the anchor out of the comment.',
        );
      }
      if (a.key === 'ignore') continue;

      if (!(a.key in owned)) {
        const gone = a.key.startsWith('wiki:') && !wikiFolders.includes(a.key.slice(5));
        add(
          'ORPHAN ANCHOR',
          `${file}:${a.line}`,
          `counts:${a.key} - this script does not know how to fill it.` +
            (gone ? ` company-wiki/${a.key.slice(5)}/ does not exist, so the folder was renamed or removed.` : ''),
          'Add the key to measure() so a script owns it, or delete the anchor.',
        );
        continue;
      }

      const want = String(owned[a.key].value);
      if (a.body !== want) {
        add(
          'STALE ANCHOR',
          `${file}:${a.line}`,
          `counts:${a.key} expected ${want}, found ${a.body.trim() || '(empty)'}`,
          'Run: node scripts/refresh-counts.mjs --write',
        );
      }
    }

    const masked = stripFences(maskAnchors(text));
    for (const [re, key] of OWNED_NOUNS) {
      re.lastIndex = 0;
      let m;
      while ((m = re.exec(masked)) !== null) {
        add(
          'UNANCHORED NUMBER',
          `${file}:${lineOf(masked, m.index)}`,
          `"${m[0].trim()}" is a count this script owns, sitting outside an anchor.`,
          `Wrap it: <!-- counts:${key} -->${owned[key].value}<!-- /counts:${key} -->` +
            '\n    Or, if it is not a count of anything on disk, mark it and say why:' +
            '\n    <!-- counts:ignore -->' + m[0].trim() + '<!-- /counts:ignore -->',
        );
      }
    }

    // Path integrity, over every root file. The file the runtime loads first is
    // the one where a broken pointer costs the most.
    for (const p of PATH_SCAN_SKIP.includes(file) ? [] : citedPaths(text)) {
      citedEverywhere.add(p);
      if (ABSENT_BY_DESIGN.includes(p) || exists(p)) continue;
      add(
        'DANGLING PATH',
        `${file}`,
        `cites ${p}, which does not exist on disk.`,
        'Restore the file, fix the path, or remove the claim. An example that points nowhere on purpose belongs inside a fenced code block.',
      );
    }
  }

  // Every rule on disk has to be named in a root file, because rules are
  // discovered by glob at load time and are invisible otherwise.
  for (const r of items.rules) {
    if (citedEverywhere.has(r)) continue;
    add(
      'UNCITED RULE',
      r,
      'is on disk and no root file names it.',
      `Add a row for it to the rule index in CLAUDE.md and a line in ${CATALOG}, with its paths: glob and what it narrows.`,
    );
  }

  // Catalog coverage. Mechanical membership only, never categorisation.
  if (exists(CATALOG)) {
    const catalog = fs.readFileSync(abs(CATALOG), 'utf8');
    const headings = (catalog.match(/^#{2,3}\s+(.+)$/gm) || [])
      .map((h) => h.replace(/^#+\s+/, '').replace(/<!--[\s\S]*?-->/g, '').replace(/\s+/g, ' ').trim())
      .map((h) => h.replace(/\s*\(\s*\d*\s*(pages?|skills?|rules?)?\s*\)\s*$/i, '').trim())
      .filter((h) => h && !/^orphan/i.test(h));

    for (const [group, paths] of Object.entries(items)) {
      for (const p of paths) {
        if (!catalog.includes(p)) {
          add(
            'ORPHAN ITEM',
            p,
            `exists on disk (${group}) and is absent from ${CATALOG}.`,
            `This script does not guess categories. File it under one of: ${headings.join(', ')}. Then re-run.`,
          );
        }
      }
    }
  }

  // Cheap invariants that each catch a whole class of decay.
  for (const f of counted(filesIn('company-wiki', ['.md']))) {
    add(
      'INVARIANT',
      f,
      'sits at the root of the company wiki.',
      'Every wiki page belongs in a folder. A file at the wiki root means the taxonomy has a hole.',
    );
  }

  for (const d of departments) {
    if (!SLUG_RE.test(d)) {
      add(
        'INVARIANT',
        `departments/${d}/`,
        'is not a valid department slug.',
        'Use lowercase a-z, 0-9 and "-" only. The engine derives the graph group from this name.',
      );
    }
    if (!exists(`departments/${d}/department.md`)) {
      add(
        'INVARIANT',
        `departments/${d}/`,
        `has no departments/${d}/department.md.`,
        'Every department folder carries its department.md. Copy it from departments/_template/.',
      );
    }
    for (const w of subdirs(`departments/${d}/workflows`)) {
      if (!SLUG_RE.test(w)) {
        add(
          'INVARIANT',
          `departments/${d}/workflows/${w}/`,
          'is not a valid workflow slug.',
          'Use lowercase a-z, 0-9 and "-" only.',
        );
      }
      if (!exists(`departments/${d}/workflows/${w}/workflow.md`)) {
        add(
          'INVARIANT',
          `departments/${d}/workflows/${w}/`,
          'has no workflow.md.',
          'Every workflow folder carries its workflow.md. Copy it from departments/_template/workflows/_template/.',
        );
      }
    }
  }

  for (const f of decisions) {
    if (!DECISION_RE.test(path.basename(f))) {
      add(
        'INVARIANT',
        f,
        'is not named YYYY-MM-DD-<slug>.md.',
        'Decisions are dated in the filename so the folder sorts as a log.',
      );
    }
  }

  return problems;
}

function report(problems) {
  const width = Math.max(...problems.map((p) => p.kind.length));
  const gutter = ' '.repeat(width);
  for (const p of problems) {
    console.log(`${p.kind.padEnd(width)}  ${p.where}`);
    console.log(`${gutter}  ${p.message}`);
    const fix = p.fix.split('\n');
    console.log(`${gutter}  -> ${fix[0]}`);
    for (const line of fix.slice(1)) console.log(`${gutter}     ${line.trim()}`);
    console.log('');
  }
}

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

const summary = (owned) =>
  [
    plural(owned.roots.value, 'content root', 'content roots'),
    plural(owned.skills.value, 'skill', 'skills'),
    plural(owned.rules.value, 'rule', 'rules'),
    plural(owned.hooks.value, 'hook', 'hooks'),
    plural(owned.departments.value, 'department', 'departments'),
    plural(owned.wiki.value, 'wiki page', 'wiki pages'),
    plural(owned.decisions.value, 'decision', 'decisions'),
  ].join(', ');

// ---------------------------------------------------------------------------
// Modes
// ---------------------------------------------------------------------------

function manifest(state, files) {
  const { owned } = state;
  console.log('counts refresher for this Company Brain');
  console.log(`repo root: ${ROOT}`);
  console.log('');
  console.log('OWNED - measured from disk, rewritten in place inside a named anchor');
  const keys = Object.keys(owned);
  const pad = Math.max(...keys.map((k) => k.length)) + 8;
  for (const k of keys) {
    console.log(
      `  ${`counts:${k}`.padEnd(pad)} ${String(owned[k].value).padStart(4)}   ${owned[k].source}`,
    );
  }
  console.log('');
  console.log(`  written into: ${files.join(', ')}`);
  console.log('  (every .md file at the repo root, discovered at runtime)');
  console.log('');
  console.log('NOT OWNED - this script will never write these, and never guesses at them');
  console.log('  - which category a file belongs under, in INDEX.md or anywhere else');
  console.log('  - the one-line description and routing phrases on a catalog entry');
  console.log('  - section headings, ordering, and every word outside an anchor');
  console.log('  - dates. verified_on belongs to scripts/freshness.mjs and to the page owner');
  console.log('  - the contents of departments/, decisions/ and raw/, which are counted');
  console.log('    and never itemised in the catalog');
  console.log('  - anything inside a _template folder or a _template.md file');
  console.log('');
  console.log('ALSO CHECKED, NEVER FIXED - reported and failed, because each one is a judgment call');
  console.log('  - ORPHAN ANCHOR      an anchor this script cannot fill');
  console.log('  - NESTED ANCHOR      an anchor inside another HTML comment, which breaks the page');
  console.log('  - MALFORMED ANCHOR   count: where the only form it matches is counts:');
  console.log('  - UNANCHORED NUMBER  a count it owns, written outside an anchor');
  console.log('  - ORPHAN ITEM        a skill, rule, hook or wiki page that INDEX.md does not mention');
  console.log('  - DANGLING PATH      any root file citing a path that is not on disk');
  console.log('  - UNCITED RULE       a rule on disk that no root file names');
  console.log('  - INVARIANT          a page at the wiki root, a department with no department.md,');
  console.log('                       a workflow with no workflow.md, a bad slug, an undated decision');
  console.log('');
  console.log('  node scripts/refresh-counts.mjs --write    rewrite the anchors');
  console.log('  node scripts/refresh-counts.mjs --check    read only, exits non-zero on any problem');
}

function main() {
  const args = process.argv.slice(2);
  const unknown = args.filter((a) => !['--write', '--check', '--help', '-h'].includes(a));
  if (unknown.length) {
    console.error(`refresh-counts: unknown argument ${unknown.join(' ')}`);
    console.error('Valid: --write, --check, or no arguments for the ownership manifest.');
    process.exit(2);
  }

  if (!exists(CATALOG) || !isDir('company-wiki')) {
    console.error(`refresh-counts: ${ROOT} does not look like a Company Brain repo.`);
    console.error(`Expected ${CATALOG} and a company-wiki/ directory beside scripts/.`);
    process.exit(2);
  }

  const state = measure();
  const files = targetFiles();

  if (args.includes('--help') || args.includes('-h') || args.length === 0) {
    manifest(state, files);
    return;
  }

  const check = args.includes('--check');

  if (!check) {
    let rewritten = 0;
    for (const file of files) {
      const text = fs.readFileSync(abs(file), 'utf8');
      const { next, changes } = rewriteAnchors(text, state.owned);
      if (next !== text) fs.writeFileSync(abs(file), next);
      for (const c of changes) {
        console.log(`${file}:${c.line}  counts:${c.key}  ${c.from} -> ${c.to}`);
        rewritten++;
      }
    }
    console.log(rewritten === 0 ? 'anchors already current, nothing rewritten.' : `${rewritten} anchor(s) rewritten.`);
    console.log('');
  }

  // Re-measured against what is on disk now, so --write reports the state it left
  // behind.
  const remaining = collectProblems(state, files);

  if (remaining.length === 0) {
    console.log(`counts are current (${summary(state.owned)})`);
    console.log(`every number in ${files.join(', ')} sits inside an anchor this script owns.`);
    return;
  }

  report(remaining);
  const noun = remaining.length === 1 ? 'problem' : 'problems';
  console.error(`FAIL: ${remaining.length} ${noun}. Counts are mechanical and get fixed by --write. Everything else above is a judgment call and needs a human.`);
  process.exit(1);
}

main();
