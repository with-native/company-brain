# AGENTS.md - the second-agent contract

<!-- Needed when a second runtime or agent reads and writes this repo: another
     coding agent, an automation, or any MCP client talking to the engine.
     This file holds only what differs by runtime. It restates no structure
     and no rules, because all of that is in CLAUDE.md and a second copy is a
     second thing to drift. Pointers run one way: this file points at
     CLAUDE.md and CLAUDE.md never restates this file. -->

**Audience boundary, restated in full on purpose.** Never write credentials, personal opinions about a named individual, personal life context, {{extra_boundary_item}}, or anything you would not hand a new hire on day one. A boundary only one side knows about is not a boundary.

---
## 1. Load order

1. `CLAUDE.md` - structure, fact rules, the engine, the safety guard. Read in full.
2. `INDEX.md` - what exists here, and which skill already covers this task.
3. `MANIFEST.yaml` - which pages to load for the kind of work in hand.
4. Any file in `.claude/rules/` whose `paths:` glob matches the path you are working in. The narrow rule wins inside its scope.
5. `MEMORY.md`, only when the task is unfamiliar.
6. Section 2 below - which task types you own and which you hand off.
7. Nothing else preloads. Department pages load when the task names the department. Decisions and raw input are searched, never preloaded.

If you are an MCP client with no file access, you have the engine only: the `brain` server at `http://localhost:8000/mcp/`. Search before you answer, limit every search to the groups your role may read (`scripts/roles.yaml`), and give the source path and `verified_on` with each fact.

---
## 2. Role boundary, by task type

| Owned by the authoring runtime | Owned by a person, or by a runtime a person has approved for it |
|---|---|
| Reading and writing pages in this repo | Sending anything to a person outside the company |
| Drafting pages, decisions and process maps | Writing to a system of record |
| Running ingest, queries and the checks | Changing a running automation or a live system |
| Building and editing skills and rules | Clearing or resetting the graph |
| Preparing a change for review | Anything that spends money |
| Marking a page `draft` or `stale` | Marking a fact `current` without its owner's confirmation |

This is ownership, not capability. An agent that technically can fire a live action still knows it is not its call.

---
## 3. Safety

The guard and its tiers are summarised in `CLAUDE.md` section 8 and defined in `.claude/hooks/safety-guard.sh`. The hook is the authority. This file only says what to do when it denies you.

1. Stop. Do not retry with a different tool, a raw interface call, or a rewritten command.
2. Tell the human in one line: what the action does, to what, reversible or not.
3. Get an explicit yes for this exact action. A general go-ahead earlier in the session is not approval.
4. Complete the unblock step exactly as the deny message names it, then retry once.
5. Still denied: emit the packet below. Never raise your own permissions.
6. Never create a two-person approval yourself, under any circumstances.

A runtime that does not run the hook (an MCP client, an automation) is not covered by the guard at all. Treat every write and every destructive graph tool as needing a person's yes.

---
## 4. The handoff packet

When you hit an action you do not own, emit these eight fields. Each one stops the receiver re-deriving a decision you already made.

1. **Goal** - the outcome in one sentence, in business terms.
2. **Why blocked** - which task type this is and who owns it.
3. **Safety tier** - reversible and internal, or irreversible and outward-facing.
4. **Approval status** - who approved, when, and what exactly they approved.
5. **Source context** - the pages and decisions it came from, by path, with `verified_on`.
6. **Exact action and payload** - the literal payload, not a description of it.
7. **Verification** - how you will know it worked, stated before it runs.
8. **Rollback** - what undoes this, or the explicit statement that nothing does.

Writing "nothing undoes this" in field 8 is often the moment you see the action needs a person and not a handoff.
