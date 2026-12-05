# MEMORY.md - the memory index

This is the index of what agents have learned about **working in this repo**: a correction someone made, a tool that behaves differently from its docs, a mistake made twice. It is not where company knowledge lives. Facts about the company go in `company-wiki/`, `departments/` and `decisions/`, and reach agents through the engine.

One line per topic file in `.claude/memory/`, and **each line is a reason to open that file**, never a summary of what is in it. A line that summarises gets read in place of the file, and the summary is the copy that goes stale.

**Line format:**

```
- [Title](.claude/memory/topic-file.md) - when to open it, and what it carries that you cannot guess. [YYYY-MM-DD]
```

**Four conventions that keep this file small:**

- **Update in place. Do not append.** A second line on the same topic is how an index doubles in a month and starts contradicting itself.
- **Date-stamp every line** in `[YYYY-MM-DD]`. An undated line cannot be triaged.
- **Hard ceiling: {{MEMORY_INDEX_CEILING}} lines** (default 120). Past it, move a whole topic into `company-wiki/` and leave one pointer line here.
- **Keep credentials out entirely,** and leave names out unless they are needed. This is the file most likely to be read aloud in a session transcript.

**What earns a line:** something an agent would otherwise re-derive, re-ask, or get wrong twice. Not a status update, not a task, not a company fact.

---

## Index

Empty in a fresh clone. The first real line arrives the first time an agent gets something wrong twice. Create `.claude/memory/` with the first topic file.

Two worked examples of the form, kept inside a code block so they are not live entries pointing at files that do not exist:

```
- [Ingest after a department rename](.claude/memory/department-rename.md) - read before renaming any folder under departments/; carries the order of steps that keeps roles and graph groups in step. [2026-01-15]
- [Which system wins for delivery dates](.claude/memory/delivery-date-source.md) - read before quoting a delivery date; carries the correction the owner made and where the real value is read from. [2026-02-03]
```

Write each real line beneath this block, in the same form, pointing at a file that exists.
