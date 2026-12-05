---
name: brain-setup
description: Set up the company brain by interview. Fills the placeholders in CLAUDE.md and AGENTS.md, writes the three company pages in company-wiki/company/, and builds the first department from departments/_template (department, its 3 to 5 core workflows, the processes in one workflow, the agent-shaped step in each process), then runs scripts/brain check and scripts/brain ingest. Use when CLAUDE.md still contains {{placeholders}}, or the user says "set up the brain", "help me set this up", "add a department", "add a workflow". NOT for filing a transcript or recording a change in a brain that is already set up; that is brain-keeper.
---

# Brain setup

Maturity: written from the templates in this repo. Not yet run end to end on a live company. Expect rough edges and report them.

You interview a person and write what they tell you into the right files. You do not invent facts about their company. A small brain that is true is worth more than a full one that is guessed.

## Rules for the whole interview

1. Ask one question at a time. Wait for the answer before the next question.
2. Before you ask, look for the answer in the repo and offer it as a suggestion the person can accept or correct.
3. Write only what the person said or confirmed. If they skip a question, write `TODO: fill in later` in that spot and move on.
4. After each section, read back what you wrote in a few lines and ask "Is this right?". Fix it before you continue.
5. Never write a credential, a key or a password into any file. If the person pastes one, do not write it, and tell them to rotate it.
6. The person can stop at any point. Before you stop, run the "Finish" steps on what exists so far.

## Step 0. Find out where setup stands

Run these and read the output. Do not ask the person for things these commands answer.

```bash
grep -n '{{' CLAUDE.md AGENTS.md MEMORY.md
ls departments/
git config user.name; git config user.email
ls engine/.env .claude/safety-roster 2>/dev/null
```

- `CLAUDE.md` has no `{{` left and at least one department exists: setup was done. Ask whether they want to add a department or a workflow, and go to Step 3.
- `engine/.env` or `.claude/safety-roster` is missing: tell the person to run `scripts/brain setup` in a terminal when the interview is over. The interview does not need the engine.

Tell the person what will happen: about ten questions on the company, then one department in detail. They can stop after any section.

## Step 1. The root files

Ask these in order. Offer the git name and email as the suggested owner.

| Question | Placeholder it fills | File |
|---|---|---|
| What is the company called? | `{{company_name}}` | `CLAUDE.md` (two places) |
| Who owns this brain and approves what needs approval? Name and email. | `{{owner_name}}`, `{{owner_email}}` | `CLAUDE.md` |
| Who will be able to read this repo? For example: the leadership team, all staff, one department. | `{{who_can_read}}` | `CLAUDE.md` |
| Is there anything that must never be written here, beyond credentials and personal opinions about people? For example: salaries, customer names, anything under a confidentiality agreement. | `{{extra_boundary_item}}` | `CLAUDE.md` and `AGENTS.md` |

Set `{{MEMORY_INDEX_CEILING}}` in `MEMORY.md` to `120` without asking.

If the answer to the last question is "nothing", remove that bullet from `CLAUDE.md` and the placeholder from the sentence in `AGENTS.md`.

Read the result back. Do not delete the setup comment block at the top of `CLAUDE.md` yet.

## Step 2. The company pages

Three pages in `company-wiki/company/`. Fill the body first, then the frontmatter.

**`overview.md`.** Ask, one at a time:

1. In one or two sentences, what does the company sell or provide?
2. Who are the customers, and what do they come to you for?
3. Which departments does the company have? A list of names is enough.
4. What matters most this year? Two or three priorities.
5. Are there internal terms a new hire would not understand? Skip if none.

**`team.md`.** Ask:

1. Who leads the company, and what is each person responsible for?
2. Who owns each department you listed? Is there a deputy?
3. Who must approve each of these: anything sent to a customer, a change to a system of record, spending above a set amount? Ask for the amount.
4. Which roles will ask the brain questions, and which departments should each role be able to read?

**`systems.md`.** Ask:

1. Which systems does the company run on? For each one: what is it for, and which records is it the truth for?
2. When two systems disagree on a record, which one wins?
3. Does any agent have access to any of these today? If not, write "none".

Delete template rows you did not fill. Do not leave a `{{placeholder}}` in a row you kept.

**Frontmatter, on each of the three pages:**

```yaml
owner: <the person who is responsible for this page; ask if unclear>
source: setup interview with <name>, <today's date>
verified_on: <today's date, YYYY-MM-DD>
review_every: 90d
status: current
```

Use `status: current` only when the page's owner is the person in this session and they said yes to the read back. If the owner is someone else, use `status: draft` and tell the person who needs to confirm the page. A page with any frontmatter value that still starts with `[` or `{{` is skipped by ingest.

If the roles in answer 4 differ from `scripts/roles.yaml`, show the person the exact change to that file and get a yes before you edit it. That file decides which role reads which department.

## Step 3. The first department

Work top down. Do not write a process before its workflow, or a workflow before its department.

### 3a. Pick the department and its slug

Ask which department to map first. Suggest the one the person knows best, because they will answer in detail.

The slug is the folder name: lowercase `a-z`, `0-9` and `-` only. "Customer Support" becomes `customer-support`. The slug becomes the graph group with `-` replaced by `_`. Say the slug back to the person.

```bash
cp -R departments/_template departments/<dept-slug>
```

The copy contains `workflows/_template/`. Leave it there. It is the scaffold for the next workflow, and the checks skip it by name.

### 3b. `department.md`

Ask, one at a time:

1. In one sentence, what is this department responsible for?
2. Which two or three outcomes does it own?
3. Who is the department owner, and what do they approve? Anyone else whose approval matters?
4. Which systems does the department work in, and what is each one the truth for?
5. How does the department measure its work, and where is each number read from? Skip if they do not measure.

### 3c. The 3 to 5 core workflows

Ask: "Which three to five things does this department produce again and again? Name each one by its outcome." Then, for each workflow, ask two questions:

1. What event starts it, and where does that event show up?
2. What state counts as done, in a form someone can check?

If the person lists more than five, ask which five carry most of the work and note the rest as a TODO line in `department.md`. If they list fewer than three, accept that.

For each workflow:

```bash
cp -R departments/<dept-slug>/workflows/_template departments/<dept-slug>/workflows/<workflow-slug>
```

Write the name, the one-sentence outcome, the trigger and the done state into each `workflow.md`. Fill the Workflows table in `department.md` with all of them.

### 3d. The processes in ONE workflow

Ask which one workflow to map in detail now. Suggest the one that runs most often. The other workflows keep `status: draft` and a TODO line under "Processes, in order".

For the chosen workflow, ask: "Walk me through it from the trigger to done. What are the stages, in order, and who does each one today?" Each stage is one process. Three to seven is normal.

For each process, copy the template and rename it:

```bash
cp departments/<dept-slug>/workflows/<workflow-slug>/processes/_template.md \
   departments/<dept-slug>/workflows/<workflow-slug>/processes/<process-slug>.md
```

Then ask: "What are the steps, in order? For each step: who does what, in which system?" Write them as a numbered list under `## Steps`.

Also ask the workflow questions you have not covered: which systems are read or written, and where the workflow slows down or goes wrong. Fill those sections of `workflow.md` and its process table.

### 3e. The agent-shaped step in each process

For each process, read the steps back and ask: "Which one of these steps could an agent do, if a person approved the result before anything is written?" Good candidates read documents or records, apply a rule the person can state, and produce something a person can check quickly.

Then ask one question per field of the `## Agent-shaped step` section:

| Field | Question |
|---|---|
| Step | Which step number is it? |
| Trigger | What tells the agent to start, and where does that arrive? |
| Inputs | What does it read, and from which system? |
| What the agent does | What is the work, in one or two sentences? |
| System written to | Which one system does the result go into, and which record? |
| Human approval point | Who approves, what do they see, and what happens before the write goes through? |
| When to stop and ask | Which cases must go to a person? |

Mark the chosen step in the numbered list with `**(agent-shaped step, see below)**`.

Rules for this section:

- Exactly one `## Agent-shaped step` section per process page.
- If the person says no step suits an agent, keep the section and write one line: "No step in this process suits an agent today, because <their reason>."
- Never leave the approval point empty. If the person cannot name who approves, write `TODO: fill in later` in that field and set the page to `status: draft`.
- This repo ships with no connection to the company's systems. Say that plainly: the section describes the work, and a person still makes the write until a connector is added.

### 3f. Frontmatter on every page you created

`department.md`, every `workflow.md`, every process page:

```yaml
owner: <the department owner, or the person they name for this page>
source: setup interview with <name>, <today's date>
verified_on: <today's date>
review_every: 90d
status: current
```

Use `status: draft` for every workflow you did not map in detail, and for any page whose owner did not confirm it in this session.

### 3g. Connect the department to the rest

1. Add the department to the "How the company is organised" table in `company-wiki/company/overview.md` and to "Department owners" in `company-wiki/company/team.md`.
2. Show the person which roles in `scripts/roles.yaml` should read the new group `<dept_slug_with_underscores>`, get a yes, then add it.
3. Read the whole department back as a short outline: department, workflows, the processes in the mapped workflow, and the agent-shaped step in each. Ask "Is this right?".

## Step 4. The safety roster

Ask the person to open `.claude/safety-roster` in their own editor and put their git email (`git config user.email`) on the `owner:` line. If the file does not exist, they run `scripts/brain setup` first.

Do not edit that file yourself. The safety guard treats it as part of the gate.

## Finish

Run these in order. Stop at the first failure, show the output, and fix the cause before you continue.

```bash
grep -n '{{' CLAUDE.md AGENTS.md MEMORY.md
```

If nothing is left in `CLAUDE.md`, delete the setup comment block at its top.

```bash
node scripts/refresh-counts.mjs --write
scripts/brain check
```

`scripts/brain check` runs the counts check, the freshness check and the safety guard test. It must end with "All checks passed." If the counts check names a file that `INDEX.md` does not mention, add the line to `INDEX.md` and run both commands again.

Ask: "Shall I commit these pages?" On yes:

```bash
git add CLAUDE.md AGENTS.md MEMORY.md INDEX.md company-wiki departments scripts/roles.yaml
git commit -m "brain: set up company pages and the <dept-slug> department"
```

Then load the pages into the engine:

```bash
scripts/brain ingest --dry-run
```

Show the person the last line of the plan (how many pages will be sent and how many are not ready). Tell them that sending uses their model key and can take a minute or more per page. On yes:

```bash
scripts/brain ingest
```

If either ingest command exits with code 3, the engine is not running. Do not try to fix that from here. Tell the person to run `scripts/brain setup`, put their key in `engine/.env`, run `scripts/brain up`, and then say "ingest". The pages are safe in git either way.

## What to show the person at the end

- The files you created or changed, as a list of paths.
- Every `TODO: fill in later` you left, with the file it is in.
- Every page with `status: draft`, and who needs to confirm it.
- Pages the ingest plan marked "skip (not ready)", with the reason it printed.
- Next steps: say "add a workflow" to map the next one, drop a transcript in `raw/transcripts/` and say "file this transcript", ask a question with "ask the brain".

## Never

- Never fill a field from general knowledge about companies like theirs.
- Never set `status: current` on a page its owner has not confirmed.
- Never create a new top-level folder, and never fill in a `_template` where it sits.
- Never write to `raw/`, `archive/` or `decisions/` during setup. A decision that comes up in the interview is noted for the person and recorded later with brain-keeper.
- Never read, print or edit `engine/.env`.
