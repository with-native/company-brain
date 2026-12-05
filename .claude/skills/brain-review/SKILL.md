---
name: brain-review
description: Weekly health report on the company brain. Reads the freshness check and the counts check, and lists pages with no owner, departments with no workflows, workflows with no processes, processes with no agent-shaped step, and pages that changed or disappeared since they were last ingested, so the graph is behind the files. Read-only: it reports and proposes, and changes nothing unless the person asks. Use once a week, before relying on the brain for something that matters, or when the user says "review the brain", "what is stale", "what needs re-verifying", "is the brain healthy". NOT for answering a question (brain-query) and NOT for writing a fix (brain-keeper).
---

# Brain review

Maturity: written against the checkers in `scripts/`. Not yet run end to end on a live company.

A brain is useful only while it is true. This skill reads it the way an auditor would and reports what is wrong, most serious first. It changes no page, no date and nothing in the graph.

Run every command from the repo root. Each check is independent: if one command fails to run, report that and go on to the next.

## Check 1. Freshness

```bash
node scripts/freshness.mjs
```

Each line starts with a state, then the page, then a note. Read them like this:

| Line | Meaning | Severity |
|---|---|---|
| `EXPIRED ... status: current` | `verified_on` plus `review_every` is in the past, and the page still claims to be current. Agents will use it as true | Highest. This is what makes the command exit 1 |
| `EXPIRED ... (reported, not failing)` | Past review, and honestly marked `stale` or `draft` | Lower. List it |

The last line gives the totals: pages checked, unfilled template pages skipped, and how many are expired and still marked current. Copy that line into the report.

## Check 2. Counts

```bash
node scripts/refresh-counts.mjs --check
```

Exit 0 means the numbers in the root files match the disk and `INDEX.md` mentions every skill, rule, hook and wiki page. On a failure, each problem is printed with its file. A wrong count is fixed by `node scripts/refresh-counts.mjs --write`. Anything else (a file on disk that `INDEX.md` does not mention, a path that points nowhere) needs a person to decide, so list each one.

Do not run `--write` during a review.

## Check 3. Pages with no owner

```bash
find company-wiki departments -name '*.md' \
  -not -name '_template.md' -not -path '*/_template/*' \
  -not -name 'guide.md' -not -name 'README.md' | sort | while read -r f; do
  o=$(awk '/^---[[:space:]]*$/ {n++; next} n==1 && /^owner:/ {sub(/^owner:[[:space:]]*/, ""); print; exit}' "$f")
  case "$o" in ""|"["*|"{{"*|TODO*) echo "NO OWNER  $f" ;; esac
done
```

A page with no owner has nobody to re-verify it. Also flag a page whose owner is a person `company-wiki/company/team.md` no longer lists, if you can tell.

## Check 4. Departments with no workflows, workflows with no processes

```bash
for d in departments/*/; do
  [ "$d" = "departments/_template/" ] && continue
  [ -f "${d}department.md" ] || echo "NO department.md  $d"
  n=$(find "${d}workflows" -mindepth 2 -maxdepth 2 -name workflow.md -not -path '*/_template/*' 2>/dev/null | wc -l | tr -d ' ')
  [ "$n" = 0 ] && echo "NO WORKFLOWS  $d"
done
find departments -mindepth 3 -maxdepth 3 -type d -path '*/workflows/*' -not -name '_template' -not -path 'departments/_template/*' | sort | while read -r w; do
  [ -f "$w/workflow.md" ] || echo "NO workflow.md  $w"
  n=$(find "$w/processes" -maxdepth 1 -name '*.md' -not -name '_template.md' 2>/dev/null | wc -l | tr -d ' ')
  [ "$n" = 0 ] && echo "NO PROCESSES  $w"
done
```

A department with no workflows is a name with nothing under it. A workflow with no processes is normal for a workflow that has not been mapped yet: list it as "not mapped yet", not as an error, when its `workflow.md` says `status: draft`.

## Check 5. Processes with no agent-shaped step

```bash
find departments -path '*/processes/*.md' -not -name '_template.md' -not -path '*/_template/*' | sort | while read -r f; do
  n=$(grep -c '^## Agent-shaped step' "$f")
  [ "$n" = 1 ] || echo "AGENT STEP SECTIONS: $n  $f"
  awk '/^## Agent-shaped step/ {on=1; next} /^## / {on=0} on' "$f" | grep -q -e '{{' -e 'TODO' && echo "AGENT STEP NOT FILLED  $f"
done
```

Every process page needs exactly one `## Agent-shaped step` section. Report:

- Zero sections: the process tells an agent what the work is and nothing about what it may do.
- More than one section.
- A section with unfilled fields. Read each flagged page and name the missing fields. A missing "Human approval point" is the most serious, so list those first.

A section that says in one line that no step suits an agent is complete. Do not flag it.

## Check 6. The graph is behind the files

```bash
scripts/brain ingest --dry-run
```

The dry run sends nothing. Read the plan:

| Line | Meaning for the review |
|---|---|
| `send (changed)` | The page changed after it was ingested. The graph still answers with the old version of these facts |
| `send (new)` | The page has never been ingested. The graph does not know it |
| `check (sent before, not confirmed)` | A past ingest did not finish for this page |
| `skip (not ready)` | The page cannot be ingested, with the reason. Usually an unfilled frontmatter field |

Then look for pages that were ingested and no longer exist. Their facts are still in the graph:

```bash
[ -f .brain/ingested.json ] && jq -r '.files | keys[]' .brain/ingested.json | while read -r p; do
  [ -f "$p" ] || echo "INGESTED, NOW MISSING  $p"
done
```

If `.brain/ingested.json` does not exist, nothing has been ingested on this machine. Say that. It is not an error on a fresh clone.

Check whether the engine is up, so the report can say if the graph is reachable at all:

```bash
scripts/brain status
```

Exit code 3 means it is not running. Report it and continue. The other checks do not need the engine.

## Also worth one line each

- Pages with `status: draft`: `grep -rln '^status: draft' company-wiki departments | grep -v _template`. For each, who has to confirm it.
- Raw items waiting: `git log --since="14 days ago" --name-only --pretty=format: -- raw/ | sort -u`. Files in `raw/` from the last two weeks that no page names in its `source` field are candidates for brain-keeper.
- Decision drafts: files under `decisions/` with `status: proposed`, and uncommitted files there (`git status --short decisions/`).

## The report

One report, most serious first. Leave out a section that has no findings, and say "No findings" if every check is clean.

```
Brain review, <today>

Summary: <N> expired and still current, <N> with no owner, <N> processes without an agent-shaped step, <N> pages the graph is behind on.

1. Expired and still marked current
   - <path>  owner <name>, verified <date>, review every <n>, <n> days overdue
2. The graph is behind the files
   - changed since ingest: <path>
   - never ingested: <path>
   - ingested, now missing: <path>
3. Structure
   - no owner: <path>
   - department with no workflows: <path>
   - process without an agent-shaped step: <path>
   - agent-shaped step with no approval point: <path>
4. Counts and catalog
   - <each problem the counts check printed>
5. Honest but open
   - expired and marked stale or draft: <path>
   - drafts waiting on <name>: <path>
   - raw items not yet processed: <path>
6. Engine: healthy / not reachable

Re-verify first: <the three pages that matter most, with their owners>
By owner: <name>: <their pages to re-verify>
```

Choose the three pages to re-verify first by this order: policies, then process pages whose agent-shaped step writes to a system, then everything else by how long overdue.

## What you may offer, and what you may not do

After the report, offer these and wait for a yes:

- Run `scripts/brain ingest` for pages that changed since ingest and are committed (hand over to brain-ingest).
- Run `node scripts/refresh-counts.mjs --write` for wrong counts.
- Set `status: stale` on a page that is expired, when its owner is not available to re-verify it. This is the honest state, and it is the only frontmatter change you may propose on your own.
- Prepare a branch with brain-keeper for a page a person has just re-verified in this session.

Do not do these, even when asked to "just make the check pass":

- Never move `verified_on` forward on a page nobody re-verified. The owner re-verifies the fact, then the date changes.
- Never set `status: current`.
- Never delete an episode or a fact from the graph to clean up a missing page, and never clear the graph. Removing facts is the person's call, and the safety guard asks for their approval. Report the missing pages and let them decide.
- Never edit a decision.
