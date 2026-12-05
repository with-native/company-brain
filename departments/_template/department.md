---
owner: [person or role]
source: [where this fact came from]
verified_on: [YYYY-MM-DD]
review_every: 90d
status: draft
---

# {{department_name}}

{{one_sentence: what this department is responsible for}}

## What this department owns

- {{outcome_1}}
- {{outcome_2}}

## People

| Role | Person | Decides |
|---|---|---|
| Department owner | {{name}} | {{what they approve}} |
| {{role}} | {{name}} | {{what they approve}} |

## Systems this department works in

| System | Used for | Authoritative for |
|---|---|---|
| {{system_name}} | {{purpose}} | {{records}} |

The company-wide list is in `company-wiki/company/systems.md`.

## Workflows

| Workflow | Starts when | Done when | Folder |
|---|---|---|---|
| {{workflow_name}} | {{trigger}} | {{end_state}} | `workflows/{{workflow-slug}}/` |

## How this department measures its work

| Measure | Where it is read from |
|---|---|
| {{measure}} | {{system or report}} |
