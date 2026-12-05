---
paths:
  - "departments/**"
---

# Departments

Every department folder is `departments/<dept-slug>/` and always contains `department.md`. Below it: `workflows/<workflow-slug>/workflow.md`, and below that `processes/<process-slug>.md`.

## Work top down

Department, then workflow, then process, then the agent-shaped step. Do not write a process page for a workflow that has no `workflow.md`, and do not write a workflow for a department that has no `department.md`. A missing parent is the cheapest signal in the repo that a page was written from one person's habits and not from what the department needs.

## Every process marks its agent-shaped step

Each process page has numbered steps and exactly one section headed `## Agent-shaped step`, with all of: the trigger, the inputs, the system written to, and the human approval point. If no step in the process suits an agent, keep the section and say so in one line. A process with no such section tells an agent what the work is and nothing about what it may do.

Never describe an agent writing to a system without naming who approves the write and what they see before it goes through.

## Fact frontmatter on every page

`owner`, `source`, `verified_on`, `review_every`, `status`. A value that starts with `[` or `{{` is an unfilled placeholder, and the page is skipped by the freshness check and by ingest until all five are real.

- Changing what a page says means re-verifying it: update `verified_on` and `source` in the same edit.
- Do not set `status: current` on a page you have not confirmed with its owner. Use `draft`.
- When a page is past review and you cannot verify it, set `status: stale`. Do not bump the date to make the check pass.

## Slugs are load-bearing

Folder slugs are lowercase `a-z`, `0-9` and `-`. The department slug becomes the graph group, with `-` replaced by `_`, and `scripts/roles.yaml` refers to that group by name. Renaming a department folder is a change to who can read its facts: update `scripts/roles.yaml` and re-run `scripts/brain ingest` in the same change.

## What stays out

Company-wide facts go to `company-wiki/`. The reason something changed goes to `decisions/`. Source material stays in `raw/` and is named in the page's `source` field. No credentials, including per-system keys.

## Precedence

Inside `departments/**` this file overrides `repo-structure.md` on what a page contains and how it is written. `repo-structure.md` still owns the layout and the `_template` naming.
