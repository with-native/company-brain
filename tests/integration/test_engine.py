"""End to end against the live engine.

Run with:  uv run pytest -m engine -v

Every graph group these tests write to starts with a random throwaway prefix,
so real data is never read or changed. The groups are cleared at the end.
The tests skip (with the reason) when Docker, the engine or a model API key is
missing. They do not start the engine: run `scripts/brain up` first.

The tests run in file order and build on each other: ingest, search,
re-ingest, role filter, then a changed page.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

import brain_mcp

pytestmark = pytest.mark.engine

PROCESS = "departments/finance/workflows/accounts-payable/processes/invoice-approval.md"
GROUPS = ("company", "decisions", "finance", "customer_support")
INGEST_TIMEOUT = "900"


def _key_present(repo_root: Path) -> bool:
    names = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY")
    if any(os.environ.get(name) for name in names):
        return True
    env_file = repo_root / "engine" / ".env"
    if not env_file.is_file():
        return False
    for line in env_file.read_text().splitlines():
        for name in names:
            if line.strip().startswith(name + "="):
                if line.split("=", 1)[1].strip().strip("'\""):
                    return True
    return False


def _skip_reason(repo_root: Path) -> str | None:
    if shutil.which("docker") is None:
        return "Docker is not installed"
    try:
        docker = subprocess.run(["docker", "info"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "the Docker daemon did not answer"
    if docker.returncode != 0:
        return "the Docker daemon is not running"
    if not _key_present(repo_root):
        return "no OPENAI_API_KEY or ANTHROPIC_API_KEY is set (shell or engine/.env)"
    try:
        brain_mcp.check_health()
    except brain_mcp.EngineUnreachable as exc:
        return f"{exc}; start it with scripts/brain up"
    return None


class Env:
    def __init__(self, repo_root: Path, root: Path, state: Path, roles: Path, prefix: str):
        self.repo_root = repo_root
        self.root = root
        self.state = state
        self.roles = roles
        self.prefix = prefix

    def ingest(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.repo_root / "scripts" / "brain_ingest.py"),
             "--root", str(self.root), "--state", str(self.state),
             "--group-prefix", self.prefix, "--timeout", INGEST_TIMEOUT, *args],
            capture_output=True, text=True, timeout=int(INGEST_TIMEOUT) + 120,
        )

    def query_raw(self, question: str, role: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.repo_root / "scripts" / "brain_query.py"), question,
             "--as", role, "--roles", str(self.roles), "--root", str(self.root),
             "--group-prefix", self.prefix, *args],
            capture_output=True, text=True, timeout=180,
        )

    def query(self, question: str, role: str) -> dict:
        done = self.query_raw(question, role, "--json", "--max-facts", "15")
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    def episodes(self, group: str) -> list[dict]:
        async def work():
            async with brain_mcp.connect() as brain:
                return await brain.get_episodes(self.prefix + group)

        return asyncio.run(work())

    def state_files(self) -> dict:
        return json.loads(self.state.read_text())["files"]


@pytest.fixture(scope="module")
def env(tmp_path_factory: pytest.TempPathFactory) -> Env:
    repo_root = Path(__file__).resolve().parents[2]
    reason = _skip_reason(repo_root)
    if reason:
        pytest.skip(f"engine tests skipped: {reason}")

    base = tmp_path_factory.mktemp("engine")
    root = base / "brain"
    shutil.copytree(repo_root / "tests" / "fixtures" / "brain", root)
    prefix = f"t{uuid.uuid4().hex[:8]}_"
    environment = Env(repo_root, root, base / "ingested.json", repo_root / "tests" / "fixtures" / "roles.yaml", prefix)
    yield environment

    async def cleanup():
        async with brain_mcp.connect() as brain:
            await brain.clear([prefix + group for group in GROUPS])

    try:
        asyncio.run(cleanup())
    except Exception as exc:  # noqa: BLE001 - report, do not hide the test result
        print(f"warning: could not clear test groups with prefix {prefix}: {exc}", file=sys.stderr)


def _texts(result: dict) -> list[str]:
    return [fact["fact"] or "" for fact in result["facts"]]


def test_tool_list_has_what_the_scripts_need(env: Env):
    async def work():
        async with brain_mcp.connect() as brain:
            return await brain.tool_schemas()

    schemas = asyncio.run(work())
    for tool in ("add_memory", "search_memory_facts", "get_episodes", "clear_graph"):
        assert tool in schemas, f"engine does not expose {tool}"
    add_memory = schemas["add_memory"].get("properties", {})
    for param in ("name", "episode_body", "group_id", "source", "source_description", "reference_time"):
        assert param in add_memory, f"add_memory has no {param} parameter in this engine version"


def test_ingest_sends_every_ready_page(env: Env):
    done = env.ingest()
    assert done.returncode == 0, done.stdout + done.stderr
    assert "7 to send, 0 to check, 0 unchanged, 2 not ready" in done.stdout
    assert "Done: 7 sent, 7 processed" in done.stdout
    files = env.state_files()
    assert len(files) == 7
    assert {entry["status"] for entry in files.values()} == {"confirmed"}
    assert {entry["group"] for entry in files.values()} == {env.prefix + g for g in GROUPS}

    finance = env.episodes("finance")
    assert sorted(ep["name"] for ep in finance) == sorted(
        path for path in files if path.startswith("departments/finance/")
    )
    approval = next(ep for ep in finance if ep["name"] == PROCESS)
    assert approval["source_description"].startswith(f"{PROCESS}@worktree | owner: Finance Director")
    assert "verified_on: 2026-01-15" in approval["source_description"]


def test_search_returns_the_expected_fact_with_its_source(env: Env):
    result = env.query("Who approves supplier invoices over 5,000 dollars?", "finance")
    assert result["groups"] == ["company", "decisions", "finance"]
    matching = [fact for fact in result["facts"] if "Okafor" in (fact["fact"] or "")]
    assert matching, f"no fact names the approver: {_texts(result)}"
    sourced = [fact for fact in result["facts"] if fact["sources"]]
    assert sourced, "no fact carries a source page"
    for fact in sourced:
        for source in fact["sources"]:
            assert source["path"].split("/")[0] in ("company-wiki", "departments", "decisions")
            assert source["verified_on"]
    assert any(
        source["path"].startswith("departments/finance/") and source["verified_on"] == "2026-01-15"
        for fact in matching for source in fact["sources"]
    ), f"approver fact has no finance source page: {matching}"

    text = env.query_raw("Who approves supplier invoices over 5,000 dollars?", "finance")
    assert text.returncode == 0, text.stderr
    assert "source: departments/finance/" in text.stdout
    assert "valid from" in text.stdout


def test_reingest_sends_zero_episodes(env: Env):
    before = len(env.episodes("finance"))
    done = env.ingest()
    assert done.returncode == 0, done.stdout + done.stderr
    assert "0 to send, 0 to check, 7 unchanged, 2 not ready" in done.stdout
    assert "Nothing to do." in done.stdout
    assert "sent " not in done.stdout.replace("Nothing was sent", "")
    assert len(env.episodes("finance")) == before


def test_role_filter_hides_the_other_department(env: Env):
    question = "Who approves refund requests and how many days do customers have?"
    support = env.query(question, "support")
    assert support["groups"] == ["company", "customer_support"]
    assert any("Lindqvist" in text or "refund" in text.lower() for text in _texts(support)), _texts(support)
    assert {fact["group"] for fact in support["facts"]} <= {"company", "customer_support"}

    finance = env.query(question, "finance")
    assert {fact["group"] for fact in finance["facts"]} <= {"company", "decisions", "finance"}
    assert not any("Lindqvist" in text for text in _texts(finance)), _texts(finance)
    assert not any(
        source["path"].startswith("departments/customer-support/")
        for fact in finance["facts"] for source in fact["sources"]
    )

    executive = env.query(question, "executive")
    assert set(executive["groups"]) == set(GROUPS)
    assert any("Lindqvist" in text for text in _texts(executive)), _texts(executive)


def test_unknown_role_is_exit_2_with_the_engine_up(env: Env):
    done = env.query_raw("anything", "intern")
    assert done.returncode == 2
    assert "unknown role" in done.stderr


def test_changed_page_makes_the_old_fact_stop_being_current(env: Env):
    before = len(env.episodes("finance"))
    shutil.copyfile(env.repo_root / "tests" / "fixtures" / "changed" / PROCESS, env.root / PROCESS)

    done = env.ingest()
    assert done.returncode == 0, done.stdout + done.stderr
    assert "1 to send, 0 to check, 6 unchanged, 2 not ready" in done.stdout
    assert f"send (changed)" in done.stdout and PROCESS in done.stdout
    assert "Done: 1 sent, 1 processed" in done.stdout

    # The change is a new episode next to the old one, dated by its verified_on.
    finance = env.episodes("finance")
    assert len(finance) == before + 1
    versions = [ep for ep in finance if ep["name"] == PROCESS]
    assert len(versions) == 2
    assert any("verified_on: 2026-03-02" in ep["source_description"] for ep in versions)

    result = env.query("Who approves supplier invoices over 5,000 dollars?", "finance")
    facts = result["facts"]
    new_current = [f for f in facts if "Raman" in (f["fact"] or "") and f["current"]]
    old_ended = [
        f for f in facts
        if "Okafor" in (f["fact"] or "") and "approv" in (f["fact"] or "").lower() and not f["current"]
    ]
    summary = [(f["fact"], f["valid_at"], f["invalid_at"], f["current"]) for f in facts]
    assert any("Raman" in (f["fact"] or "") for f in facts), f"the new approver is not in the graph: {summary}"
    assert new_current or old_ended, f"no temporal change recorded: {summary}"
    for fact in old_ended:
        assert fact["invalid_at"] or fact["expired_at"]
    print("\nTemporal check, facts returned:")
    for row in summary:
        print("  ", row)

    again = env.ingest()
    assert again.returncode == 0
    assert "0 to send, 0 to check, 7 unchanged" in again.stdout
