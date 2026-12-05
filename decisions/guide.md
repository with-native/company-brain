# decisions

The decision log. Why the company chose what it chose, with the date and what was known at the time.

Enforced by `.claude/rules/decisions.md`. In the engine, every decision goes into the graph group `decisions`.

## The rule that matters most

**A recorded decision is never edited.** If it changes, write a new one that supersedes the earlier one and names it. This folder is append-only.

Rewriting an old decision loses the one thing worth keeping, which is what you knew when you made it. Six months later nobody needs to be told that you chose X. They need to know you chose it because Y did not exist yet.

The engine keeps this history as well. When a new decision contradicts an old fact, the graph marks the old fact as no longer valid from that date and keeps it, so an agent can answer both "what is true now" and "what was true then".

## How to write one

One file per decision, named `YYYY-MM-DD-<slug>.md`. Copy `decisions/_template.md`. The title states the decision, not the topic.

Decisions do not carry the fact frontmatter used in `company-wiki/` and `departments/`. They have their own short header (date, who decided, status) and they never expire, so the freshness check skips this folder.

## When to write one

When the answer to "why do we do it this way?" is longer than one line, or when the discussion was hard. If it was hard once it will be hard again.

A decision usually changes a page somewhere else. Update that page in the same change, set its `verified_on` to today, and link the page to the decision.

## Status, and how a decision is superseded

- `proposed` is a draft: written down, not yet agreed, and not yet committed. It can still be edited.
- `accepted` is in force. Commit a decision when it is accepted. From that commit on, the file is a record and is never edited again.

There is no "superseded" status to set, because that would mean editing a recorded decision. A decision is superseded when a later one names it in its `supersedes` field. To see whether a decision still stands, search the folder for its filename.

The safety guard enforces this for agents: a decision file that exists in the last commit cannot be edited, moved or deleted through an agent. New files are always allowed.
