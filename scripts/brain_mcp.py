"""Shared helpers for the Company Brain scripts.

Everything in this module imports without a running engine. The MCP client
library is only loaded when a connection is opened, so unit tests can use the
pure functions here with no network.

Run as a script for a few small engine tasks used by `scripts/brain`:

    brain_mcp.py tools             list the tools the engine exposes
    brain_mcp.py groups            list the graph groups this repo maps to
    brain_mcp.py clear [groups]    clear the given groups (default: all known)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_CHECK_FAILED = 1
EXIT_USAGE = 2
EXIT_ENGINE = 3

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MCP_URL = "http://localhost:8000/mcp/"
CONTENT_ROOTS = ("company-wiki", "departments", "decisions")
TEMPLATE_DIR = "_template"

GROUP_COMPANY = "company"
GROUP_DECISIONS = "decisions"

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_GROUP_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class EngineUnreachable(Exception):
    """The engine did not answer. Callers turn this into exit code 3."""


class ToolError(Exception):
    """The engine answered, but the tool call reported an error."""


class UsageError(Exception):
    """Bad input from the caller. Callers turn this into exit code 2."""


# --------------------------------------------------------------------------
# Pure helpers (no network)
# --------------------------------------------------------------------------


def mcp_url() -> str:
    return os.environ.get("BRAIN_MCP_URL", DEFAULT_MCP_URL)


def health_url(url: str | None = None) -> str:
    """The health endpoint that belongs to an MCP endpoint URL."""
    base = (url or mcp_url()).rstrip("/")
    if base.endswith("/mcp"):
        base = base[: -len("/mcp")]
    return base + "/health"


def group_prefix(explicit: str | None = None) -> str:
    """Prefix put in front of every group id. Empty in normal use.

    Tests set it so they never touch real groups.
    """
    prefix = explicit if explicit is not None else os.environ.get("BRAIN_GROUP_PREFIX", "")
    if prefix and not _GROUP_RE.match(prefix):
        raise UsageError(f"group prefix {prefix!r} may only contain letters, digits, '_' and '-'")
    return prefix


def department_group(slug: str) -> str:
    """Graph group for a department folder slug: every '-' becomes '_'."""
    if not _SLUG_RE.match(slug):
        raise ValueError(
            f"department folder {slug!r} is not a valid slug (lowercase a-z, 0-9 and '-')"
        )
    return slug.replace("-", "_")


def group_for_path(rel_path: str) -> str | None:
    """Map a repo-relative path to its graph group, or None when it is never ingested."""
    parts = Path(rel_path).as_posix().split("/")
    if len(parts) < 2:
        return None
    root = parts[0]
    if root == "company-wiki":
        return GROUP_COMPANY
    if root == "decisions":
        return GROUP_DECISIONS
    if root == "departments":
        if len(parts) < 3:
            return None
        return department_group(parts[1])
    return None


def known_groups(root: Path, state_groups: list[str] | None = None, prefix: str = "") -> list[str]:
    """Every group this repo maps to: company, decisions, one per department folder,
    plus any group recorded in the ingest state. The prefix is applied to all of them."""
    groups = [GROUP_COMPANY, GROUP_DECISIONS]
    departments = root / "departments"
    if departments.is_dir():
        for child in sorted(departments.iterdir()):
            if child.is_dir() and child.name != TEMPLATE_DIR and _SLUG_RE.match(child.name):
                groups.append(department_group(child.name))
    result = [prefix + g for g in groups]
    for g in state_groups or []:
        if g not in result and (not prefix or g.startswith(prefix)):
            result.append(g)
    return result


def filter_tool_args(args: dict[str, Any], input_schema: dict[str, Any] | None) -> dict[str, Any]:
    """Drop None values, and drop arguments the tool's schema does not list.

    The engine image is pinned, but this keeps the client working if a
    different server version exposes a slightly different parameter set.
    """
    clean = {k: v for k, v in args.items() if v is not None}
    properties = (input_schema or {}).get("properties")
    if not properties:
        return clean
    return {k: v for k, v in clean.items() if k in properties}


def parse_tool_result(result: Any) -> dict[str, Any]:
    """Turn an MCP tool result into a plain dict. Raises ToolError on an error result."""
    structured = getattr(result, "structured_content", None)
    if structured is None:
        structured = getattr(result, "structuredContent", None)
    is_error = getattr(result, "is_error", None)
    if is_error is None:
        is_error = getattr(result, "isError", False)

    data: Any = structured
    text = ""
    if data is None:
        for block in getattr(result, "content", None) or []:
            block_text = getattr(block, "text", None)
            if block_text:
                text = block_text
                break
        try:
            data = json.loads(text) if text else {}
        except json.JSONDecodeError:
            data = {"message": text}
    if isinstance(data, dict) and set(data.keys()) == {"result"} and isinstance(data["result"], dict):
        data = data["result"]
    if not isinstance(data, dict):
        data = {"result": data}
    if is_error:
        raise ToolError(str(data.get("error") or data.get("message") or text or "tool call failed"))
    if "error" in data and data["error"]:
        raise ToolError(str(data["error"]))
    return data


def _is_connection_error(exc: BaseException) -> bool:
    if isinstance(exc, BaseExceptionGroup):
        return any(_is_connection_error(e) for e in exc.exceptions)
    if isinstance(exc, (ConnectionError, TimeoutError, OSError)):
        return True
    name = type(exc).__name__
    if name in {
        "ConnectError",
        "ConnectTimeout",
        "ReadTimeout",
        "ReadError",
        "RemoteProtocolError",
        "TransportError",
        "NetworkError",
        "StreamableHTTPError",
        "HTTPStatusError",
    }:
        return True
    cause = exc.__cause__ or exc.__context__
    return _is_connection_error(cause) if cause is not None else False


# --------------------------------------------------------------------------
# Engine access
# --------------------------------------------------------------------------


def check_health(url: str | None = None, timeout: float = 5.0) -> None:
    """Raise EngineUnreachable unless GET /health answers 200."""
    import httpx

    target = health_url(url)
    try:
        response = httpx.get(target, timeout=timeout)
    except httpx.HTTPError as exc:
        raise EngineUnreachable(f"engine not reachable at {target} ({type(exc).__name__})") from exc
    if response.status_code != 200:
        raise EngineUnreachable(f"engine health check at {target} returned HTTP {response.status_code}")


class Brain:
    """A thin wrapper over an open MCP client session to the engine."""

    def __init__(self, client: Any):
        self._client = client
        self._schemas: dict[str, dict[str, Any]] | None = None

    async def tool_schemas(self) -> dict[str, dict[str, Any]]:
        if self._schemas is None:
            listing = await self._client.list_tools()
            schemas: dict[str, dict[str, Any]] = {}
            for tool in listing.tools:
                schema = getattr(tool, "input_schema", None)
                if schema is None:
                    schema = getattr(tool, "inputSchema", None)
                schemas[tool.name] = schema or {}
            self._schemas = schemas
        return self._schemas

    async def tool_names(self) -> list[str]:
        return sorted((await self.tool_schemas()).keys())

    async def call(self, tool: str, **args: Any) -> dict[str, Any]:
        schemas = await self.tool_schemas()
        if tool not in schemas:
            raise ToolError(f"the engine does not expose a tool named {tool!r}")
        result = await self._client.call_tool(tool, filter_tool_args(args, schemas[tool]))
        return parse_tool_result(result)

    async def add_memory(self, **episode: Any) -> dict[str, Any]:
        return await self.call("add_memory", **episode)

    async def get_episodes(self, group_id: str, max_episodes: int = 10000) -> list[dict[str, Any]]:
        data = await self.call("get_episodes", group_ids=[group_id], max_episodes=max_episodes)
        return list(data.get("episodes") or [])

    async def search_facts(self, query: str, group_id: str, max_facts: int = 10) -> list[dict[str, Any]]:
        data = await self.call(
            "search_memory_facts", query=query, group_ids=[group_id], max_facts=max_facts
        )
        return list(data.get("facts") or [])

    async def clear(self, groups: list[str]) -> None:
        # One call per group, so a failure names the group it happened in.
        for group in groups:
            await self.call("clear_graph", group_ids=[group])


@asynccontextmanager
async def connect(url: str | None = None):
    """Open a connection to the engine. Raises EngineUnreachable when it is down."""
    target = url or mcp_url()
    check_health(target)
    from mcp import Client

    try:
        async with Client(target) as client:
            yield Brain(client)
    except (EngineUnreachable, ToolError, UsageError):
        raise
    except BaseException as exc:  # noqa: BLE001 - the client raises exception groups
        if isinstance(exc, (KeyboardInterrupt, SystemExit, asyncio.CancelledError)):
            raise
        if _is_connection_error(exc):
            raise EngineUnreachable(f"lost the connection to the engine at {target}") from exc
        raise


def run(coro: Any) -> Any:
    return asyncio.run(coro)


# --------------------------------------------------------------------------
# Small CLI used by scripts/brain
# --------------------------------------------------------------------------


def _state_groups(root: Path) -> list[str]:
    state_file = root / ".brain" / "ingested.json"
    try:
        files = json.loads(state_file.read_text()).get("files", {})
    except (OSError, ValueError):
        return []
    return sorted({entry.get("group") for entry in files.values() if entry.get("group")})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="brain_mcp.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("tools", help="list the engine's MCP tools, one per line")
    sub.add_parser("groups", help="list the graph groups this repo maps to")
    clear = sub.add_parser("clear", help="clear graph groups")
    clear.add_argument("groups", nargs="*", help="groups to clear (default: every known group)")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE if exc.code not in (0, None) else EXIT_OK

    try:
        prefix = group_prefix()
        if args.command == "groups":
            print("\n".join(known_groups(REPO_ROOT, _state_groups(REPO_ROOT), prefix)))
            return EXIT_OK

        async def work() -> int:
            async with connect() as brain:
                if args.command == "tools":
                    print("\n".join(await brain.tool_names()))
                    return EXIT_OK
                groups = args.groups or known_groups(REPO_ROOT, _state_groups(REPO_ROOT), prefix)
                await brain.clear(groups)
                print(f"cleared {len(groups)} group(s): {', '.join(groups)}")
                return EXIT_OK

        return run(work())
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except EngineUnreachable as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ENGINE
    except ToolError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_CHECK_FAILED


if __name__ == "__main__":
    sys.exit(main())
