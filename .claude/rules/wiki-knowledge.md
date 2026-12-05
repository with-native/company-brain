---
paths:
  - "company-wiki/**"
---

# Wiki knowledge

The wiki holds facts true of the whole company that a named person owns. Material graduates into it from `raw/`, and the graduation step is the point: nothing reaches an agent's answer straight out of an unprocessed dump.

## What graduates

A page earns a place here when the same question has been answered twice from memory, or when a fact will still be true next quarter. Transcripts, exports and documents do not graduate. The page written from them does, and its `source` field names where it came from.

## Authoring bar

- Every page lives in a subfolder. Zero pages at the wiki root. The one named exemption is `guide.md`, which describes the root itself.
- Every page opens with the fact frontmatter: `owner`, `source`, `verified_on`, `review_every`, `status`. A value starting with `[` or `{{` is an unfilled placeholder and keeps the page out of the engine.
- Editing what a page says means re-verifying it. Update `verified_on` and `source` in the same edit. Never bump `verified_on` on its own to quiet the freshness check: set `status: stale` if you cannot verify.
- Split by rate of change and by owner before you split by topic. A fast-changing line inside a slow-changing page teaches people to distrust the whole page.
- One topic per page. State what the page is for in its first two lines.
- A number carries the date it was checked, or sits inside an anchor the counts refresher in `scripts/` owns, or does not get written.
- State what is true now. The reason it became true belongs in `decisions/`, linked from the page.

## Precedence

Inside `company-wiki/**` this file overrides `repo-structure.md` on what a page must contain. `repo-structure.md` still owns the top level.

`raw-input.md` governs material before it graduates and this rule does not reach into `raw/**`. The moment content lands here it is held to the bar above, whoever moved it.
