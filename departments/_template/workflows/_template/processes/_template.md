---
owner: [person or role]
source: [where this fact came from]
verified_on: [YYYY-MM-DD]
review_every: 90d
status: draft
---

# {{process_name}}

{{one_sentence: what this process takes in and what it hands on}}

Part of the workflow `../workflow.md`.

## Steps

1. {{step: who does what, in which system}}
2. {{step}}
3. {{step}} **(agent-shaped step, see below)**
4. {{step}}

## Agent-shaped step

<!-- Exactly one section with this heading per process page. It marks the single
     step an agent can take on, and the boundary around it. -->

- **Step:** {{the number of the step above}}
- **Trigger:** {{the event that tells the agent to start, and where it arrives}}
- **Inputs:** {{the records, documents or fields the agent reads, and from which system}}
- **What the agent does:** {{the work, in one or two sentences}}
- **System written to:** {{the one system the result is written to, and which record}}
- **Human approval point:** {{who approves, what they see, and what happens before the write goes through}}
- **When to stop and ask:** {{the cases the agent must hand to a person}}

## Exceptions

| Case | What happens |
|---|---|
| {{exception}} | {{handling}} |

## Done when

{{the check that shows this process finished correctly}}
