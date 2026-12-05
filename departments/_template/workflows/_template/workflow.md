---
owner: [person or role]
source: [where this fact came from]
verified_on: [YYYY-MM-DD]
review_every: 90d
status: draft
---

# {{workflow_name}}

{{one_sentence: the outcome this workflow produces}}

## Trigger

{{the event that starts this workflow, and where it shows up}}

## Done when

{{the state that counts as finished, in a form someone can check}}

## Processes, in order

| Step | Process | Who does it today | File |
|---|---|---|---|
| 1 | {{process_name}} | {{role}} | `processes/{{process-slug}}.md` |
| 2 | {{process_name}} | {{role}} | `processes/{{process-slug}}.md` |

## Systems touched

| System | Read or write | What changes |
|---|---|---|
| {{system_name}} | {{read / write}} | {{records}} |

## Where it slows down or goes wrong

- {{known_bottleneck_or_error}}

## Volume

{{how often this runs and how long it takes, with the date the figure was checked, or leave this section out}}
