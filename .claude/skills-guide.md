# Skills

A skill is a written procedure the agent loads when the work matches it. It turns something you would otherwise explain again each time into something the agent does the same way every time.

This guide covers `.claude/skills/`. The rest of the agent config: `.claude/rules/` holds path-scoped rules, `.claude/hooks/` holds the safety guard and the session logger (see `hooks/setup-guide.md`), and `.claude/settings.json` wires the hooks in.

## Layout: flat, one folder per skill

```
.claude/skills/
  brain-setup/SKILL.md
  brain-ingest/SKILL.md
  brain-query/SKILL.md
  brain-keeper/SKILL.md
  brain-review/SKILL.md
```

Skills are found one level under `.claude/skills/` and no deeper. If you group them into subfolders they stop loading, with no error and no warning. The agent just behaves as if the skill was never written.

Grouping still exists. It lives in the name prefix (every skill that ships here starts with `brain-`) and in `INDEX.md`, which is the only list of skills in the repo.

A skill folder can hold more than `SKILL.md`. Reference files, templates and scripts sit beside it, and the body says when to read each one.

## The five that ship here

| Skill | Use it when | It changes |
|---|---|---|
| `brain-setup` | The brain is new, or you are adding a department or a workflow. Say "set up the brain" | `CLAUDE.md`, the company pages, a department folder |
| `brain-ingest` | Pages were approved and committed and the graph should learn them. Say "ingest" | The graph, through `scripts/brain ingest` |
| `brain-query` | You want an answer with its sources. Say "ask the brain" and name a role | Nothing |
| `brain-keeper` | A transcript or document landed in `raw/`, or something changed. Say "file this transcript" or "record this" | A new branch with page edits and a decision draft. It never merges and never ingests |
| `brain-review` | Once a week, or before you rely on the brain for something that matters. Say "review the brain" | Nothing. It reports |

They hand over to each other in one direction: keeper prepares a change, a person approves and merges it, ingest loads it, query answers from it, and review finds what has drifted and sends it back to keeper.

## Anatomy of a SKILL.md

```markdown
---
name: brain-query
description: Answer a question from the company brain as a named role. [what it
  touches] Use when the user says "ask the brain", "what do we know about".
  NOT for changing what the brain says (brain-keeper).
---

# Brain query

[the procedure]
```

The frontmatter is `name` and `description`. The name matches the folder name.

The description decides when the skill loads, so write it as a router and not as a summary. Four things belong in it: what the skill does, the files and systems it touches, the phrases that should start it, and a "NOT for" clause that names the sibling it could be confused with. Descriptions are loaded into every session, so keep them tight.

The body is the procedure. The skills here share one shape, and a new one should follow it:

1. A maturity line: has this been run for real, or only written.
2. The one rule that governs everything else.
3. Numbered steps with the exact commands to run.
4. Stop conditions: the points where the agent must wait for a person.
5. What to show the person at the end.
6. A "Never" list. Each line should trace to something that would go wrong.

## Rules for skills that touch the brain

- Read through `scripts/brain query` or the `brain` MCP search tools, and state the role the read was made as.
- Write knowledge to the markdown files first. The graph is rebuilt from them. A fact written only to the graph is lost on the next reset and has no owner.
- Nothing reaches the graph before a person has approved it.
- Never work around the safety guard. If it blocks an action, the skill says what the action does and waits.

## Adding a skill

1. Create `.claude/skills/<skill-name>/SKILL.md`. Flat, no category folder.
2. Write the description first. If you cannot say what the skill is NOT for, you may have two skills, or a copy of one you already have.
3. Write the body in the shape above.
4. Run it on a real case, end to end, before you commit it. The first real run is what shows the defects.
5. Check that every file the body points to exists.
6. Add its line to `INDEX.md`, then run `node scripts/refresh-counts.mjs --write`. The script updates counts and never invents a catalog entry, so a skill that is not in `INDEX.md` fails the check.

Or ask the agent:

```
Read .claude/skills/brain-review/SKILL.md for the house pattern,
then help me write a new skill for [the task you repeat].
Interview me first. Do not write the file until we agree on the description.
```

## Rules that do not bend

- **Do not change a skill while it is running live work.** Change it before or after.
- **Do not keep a second copy of a skill.** Two copies drift apart, and then neither is the authority.
- **Say how mature the skill is.** "Not yet run end to end" in the body is more useful than polish.

The full rule is `.claude/rules/skill-development.md`, which loads whenever an agent works in this folder.
