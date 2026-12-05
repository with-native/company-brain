# Third-party notices

Company Brain is released under the MIT License (see `LICENSE`, Copyright (c) 2026 Devan Group LLC). It builds on three open-source projects. This file carries their copyright and licence notices and says which of our files derive from which project.

| Project | Licence | Pinned commit | How it is used |
|---|---|---|---|
| [Workflowsio/company-os-starter-kit](https://github.com/Workflowsio/company-os-starter-kit) | MIT | `cd08a13b3df7ff3fc1b7b7f89420dca53b46a6db` | Files adapted and modified |
| [Castaldo-Solutions/company-brain-template](https://github.com/Castaldo-Solutions/company-brain-template) | MIT | `b1a336e3fe47ee11f96a44552bd16e115dccc0b8` | Files adapted and modified |
| [getzep/graphiti](https://github.com/getzep/graphiti) | Apache-2.0 | `736cc2a1bf96a375242c94d2642b5ecb1b1fe1e2` | Used unmodified, as a container image that our Python client talks to over MCP |

---

## 1. company-os-starter-kit

Source: https://github.com/Workflowsio/company-os-starter-kit at commit `cd08a13b3df7ff3fc1b7b7f89420dca53b46a6db`.

```
MIT License

Copyright (c) 2026 Dan Rosenthal / workflows.io

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Files in this repo derived from it

All of these were modified: the account and sales material was removed, the account root was replaced by `departments/`, a `decisions/` root was added, and the engine, roles and fact rules were written in.

| Our file | Derived from (upstream path) |
|---|---|
| `CLAUDE.md` | `CLAUDE.md` |
| `AGENTS.md` | `AGENTS.md` |
| `INDEX.md` | `INDEX.md` |
| `MEMORY.md` | `MEMORY.md` |
| `scripts/refresh-counts.mjs` | `scripts/refresh-counts.mjs` |
| `.claude/rules/repo-structure.md` | `.claude/rules/repo-structure.md` |
| `.claude/rules/wiki-knowledge.md` | `.claude/rules/wiki-knowledge.md` |
| `.claude/rules/raw-input.md` | `.claude/rules/raw-input.md` |
| `.claude/rules/skill-development.md` | `.claude/rules/skill-development.md` |
| `.claude/rules/departments.md` | `.claude/rules/client-data.md` (structure of the rule only) |
| `company-wiki/guide.md` | `company-wiki/guide.md` |
| `departments/guide.md` | `clients/guide.md` (structure of the guide only) |
| `raw/guide.md` and the README in each `raw/` bucket | `raw/guide.md`, `raw/*/README.md` |
| `archive/guide.md` | `archive/guide.md` |
| `.claude/hooks/safety-guard.sh`, `.claude/hooks/safety-guard-test.sh`, `.claude/hooks/session-logger.sh`, `.claude/hooks/setup-guide.md` | the files of the same name in `.claude/hooks/` |
| `.claude/settings.json`, `.claude/safety-roster.example`, `.claude/skills-guide.md` | the files of the same name in `.claude/` |
| `.github/workflows/` | `.github/workflows/check-counts.yml`, `.github/workflows/safety-guard.yml` |

---

## 2. company-brain-template

Source: https://github.com/Castaldo-Solutions/company-brain-template at commit `b1a336e3fe47ee11f96a44552bd16e115dccc0b8`.

```
MIT License

Copyright (c) 2026 Castaldo Solutions SRL

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Files in this repo derived from it

| Our file | Derived from (upstream path) | What changed |
|---|---|---|
| `MANIFEST.yaml` | `MANIFEST.yaml` | Rings kept. Entries rewritten for this tree, graph groups and an ingest flag added |
| `scripts/freshness.mjs` | `validators/freshness.mjs` | Fails only on an expired page marked `current`. Walks only the two fact roots, skips templates and placeholders, adds `--root` and `--today` |
| `decisions/guide.md`, `decisions/_template.md` | `decisions/README.md` | Reworded. Header fields changed |
| The fact frontmatter (`owner`, `source`, `verified_on`, `review_every`, `status`) on every page in `company-wiki/` and `departments/` | the frontmatter convention in `company/*.md` | Same five fields. The page templates themselves are new |
| `.claude/skills/brain-setup/`, `.claude/skills/brain-review/`, `.claude/skills/brain-keeper/` | `plugin/skills/setup/`, `plugin/skills/review/`, `plugin/skills/capture/` | Where those skills borrow from the upstream ones |

---

## 3. Graphiti

Source: https://github.com/getzep/graphiti at commit `736cc2a1bf96a375242c94d2642b5ecb1b1fe1e2`.

Licensed under the Apache License, Version 2.0. The full licence text is at https://www.apache.org/licenses/LICENSE-2.0 and in the upstream repository at https://github.com/getzep/graphiti/blob/736cc2a1bf96a375242c94d2642b5ecb1b1fe1e2/LICENSE.

How it is used here:

- The Graphiti MCP server runs as an **unmodified container image** (`zepai/knowledge-graph-mcp`, pinned by digest in `engine/docker-compose.yml`). The image contains the `graphiti-core` Python library, also unmodified.
- Our own Python under `scripts/` is a **client** of that server. It talks to it over MCP and imports no Graphiti code.
- `engine/config.yaml` and `engine/docker-compose.yml` are configuration files written for this repo, following the examples in the upstream `mcp_server/` folder. Where they reuse upstream text they are modified copies under the Apache License, Version 2.0, changed to bind every port to localhost, pin the images and read settings from `engine/.env`.

No Graphiti source code is copied into this repo. The upstream repository has no `NOTICE` file at the pinned commit, so there are no additional attribution notices to reproduce. Graphiti is developed by Zep (getzep) and its contributors. The name is used here only to identify the software.

The engine also runs FalkorDB as an unmodified container image. FalkorDB is distributed by its authors under their own terms: at the time of writing it is dual-licensed under the Server Side Public License v1 or the GNU Affero General Public License v3. This repository does not copy or change any FalkorDB code. Check the terms at https://github.com/FalkorDB/FalkorDB before you offer the engine to others as a hosted service.

With the Anthropic setup (option B in `engine/.env.example`) the engine also runs Ollama (https://github.com/ollama/ollama, MIT License) as an unmodified container image, and Ollama downloads the `nomic-embed-text` embedding model, which its authors publish under the Apache License 2.0. Neither is copied into this repo.

---

## Which files are original

Everything not listed above is original to this repo, including `README.md`, the page templates under `company-wiki/` and `departments/`, `.claude/rules/decisions.md`, `scripts/brain`, the Python under `scripts/`, `scripts/roles.yaml`, `engine/` and `tests/`.
