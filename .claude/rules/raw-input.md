---
paths:
  - "raw/**"
---

# Raw input

Everything unprocessed lands here first, bucketed by the SHAPE of the artifact and never by its subject.

## The buckets

- `raw/transcripts/` recordings and meeting notes, one file per conversation.
- `raw/documents/` files a person handed you: decks, PDFs, contracts, briefs.
- `raw/data-exports/` machine output: CSV, JSON, report dumps.
- `raw/external-sources/` material from outside the company: articles, standards, vendor pages.
- `raw/misc/` the landing zone.

Shape can be decided in a second, subject cannot. A bucket named after a department or a project forces a judgment call on every drop. Do not add a subject bucket, and do not add a shape bucket without a real second example. Keep each bucket's README, even in a bucket that stays nearly empty: it is what keeps the next article out of `transcripts/`.

## The landing zone

`raw/misc/` is the guaranteed destination for anything that does not fit. It is expected to be messy and it is sorted on a schedule, not at drop time. Do not tidy it out of existence.

## One-way flow, and never into the engine

Material moves from here into `company-wiki/`, `departments/` or `decisions/` through a distillation step a person owns, and never in the other direction. Nothing in `raw/` is a citable source on its own: quote it in an answer only after saying it is unprocessed input.

`raw/` is never ingested. Do not pass a `raw/` path to `scripts/brain ingest`, and do not write raw material into the graph with the `brain` MCP tools.

## Before a file lands

Check it for credentials and for personal data the readers of this repo should not see. A transcript pasted whole is the most common way a secret enters a repo.

## Precedence

Inside `raw/**` this file overrides `repo-structure.md` on bucketing. `wiki-knowledge.md` and `departments.md` do not apply here, and take over the moment content graduates into their roots.
