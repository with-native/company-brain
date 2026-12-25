# Contributing to Company Brain

Bug reports, fixes and small improvements are welcome. For a larger change, open an issue first so we can agree on the approach before you build it.

## Never include real company data

Your own copy of the brain holds private information. Check that your issue, logs and pull request contain no company pages, names, API keys or `engine/.env` values. Use made-up examples.

## Run the checks

These need no API key and no running engine:

```bash
node scripts/refresh-counts.mjs --check
node scripts/freshness.mjs
bash .claude/hooks/safety-guard-test.sh
uv sync
uv run pytest -q tests/unit
bash tests/setup/test_fresh_clone.sh --no-live
```

If you change anything in `engine/` or the ingest and query scripts, also start the engine and run `uv run pytest -m engine -q`. Those tests make paid model calls on your key.

## What to know before you edit

- `.claude/rules/repo-structure.md` says where each kind of file goes. There are five content roots, and we don't add a sixth.
- Counts in the root files are written by a script. Run `node scripts/refresh-counts.mjs --write` and don't edit them by hand.
- A change to the safety guard needs a test for it in `.claude/hooks/safety-guard-test.sh`.

By contributing, you agree that your work is released under the MIT License.
