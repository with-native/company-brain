---
name: brain-keeper
description: Turn a new item in raw/ (a meeting transcript, a document, an export) or a stated change into reviewed knowledge. Extracts what changed, proposes edits to company-wiki/ and departments/ pages and a new decisions/ entry on a new git branch, updates frontmatter (source is the raw path, verified_on is today), runs scripts/brain check, and opens a pull request when a remote and gh exist, otherwise leaves the branch and a summary. Use when the user says "file this transcript", "process raw/", "record this", "we decided", "this page is wrong". It never merges, never edits a recorded decision, and never ingests before a person approves. NOT for first-time setup (brain-setup) and NOT for loading approved pages into the graph (brain-ingest).
---

# Brain keeper

Maturity: written against the rules and templates in this repo. Not yet run end to end on a live company.

You read one piece of raw input and prepare a change for a person to review. You are the drafter. A person approves, a person merges, and only after that does anything reach the graph.

## Hard limits

1. You never merge, and you never push to the main branch.
2. You never edit, move or delete a recorded decision. The safety guard blocks it. If a decision changed, you write a new one that names the old one in `supersedes`.
3. You never run `scripts/brain ingest` and never call a write tool on the `brain` MCP server. Ingest happens after a person has approved and merged.
4. You never copy raw text into a page wholesale. You write the fact and name the raw file as its source.
5. You never write a credential or anything the audience boundary in `CLAUDE.md` section 2 forbids. If the raw item contains one, stop and tell the person before you do anything else.

## Procedure

### 1. Pick the item

- The person named a file: use it.
- They did not: list what is new and ask which one.

```bash
git status --short raw/
git log --since="14 days ago" --name-only --pretty=format: -- raw/ | sort -u
```

Work on one item per run. One item, one branch, one pull request.

If the person stated a change in the chat and there is no file, save their words first as `raw/misc/<today>-<slug>.md`, with a first line that says who said it and when. That file is the source.

### 2. Read it and check it

Read the whole item. Before extracting anything:

- It contains a password, a key or a token: stop. Tell the person which file and that it must be removed and the secret rotated. Do not continue.
- It contains something the audience boundary forbids: stop and ask how to proceed.
- It is in the wrong bucket (for example an export sitting in `transcripts/`): note it in your summary. Do not move it in this run.

### 3. Extract what changed

Make a list. For each entry, record four things: the statement, who said or wrote it, where in the raw item it appears, and its type.

| Type | Test | Where it goes |
|---|---|---|
| Fact | True of the company now: a rule, a number, an owner, a system, a step | The page that owns that topic in `company-wiki/` or `departments/` |
| Decision | A choice was made, with a reason | A new file in `decisions/`, plus the page the decision changes |
| Process change | A step, trigger, approval point or system in a workflow changed | The process or workflow page under `departments/` |
| Open question | Raised and not settled | Your summary only. Not a page |
| Action item | Someone will do something | Your summary only. Not a page |

Leave out opinions, small talk and anything said about a named person's character or private life.

### 4. Find the page each entry belongs to

For each fact and process change, find the page that already covers it:

```bash
grep -rn -i "<key term>" company-wiki departments --include="*.md"
```

- A page covers it and says the same: nothing to do. Note "already recorded".
- A page covers it and says something different: this is an edit. Keep the old wording in mind for the summary.
- No page covers it: propose a new page from the nearest `_template`, in the folder the rules allow. Work top down in `departments/`: no process without its workflow, no workflow without its department. If the department does not exist, do not create it here. Put the entry in the summary and suggest brain-setup.
- Two pages cover it and disagree: do not choose. Put both in the summary as a conflict for the owners.

### 5. Show the plan and wait

Before you change any file, show the person:

```
Source: raw/<bucket>/<file>

Proposed changes
1. EDIT  <path>: "<old wording>" becomes "<new wording>"  (said by <who>)
2. NEW   <path>: <one line on what the page will hold>
3. NEW   decisions/<today>-<slug>.md: <the decision in one sentence>  (decided by <who>)

Not turned into pages
- Open question: <...>
- Action item: <...>
- Conflict: <path A> and <path B> disagree about <...>
```

Ask: "Shall I prepare this on a branch?" Do not continue without a yes. If the person removes or corrects an entry, update the plan and show it again.

### 6. Make the branch

```bash
git status --short
```

If there are uncommitted changes that are not yours, stop and ask. Do not stash or discard another person's work.

```bash
git checkout -b keeper/<today>-<slug>
```

`<today>` is the date as YYYY-MM-DD. `<slug>` is two to four words from the item, lowercase with `-`.

### 7. Write the page edits

For each edited or new page in `company-wiki/` and `departments/`:

1. Change only what the raw item supports. Leave the rest of the page as it is.
2. Update the frontmatter in the same edit:

```yaml
source: raw/<bucket>/<file>
verified_on: <today, YYYY-MM-DD>
```

3. Leave `owner` and `review_every` as they are on an existing page. On a new page, set `owner` to the person the raw item names as responsible, or ask.
4. Set `status: draft` unless the page's owner is the person in this session and they confirmed the new wording. Do not set `current` on someone's behalf.
5. If a page had another `source` before, do not lose it: when the old source still supports the unchanged parts of the page, write both, for example `source: raw/transcripts/<new file>; earlier: <old source>`.
6. If the edit follows from a decision, add a line on the page that links to the decision file.

For a process page, keep exactly one `## Agent-shaped step` section. If the change moves the approval point or the system written to, say so first in your summary.

### 8. Write the decision draft

Only if the item contains a decision. Copy the template:

```bash
cp decisions/_template.md decisions/<decision date>-<slug>.md
```

- The date in the filename and the header is the day the decision was made, taken from the raw item, not the day you file it.
- `decided_by` is the person or group who made it, as the raw item states. If the item does not say who decided, write `TODO: confirm who decided` and say so in the summary.
- `status: proposed`.
- `supersedes` names the earlier decision file if this one replaces it. Find candidates with `grep -rn -i "<key term>" decisions/`. Do not touch the earlier file.
- Context: what was known at the time, from the raw item. Decision: one sentence. Alternatives rejected: only those the item mentions. Consequences: the pages you changed in step 7.
- The title states the decision, not the topic.

Show the person the full text of the decision draft and ask: "Does this state the decision correctly, and can <decided_by> confirm it?"

- Confirmed in this session by the person who decided, or by someone who speaks for them: set `status: accepted`. The decision goes into the commit in step 10.
- Not confirmed: leave `status: proposed` and leave the file OUT of the commit. It stays in the working folder as a draft. Name who must confirm it in the summary.

The reason: once a decision file is committed it is a record. Neither you nor any other agent can change it afterwards, so the wording must be confirmed before the commit.

### 9. Check

```bash
node scripts/refresh-counts.mjs --write
scripts/brain check
```

`scripts/brain check` must end with "All checks passed." If the counts check reports a new page that `INDEX.md` does not mention, add its line to `INDEX.md` and run both again. If the freshness check fails on a page you did not touch, do not fix it by changing a date. Report it.

Fix what your own changes broke. If you cannot make the check pass, stop, leave the branch as it is, and report the output.

### 10. Commit

Stage only the files in the approved plan. Never use `git add -A`.

```bash
git add <each page you edited or created> INDEX.md
git add decisions/<file>        # only if it was confirmed in step 8
git add raw/<bucket>/<file>     # only if the raw item is not committed yet
git commit -m "keeper: <what changed, in plain words> (source: raw/<bucket>/<file>)"
```

### 11. Open the pull request, or leave the branch

```bash
git remote -v
command -v gh && gh auth status
```

**A remote exists and `gh` is installed and signed in:**

```bash
git push -u origin keeper/<today>-<slug>
gh pr create --title "keeper: <what changed>" --body "<the summary from step 12>"
```

If a decision draft was left out of the commit, add `--draft` and say why in the body.

**No remote, or no `gh`, or `gh` is not signed in:** do not push anywhere else. Leave the branch and give the person the summary and these lines:

```
Branch: keeper/<today>-<slug>
Review it with: git diff main...keeper/<today>-<slug>
```

Use the repo's default branch name in place of `main` if it differs (`git symbolic-ref --short refs/remotes/origin/HEAD` or `git branch --list main master`).

Stay on the keeper branch if an unconfirmed decision draft is in the working folder, and say so. Otherwise ask whether to switch back to the default branch.

### 12. The summary

Show this to the person, and use it as the pull request body:

```
Source: raw/<bucket>/<file>

Changed
- <path>: <old> becomes <new>
- <path>: new page, <what it holds>
- decisions/<file>: <decision in one sentence>, decided by <who>, status accepted

Waiting on a person
- decisions/<file> is a draft in the working folder, not committed. <who> must confirm it.
- <path> is status: draft. <owner> must confirm it.

Not turned into pages
- Open questions, action items, conflicts

Checks: scripts/brain check passed
After merge: run scripts/brain ingest (say "ingest")
```

Then stop. Do not merge, and do not ingest.

## If the guard blocks you

- "decisions are append-only": you tried to change a recorded decision. Do not look for another way. Write a new decision that supersedes it, or tell the person the record needs a correction by hand.
- Any other block: tell the person what the action does and follow the message. See `CLAUDE.md` section 8.

## Never

- Never merge, never push to the default branch, never force push.
- Never edit, move or delete a file under `decisions/` that is already committed.
- Never run `scripts/brain ingest`, `mcp__brain__add_memory` or `mcp__brain__add_triplet` from this skill.
- Never set `status: current`, and never bump `verified_on` on a page whose content you did not change.
- Never move or delete the raw item. It stays where it is as the source.
- Never process two raw items in one branch.
