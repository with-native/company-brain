# The safety layer

Two hooks, a test, and the settings file that wires them in. The safety guard is the one that matters. It runs before every tool call and decides, from who is acting and what the action can damage, whether the action goes through, goes through with a warning, or stops until a person says yes.

It matters most when permission prompts are switched off or an agent runs unattended. In those cases the guard is the only thing between the model and the action.

| File | What it does | Wired to |
|---|---|---|
| `safety-guard.sh` | The gate. Also prints the policy at session start and clears approvals at session end | PreToolUse, SessionStart, SessionEnd |
| `safety-guard-test.sh` | Fires payloads at the gate and checks every outcome | run by hand, by `scripts/brain check`, and in CI |
| `session-logger.sh` | Writes every event to `.claude/sessions/<session_id>.jsonl` | UserPromptSubmit, PreToolUse, PostToolUse, PostToolUseFailure, Stop, PreCompact, SessionEnd |
| `../settings.json` | Wires the hooks to the events | config |
| `../safety-roster.example` | Template for the tier roster | copied to `../safety-roster` |

## Set it up

```bash
# 1. The gate needs jq. Without it the gate blocks everything, on purpose.
brew install jq          # or: sudo apt install jq

# 2. Create your roster. `scripts/brain setup` does this copy for you.
cp .claude/safety-roster.example .claude/safety-roster

# 3. Open .claude/safety-roster in your own editor.
#    Put your git email under owner:  (check it with: git config user.email)

# 4. Prove the gate works on this machine.
bash .claude/hooks/safety-guard-test.sh
```

Step 3 is done by a person. The guard treats the roster as part of the gate, so an agent that tries to edit it is stopped until someone approves.

Until the roster names you, you are on the team tier and every guarded action asks for confirmation. The session start banner tells you which identity and tier the guard resolved.

Two details in `settings.json` look like formatting and are not:

- Each hook is called as `bash "$CLAUDE_PROJECT_DIR/.claude/hooks/<name>.sh"`. The quotes keep the call working when the repo path has a space in it.
- The call goes through `bash`, so a copy of the script that lost its executable bit still runs. A hook that fails to start does not block anything, which would leave the gate off with no message.

The real roster and the session logs are gitignored. Who is trusted is a decision for one machine, and the session logs hold prompts and tool inputs.

## The model

Two questions: how much is the acting identity trusted, and how much damage can the action do.

### Operation classes

| Class | Meaning | Examples |
|---|---|---|
| Reversible internal | Internal, small, easily undone | Editing a page, a routine write to the graph, a chat post, a draft |
| Destructive internal | Deletes or bulk-changes internal records | Clearing the graph, deleting an episode, a force push, a recursive delete |
| Production mutation | Changes a running system other people depend on | Live SQL, a deploy, a live automation, a change to the gate's own files |
| Irreversible outward | Reaches a person outside the company, or moves money | Sending mail, publishing, an invoice, a refund |

Class an action by its consequence, not by how technical it feels.

### Identity tiers

The identity is the git committer email, lowercased, matched against the roster.

| Tier | Who |
|---|---|
| owner | Carries the consequences |
| trusted | Works in the brain daily and is accountable for it |
| team | Everyone else, including every address the roster does not list |
| unresolved | No git email at all. Treated as the strictest tier |

### The matrix

| | Reversible internal | Destructive internal | Production mutation | Irreversible outward |
|---|---|---|---|---|
| owner | allow | allow, with a warning | confirm | confirm |
| trusted | allow | confirm | confirm | confirm |
| team | allow | confirm | two-person | two-person |
| unresolved | allow | confirm | two-person | two-person |

The owner warning cell is deliberate. A gate that blocks its own author on every destructive command gets switched off, and then it protects nobody.

- **Confirm** means the agent tells you what it is about to do, you say yes, and the agent creates a one-time approval file for that exact payload.
- **Two-person** means an owner creates the approval file in their own terminal. The agent is blocked from creating it.

## The knowledge graph tools

The MCP server is registered as `brain`, so its tools appear as `mcp__brain__<tool>`.

| Tool | Class | owner | trusted | team | unresolved |
|---|---|---|---|---|---|
| `search_memory_facts`, `search_nodes`, `get_episodes`, `get_status` | read | allow | allow | allow | allow |
| `add_memory`, `add_triplet`, `summarize_saga` | reversible internal | allow | allow | allow | allow |
| `delete_episode`, `delete_entity_edge` | destructive internal | warn | confirm | confirm | confirm |
| `build_communities` | destructive internal | warn | confirm | confirm | confirm |
| `clear_graph` | destructive internal | warn | confirm | confirm | confirm |
| any other tool on the brain server that is not a read | destructive internal | warn | confirm | confirm | confirm |

Why these classes:

- `add_memory` and `add_triplet` are the routine writes. They add to the graph and an episode can be deleted, so they pass without a prompt. `scripts/brain ingest` uses the same write.
- `clear_graph` erases the graph for the groups it is given, or all of it. The graph can be rebuilt from the markdown with `scripts/brain ingest`, which is why it is destructive internal and not higher, but the rebuild costs time and model spend. It is listed by name, the verb `clear` is guarded on every connector, and any brain tool the guard does not know is guarded by default. Three separate rules have to fail before it passes unguarded.
- `build_communities` replaces every community summary and spends model calls.

If you want an owner to confirm `clear_graph` as well, change its line in `EXPLICIT_RULES` in the guard from `destructive-internal` to `production-mutation`. Team and unresolved then need an owner's approval. Do the same for the `brain reset` shell rule so the two paths agree, and update the test.

## Shell rules for this repo

| Command | Class |
|---|---|
| `scripts/brain reset` (with or without `--yes`) | destructive internal |
| `scripts/brain down -v` | destructive internal |
| `docker compose ... down -v` or `--volumes` | destructive internal |
| `docker volume rm`, `docker volume prune`, `docker system prune --volumes` | destructive internal |
| `FLUSHALL`, `FLUSHDB`, `GRAPH.DELETE` sent to the database | destructive internal |
| A script or `curl` call that names `clear_graph` | destructive internal |
| `git push --force`, `git reset --hard`, `rm -rf`, deleting a credentials file | destructive internal |
| `DROP TABLE` and similar, piping a download into a shell, changing `git config user.email` | production mutation |
| Writing to `.claude/safety-roster`, `.claude/hooks/safety-guard.sh` or `.claude/settings.json` | production mutation |
| Any command that names a host listed under `guarded-hosts` in the roster | irreversible outward |

`scripts/brain up`, `down` (without `-v`), `status`, `doctor`, `check`, `ingest` and `query` are not guarded.

## Decisions are append-only

`decisions/` is the record of what was decided and why. The guard blocks an agent from changing it.

- A decision file that exists in the last commit is **recorded**. Edit, Write, MultiEdit, and shell commands that delete, move, overwrite or edit it in place are blocked. This covers `rm`, `mv`, `git rm`, `git mv`, `sed -i`, `perl -i`, `truncate`, `tee`, `cp` onto the file, a redirect into the file, and deleting the folder.
- A **new** file under `decisions/` is allowed.
- A decision file that has not been committed yet is a **draft** and can still be edited. This lets an agent fix its own draft while a person reviews it.
- Outside a git repository, any existing file under `decisions/` counts as recorded.
- `README.md`, `guide.md` and names that start with `_` are not decisions and are not covered.
- No tier and no approval file unlocks a recorded decision. When a decision changes, the agent writes a new file that names the one it replaces. A person who needs to correct a record does it by hand.

Known limit: the shell rule reads the command text. A script file, an interpreter one-liner or `xargs` can change a file without the guard seeing it. Protect the main branch on your git host and review pull requests, so a change to a recorded decision is seen by a person before it lands.

## Approvals

| Kind | Bound to | Lifetime | Available on | Who creates it |
|---|---|---|---|---|
| Per-call | A hash of the tool name and the full input | One use. Expires after 900 seconds | Any class, for owner and trusted. Destructive internal for everyone | The agent, after it stated the effect and a person said yes |
| Batch | The operation name | Many uses inside 900 seconds | Destructive internal only | The agent, after one stated approval that covers a described run |
| Two-person | A hash of the tool name and the full input | One use | Production mutation and irreversible outward, for team and unresolved | An owner, in their own terminal. Never the agent |

The block message prints the exact command to run. Approvals live in `${TMPDIR:-/tmp}/.claude-safety` and are cleared when the session ends. An expired approval is deleted and the next block message says so.

What the approvals prove, stated plainly: an approval file shows that something with write access to that folder created it. A per-call approval shows the agent says a person agreed. The guard blocks the agent from creating a two-person file through its own tools, but a file on a shared disk is a presence check, not proof of identity. For stronger proof, have the owner create the file from a second machine or move approval to a channel the agent cannot write to.

## What is not guarded, and why

| Not guarded | Why |
|---|---|
| Reads of any kind | A lookup that needs approval is why teams switch gates off |
| Edits to pages in this repo | Reversible through git. Recorded decisions and the gate's own files are the exceptions |
| Routine graph writes (`add_memory`, `add_triplet`) | Additive, and an episode can be deleted |
| Internal team chat, mail drafts and labels, calendar writes | Internal and easily undone. Nothing leaves until a person sends it |
| Issues, comments and opening a pull request | Reviewable before they change anything. Merging IS guarded |

Known gaps are listed in the header of `safety-guard.sh`, which is the authority. Read that list before you connect a new system. The short version: identity comes from git config, shell patterns are narrow, a connector that hides a write behind a read name needs a line in `EXPLICIT_RULES`, and a chat channel shared with outsiders should be guarded by hand.

## Add a system of your own

A new MCP connector is guarded by its verbs with no change from you: delete, send, publish, execute, update and the rest are matched on the tool name. Add a line to `EXPLICIT_RULES` in the guard only when the verb rule would get the class wrong.

```bash
EXPLICIT_RULES=(
  ...
  "mcp__yourledger__post_journal:production-mutation"
)
```

Then add a case for it to `safety-guard-test.sh` using the real tool name, and run the test. To guard direct API calls from a shell, add the hostname under `guarded-hosts` in your roster.

## The audit log

Every guarded decision writes one tab-separated row to `~/.claude/safety-guard.log`: timestamp, identity, tier, class, operation, decision, detail. Silent allows of reads and reversible work are not logged.

```bash
# what was stopped
grep -E 'blocked-' ~/.claude/safety-guard.log

# which operations get approved most often (candidates for a second look)
grep -E 'allowed-|warned-owner' ~/.claude/safety-guard.log | cut -f5 | sort | uniq -c | sort -rn | head

# prove the gate is alive: fires a payload built to block and tags the row
bash .claude/hooks/safety-guard.sh --synthetic </dev/null
```

The probe exits non-zero if the payload was not blocked. Run it on a schedule if agents run unattended.

## Verify

```bash
bash .claude/hooks/safety-guard-test.sh          # every case, ends with "N passed, 0 failed"
bash .claude/hooks/safety-guard.sh --session-start </dev/null   # your identity and tier
```

The test builds scratch repositories, a scratch home folder, a scratch roster, a scratch approval folder and a scratch log. It does not touch your real ones. It runs on macOS and Linux with bash 3.2 or newer, git, jq, perl, and shasum or sha256sum.

Run the test after every edit to the guard. If you change a rule, change its test case in the same commit.

## The session logger

`session-logger.sh` appends one JSON line per event to `.claude/sessions/<session_id>.jsonl`: prompts (first 2000 characters), tool calls (name and the first 1000 characters of the input), completions, failures, and a summary at session end. It never blocks anything. Use it to answer "what did the agent do in that session".

```bash
jq -r 'select(.event == "tool_start") | .tool' .claude/sessions/<session_id>.jsonl | sort | uniq -c | sort -rn
```

The folder is gitignored. Delete old files when you no longer need them.

## Configuration

All optional, all environment variables.

| Variable | Default | Purpose |
|---|---|---|
| `SAFETY_GUARD_ROSTER` | `.claude/safety-roster`, then `~/.claude/safety-roster` | Roster path |
| `SAFETY_GUARD_TTL` | `900` | Approval lifetime in seconds |
| `SAFETY_GUARD_APPROVAL_DIR` | `${TMPDIR:-/tmp}/.claude-safety` | Where approval files live |
| `SAFETY_GUARD_LOG` | `~/.claude/safety-guard.log` | Audit log path |
| `SAFETY_GUARD_LOG_MAX` | `2000000` | Log size in bytes before it is trimmed to the last 2000 rows |
| `SAFETY_GUARD_PROJECT_DIR` | `$CLAUDE_PROJECT_DIR`, then the git root | Project root, used to find `decisions/` |

## Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| Every action is blocked with "Missing dependency: jq" | jq is not installed | `brew install jq` or `sudo apt install jq` |
| Session start says the roster is MISSING | No `.claude/safety-roster` | `cp .claude/safety-roster.example .claude/safety-roster`, then add your email |
| You are the owner but get confirm prompts on deletes | Your git email does not match the roster | Compare `git config user.email` with the `owner:` line |
| "tier: unresolved" | No git email is set | `git config user.email you@yourcompany.example` in your own terminal |
| "decisions are append-only" | The agent tried to change a recorded decision | Have it write a new decision that names the old one |
| An approval did not work | It expired, or the payload changed after approval | Ask again. The approval covers one exact payload |
| Nothing is ever blocked | The hooks are not loaded | Check `.claude/settings.json` is present, restart the session, run the synthetic probe |
