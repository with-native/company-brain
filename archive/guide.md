# archive

Superseded material that is still worth keeping: retired pages, closed departments, old versions of a workflow.

Archive is a content root for one reason: a delete is invisible and a move can be audited. Agents do not load this tree unless you point them at it, and the engine never ingests it.

## Move, never delete

Two checks before anything comes in here.

**Check the references, not how often it is used.** A page that looks idle may be the one another page or a skill depends on. Search for every reference by name and by path before the move. Names and paths break separately.

**Check what is nested inside the folder you are about to move.** A whole department folder can hide a workflow that is still live.

## After the move

1. Update `INDEX.md` in the same change, then run `node scripts/refresh-counts.mjs --write`.
2. The engine never ingests `archive/`, but facts ingested before the move stay in the graph until someone removes them. Ask the `brain-keeper` skill to remove the facts that came from the archived page.
3. Leave a one-line pointer where the page used to be if anything still refers to it.
4. Say in the commit message why it was archived. Six months later that sentence is the only thing that tells retired from broken.

## What belongs here and what does not

Retired material belongs here. A decision never does: decisions are superseded in place in `decisions/` and stay there. Secrets never do either, because archiving is not deleting and everything here still ships to everyone who clones the repo.

## Restoring

Move it back, re-verify it, set `verified_on` to today and update `INDEX.md`.
