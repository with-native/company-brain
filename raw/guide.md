# raw

Everything unprocessed lands here first: call recordings, exports, documents, saved articles, half-formed notes.

Enforced by `.claude/rules/raw-input.md`. Nothing in this root is ever ingested into the engine.

## Buckets are typed by shape, not by subject

| Bucket | What goes in it |
|---|---|
| `transcripts/` | Recordings and meeting notes, one file per conversation |
| `documents/` | Files a person handed you: decks, PDFs, contracts, briefs |
| `data-exports/` | Machine output: CSV, JSON, report dumps |
| `external-sources/` | Material from outside the company: articles, standards, vendor pages |
| `misc/` | The landing zone. Anything that does not fit |

Each bucket has a README stating its test. Shape can be decided in a second and subject cannot. A bucket named after a department or a project forces a judgment call on every drop, and material that needs a judgment call at drop time ends up unfiled.

## The landing zone

`misc/` is the guaranteed destination. It is allowed to be messy and it is sorted on a schedule, not at drop time. It is what makes the rule against new top-level folders survivable.

## Processing

Material flows one way: from `raw/` into `company-wiki/`, `departments/` or `decisions/`, through a distillation step a person owns. Nothing here is a citable source on its own.

Ask for a pass over a bucket like this:

```
Read everything in raw/transcripts/ added this week.
Tell me which items are worth a new page, which are one-line additions
to a page that already exists, and which are neither.
Do not write anything yet.
```

Approve the list, then let the agent write the pages. Each new page names the raw file in its `source` field. The originals stay here.

## What does not belong here

Anything with a credential in it, and anything the people who can read this repo should not see. Check a transcript or an export for both before you drop it in.

## What breaks if you get it wrong

An article filed under transcripts costs nothing on the day and wears the buckets down over a year, because the next reader copies what they see. Material that reaches an answer without the distillation step gets quoted as settled knowledge when it is a first draft somebody said out loud in a meeting.
