---
paths:
  - ".claude/skills/**"
---

# Skill development

One folder per skill, one `SKILL.md` inside it, flat at `.claude/skills/<skill-name>/`. No category subfolders, no routers, no second copy anywhere. Nesting reads well and silently stops the skill loading.

Taxonomy goes in the name prefix (the skills that ship here all start with `brain-`) and in `INDEX.md`, which is the only list of skills in the repo.

## Frontmatter

`name` and `description`, and nothing else unless it differs for this skill. The description is a router, not a summary: what the skill does, the systems and files it touches, the phrases that should invoke it, and a negative clause naming the sibling it must not be confused with. Descriptions stay resident in every session, so keep them tight.

## Skills that touch the brain

- Read through the `brain` MCP server or `scripts/brain query`, and say which role the read was made as.
- Write knowledge to the markdown files first, then ingest. The files in git are the source of truth and the graph is rebuilt from them. A fact written only to the graph is lost on the next `scripts/brain reset`.
- Never call a destructive graph tool (clearing the graph, deleting an episode or an edge) without the confirmation the safety guard asks for.

## Before committing

- Run it on a real scenario, end to end. The first real run is what produces the defect list.
- Check that every reference file the skill routes to exists.
- File its catalog entry in `INDEX.md` yourself, then run `node scripts/refresh-counts.mjs --write`. The refresher rewrites counts and will never invent a category.
- State the skill's own maturity in the body if it has not been run for real yet.

## Never modify a skill while it is running live work

Change it before or after. A skill edited mid-run changes the rules underneath work already delivered, and nobody can tell afterwards which version produced what.

## Precedence

Inside `.claude/skills/**` this file overrides `repo-structure.md` on everything about a skill's contents. The two must agree on layout. Where they read differently, `repo-structure.md` wins, since the flat rule protects the loader and this file only describes it.
