# Catalog

<!-- THIS IS THE ONLY LIST IN THE REPO.
     CLAUDE.md explains how things are routed and never lists them, because a
     second list is a second thing to drift.

     OWNERSHIP. Every number on this page sits inside a counts anchor and is
     measured from disk by scripts/refresh-counts.mjs. Everything outside an
     anchor is yours: the categories, the one-line descriptions, the routing
     phrases, the ordering. The script never invents a category, and it fails
     when it finds a skill, rule, hook or wiki page on disk that this page does
     not mention.

     ADDING A NUMBER. Name the anchor or do not write the number. The literal
     syntax is at the bottom of this page, because an HTML comment cannot
     contain another one. -->

<!-- counts:roots -->5<!-- /counts:roots --> content roots holding
<!-- counts:departments -->0<!-- /counts:departments --> departments,
<!-- counts:wiki -->3<!-- /counts:wiki --> wiki pages and
<!-- counts:decisions -->0<!-- /counts:decisions --> decisions, worked by
<!-- counts:skills -->5<!-- /counts:skills --> skills under
<!-- counts:rules -->6<!-- /counts:rules --> rules and
<!-- counts:hooks -->2<!-- /counts:hooks --> hooks.

Run `node scripts/refresh-counts.mjs` to see which of those numbers a script owns
and which parts of this page it will never touch.

---

## Content roots

Five roots, and there is no sixth. When something has no obvious home it goes into
an existing bucket or into `raw/misc/`.

| Root | Holds | Graph group | Guide |
|---|---|---|---|
| `company-wiki/` | Facts true of the whole company, and policies | `company` | `company-wiki/guide.md` |
| `departments/` | One folder per department: workflows, processes, the agent-shaped step | the department slug, with `-` replaced by `_` | `departments/guide.md` |
| `decisions/` | The append-only decision log | `decisions` | `decisions/guide.md` |
| `raw/` | Transcripts, documents, exports and clippings, bucketed by shape | never ingested | `raw/guide.md` |
| `archive/` | Anything superseded but worth keeping | never ingested | `archive/guide.md` |

Beside the roots sits the machinery, which holds no knowledge: `engine/` (the graph
database and the MCP server), `scripts/` (the `brain` command and the checkers),
`tests/` and `.claude/` (skills, rules, hooks, settings). `MANIFEST.yaml` maps each
root to a ring, which says what an agent loads and when.

---

## Skills

<!-- counts:skills -->5<!-- /counts:skills --> skills, flat, one folder each.

Flat is not a style preference. The loader discovers skills at one directory depth
only, so a nested library quietly stops loading. See `.claude/skills-guide.md`
before adding one.

- **brain-setup** (`.claude/skills/brain-setup/SKILL.md`) - interviews you to set the brain up: fills in `CLAUDE.md`, the company pages and your first department, one question at a time. Routes on "set up the brain", "help me set this up", "add a department".
- **brain-ingest** (`.claude/skills/brain-ingest/SKILL.md`) - loads new and changed pages into the engine and reports what was added, changed or skipped. Routes on "ingest", "update the graph", "load these pages".
- **brain-query** (`.claude/skills/brain-query/SKILL.md`) - answers a question from the engine as a named role, with the source page and `verified_on` for every fact. Routes on "what do we know about", "ask the brain", "answer as finance".
- **brain-keeper** (`.claude/skills/brain-keeper/SKILL.md`) - writes new knowledge back: turns a change, a correction or a piece of raw input into a proposed page edit or decision on a branch for a person to approve. It never merges and never ingests. Routes on "record this", "we decided", "this page is wrong", "file this transcript".
- **brain-review** (`.claude/skills/brain-review/SKILL.md`) - reviews the brain for facts that are past review, unowned or contradicted, and lists what each owner needs to re-verify. Routes on "review the brain", "what is stale", "what needs re-verifying".

---

## Rules

<!-- counts:rules -->6<!-- /counts:rules --> rules in `.claude/rules/`.

A rule file carries a `paths:` glob in its frontmatter and loads only when the agent
touches a matching path, so it costs nothing when it is not loading.

- **repo-structure** (`.claude/rules/repo-structure.md`) - globs `**`. The five content roots and no sixth, the `_template` naming, graph groups that follow paths, where a scheduled check lives, and the flat skill library. The broad rule that the others override inside their own globs.
- **departments** (`.claude/rules/departments.md`) - globs `departments/**`. Department, workflow, process and the agent-shaped step, in that order. Fact frontmatter on every page, and slugs that the engine depends on.
- **wiki-knowledge** (`.claude/rules/wiki-knowledge.md`) - globs `company-wiki/**`. What graduates out of raw input into the wiki, the authoring bar, fact frontmatter, and no pages at the wiki root.
- **decisions** (`.claude/rules/decisions.md`) - globs `decisions/**`. Append-only: a committed decision is never edited or deleted, a new one supersedes it by name, and the page it affects is updated in the same change.
- **raw-input** (`.claude/rules/raw-input.md`) - globs `raw/**`. Bucket by the shape of the artifact, the misc landing zone, and never ingest raw material.
- **skill-development** (`.claude/rules/skill-development.md`) - globs `.claude/skills/**`. Flat layout only, the frontmatter router, files before graph, test on a real scenario before committing.

Write a rule only when you can name the consequence the filesystem does not reveal
on inspection. Both sides declare precedence: the broad rule names the narrow one,
and the narrow one states in its own body that it overrides the broad rule inside
its scope.

---

## Hooks

<!-- counts:hooks -->2<!-- /counts:hooks --> hooks, wired to lifecycle events in
`.claude/settings.json`. Full documentation in `.claude/hooks/setup-guide.md`.

- **safety-guard** (`.claude/hooks/safety-guard.sh`) - runs before every tool call, sorts the action by who is asking and how far the damage could reach, then allows it, warns, or holds it for approval. It also blocks any edit to a committed decision.
- **session-logger** (`.claude/hooks/session-logger.sh`) - appends every lifecycle event to a per-session log, which is what makes "did the guard fire" a question with an answer.

One more shell file sits in the folder and is not a hook. `.claude/hooks/safety-guard-test.sh`
fires test actions at the guard to prove its matrix. It is never wired to a lifecycle
event, and the refresher exempts it by exact path so the count above stays a count
of things that run.

---

## Company wiki

<!-- counts:wiki -->3<!-- /counts:wiki --> pages. Every page lives in a folder: a
page at the wiki root fails the check.

### Company (<!-- counts:wiki:company -->3<!-- /counts:wiki:company --> pages)

- `company-wiki/company/overview.md` - what the company does, who it serves, how it is organised, the words it uses.
- `company-wiki/company/team.md` - who leads what, who owns each department, who approves what.
- `company-wiki/company/systems.md` - which system holds which record, and which one wins when two disagree.

### Policies (<!-- counts:wiki:policies -->0<!-- /counts:wiki:policies --> pages)

Empty in a fresh clone. Copy `company-wiki/policies/_template.md` once per policy and
add a line here for each.

---

## Departments

<!-- counts:departments -->0<!-- /counts:departments --> departments in `departments/`.

Each department folder is `departments/<dept-slug>/department.md`, with
`workflows/<workflow-slug>/workflow.md` and `processes/<process-slug>.md` below it.
The refresher checks that every department has its `department.md`, that every
workflow has its `workflow.md`, and that slugs are lowercase letters, digits and
hyphens.

Departments, workflows and processes are deliberately not itemised on this page.
They change often, and each `department.md` already lists its own workflows. The
count is owned. The contents are not.

`departments/_template/` is the scaffolding to copy. It is not a department and is
not counted.

---

## Decisions

<!-- counts:decisions -->0<!-- /counts:decisions --> decisions in `decisions/`.

One file per decision, named by date, never rewritten. Not itemised here: the
folder sorted by name is the log. Copy `decisions/_template.md` to start one.

---

## Raw input and archive

- `raw/` - <!-- counts:raw-buckets -->5<!-- /counts:raw-buckets --> buckets, typed by the shape of the artifact and never by subject: `raw/transcripts/`, `raw/documents/`, `raw/data-exports/`, `raw/external-sources/`, and `raw/misc/` as the guaranteed landing zone.
- `archive/` - superseded material, moved and not deleted, because a delete is invisible and a move can be audited.

---

## Checks

- `scripts/refresh-counts.mjs` - owns every number on this page. `--check` fails on drift, on a file this page does not mention, and on a root file that cites a path that is not on disk.
- `scripts/freshness.mjs` - fails when a page is past its review date and still says `status: current`.
- `.github/workflows/` - <!-- counts:ci-workflows -->1<!-- /counts:ci-workflows --> workflow files run the checks on every pull request and every push to main.

`scripts/brain check` runs the first two and the safety guard test in one go.

---

## Orphans

Empty in the healthy state. Nobody maintains this section by hand: the orphan
report is the output of the refresher.

A skill, rule, hook or wiki page on disk that this page does not mention is an
orphan. The script reports it by path, names the headings above that it could be
filed under, and exits non-zero. It never picks the heading for you.

```
node scripts/refresh-counts.mjs --check
```

---

## How the numbers on this page stay true

`scripts/refresh-counts.mjs` measures every count above from disk and rewrites it
inside its anchor. An anchor is a matched pair of HTML comments named for what they
count, with the digit between them and the noun outside:

```markdown
<!-- counts:skills -->5<!-- /counts:skills --> skills
```

Two rules follow from the syntax. The noun stays outside, because the body between
the markers is replaced on every run. And an anchor never goes inside another HTML
comment, because comments do not nest.
