---
paths:
  - "**"
---

# Repo structure

The broad rule. It owns the top level, plus the layout invariants whose violation is invisible on inspection.

## Five content roots, and nothing else for knowledge

`company-wiki/` company-wide facts and policies, `departments/` one folder per department, `decisions/` the append-only decision log, `raw/` unprocessed input, `archive/` superseded material.

Beside them sits the machinery, which holds no knowledge: `engine/` the graph database and MCP server, `scripts/` the `brain` command and the checkers, `tests/`, `.claude/` agent config, `.github/`. The root files are `README.md`, `CLAUDE.md`, `AGENTS.md`, the catalog `INDEX.md`, the memory index `MEMORY.md`, the ring map `MANIFEST.yaml`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, and the config files `.mcp.json`, `.gitignore` and `pyproject.toml`.

Do not add a sixth content root. Anything with no obvious home goes in an existing bucket or in the landing zone at `raw/misc/`, which exists so this rule survives the week someone is in a hurry.

## Templates are named `_template`

A folder named `_template` and a file named `_template.md` are scaffolding. Counts, the freshness check and ingest all skip them by that exact name. Copy a template, never fill one in where it sits, and never rename one.

## The engine reads paths

Ingest decides which graph group a page belongs to from its path: `company-wiki/**` is `company`, `departments/<dept-slug>/**` is the slug with `-` replaced by `_`, `decisions/**` is `decisions`. Moving a page between roots or renaming a department folder changes who can read its facts. Re-run `scripts/brain ingest` after any such move, and update `scripts/roles.yaml` if a department was renamed.

## A scheduled check lives where the scheduler looks

`.github/workflows/` is the only place a scheduled job is discovered. Keep the workflow file a thin stub and put its logic in `scripts/`. Moving a scheduled check produces no error and no notification. It just stops running.

## Skills stay flat

`.claude/skills/<skill-name>/SKILL.md`, one level deep. A category subfolder stops the loader finding the skill and nothing reports it.

## Precedence

Inside their globs, `departments.md`, `wiki-knowledge.md`, `decisions.md`, `raw-input.md` and `skill-development.md` override this file on what a file must contain and how it is written.

This file still decides where a file may live. None of those five can authorize a new content root, a nested skill, or a scheduled check outside `.github/workflows/`.
