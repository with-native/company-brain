# company-wiki

Facts that are true of the whole company. This is the root your agents answer from when a question is not about one department, so everything in it has to be something a named person decided was true.

Enforced by `.claude/rules/wiki-knowledge.md`, which loads whenever an agent touches this tree. In the engine, every page here goes into the graph group `company`.

## What belongs here

| Folder | Holds |
|---|---|
| `company/` | What the company does, who is on the team and who decides what, and which systems hold which records |
| `policies/` | One policy per page: the rule, who it applies to, who can grant an exception |

Add a folder when a new kind of company-wide fact appears, not when a new topic does. The test of a good split is that nobody has to discuss where a new page goes.

## What does not belong here

- **How one department works.** That lives in `departments/<dept-slug>/`. A department name in the title of a wiki page is a sign the page is in the wrong root.
- **Raw material.** Transcripts, exports and documents live in `raw/`. The page you write from them belongs here; the source does not.
- **Why something was decided.** The reasoning goes in `decisions/`. The wiki states what is true now and links to the decision.
- **Credentials.** Keys never enter this repo.

## Every page carries fact frontmatter

```yaml
---
owner: <person or role>
source: <where this fact came from>
verified_on: YYYY-MM-DD
review_every: 90d        # <n>[dwmy]
status: current          # draft | current | stale
---
```

A page whose values still start with `[` or `{{` is an unfilled template. The freshness check and the engine both skip it, so a half-filled page never reaches an agent's answer. Fill in all five fields, set `status: current`, and the page becomes a fact the brain will serve.

`node scripts/freshness.mjs` fails when a page is past its review date and still says `current`. The fix is to re-verify the page and update `verified_on`, or to set the status to `stale`.

## What breaks if you get it wrong

A transcript filed here becomes a source the agent quotes as settled knowledge when nobody reviewed it. A page with no owner cannot be re-verified, so it stays "current" until someone is burned by it. A page at the wiki root means the taxonomy has a hole, and the next page lands at the root too. That last one is checked: `node scripts/refresh-counts.mjs --check` fails on any page at this root. This guide is the one exemption.

## The authoring bar

1. The first two lines say what the page is for.
2. `source` names where the fact came from, so a reader can go back to it.
3. One topic per page. If the page needs two titles it is two pages.
4. A number carries the date it was checked, or it is left out.
5. Add the page to `INDEX.md` yourself, then run `node scripts/refresh-counts.mjs --write`.
