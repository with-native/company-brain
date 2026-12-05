"""Ask the graph a question as a role.

    brain query "<question>" --as <role> [--json]

The role decides which graph groups are searched (scripts/roles.yaml). Each
fact is printed with the dates it is valid for and the page it came from.

Exit codes: 0 ok, 1 the engine rejected the call, 2 usage error (including an
unknown role), 3 engine not reachable.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import yaml

import brain_mcp
from brain_ingest import parse_source_description
from brain_mcp import (
    EXIT_CHECK_FAILED,
    EXIT_ENGINE,
    EXIT_OK,
    EXIT_USAGE,
    REPO_ROOT,
    EngineUnreachable,
    ToolError,
    UsageError,
    group_prefix,
    known_groups,
)

ALL = "*"
DEFAULT_ROLES_FILE = Path(__file__).resolve().parent / "roles.yaml"


# --------------------------------------------------------------------------
# Pure logic: roles, filtering, formatting
# --------------------------------------------------------------------------


def load_roles(roles_file: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(roles_file.read_text()) or {}
    except FileNotFoundError:
        raise UsageError(f"roles file not found: {roles_file}") from None
    except yaml.YAMLError as exc:
        raise UsageError(f"roles file is not valid YAML: {roles_file} ({exc})") from exc
    roles = data.get("roles") if isinstance(data, dict) else None
    if not isinstance(roles, dict) or not roles:
        raise UsageError(f"{roles_file} has no `roles:` mapping")
    return roles


def groups_for_role(
    roles: dict[str, Any], role: str, all_groups: list[str], prefix: str = ""
) -> list[str]:
    """The groups a role may search. Raises UsageError for an unknown role.

    `all_groups` already carries the prefix; it is only used for the "*" role.
    """
    if role not in roles:
        raise UsageError(f"unknown role {role!r}. Roles in roles.yaml: {', '.join(sorted(roles))}")
    allowed = roles[role]
    if allowed == ALL or allowed == [ALL]:
        return list(all_groups)
    if isinstance(allowed, str):
        allowed = [allowed]
    if not isinstance(allowed, list) or not all(isinstance(g, str) for g in allowed):
        raise UsageError(f"role {role!r} must list group ids, or be \"*\"")
    return [prefix + g for g in allowed if g != ALL]


def only_allowed(facts: list[dict[str, Any]], allowed: list[str]) -> list[dict[str, Any]]:
    """Second line of defence: drop any fact that is not in an allowed group."""
    allowed_set = set(allowed)
    return [fact for fact in facts if fact.get("group_id") in allowed_set]


def is_current(fact: dict[str, Any]) -> bool:
    return not fact.get("invalid_at") and not fact.get("expired_at")


def short_date(value: str | None) -> str | None:
    return value[:10] if isinstance(value, str) and len(value) >= 10 else None


def merge_ranked(per_group: list[list[dict[str, Any]]], limit: int) -> list[dict[str, Any]]:
    """Interleave ranked lists (one per group), drop duplicates, current facts first."""
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rank in range(max((len(facts) for facts in per_group), default=0)):
        for facts in per_group:
            if rank < len(facts):
                key = facts[rank].get("uuid") or json.dumps(facts[rank], sort_keys=True)
                if key not in seen:
                    seen.add(key)
                    merged.append(facts[rank])
    merged.sort(key=lambda fact: 0 if is_current(fact) else 1)
    return merged[:limit]


def shape_fact(fact: dict[str, Any], episodes: dict[str, dict[str, Any]], prefix: str = "") -> dict[str, Any]:
    """The fields we print, with the source pages looked up from the fact's episodes."""
    sources = []
    for episode_id in fact.get("episodes") or []:
        episode = episodes.get(episode_id)
        if not episode:
            continue
        info = parse_source_description(episode.get("source_description") or "")
        sources.append(
            {
                "path": info.get("path") or episode.get("name"),
                "verified_on": info.get("verified_on") or info.get("decided_on"),
                "owner": info.get("owner"),
                "source": info.get("source"),
                "git_ref": info.get("git_ref"),
            }
        )
    group = fact.get("group_id") or ""
    return {
        "fact": fact.get("fact"),
        "name": fact.get("name"),
        "group": group[len(prefix):] if prefix and group.startswith(prefix) else group,
        "current": is_current(fact),
        "valid_at": fact.get("valid_at"),
        "invalid_at": fact.get("invalid_at"),
        "expired_at": fact.get("expired_at"),
        "created_at": fact.get("created_at"),
        "sources": sources,
        "uuid": fact.get("uuid"),
    }


def format_text(question: str, role: str, groups: list[str], facts: list[dict[str, Any]]) -> str:
    lines = [f'Question: "{question}"', f"Role: {role} (groups: {', '.join(groups) or 'none'})", ""]
    if not facts:
        lines.append("No facts found. If you have not ingested yet, run: scripts/brain ingest")
        return "\n".join(lines)
    for number, fact in enumerate(facts, 1):
        start = short_date(fact["valid_at"]) or "unknown"
        end = short_date(fact["invalid_at"])
        if fact["current"]:
            validity = f"valid from {start}, current"
        else:
            validity = f"valid from {start} to {end or 'unknown'}, no longer current"
        lines.append(f"{number}. {fact['fact']}")
        lines.append(f"   {validity}  [group: {fact['group']}]")
        if fact["sources"]:
            for source in fact["sources"]:
                detail = [f"verified_on {source['verified_on']}"] if source.get("verified_on") else []
                if source.get("owner"):
                    detail.append(f"owner {source['owner']}")
                suffix = f" ({', '.join(detail)})" if detail else ""
                lines.append(f"   source: {source['path']}{suffix}")
        else:
            lines.append("   source: not recorded")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Engine work
# --------------------------------------------------------------------------


async def search(brain: Any, question: str, groups: list[str], max_facts: int, prefix: str) -> list[dict[str, Any]]:
    per_group = []
    errors = []
    for group in groups:
        try:
            facts = await brain.search_facts(question, group, max_facts)
        except ToolError as exc:
            # One group failing (for example, a group with no data yet) should not
            # hide the answers from the others.
            errors.append(f"{group}: {exc}")
            continue
        # A role never sees a group it is not listed for, whatever the engine returns.
        per_group.append(only_allowed(facts, [group]))
    if errors and len(errors) == len(groups):
        raise ToolError("; ".join(errors))
    for error in errors:
        print(f"warning: search skipped a group ({error})", file=sys.stderr)
    merged = merge_ranked(per_group, max_facts)

    episodes: dict[str, dict[str, Any]] = {}
    for group in sorted({fact.get("group_id") for fact in merged if fact.get("episodes")}):
        for episode in await brain.get_episodes(group):
            episodes[episode.get("uuid")] = episode
    return [shape_fact(fact, episodes, prefix) for fact in merged]


def _state_groups(root: Path) -> list[str]:
    try:
        files = json.loads((root / ".brain" / "ingested.json").read_text()).get("files", {})
    except (OSError, ValueError, AttributeError):
        return []
    return sorted({entry.get("group") for entry in files.values() if entry.get("group")})


async def query(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve() if args.root else REPO_ROOT
    prefix = group_prefix(args.group_prefix)
    roles = load_roles(Path(args.roles) if args.roles else DEFAULT_ROLES_FILE)
    groups = groups_for_role(roles, args.role, known_groups(root, _state_groups(root), prefix), prefix)
    if args.max_facts <= 0:
        raise UsageError("--max-facts must be a positive number")
    if not args.question.strip():
        raise UsageError("the question is empty")

    async with brain_mcp.connect(args.url) as brain:
        facts = await search(brain, args.question, groups, args.max_facts, prefix)
    if args.current_only:
        facts = [fact for fact in facts if fact["current"]]

    if args.json:
        shown = [g[len(prefix):] if prefix and g.startswith(prefix) else g for g in groups]
        print(json.dumps({"question": args.question, "role": args.role, "groups": shown, "facts": facts}, indent=2))
    else:
        shown = [g[len(prefix):] if prefix and g.startswith(prefix) else g for g in groups]
        print(format_text(args.question, args.role, shown, facts))
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brain query",
        description="Ask the graph a question, limited to the groups a role may see.",
    )
    parser.add_argument("question", help="the question, in quotes")
    parser.add_argument("--as", dest="role", required=True, metavar="ROLE", help="role from scripts/roles.yaml")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--max-facts", type=int, default=10, help="most facts to return (default 10)")
    parser.add_argument("--current-only", action="store_true", help="hide facts that are no longer current")
    parser.add_argument("--roles", default=None, help="roles file (default: scripts/roles.yaml)")
    parser.add_argument("--root", default=None, help="content root used to list groups for \"*\" (default: the repo)")
    parser.add_argument("--group-prefix", default=None, help="prefix for every group id (used by tests)")
    parser.add_argument("--url", default=None, help="MCP endpoint (default: BRAIN_MCP_URL or http://localhost:8000/mcp/)")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return EXIT_OK if exc.code in (0, None) else EXIT_USAGE
    try:
        return asyncio.run(query(args))
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except EngineUnreachable as exc:
        print(f"error: {exc}", file=sys.stderr)
        print("Start the engine with: scripts/brain up", file=sys.stderr)
        return EXIT_ENGINE
    except ToolError as exc:
        print(f"error: the engine rejected the call: {exc}", file=sys.stderr)
        return EXIT_CHECK_FAILED


if __name__ == "__main__":
    sys.exit(main())
