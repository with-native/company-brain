# Company Brain

**By [Native](https://withnative.com).** An open starting point for the shared memory your AI agents read from and write to.

A company brain is one place that holds how your company works: who owns what, how each department gets its work done, and why past decisions were made. People maintain it, and AI agents read it before they act and write back to it when something changes. Every fact in it has an owner, a source and a date, so an agent can tell you where an answer came from and how fresh it is.

Without one, every agent you deploy learns your business from scratch, from whatever it was handed that day. With one, they all work from the same picture, and the picture gets better each time someone corrects it.

This repo is a working version you can run on a laptop in an afternoon. It's a template: it ships empty, and you fill it with your own company.

## The four layers

```
  +---------------------------------------------------------------+
  |  4. AGENTS      skills that set up, load, query and maintain   |
  |                 the brain, behind a safety guard               |
  +---------------------------------------------------------------+
  |  3. ENGINE      a temporal knowledge graph, served to agents   |
  |                 over MCP. Answers by role, with sources.       |
  +---------------------------------------------------------------+
  |  2. FACT RULES  owner, source, verified_on, review_every on    |
  |                 every page. A check that fails on stale facts. |
  +---------------------------------------------------------------+
  |  1. FILES       markdown in git: company wiki, departments,    |
  |                 workflows, processes, decisions                |
  +---------------------------------------------------------------+
```

**1. Files.** Plain markdown in git, so anyone can read it and every change has an author and a date. The company wiki holds what's true of the whole org. Each department gets a folder that goes from the department, to its workflows, to the processes inside each workflow, down to the one step in each process that an agent could take on. A decision log records why things are the way they are, and it's never rewritten.

**2. Fact rules.** Every page says who owns it, where the fact came from, when it was last verified and how often it should be reviewed. A check fails when a page is past its review date and still claims to be current.

**3. Engine.** The files are loaded into a temporal knowledge graph ([Graphiti](https://github.com/getzep/graphiti) on FalkorDB, running in Docker on your machine). "Temporal" means it keeps history: when a fact changes, the old one is marked as no longer valid, not deleted. Agents reach it over MCP, the open protocol most AI tools now speak.

**4. Agents.** A small set of skills for Claude Code: one interviews you to set the brain up, one loads pages into the engine, one answers questions as a given role, one writes new knowledge back, and one reviews what has gone stale. A safety guard sits in front of every action and holds the risky ones for a person.

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/), running
- [Node.js](https://nodejs.org) 18 or later
- [uv](https://docs.astral.sh/uv/) (it manages Python for you)
- [jq](https://jqlang.github.io/jq/), plus `git`, `curl` and `perl` (already on macOS and most Linux systems)
- An OpenAI API key or an Anthropic API key. The engine uses it to read your pages into the graph. With OpenAI the same key covers search. With Anthropic the engine also starts a small local service for search, which adds about 2.5 GB to the first download.
- [Claude Code](https://claude.com/claude-code), for the setup interview and the skills

## Quick start

```bash
# 1. Get the repo
git clone https://github.com/shaundevan/company-brain.git company-brain
cd company-brain

# 2. Check prerequisites and create engine/.env
scripts/brain setup

# 3. Open engine/.env and set your key (OpenAI, or Anthropic: follow option B in that file)

# 4. Start the engine and confirm everything is healthy
scripts/brain up
scripts/brain doctor
```

Now open Claude Code in this folder, with the engine still running. The first time, Claude Code asks you to approve the project's `brain` MCP server and its hooks; say yes to both. `scripts/brain setup` also created `.claude/safety-roster`: add your git email under `owner:` there, or the safety guard treats you as a regular team member and blocks resets.

Then run the `brain-setup` skill (say "set up the brain"). It interviews you one question at a time and fills in your company pages and your first department. You can stop after one department and come back later.

```bash
# 5. Commit your pages, then load them into the engine (the setup skill already did this once)
scripts/brain ingest

# 6. Ask it something, as one of the roles in scripts/roles.yaml
scripts/brain query "Who approves a change to our pricing?" --as executive
```

The repo ships with example roles (`executive`, `finance`, `operations`). Replace them with your own in `scripts/roles.yaml`.

The answer comes back as facts, each with the page it came from and the date that page was last verified.

When you want to stop: `scripts/brain down`. To run every check at once: `scripts/brain check`.

## What's in the repo

```
company-wiki/    what's true of the whole company: overview, team, systems, policies
departments/     one folder per department: workflows, processes, the agent-shaped step
decisions/       the decision log, one dated file per decision, never rewritten
raw/             transcripts, documents and exports waiting to be distilled
archive/         retired pages
engine/          the graph database and MCP server (Docker)
scripts/         the brain command and the checks
.claude/         agent skills, rules and the safety guard
```

`INDEX.md` is the catalog of everything in the repo. `CLAUDE.md` is the short file every agent reads first. Each content folder has a `guide.md` that says what belongs in it.

## How a department is mapped

You work from the top down, in four levels:

1. **Department.** What it owns, who decides, which systems it works in.
2. **Workflow.** One outcome the department produces again and again, from the event that starts it to the state that counts as done.
3. **Process.** One stretch of that workflow, as numbered steps.
4. **The agent-shaped step.** The one step in the process an agent could take on, written down precisely: what triggers it, what it reads, which system it writes to, and where a person approves.

That last level is the useful one. It turns "we should use AI in operations" into a short list of specific steps, each with a clear boundary and a named approver.

## How facts stay true

Every page in the wiki and in a department starts with five fields:

```yaml
owner: Head of Operations
source: Operations handbook, section 4, confirmed with the owner
verified_on: 2026-01-15
review_every: 90d
status: current
```

- **owner** is the person or role who can say whether it's still true.
- **source** is where the fact came from, so someone can go back and check.
- **verified_on** is the last date someone confirmed it.
- **review_every** is how long it can go before it needs another look.
- **status** is `draft`, `current` or `stale`.

`node scripts/freshness.mjs` reads every page and fails if one is past its review date and still marked `current`. A page marked `stale` or `draft` is reported and doesn't fail, because it's already honest about itself. The fix for a failing page is to re-verify it with its owner, or to mark it stale. It's never to bump the date.

Pages that haven't been filled in yet are skipped by the check and by the engine, so a half-finished template never ends up in an answer.

## Access by role, and its limits

Each top-level area becomes its own group in the graph: the company wiki is one group, each department is its own, and the decision log is another. `scripts/roles.yaml` lists which groups each role can read. When you run `scripts/brain query` with `--as` and a role name, the search is limited to that role's groups, so a question asked as one department head doesn't return another department's facts.

Be clear about what this is. It's a demonstration of how answers can be scoped by role. It isn't access control:

- **The MCP server has no authentication.** Anything that can reach it can read every group and can write to the graph.
- **It's bound to localhost** for that reason. Don't expose it to your network or the internet, and don't put it behind a tunnel.
- **The role is whatever the caller says it is.** Nothing verifies it.
- **The files are readable by anyone with the repo.** Git access is the real boundary for the markdown.

Run it on one machine, with knowledge you're comfortable having on that machine, until proper access control is in front of it. Your pages are also sent to your model provider (OpenAI or Anthropic) when they're loaded, and to OpenAI when they're searched if you use the OpenAI setup, so leave out anything that can't go there.

## What Native adds on a real deployment

This repo gives you the structure and a working engine. Putting a company brain into production at your org takes more, and that's the work [Native](https://withnative.com) does:

- **Connectors to your systems.** The brain reads from, and agents write to, the systems your teams already work in, with a person approving where it matters.
- **Real access control.** Sign-in, permissions tied to your identity provider, and an audit trail, in place of a role name on a command line.
- **Your own workflows, mapped and built.** We sit with each department, map its workflows down to the agent-shaped steps, and build the agents that take those steps on.
- **Monitoring.** Who asked what, which facts were used, what has gone stale, and where an agent stopped to ask a person.

If you'd like that for your company, get in touch at [withnative.com](https://withnative.com).

## Credits and licence

Company Brain is MIT licensed. See `LICENSE`.

It builds on three open-source projects: a starter kit for the files layer, a brain template for the fact rules and freshness check, and Graphiti for the engine. Their licences, copyright notices and the list of which files derive from which project are in `THIRD_PARTY_NOTICES.md`.
