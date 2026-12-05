# departments

One folder per department. Each one maps how the department's work gets done, from the department down to the single step where an agent does the work.

Enforced by `.claude/rules/departments.md`. In the engine, each department is its own graph group, which is what lets a query be limited to the departments a role can read.

## The shape

```
departments/
  <dept-slug>/
    department.md                         what the department owns, its people and systems
    workflows/
      <workflow-slug>/
        workflow.md                       one outcome, from trigger to done
        processes/
          <process-slug>.md               numbered steps, with the agent-shaped step marked
```

Four levels, in this order:

1. **Department.** Who owns the work and which systems it touches.
2. **Workflow.** One outcome the department produces again and again, from the event that starts it to the state that counts as done.
3. **Process.** One stretch of that workflow, written as numbered steps a new hire could follow.
4. **The agent-shaped step.** The one step in the process that an agent can take on: its trigger, its inputs, the system it writes to, and the point where a person approves.

Start at the top. A process written before its workflow is named tends to describe how one person works today, not what the department needs.

## Adding a department

1. Copy `departments/_template/` to `departments/<dept-slug>/`.
2. Fill in `department.md`, including all five frontmatter fields.
3. Copy `workflows/_template/` once per workflow and fill in `workflow.md`.
4. Copy `processes/_template.md` once per process.
5. Add the department's graph group to the roles that should read it in `scripts/roles.yaml`.
6. Run `node scripts/refresh-counts.mjs --write`, then `scripts/brain ingest`.

The `brain-setup` skill walks you through this as an interview.

## Slugs

Lowercase `a-z`, `0-9` and `-`. The engine turns the department slug into the graph group by replacing every `-` with `_`, so `customer-support` becomes the group `customer_support`. A slug with any other character fails `node scripts/refresh-counts.mjs --check`.

## Templates are skipped

Anything in a folder named `_template`, and any file named `_template.md`, is scaffolding. It is not counted, not checked for freshness and not ingested. The same is true of a page whose frontmatter values still start with `[` or `{{`.

## What does not belong here

- **Company-wide facts and policies.** Those live in `company-wiki/`.
- **The reason a workflow changed.** Write a decision in `decisions/` and link to it.
- **Meeting transcripts and exports.** Those live in `raw/` until someone distills them.
- **Credentials.** Never, including per-system keys.

## What breaks if you get it wrong

A department folder with no `department.md` has no owner, so nobody re-verifies its pages. A process with no marked agent-shaped step gives an agent a description of the work and no boundary on what it may do. A process that names the system but not the approval point is the one that writes to production unasked.
