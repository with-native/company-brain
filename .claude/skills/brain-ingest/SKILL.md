---
name: brain-ingest
description: Load new and changed markdown pages into the knowledge graph with scripts/brain ingest. Covers when to run it, the dry run first, how to read the plan and the summary, and what to do when the engine is down. Use after pages are committed or a pull request is merged, after a department folder is renamed, after scripts/brain reset, or when the user says "ingest", "update the graph", "load these pages". NOT for writing or changing pages (brain-keeper), and NOT for answering questions (brain-query).
---

# Brain ingest

Maturity: written against the `scripts/brain` command in this repo. Not yet run end to end on a live company.

Ingest sends each page in `company-wiki/`, `departments/` and `decisions/` to the engine as one episode. The engine reads the page and builds facts from it. The markdown in git stays the source of truth. The graph is a copy that can be rebuilt.

## When to run it

| Situation | Run ingest? |
|---|---|
| A page was added or changed and the change is committed on the main branch | Yes |
| A pull request from brain-keeper was merged | Yes |
| A department folder was renamed or a page moved between roots | Yes, after `scripts/roles.yaml` is updated |
| `scripts/brain reset` was run | Yes, to rebuild |
| Changes sit on a branch that a person has not approved yet | No. Wait for the approval |
| The material is in `raw/` or `archive/` | Never. Those roots are not ingested |

Ingest is safe to repeat. A page that has not changed since the last run is not sent again.

## Procedure

### 1. Check the engine

```bash
scripts/brain status
```

- `engine: healthy` and exit code 0: continue.
- Exit code 3: go to "When the engine is down".

### 2. Check what is committed

```bash
git status --short company-wiki departments decisions
```

If pages have uncommitted changes, tell the person. Ingest still works, but the graph then records those facts against the working copy and not against a commit. The normal order is commit, then ingest. Ask whether to continue.

### 3. Dry run first, always

```bash
scripts/brain ingest --dry-run
```

To limit the run to some pages, name files or folders:

```bash
scripts/brain ingest --dry-run departments/<dept-slug>
```

The dry run sends nothing and writes nothing. Read the plan:

| Line starts with | Meaning |
|---|---|
| `send (new)` | The page has never been sent. It will be sent |
| `send (changed)` | The page changed since it was last sent. It will be sent again as a new episode, so the graph records the change in time |
| `check (sent before, not confirmed)` | A previous run sent it but did not see the engine finish. This run checks, and sends again only if needed |
| `skip (unchanged)` | Nothing to do |
| `skip (not ready)` | The page will not be sent. The reason is in brackets, most often an unfilled placeholder in the frontmatter |

Each send line also shows the graph group the page goes to and the date the fact is recorded against. Check the group: `company-wiki/` goes to `company`, `decisions/` to `decisions`, and `departments/<dept-slug>/` to the slug with `-` replaced by `_`.

The last plan line is the total: `N to send, N to check, N unchanged, N not ready`.

### 4. Tell the person before you send

Say how many pages will be sent, that each one uses their model key, and that the engine can take a minute or more per page. If the number is far higher than the change they made, stop and find out why before sending. A reset, a renamed department or a deleted `.brain/` folder all make every page look new.

If any page is "not ready", list each one with its reason. Do not fill placeholders yourself to make a page ready.

### 5. Run it

```bash
scripts/brain ingest
```

The command prints `sent <path>` for each page, waits for the engine, then prints the summary:

```
Done: N sent, N processed, N unchanged, N not ready.
```

| Result | Meaning | What to do |
|---|---|---|
| Exit 0, sent equals processed | Everything is in the graph | Go to step 6 |
| Exit 1, "Not confirmed before the timeout" with a list of paths | The engine has the pages but had not finished them in time | Wait a few minutes and run `scripts/brain ingest` again. It checks those pages and does not send them twice |
| Exit 1 again for the same paths | The engine is failing on them | Show the person the paths and this command: `docker compose -f engine/docker-compose.yml logs brain-mcp` |
| Exit 2 | The command was called wrongly | Run `scripts/brain help` |
| Exit 3 | The engine went away | Go to "When the engine is down" |

For a large first load, `scripts/brain ingest --no-wait` sends everything and returns. The next plain `scripts/brain ingest` confirms what was processed.

### 6. Spot check

Pick one fact from a page that was just sent and ask for it as a role that may read that group:

```bash
scripts/brain query "<a question that page answers>" --as <role>
```

The answer should name the page under `source:` with its `verified_on`. If it does not, say so in your report.

## When the engine is down

Exit code 3 means the engine is not reachable. Do not retry in a loop and do not look for another way to write to the graph.

1. Run `scripts/brain doctor` and read which check fails.
2. Report the failing check to the person with the fix:
   - Docker is not running: they start Docker, then run `scripts/brain up`.
   - `engine/.env` is missing or has no key: they run `scripts/brain setup`, put their key in `engine/.env` themselves, then run `scripts/brain up`.
   - The engine did not become healthy: `docker compose -f engine/docker-compose.yml logs` shows why.
3. You may run `scripts/brain up` yourself if the person asks you to. Never read, print or write `engine/.env`.
4. Tell the person that nothing is lost. The pages are in git, and ingest picks up where it stopped once the engine is back.

## What to show the person

- The total line of the plan, and the `Done:` line.
- Every page that was not ready, with its reason.
- Every page not confirmed, and when you will check again.
- The spot check question and whether the answer cited the right page.

## Never

- Never ingest before the dry run.
- Never pass a path under `raw/` or `archive/`.
- Never ingest a branch that is waiting for a person's approval.
- Never use `mcp__brain__add_memory` to push a page by hand when ingest fails. A fact written only to the graph has no page, no owner and no review date.
- Never run `scripts/brain reset`, `scripts/brain down -v` or `mcp__brain__clear_graph` to "start clean" unless the person asked for exactly that. The safety guard will stop and ask for approval. Do not work around it.
