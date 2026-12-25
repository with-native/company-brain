<p align="center">
  <img src="https://img.shields.io/badge/Works_with-Any_AI_agent-blueviolet?style=for-the-badge" alt="Works with any AI agent" />
  <img src="https://img.shields.io/badge/Knowledge_graph-Temporal-orange?style=for-the-badge" alt="Temporal knowledge graph" />
  <img src="https://img.shields.io/badge/Every_fact-Owned_and_dated-green?style=for-the-badge" alt="Every fact owned and dated" />
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="MIT License" />
</p>

# Company Brain

**Give every AI agent in your company the same memory, with an owner, a source and a date on every fact.**

A working company brain you can run on a laptop in an afternoon: your company written down as plain files, a knowledge graph that keeps the history of every fact, a set of agent skills that set it up, query it and keep it current, and a safety guard in front of every action. It works with the agent you already use: a coding agent, a chat agent, or your own harness. It ships empty. You fill it with your own company.

We build company brains, and the agents that work from them, for a living: 500+ successful AI deployments, from Fortune 500 companies to PE-backed ones. What's in here is the structure we start from.

Built by [Native](https://withnative.com). The full write-up is at [withnative.com/resources/company-brain](https://withnative.com/resources/company-brain).

---

## What is a company brain?

A company brain is one place that holds how your company works: who owns what, how each department gets its work done, and why past decisions were made. People maintain it. AI agents read it before they act and write back to it when something changes.

Without one, every agent you deploy learns your business from scratch, from whatever it was handed that day. Ten agents end up with ten different pictures of the same company. With one, they all work from the same picture, and the picture gets better each time someone corrects it.

Prompts don't get you there. A prompt is a copy of what somebody knew on the day they wrote it. A brain has an owner for every fact, a date it was last checked, and a record of what it used to say.

---

## The four layers

| Layer | What it is | What breaks without it |
|---|---|---|
| **1. Files** | Plain markdown in git: the company wiki, one folder per department, a decision log | Knowledge lives in people's heads and old chat threads. Nobody can review a change, and nobody can say who made it |
| **2. Fact rules** | Every page carries an owner, a source, a verified date and a review interval. A check fails on a stale page that still claims to be current | Agents answer from pages nobody has looked at in a year, with the same confidence as a page checked last week |
| **3. Engine** | A temporal knowledge graph ([Graphiti](https://github.com/getzep/graphiti) on FalkorDB) in Docker on your machine, served to agents over MCP | Agents have to read every file to answer one question, and a changed fact overwrites the old one with no record that it changed |
| **4. Agents** | Skills that set up, load, query, maintain and review the brain, written as plain markdown any agent can follow, behind a tiered safety guard | The brain is a folder that someone has to remember to update, and it goes out of date in a month |

"Temporal" means the graph keeps history. When a fact changes, the old one is marked as no longer valid. It isn't deleted, so you can always ask what was true before.

---

## The five content roots

<!-- counts:roots -->5<!-- /counts:roots --> content roots, four root files, the engine, the scripts and one config area. That's the whole top level. Each content root carries a `guide.md` that says what belongs in it.

| Root | Why it exists | What breaks if you put the wrong thing here |
|---|---|---|
| `company-wiki/` | What's true of the whole company: overview, team, systems, policies | Put raw or fast-changing material here and people stop trusting the wiki. Once one page is known to be stale, readers discount all of it |
| `departments/` | One folder per department, from the department, to its workflows, to the processes in each workflow, to the one step an agent could take on | Skip a level and you get "we should use AI in operations" with nothing an agent can actually pick up |
| `decisions/` | The decision log. One dated file per decision, never rewritten | Edit a past decision and you lose the reason things are the way they are. The safety guard blocks it |
| `raw/` | Transcripts, documents and exports waiting to be distilled, sorted by the type of file and never by subject | Let raw material reach an agent's answer without a person reviewing it and the brain stops being something you can rely on |
| `archive/` | Retired pages, moved here and never deleted | Delete a page and every link to it breaks without anyone noticing |

Then the four root files:

| File | Role |
|---|---|
| `CLAUDE.md` | The short file every agent reads first. Who the company is, the map of the repo, the rules, and the list of things an agent must never do |
| `AGENTS.md` | The contract for a second agent runtime. Only what differs: load order, who does which kind of task, and the handoff packet |
| `INDEX.md` | The catalog of everything in the repo, with counts a script keeps true |
| `MEMORY.md` | The memory index. One line per topic, each one a reason to open the file |

`MANIFEST.yaml` sits beside them and tells an agent which folders to load for which kind of task, so it doesn't read the whole company to answer one question.

---

## Quick start

Setting this up for your own company? Click **Use this template** at the top of this page and make your copy **private** first, because you're about to write your company down in it. Then clone your copy in step 1. To try it out, clone this repo as shown.

You need [Docker](https://docs.docker.com/get-docker/) running, [Node.js](https://nodejs.org) 18 or later, [uv](https://docs.astral.sh/uv/), [jq](https://jqlang.github.io/jq/), an OpenAI or Anthropic API key, and an AI agent to work in the repo. The examples below use [Claude Code](https://claude.com/claude-code), and any other coding agent or harness works too (see [Use it with any agent](#use-it-with-any-agent)). The first start downloads the engine, which is about 10.5 GB. With an Anthropic key it also starts a small local search service, which adds about 2.5 GB.

<table>
<tr>
<td width="50%">

**Option A: Terminal**

```bash
# 1. Get the repo
git clone https://github.com/with-native/company-brain.git
cd company-brain

# 2. Check prerequisites and create
#    engine/.env
scripts/brain setup

# 3. Open engine/.env and set your key.
#    OpenAI is the default. For Anthropic,
#    follow option B in that file.

# 4. Start the engine and confirm
#    everything is healthy
scripts/brain up
scripts/brain doctor

# 5. Fill in your company pages, commit
#    them, then load them into the engine
scripts/brain ingest

# 6. Ask it something, as a role from
#    scripts/roles.yaml
scripts/brain query \
  "Who approves a change to our pricing?" \
  --as executive
```

</td>
<td width="50%">

**Option B: Just ask your agent**

Do steps 1 to 4 on the left, then open the folder in your coding agent and say:

```
Set up the brain. Interview me about my
company one question at a time, write the
company pages, and map my first department
down to the steps an agent could take on.
```

Your agent will:
- Ask about your company, team and systems
- Write your company pages, each with an owner, a source and a date
- Map your first department: its core workflows, the processes in one of them, and the agent-shaped step in each
- Run the checks and load everything into the engine

No manual markdown editing required. You can stop after one department and come back later.

</td>
</tr>
</table>

In Claude Code, the first run asks you to approve the project's `brain` MCP server and its hooks. Say yes to both. `scripts/brain setup` also creates `.claude/safety-roster`: add your git email under `owner:` there, or the safety guard treats you as a regular team member and blocks resets.

Answers come back as facts, each with the page it came from and the date that page was last verified. To stop the engine: `scripts/brain down`. To run every check at once: `scripts/brain check`.

---

## Use it with any agent

Nothing in the brain itself belongs to one vendor. The knowledge is markdown, the engine speaks MCP, and the skills are instructions in plain files.

| You use | How it connects |
|---|---|
| **Claude Code** | Opens the repo and loads everything: `CLAUDE.md`, the skills, the rules, the hooks and the `brain` MCP server from `.mcp.json` |
| **Another coding agent** (Codex, Cursor, Gemini CLI and the like) | Reads `AGENTS.md` first, which gives it the load order and its role. Add the MCP server at `http://localhost:8000/mcp/` in that agent's own config. Each skill is a markdown file it can follow as written |
| **Your own harness, or a chat or voice agent** | Connect any MCP client to `http://localhost:8000/mcp/`. The agent searches the graph before it answers and gives the source page and verified date with each fact. It needs no access to the files |

One part is specific to Claude Code today: the safety guard and the session logger run as its hooks. In another runtime, put your own approval step in front of anything that deletes, sends or deploys.

---

## What ships in `.claude/`

### The skills

<!-- counts:skills -->5<!-- /counts:skills --> skills, each at `.claude/skills/<name>/SKILL.md`. A skill is a reusable instruction set, in plain markdown, that tells an agent how to do one job well.

| Skill | What it does | Example prompt |
|---|---|---|
| **brain-setup** | Interviews you, writes your company pages, and maps your first department down to the agent-shaped steps | `Set up the brain` |
| **brain-ingest** | Loads new and changed pages into the knowledge graph, with a dry run first | `Load these pages into the brain` |
| **brain-query** | Answers a question as a named role. Every claim cites its page and verified date, and it says so when a fact is past its review date or isn't in the brain | `Ask the brain, as finance: who approves a $7,500 invoice?` |
| **brain-keeper** | Turns a transcript, a document or a stated change into proposed page edits and a new decision record, on a branch for a person to review. It never merges | `File this transcript` |
| **brain-review** | A weekly health report: stale pages, pages with no owner, processes with no agent-shaped step, and anything the graph hasn't caught up on | `Review the brain. What's stale?` |

The skills are written against this repo and tested on a sample company. Expect to adjust them once they meet yours.

### The rules layer

<!-- counts:rules -->6<!-- /counts:rules --> path-scoped rules in `.claude/rules/`. Each one is a small file that loads only when the agent touches a matching folder, so a rule costs nothing when it isn't needed. They cover the repo layout, how a department is mapped, what a wiki page must carry, how raw input is handled, the append-only decision log, and how to write a new skill.

### The tiered safety guard

`.claude/hooks/safety-guard.sh` runs before every tool call, reads the whole pending action, and decides whether it goes through, goes through with a warning, or stops until a person says yes. It matters most when permission prompts are off or an agent runs unattended, because then the guard is the only thing between the model and the action.

- **Four classes of action, sorted by what they can damage.** Reaching someone outside the company or moving money. Changing a live system other people depend on. Deleting or bulk-changing internal records. And everything that's internal and easily undone, which isn't guarded.
- **Four tiers of person.** Owner, trusted, team and unresolved. An owner gets a warning on a destructive action and a confirmation on anything that leaves the company. Team members need a second person for the top two classes. An identity the guard can't resolve is treated as the strictest tier.
- **The knowledge graph is covered.** Searching and adding are allowed. Deleting from the graph or clearing it needs a confirmation.
- **Recorded decisions can't be changed through an agent.** No tier and no approval unlocks that.
- **Anything the guard can't read is blocked.** A payload it can't parse stops, with a row in the audit log.
- **The audit log records what was allowed as well as what was blocked**, so you can see which checks fire so often that people stop reading them.

Don't take the matrix on trust. `bash .claude/hooks/safety-guard-test.sh` fires several hundred payloads at the guard and reports each result. `.claude/hooks/setup-guide.md` covers the wiring.

### The hooks

<!-- counts:hooks -->2<!-- /counts:hooks --> hooks in `.claude/hooks/`: the safety guard and a session logger, wired to lifecycle events in `.claude/settings.json`. A hook that's on disk and not named in that file doesn't run, and nothing tells you.

---

## The engine

`engine/` holds a Docker setup for the knowledge graph and its MCP server. One command, `scripts/brain`, runs it:

| Command | What it does |
|---|---|
| `scripts/brain setup` | Checks prerequisites and creates `engine/.env` |
| `scripts/brain up` / `down` | Starts and stops the engine. Your graph data is kept |
| `scripts/brain doctor` | Checks Docker, your key, your model and the MCP server, and says which one failed |
| `scripts/brain ingest` | Loads new and changed pages. Run it twice and the second run sends nothing |
| `scripts/brain query "..." --as <role>` | Answers from the graph, limited to what that role can read |
| `scripts/brain check` | Runs the freshness check, the counts check and the guard tests |
| `scripts/brain reset` | Clears the graph, after you confirm. Your files are not touched |

Each top-level area becomes its own group in the graph: the company wiki is one group, each department is its own, and the decision log is another. `scripts/roles.yaml` lists which groups each role can read, so a question asked as one department head doesn't return another department's facts. The repo ships with example roles (`executive`, `finance`, `operations`). Replace them with your own.

---

## How a department is mapped

You work from the top down, in four levels:

1. **Department.** What it owns, who decides, which systems it works in.
2. **Workflow.** One outcome the department produces again and again, from the event that starts it to the state that counts as done.
3. **Process.** One stretch of that workflow, as numbered steps.
4. **The agent-shaped step.** The one step in the process an agent could take on, written down precisely: what triggers it, what it reads, which system it writes to, and where a person approves.

That last level is the useful one. It turns "we should use AI in operations" into a short list of specific steps, each with a clear boundary and a named approver.

---

## How facts stay true

Every page in the wiki and in a department starts with five fields:

```yaml
owner: Head of Operations
source: Operations handbook, section 4, confirmed with the owner
verified_on: 2026-01-15
review_every: 90d
status: current
```

`node scripts/freshness.mjs` reads every page and fails if one is past its review date and still marked `current`. A page marked `stale` or `draft` is reported and doesn't fail, because it's already honest about itself. The fix for a failing page is to check it again with its owner, or to mark it stale. It's never to bump the date.

`node scripts/refresh-counts.mjs --check` does the same job for the numbers in the root files. Every count sits inside a named anchor and is measured from disk, so the catalog can't quietly drift from what's in the repo. Both checks run on every pull request.

Pages that haven't been filled in yet are skipped by the checks and by the engine, so a half-finished template never ends up in an answer.

---

## What this repo doesn't do

Stated limits, so you know what you're running.

- **The role filter is a demonstration. It isn't access control.** The MCP server has no authentication, the role is whatever the caller says it is, and anything that can reach the server can read and write every group. It's bound to localhost for that reason. Don't expose it to your network or put it behind a tunnel.
- **Your pages leave your machine when they're loaded.** They're sent to your model provider (OpenAI or Anthropic) to be read into the graph, and to OpenAI again when they're searched if you use the OpenAI setup. Leave out anything that can't go there.
- **It doesn't connect to your systems.** Nothing here reads your CRM, your ERP or your inbox. Knowledge comes in through the files.
- **It doesn't fill itself in.** The setup interview gets you one department. A whole company takes the people who own each area.
- **Git access is the real boundary for the files.** Anyone with the repo can read every page.
- **The two-person approval checks that a second person was present. It doesn't check who they were.**
- **The first download is large**, about 10.5 GB for the engine.

---

## Philosophy

**Why files and a graph?** Files are what people can read, review and correct. A graph is what an agent can search in one call and what keeps the history. Each one alone falls short: files without a graph are slow to answer from, and a graph without files is a black box nobody can audit.

**Why an owner and a date on every fact?** Because the question that matters about any answer is whether it's still true, and only a named person can say. A fact with no owner is nobody's job to fix.

**Why top down?** Start from the department and what it produces, and the steps an agent can take on show up by themselves. Start from the tool and you automate whatever's nearest.

**Why version control?** Every change has an author, a date and a diff somebody can review. When something's wrong you can see when it went wrong and put it back.

**Start small.** One department, one workflow, mapped properly and kept current, beats a whole company sketched once and never touched again.

---

## What Native adds on a real deployment

This repo gives you the structure and a working engine. Putting a company brain into production at your org takes more, and that's the work [Native](https://withnative.com) does:

- **Connectors to your systems.** The brain reads from, and agents write to, the systems your teams already work in, with a person approving where it matters.
- **Real access control.** Sign-in, permissions tied to your identity provider, and an audit trail, in place of a role name on a command line.
- **Your own workflows, mapped and built.** We sit with each department, map its workflows down to the agent-shaped steps, and build the agents that take those steps on.
- **Monitoring.** Who asked what, which facts were used, what has gone stale, and where an agent stopped to ask a person.

Still deciding where to start? Our [AI Transformation Skills](https://github.com/with-native/ai-transformation-skills) help you map a department, pick the first workflow and plan the year.

If you'd like that for your company, get in touch at [withnative.com](https://withnative.com).

---

## Contributing

Bug reports and fixes are welcome. [Open an issue](https://github.com/with-native/company-brain/issues), or read [the contributing guide](.github/CONTRIBUTING.md) before you send a pull request. Report a security problem [privately](https://github.com/with-native/company-brain/security/advisories/new), not in an issue.

---

## Credits and licence

Built by [Native](https://withnative.com). MIT licensed, see `LICENSE`.

Company Brain builds on three open-source projects: a starter kit for the files layer, a brain template for the fact rules and freshness check, and [Graphiti](https://github.com/getzep/graphiti) for the engine. Their licences, copyright notices and the list of which files derive from which project are in `THIRD_PARTY_NOTICES.md`.

---

**[Follow Native on LinkedIn](https://linkedin.com/company/with-native)** for more on company brains, AI agents and what it takes to go AI native.

**Star this repo** if it saved you a few weeks of structure.
