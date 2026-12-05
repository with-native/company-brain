---
owner: [person or role]
source: [where this fact came from]
verified_on: [YYYY-MM-DD]
review_every: 90d
status: draft
---

# Team and decision rights

Who leads what, and who can approve what. An agent reads this page to find the right person to ask and the right person to approve.

## Leadership

| Role | Person | Responsible for |
|---|---|---|
| {{role}} | {{name}} | {{area}} |

## Department owners

| Department | Owner | Deputy |
|---|---|---|
| {{department_name}} | {{owner}} | {{deputy}} |

## Who approves what

| Kind of action | Approver | Notes |
|---|---|---|
| {{for example: anything sent to a customer}} | {{role}} | {{limits or conditions}} |
| {{for example: a change to a system of record}} | {{role}} | {{limits or conditions}} |
| {{for example: spending above a set amount}} | {{role}} | {{limits or conditions}} |

## Roles that query the brain

The demo maps each role to the departments it can read in `scripts/roles.yaml`. Keep this table and that file in step.

| Role | Can read |
|---|---|
| {{role}} | {{company, plus which departments}} |
