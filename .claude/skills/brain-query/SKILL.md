---
name: brain-query
description: Answer a question from the company brain as a named role. Searches the knowledge graph with scripts/brain query or the mcp__brain__ search tools, limited to the graph groups that role may read in scripts/roles.yaml, then reads the source pages. Every claim cites its source path and verified_on, and the answer says when a fact is past its review date, no longer current, or not in the brain. Use when the user says "ask the brain", "what do we know about", "what is our policy on", "answer as the COO", or asks any question about how the company works. NOT for changing what the brain says (brain-keeper) and NOT for a health report (brain-review).
---

# Brain query

Maturity: written against the `scripts/brain` command and the `brain` MCP server in this repo. Not yet run end to end on a live company.

The governing rule: every statement about the company in your answer comes from a page in this repo and carries that page's path and `verified_on`. If the brain does not hold the answer, you say so. You never fill a gap with general knowledge and present it as company fact.

## Procedure

### 1. Fix the role

The role decides which graph groups you may search. Roles and their groups are in `scripts/roles.yaml`.

- The person named a role ("answer as finance"): use it.
- They did not: ask "Which role am I answering for?" and list the roles from the file. Do not pick the widest role to be helpful.
- The role is not in the file: say so, list the roles that are, and stop.

State the role in your answer.

### 2. Search the graph

Preferred, from a shell:

```bash
scripts/brain query "<the question, in the person's words>" --as <role>
```

Add `--json` if you need the fields. Add `--max-facts 20` for a broad question. Each fact comes back as:

```
1. <the fact>
   valid from <date>, current  [group: <group>]
   source: <path> (verified_on <date>, owner <name>)
```

A fact marked `no longer current` was true once and has been replaced. Keep it only to answer "what changed" or "what was true then".

Alternative, when you are working through the MCP server: call `mcp__brain__search_memory_facts` with `query` and with `group_ids` set to exactly the groups the role has in `scripts/roles.yaml`. For a role mapped to `"*"`, the groups are `company`, `decisions`, and one per folder in `departments/` with `-` replaced by `_`. Never call a search tool without `group_ids`, and never add a group the role does not have. Use `mcp__brain__search_nodes` the same way when the question is about a person, a system or a department and not about one fact.

Exit codes from `scripts/brain query`:

| Code | Meaning | What to do |
|---|---|---|
| 0 | Facts were returned, or "No facts found" | Continue |
| 2 | Unknown role or wrong usage | Fix the role. Do not switch to another role to get an answer |
| 3 | The engine is not reachable | Go to "When the engine is down" |

If the first search returns nothing useful, try at most two rewordings that use the company's own terms (check "Words we use" in `company-wiki/company/overview.md`). Then stop searching.

### 3. Read the source pages

For each fact you intend to use, open the page named under `source:` and read the part the fact came from. Check three things:

1. **The page still says it.** If the page now says something different from the graph, the page wins. Use the page, and tell the person the graph is behind and needs `scripts/brain ingest`.
2. **The status.** Read `status` in the frontmatter. `stale` or `draft` must be stated next to the claim.
3. **The review date.** Add `review_every` to `verified_on`. If that date is before today, the fact is past its review date and you say so next to the claim. `90d` is 90 days, `6m` is 6 months, `1y` is 1 year.

Decisions carry `date` and `decided_by`, not review dates. Cite a decision with its date. A decision named in a later decision's `supersedes` field has been replaced: cite the later one.

Only read pages inside the role's groups. If a source path lies outside them, do not open it and do not use the fact.

### 4. Write the answer

Lead with the answer in one or two sentences. Then the support, one claim per line, each with its citation:

```
Answering as: finance

<the answer>

- <claim>  [company-wiki/policies/<page>.md, verified 2026-03-02]
- <claim>  [departments/finance/workflows/<workflow>/processes/<process>.md, verified 2025-11-10, PAST REVIEW since 2026-02-08]
- <claim>  [decisions/2026-01-15-<slug>.md, decided 2026-01-15]

Not in the brain: <the part of the question no page answers>
```

Rules for the answer:

- A claim with no page behind it does not go in the list.
- Mark a fact `PAST REVIEW`, `STALE`, `DRAFT` or `NO LONGER CURRENT` when it is. Do not drop the fact and do not hide the mark.
- When two pages disagree, show both with their dates and say they disagree. Do not pick one silently. The page owner decides.
- When part of the question has no answer in the brain, say "Not in the brain" and name the gap. Suggest who could answer it, from `company-wiki/company/team.md`.
- If the person asks for your general view on top, give it in a separate paragraph that starts "General knowledge, not from the brain:".
- Material in `raw/` is unprocessed input and is not a source. If the only trace of an answer is in `raw/`, say the brain has no reviewed page on it and name the raw file as a lead.

### 5. Offer the follow up

If you found a gap, a disagreement, or a fact past review, end with one line that names it and offer to hand it to brain-keeper (to record a correction) or brain-review (for the full list). Do not fix pages from this skill.

## When the engine is down

Exit code 3. Say so in the first line of your answer: "The engine is not reachable, so this answer comes from reading the files directly."

Then answer from the files:

```bash
grep -rn -i "<key term>" company-wiki departments/<dept-slug> decisions
```

Search only the folders the role's groups map to: `company` is `company-wiki/`, `decisions` is `decisions/`, and a department group is its folder under `departments/`. Read the pages you find and apply steps 3 and 4 unchanged. Skip `_template` files and any page whose frontmatter still holds placeholders.

Tell the person the engine can be started with `scripts/brain up`. Do not start it yourself unless asked.

## Never

- Never answer from general knowledge as if it were company fact.
- Never search or read outside the role's groups, and never query as `executive` or any `"*"` role because the narrower role found nothing.
- Never cite a page you did not open.
- Never present a fact that is past review, stale, draft or no longer current without its mark.
- Never write to the graph or to a page from this skill.
