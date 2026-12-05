"""Send the repo's markdown knowledge to the graph engine, one episode per file.

    brain ingest [--dry-run] [paths...]

Walks company-wiki/, departments/ and decisions/. A file that has not changed
since the last run is not sent again. A file that has changed is sent as a new
episode, so the graph records the change in time. State lives in
.brain/ingested.json (gitignored).

Exit codes: 0 ok, 1 some episodes were not confirmed, 2 usage error,
3 engine not reachable.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import frontmatter

import brain_mcp
from brain_mcp import (
    CONTENT_ROOTS,
    EXIT_CHECK_FAILED,
    EXIT_ENGINE,
    EXIT_OK,
    EXIT_USAGE,
    REPO_ROOT,
    TEMPLATE_DIR,
    EngineUnreachable,
    ToolError,
    UsageError,
    group_for_path,
    group_prefix,
)

STATE_VERSION = 1
SKIP_NAMES = {"guide.md", "README.md"}
FACT_FIELDS = ("owner", "source", "verified_on", "review_every", "status")
REQUIRED_FIELDS = ("owner", "source", "verified_on")
WORKTREE = "worktree"

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_FIELD_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*)[ \t]*:[ \t]*(.*)$")
_DECISION_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-.+\.md$")


# --------------------------------------------------------------------------
# Pure logic: frontmatter, walk, hash, episode build, plan
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Page:
    path: str  # repo-relative, forward slashes
    group: str  # graph group, without any prefix
    body: str
    content_hash: str
    reference_date: str  # YYYY-MM-DD
    owner: str = ""
    source: str = ""
    status: str = ""


@dataclass(frozen=True)
class Skipped:
    path: str
    reason: str


def split_frontmatter(text: str) -> tuple[str | None, str]:
    """Return (raw frontmatter block or None, body)."""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return None, text
    return match.group(1), text[match.end():]


def raw_fields(raw: str) -> dict[str, str]:
    """Top-level `key: value` pairs of a frontmatter block, values as written.

    Read line by line on purpose: an unfilled `{{placeholder}}` is not valid
    YAML, so the check for placeholders cannot depend on a YAML parse.
    """
    fields: dict[str, str] = {}
    for line in raw.splitlines():
        if not line or line[0] in " \t#":
            continue
        match = _FIELD_RE.match(line)
        if match:
            value = match.group(2)
            if " #" in value and not value.lstrip().startswith(("'", '"')):
                value = value.split(" #", 1)[0]
            fields[match.group(1)] = value.strip()
    return fields


def is_placeholder(value: Any) -> bool:
    """True for an unfilled template value: one that starts with `[` or `{{`."""
    if isinstance(value, (list, dict)):
        return True
    if not isinstance(value, str):
        return False
    stripped = value.strip().strip("'\"").strip()
    return stripped.startswith("[") or stripped.startswith("{{")


def placeholder_fields(raw: str) -> list[str]:
    fields = raw_fields(raw)
    return [name for name in FACT_FIELDS if name in fields and is_placeholder(fields[name])]


def parse_date(value: Any) -> str | None:
    """Normalise a frontmatter date to YYYY-MM-DD, or None when it is not a date."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip()).isoformat()
        except ValueError:
            return None
    return None


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_candidate(rel_path: str) -> bool:
    """A markdown file under a content root that is not a template, guide or README."""
    parts = Path(rel_path).as_posix().split("/")
    if parts[0] not in CONTENT_ROOTS or len(parts) < 2:
        return False
    name = parts[-1]
    if TEMPLATE_DIR in parts or name == f"{TEMPLATE_DIR}.md":
        return False
    if not name.endswith(".md") or name in SKIP_NAMES:
        return False
    return not any(part.startswith(".") for part in parts)


def load_page(rel_path: str, data: bytes) -> Page | Skipped:
    """Read one file into a Page, or say why it is skipped."""
    rel_path = Path(rel_path).as_posix()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return Skipped(rel_path, "not UTF-8 text")
    try:
        group = group_for_path(rel_path)
    except ValueError as exc:
        return Skipped(rel_path, str(exc))
    if group is None:
        return Skipped(rel_path, "not under a department folder")

    raw, body = split_frontmatter(text)
    is_decision = rel_path.startswith("decisions/")

    if raw is not None:
        unfilled = placeholder_fields(raw)
        if unfilled:
            return Skipped(rel_path, f"unfilled placeholder in: {', '.join(unfilled)}")
        try:
            meta = dict(frontmatter.loads(text).metadata)
        except Exception as exc:  # noqa: BLE001 - any YAML problem means the same thing here
            return Skipped(rel_path, f"frontmatter is not valid YAML ({type(exc).__name__})")
    else:
        meta = {}

    if not body.strip():
        return Skipped(rel_path, "no content below the frontmatter")

    if is_decision:
        match = _DECISION_RE.match(Path(rel_path).name)
        reference = parse_date(match.group(1)) if match else None
        if reference is None:
            return Skipped(rel_path, "decision filename does not start with a YYYY-MM-DD date")
    else:
        if raw is None:
            return Skipped(rel_path, "no frontmatter")
        missing = [name for name in REQUIRED_FIELDS if meta.get(name) in (None, "")]
        if missing:
            return Skipped(rel_path, f"frontmatter is missing: {', '.join(missing)}")
        reference = parse_date(meta.get("verified_on"))
        if reference is None:
            return Skipped(rel_path, "verified_on is not a YYYY-MM-DD date")

    def text_of(key: str) -> str:
        value = meta.get(key)
        return "" if value is None else str(value).strip()

    return Page(
        path=rel_path,
        group=group,
        body=body.strip() + "\n",
        content_hash=content_hash(data),
        reference_date=reference,
        owner=text_of("owner"),
        source=text_of("source"),
        status=text_of("status"),
    )


def resolve_targets(root: Path, paths: list[str] | None, cwd: Path | None = None) -> list[Path]:
    """Turn the optional path arguments into absolute paths inside the content roots."""
    if not paths:
        return [root / name for name in CONTENT_ROOTS if (root / name).is_dir()]
    targets = []
    for raw in paths:
        candidate = Path(raw)
        options = [candidate] if candidate.is_absolute() else [(cwd or Path.cwd()) / candidate, root / candidate]
        existing = [p.resolve() for p in options if p.exists()]
        if not existing:
            raise UsageError(f"path not found: {raw}")
        rel = None
        for found in existing:
            try:
                rel = found.relative_to(root.resolve())
                break
            except ValueError:
                continue
        if rel is None:
            raise UsageError(f"path is outside the repo: {raw}")
        if not rel.parts or rel.parts[0] not in CONTENT_ROOTS:
            raise UsageError(
                f"{raw} is not under {', '.join(name + '/' for name in CONTENT_ROOTS)}; "
                "raw/ and archive/ are never ingested"
            )
        targets.append(root / rel)
    return targets


def discover(
    root: Path, paths: list[str] | None = None, cwd: Path | None = None
) -> tuple[list[Page], list[Skipped]]:
    """Walk the content roots (or the given paths) and load every candidate file."""
    files: set[Path] = set()
    for target in resolve_targets(root, paths, cwd):
        if target.is_file():
            files.add(target)
        else:
            files.update(p for p in target.rglob("*.md") if p.is_file())
    pages: list[Page] = []
    skipped: list[Skipped] = []
    for file in sorted(files):
        rel = file.relative_to(root).as_posix()
        if not is_candidate(rel):
            continue
        loaded = load_page(rel, file.read_bytes())
        (pages if isinstance(loaded, Page) else skipped).append(loaded)
    return pages, skipped


def hash_marker(page_hash: str) -> str:
    """Short tag written into source_description, used to find the episode again."""
    return f"hash:{page_hash[:12]}"


def build_episode(page: Page, git_ref: str = WORKTREE, prefix: str = "") -> dict[str, Any]:
    """The add_memory arguments for one page."""
    description = [f"{page.path}@{git_ref}"]
    if page.owner:
        description.append(f"owner: {page.owner}")
    if page.source:
        description.append(f"source: {page.source}")
    label = "decided_on" if page.group == brain_mcp.GROUP_DECISIONS else "verified_on"
    description.append(f"{label}: {page.reference_date}")
    description.append(hash_marker(page.content_hash))

    header = f"Company knowledge page: {page.path}"
    details = []
    if page.owner:
        details.append(f"owner: {page.owner}")
    details.append(f"{label.replace('_', ' ')}: {page.reference_date}")
    header += f" ({', '.join(details)})"

    return {
        "name": page.path,
        "episode_body": f"{header}\n\n{page.body}",
        "group_id": prefix + page.group,
        "source": "text",
        "source_description": " | ".join(description),
        "reference_time": f"{page.reference_date}T00:00:00Z",
    }


def parse_source_description(description: str) -> dict[str, str]:
    """Read back the fields build_episode wrote. Unknown text is ignored."""
    result: dict[str, str] = {}
    parts = [part.strip() for part in (description or "").split(" | ")]
    if parts and "@" in parts[0]:
        result["path"], result["git_ref"] = parts[0].rsplit("@", 1)
    for part in parts[1:]:
        if part.startswith("hash:"):
            result["hash"] = part[len("hash:"):]
        elif ": " in part:
            key, value = part.split(": ", 1)
            result[key] = value
    return result


def load_state(state_file: Path) -> dict[str, Any]:
    try:
        state = json.loads(state_file.read_text())
    except FileNotFoundError:
        return {"version": STATE_VERSION, "files": {}}
    except (OSError, ValueError) as exc:
        raise UsageError(f"cannot read {state_file}: {exc}. Delete it to start over.") from exc
    if not isinstance(state, dict) or not isinstance(state.get("files"), dict):
        raise UsageError(f"{state_file} is not an ingest state file. Delete it to start over.")
    return state


def save_state(state_file: Path, state: dict[str, Any]) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
    tmp.replace(state_file)


@dataclass(frozen=True)
class Action:
    page: Page
    kind: str  # "new" | "changed" | "unchanged" | "unconfirmed"

    @property
    def sends(self) -> bool:
        return self.kind in ("new", "changed")


def plan(pages: list[Page], state: dict[str, Any], prefix: str = "") -> list[Action]:
    """Decide what to do with each page, given what was ingested before."""
    actions = []
    files = state.get("files", {})
    for page in pages:
        entry = files.get(page.path)
        if entry is None:
            kind = "new"
        elif entry.get("hash") != page.content_hash or entry.get("group") != prefix + page.group:
            kind = "changed"
        elif entry.get("status") != "confirmed":
            kind = "unconfirmed"
        else:
            kind = "unchanged"
        actions.append(Action(page, kind))
    return actions


def record(state: dict[str, Any], page: Page, prefix: str, status: str, git_ref: str) -> None:
    state.setdefault("files", {})[page.path] = {
        "hash": page.content_hash,
        "group": prefix + page.group,
        "reference_time": f"{page.reference_date}T00:00:00Z",
        "git_ref": git_ref,
        "status": status,
        "sent_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }


def git_refs(root: Path, rel_paths: list[str]) -> dict[str, str]:
    """Short commit sha for files that match the last commit, 'worktree' for the rest."""
    refs = {path: WORKTREE for path in rel_paths}

    def git(*args: str) -> str | None:
        try:
            done = subprocess.run(
                ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout if done.returncode == 0 else None

    top = git("rev-parse", "--show-toplevel")
    sha = git("rev-parse", "--short", "HEAD")
    if not top or not sha:
        return refs
    if Path(top.strip()).resolve() != root.resolve():
        return refs
    tracked = git("ls-files", "-z", "--", *CONTENT_ROOTS)
    dirty = git("status", "--porcelain", "-z", "--", *CONTENT_ROOTS)
    if tracked is None or dirty is None:
        return refs
    tracked_set = {p for p in tracked.split("\0") if p}
    dirty_set = {entry[3:] for entry in dirty.split("\0") if len(entry) > 3}
    for path in rel_paths:
        if path in tracked_set and path not in dirty_set:
            refs[path] = sha.strip()
    return refs


# --------------------------------------------------------------------------
# Engine work
# --------------------------------------------------------------------------


def episode_present(episodes: list[dict[str, Any]], page: Page) -> bool:
    marker = hash_marker(page.content_hash)
    return any(
        ep.get("name") == page.path and marker in (ep.get("source_description") or "")
        for ep in episodes
    )


async def find_processed(brain: Any, pages: list[Page], prefix: str) -> set[str]:
    """Paths of the given pages whose current version is already in the graph."""
    found: set[str] = set()
    by_group: dict[str, list[Page]] = {}
    for page in pages:
        by_group.setdefault(prefix + page.group, []).append(page)
    for group, group_pages in by_group.items():
        episodes = await brain.get_episodes(group)
        found.update(p.path for p in group_pages if episode_present(episodes, p))
    return found


async def wait_for(
    brain: Any, pages: list[Page], prefix: str, timeout: float, interval: float = 5.0, quiet: bool = False
) -> set[str]:
    """Poll until every page's episode shows up in the graph, or the timeout passes."""
    deadline = time.monotonic() + timeout
    done: set[str] = set()
    last_report = -1
    while True:
        remaining = [p for p in pages if p.path not in done]
        done |= await find_processed(brain, remaining, prefix)
        if len(done) != last_report and not quiet:
            print(f"  processed {len(done)}/{len(pages)}", file=sys.stderr, flush=True)
            last_report = len(done)
        if len(done) == len(pages) or time.monotonic() >= deadline:
            return done
        await asyncio.sleep(interval)


def print_plan(actions: list[Action], skipped: list[Skipped], prefix: str, verbose: bool) -> None:
    labels = {
        "new": "send (new)",
        "changed": "send (changed)",
        "unconfirmed": "check (sent before, not confirmed)",
        "unchanged": "skip (unchanged)",
    }
    for action in actions:
        if action.kind == "unchanged" and not verbose:
            continue
        page = action.page
        print(f"  {labels[action.kind]:<36} {page.path}  ->  {prefix + page.group}  @ {page.reference_date}")
    for item in skipped:
        print(f"  {'skip (not ready)':<36} {item.path}  ({item.reason})")


async def ingest(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve() if args.root else REPO_ROOT
    state_file = Path(args.state).resolve() if args.state else root / ".brain" / "ingested.json"
    prefix = group_prefix(args.group_prefix)

    pages, skipped = discover(root, args.paths)
    state = load_state(state_file)
    actions = plan(pages, state, prefix)
    to_send = [a.page for a in actions if a.sends]
    unconfirmed = [a.page for a in actions if a.kind == "unconfirmed"]
    unchanged = sum(1 for a in actions if a.kind == "unchanged")

    print(f"Ingest plan for {root}")
    print_plan(actions, skipped, prefix, verbose=args.dry_run or args.verbose)
    print(
        f"  {len(to_send)} to send, {len(unconfirmed)} to check, "
        f"{unchanged} unchanged, {len(skipped)} not ready"
    )
    if args.dry_run:
        print("Dry run: nothing was sent and no state was written.")
        return EXIT_OK
    if not to_send and not unconfirmed:
        print("Nothing to do.")
        return EXIT_OK

    refs = git_refs(root, [p.path for p in to_send + unconfirmed])
    async with brain_mcp.connect(args.url) as brain:
        if unconfirmed:
            present = await find_processed(brain, unconfirmed, prefix)
            for page in unconfirmed:
                if page.path in present:
                    record(state, page, prefix, "confirmed", refs[page.path])
                else:
                    to_send.append(page)
            save_state(state_file, state)

        for page in to_send:
            await brain.add_memory(**build_episode(page, refs[page.path], prefix))
            record(state, page, prefix, "sent", refs[page.path])
            save_state(state_file, state)
            print(f"  sent {page.path}")

        if args.no_wait or not to_send:
            confirmed = set()
        else:
            timeout = args.timeout if args.timeout is not None else max(180.0, 90.0 * len(to_send))
            print(f"Waiting for the engine to process {len(to_send)} episode(s) (up to {int(timeout)}s)...")
            confirmed = await wait_for(brain, to_send, prefix, timeout)
            for page in to_send:
                if page.path in confirmed:
                    record(state, page, prefix, "confirmed", refs[page.path])
            save_state(state_file, state)

    pending = [p.path for p in to_send if p.path not in confirmed]
    print(
        f"Done: {len(to_send)} sent, {len(to_send) - len(pending)} processed, "
        f"{unchanged} unchanged, {len(skipped)} not ready."
    )
    if args.no_wait and to_send:
        print("Not waited for. The next `brain ingest` checks that they were processed.")
        return EXIT_OK
    if pending:
        print("Not confirmed before the timeout (the next `brain ingest` checks them again):")
        for path in pending:
            print(f"  {path}")
        print("If they never show up, look at the engine log: docker compose -f engine/docker-compose.yml logs brain-mcp")
        return EXIT_CHECK_FAILED
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brain ingest",
        description="Send markdown knowledge to the graph engine, one episode per file.",
    )
    parser.add_argument("paths", nargs="*", help="files or folders to ingest (default: all content roots)")
    parser.add_argument("--dry-run", action="store_true", help="print the plan; send nothing, write nothing")
    parser.add_argument("--no-wait", action="store_true", help="do not wait for the engine to process the episodes")
    parser.add_argument("--timeout", type=float, default=None, help="seconds to wait for processing")
    parser.add_argument("--verbose", action="store_true", help="also list unchanged files")
    parser.add_argument("--root", default=None, help="content root (default: the repo)")
    parser.add_argument("--state", default=None, help="state file (default: <root>/.brain/ingested.json)")
    parser.add_argument("--group-prefix", default=None, help="prefix for every group id (used by tests)")
    parser.add_argument("--url", default=None, help="MCP endpoint (default: BRAIN_MCP_URL or http://localhost:8000/mcp/)")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return EXIT_OK if exc.code in (0, None) else EXIT_USAGE
    try:
        return asyncio.run(ingest(args))
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except EngineUnreachable as exc:
        print(f"error: {exc}", file=sys.stderr)
        print("Start the engine with: scripts/brain up", file=sys.stderr)
        return EXIT_ENGINE
    except ToolError as exc:
        print(f"error: the engine rejected a call: {exc}", file=sys.stderr)
        return EXIT_CHECK_FAILED


if __name__ == "__main__":
    sys.exit(main())
