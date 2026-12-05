# CLAUDE.md - {{company_name}} Company Brain

<!-- SETUP MODE - INSTRUCTIONS FOR THE AGENT, NOT FOR THE READER

     While this file still contains {{placeholders}}, the brain is not set up.
     Do not wait for the user to fill them in by hand. Run the `brain-setup`
     skill, which interviews them: it asks one question at a time, detects
     what it can from the repo before asking, fills in this file and the pages
     in company-wiki/ and departments/, and reads each finished section back
     for a yes. Leave "TODO: fill in later" where they skip something, so the
     gap is visible. When setup is done, run `scripts/brain check`, then
     delete this comment block. -->

## 1. What this repo is

The company brain for **{{company_name}}**: the versioned knowledge that every agent reads before it acts, and writes back to when something changes. Markdown in git is the source of truth. A temporal knowledge graph (the engine) is built from it and answers questions with the source page and the date the fact was last verified.

- **Owner:** {{owner_name}} ({{owner_email}}) approves anything this file says needs approval.
- **What the company does:** `company-wiki/company/overview.md`. **Who decides what:** `company-wiki/company/team.md`.

## 2. Audience boundary

**Who reads this repo:** {{who_can_read}}

**Never written here, in any file, for any reason:**

- Credentials, tokens, keys or password hints. The one key the engine needs lives in `engine/.env`, which is gitignored, or in the environment (`OPENAI_API_KEY` or `ANTHROPIC_API_KEY`).
- Personal opinions about a named individual, or anyone's personal life.
- {{extra_boundary_item}}
- Anything you would not hand a new hire on their first day.

## 3. Structure

```
company-wiki/    facts true of the whole company: company/ and policies/
departments/     <dept-slug>/department.md
                   workflows/<workflow-slug>/workflow.md
                     processes/<process-slug>.md   numbered steps + the agent-shaped step
decisions/       YYYY-MM-DD-<slug>.md, append-only
raw/             unprocessed input, bucketed by shape. Never ingested.
archive/         superseded material. Never ingested.
engine/          FalkorDB + the Graphiti MCP server, in Docker
scripts/         the `brain` command, roles.yaml, the checkers
.claude/         skills (flat), rules (path-scoped), hooks, settings
```

- Five content roots. Do not create a sixth. Anything with no home goes to `raw/misc/`.
- Work top down: department, then workflow, then process, then the agent-shaped step (trigger, inputs, system written to, human approval point).
- A folder named `_template` or a file named `_template.md` is scaffolding. Copy it. Counts, freshness and ingest all skip it.
- `INDEX.md` is the only catalog. Read it before writing a new page or skill. `MANIFEST.yaml` says what loads when: this file always, wiki and department pages on demand, decisions and raw input only by search.

## 4. Fact rules

Every page in `company-wiki/` and `departments/` opens with:

```yaml
owner: <person or role>
source: <where this fact came from>
verified_on: YYYY-MM-DD
review_every: 90d        # <n>[dwmy]
status: current          # draft | current | stale
```

- A value starting with `[` or `{{` is unfilled. That page is skipped by the freshness check and by ingest.
- Changing what a page says means re-verifying it: update `verified_on` and `source` in the same edit.
- Cannot verify it? Set `status: stale`. Never bump the date to make the check pass.
- When you answer from a page or from the engine, give the source path and its `verified_on`. Say so plainly when a fact is `stale` or past review.

## 5. The engine

The MCP server is named `brain` (configured in `.mcp.json`, served at `http://localhost:8000/mcp/`). Its tools appear as `mcp__brain__search_memory_facts`, `mcp__brain__search_nodes`, `mcp__brain__get_episodes`, `mcp__brain__add_memory` and others. Run `scripts/brain doctor` for the live list.

| Command | What it does |
|---|---|
| `scripts/brain setup` | checks prerequisites, creates `engine/.env` from the example |
| `scripts/brain up` / `down` | starts or stops the engine |
| `scripts/brain status` / `doctor` | health in one line / every prerequisite and the live tool list |
| `scripts/brain ingest [--dry-run] [paths...]` | markdown to graph. Safe to re-run |
| `scripts/brain query "<question>" --as <role>` | facts with source path and `verified_on`, limited to the role's groups |
| `scripts/brain check` | counts, freshness and the safety guard test |
| `scripts/brain reset` | clears the graph. Asks first |

- **Graph groups come from the path.** `company-wiki/**` is `company`. `departments/<dept-slug>/**` is the slug with `-` replaced by `_`. `decisions/**` is `decisions`.
- **Roles limit reads.** `scripts/roles.yaml` maps each role to the groups it may read. Always pass the role you are answering for. Do not query across all groups to get around it.
- **Files first, then the graph.** Write knowledge to markdown, commit, then run `scripts/brain ingest`. A fact written only to the graph is lost on the next reset and has no owner.
- **The graph is temporal.** When a new fact contradicts an old one, the old one is kept and marked as no longer valid. Prefer the currently valid fact, and use the history to answer "what changed".
- If the engine is not reachable (exit code 3), say so and answer from the files. Do not guess.

## 6. Machine-written paths

| Path | Written by |
|---|---|
| Counts inside `<!-- counts:* -->` anchors in the root `.md` files | `scripts/refresh-counts.mjs --write` |
| `.brain/ingested.json` (gitignored) | `scripts/brain ingest` |
| `.claude/sessions/` (gitignored) | `.claude/hooks/session-logger.sh` |

Do not hand-edit these, and do not move a row's path without updating its writer in the same change.

## 7. Path-scoped rules

| Rule file | `paths:` glob | What it narrows |
|---|---|---|
| `.claude/rules/repo-structure.md` | `**` | the broad rule: five content roots, `_template` naming, graph groups follow paths, flat skills. |
| `.claude/rules/departments.md` | `departments/**` | top-down order, the agent-shaped step, fact frontmatter, slugs. |
| `.claude/rules/wiki-knowledge.md` | `company-wiki/**` | what graduates from raw input, the authoring bar, no pages at the wiki root. |
| `.claude/rules/decisions.md` | `decisions/**` | append-only, supersede and never rewrite. |
| `.claude/rules/raw-input.md` | `raw/**` | bucket by shape, the landing zone, never ingested. |
| `.claude/rules/skill-development.md` | `.claude/skills/**` | flat library, files before graph, test before commit. |

The narrow rule wins inside its glob and says so in its own body.

## 8. Safety guard

`.claude/hooks/safety-guard.sh` runs before every tool call. It sorts the action by blast radius (reversible and internal, destructive and internal, a change to a live system, or something that reaches a person outside the company) and by who is asking, read from `.claude/safety-roster`. Then it allows, warns, asks for confirmation, or requires a second person. Two things are blocked outright for agents: editing a decision that has been committed, and creating a two-person approval. The hook's own header is the authority on what is covered and what is not. `.claude/hooks/safety-guard-test.sh` proves the matrix by running it.

**When an action is denied:**

1. Stop. Do not retry with another tool, a raw API call or a rewritten command.
2. Tell the human in one line what the action does, to what, and whether it can be undone.
3. Get an explicit yes for this exact action. An earlier general go-ahead is not approval.
4. Complete the unblock step exactly as the deny message names it, and retry once. Still denied: emit the handoff packet in `AGENTS.md` and stop.

## 9. Connected systems

The full list, with which system is authoritative for which record, is `company-wiki/company/systems.md`. When two systems disagree, the one that page marks authoritative wins. If neither is marked, stop and ask. This repo ships with no connectors to your systems. Until one is added, an agent-shaped step is a description of the work, and any write to a live system is done by a person.

## 10. Working principles

- **Research before acting, and never ship a guess.** Find the real page or decision first. Flag what you could not verify, and say what you did not check.
- **Ask when the action cannot be undone, reaches someone outside the company, or spends money.** Test one before you run a hundred.
- **After two failed attempts at the same fix, stop and find the root cause.**

## 11. Keeping the brain true

- New company-wide fact: a page in `company-wiki/`. New department knowledge: under that department. Why something changed: a new file in `decisions/`. Unprocessed material: `raw/`, never straight into a page.
- After adding or removing a page, skill, rule or hook: update `INDEX.md`, then run `node scripts/refresh-counts.mjs --write`.
- After changing a page: commit, then `scripts/brain ingest`. Before you finish: `scripts/brain check`.

## 12. Do NOT

- **Do NOT edit or delete a decision.** Write a new one that supersedes it.
- **Do NOT set `status: current` or bump `verified_on` on a fact you did not verify.**
- **Do NOT ingest `raw/` or `archive/`,** and do not write a fact to the graph that is not in a markdown page.
- **Do NOT query as a role you are not answering for.**
- **Do NOT create a new top-level folder, nest the skill library, or write a count outside an anchor.**
- **Do NOT commit a secret.** Not in a page, a transcript, an export or a config file.
- **Do NOT expose the engine beyond localhost.** The MCP server has no authentication.
- **Do NOT work around a blocked action,** and never create a two-person approval yourself.
- **Do NOT send anything to a person outside the company without an explicit yes for that exact content.**
