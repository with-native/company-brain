---
paths:
  - "decisions/**"
---

# Decisions

The decision log is append-only. One file per decision, named `decisions/YYYY-MM-DD-<slug>.md`, copied from the template in the same folder.

## Never edit a recorded decision

A decision records what was known on the day. Once it is committed it is a record: do not fix its reasoning, tidy its wording, update its facts or change its status. If it changes, write a new decision whose `supersedes` field names the old file. The old file is left exactly as it was, and the link lives only in the new one.

The safety guard hard-blocks an agent from editing, moving or deleting a decision file that exists in the last commit. Do not look for a way around it. A file that has not been committed yet is a draft with `status: proposed` and can still be edited.

Never delete a decision and never move one to `archive/`. Superseded decisions stay where they are, because the log is only useful if it is complete.

## What a decision contains

Context, the decision in one sentence, the alternatives rejected, the consequences. The title states the decision, not the topic. Context is the part that carries the value: write what was known at the time, including what did not exist yet.

Decisions carry their own short header (`date`, `decided_by`, `status`), not the fact frontmatter used in `company-wiki/` and `departments/`. They do not expire and the freshness check skips them.

## A decision changes a page somewhere else

Update the wiki or department page it affects in the same change, set that page's `verified_on` to today, and link the page to the decision. A decision with no matching page update leaves the brain saying two things at once.

Do not write a decision on someone's behalf from a transcript without their confirmation. Draft it with `status: proposed`, leave it uncommitted, and name who needs to confirm.

## Precedence

Inside `decisions/**` this file overrides `repo-structure.md` on what a file contains and on the rule that superseded material moves to `archive/`. `repo-structure.md` still owns the top level.
