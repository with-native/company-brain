"""Usage errors and exit codes. Nothing here reaches an engine: the only
connection attempts go to a closed local port."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

import brain_ingest
import brain_query

CLOSED = "http://127.0.0.1:1/mcp/"


def run_brain(repo_root: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ, BRAIN_MCP_URL=CLOSED)
    return subprocess.run(
        ["bash", str(repo_root / "scripts" / "brain"), *args],
        capture_output=True, text=True, env=env, cwd=cwd or repo_root, timeout=120,
    )


def test_no_command_is_usage_error(repo_root: Path):
    done = run_brain(repo_root)
    assert done.returncode == 2
    assert "Usage: scripts/brain" in done.stderr


def test_help_is_ok(repo_root: Path):
    done = run_brain(repo_root, "help")
    assert done.returncode == 0
    for command in ("setup", "up", "down", "status", "doctor", "ingest", "query", "check", "reset"):
        assert command in done.stdout


def test_unknown_command_is_usage_error(repo_root: Path):
    done = run_brain(repo_root, "launch")
    assert done.returncode == 2
    assert "unknown command: launch" in done.stderr


@pytest.mark.parametrize(
    "args",
    [("down", "--everything"), ("down", "-v", "extra"), ("reset", "--now"), ("status", "x"),
     ("up", "x"), ("doctor", "x"), ("check", "x"), ("setup", "x")],
)
def test_bad_arguments_are_usage_errors(repo_root: Path, args):
    assert run_brain(repo_root, *args).returncode == 2


def test_status_when_engine_is_down_is_exit_3(repo_root: Path):
    done = run_brain(repo_root, "status")
    assert done.returncode == 3
    assert done.stdout.count("\n") == 1
    assert "not reachable" in done.stdout


def test_reset_when_engine_is_down_changes_nothing(repo_root: Path):
    done = run_brain(repo_root, "reset", "--yes")
    assert done.returncode == 3
    assert "Nothing was changed" in done.stderr


def test_brain_works_from_another_directory(repo_root: Path, tmp_path: Path):
    done = run_brain(repo_root, "status", cwd=tmp_path)
    assert done.returncode == 3


def test_script_is_executable(repo_root: Path):
    assert os.access(repo_root / "scripts" / "brain", os.X_OK)


# ---- query -----------------------------------------------------------------


def test_query_without_role_is_usage_error(capsys):
    assert brain_query.main(["What is the refund window?"]) == 2
    assert "--as" in capsys.readouterr().err


def test_query_without_question_is_usage_error():
    assert brain_query.main(["--as", "finance"]) == 2


def test_query_unknown_role_is_exit_2_before_any_connection(fixtures_dir: Path, capsys):
    code = brain_query.main(
        ["q", "--as", "intern", "--roles", str(fixtures_dir / "roles.yaml"), "--url", CLOSED]
    )
    assert code == 2
    assert "unknown role 'intern'" in capsys.readouterr().err


def test_query_bad_max_facts_is_usage_error(fixtures_dir: Path):
    code = brain_query.main(
        ["q", "--as", "finance", "--max-facts", "0", "--roles", str(fixtures_dir / "roles.yaml"), "--url", CLOSED]
    )
    assert code == 2


def test_query_engine_down_is_exit_3(fixtures_dir: Path, capsys):
    code = brain_query.main(["q", "--as", "finance", "--roles", str(fixtures_dir / "roles.yaml"), "--url", CLOSED])
    assert code == 3
    assert "not reachable" in capsys.readouterr().err


def test_query_help_is_ok():
    assert brain_query.main(["--help"]) == 0


def test_query_through_the_wrapper_keeps_exit_codes(repo_root: Path):
    assert run_brain(repo_root, "query", "q").returncode == 2
    assert run_brain(repo_root, "query", "q", "--as", "no-such-role").returncode == 2


# ---- ingest ----------------------------------------------------------------


def test_ingest_unknown_option_is_usage_error():
    assert brain_ingest.main(["--frobnicate"]) == 2


def test_ingest_missing_path_is_usage_error(brain_tree: Path, tmp_path: Path, capsys):
    code = brain_ingest.main(
        ["--root", str(brain_tree), "--state", str(tmp_path / "s.json"), "--dry-run", "departments/nope"]
    )
    assert code == 2
    assert "path not found" in capsys.readouterr().err


def test_ingest_bad_prefix_is_usage_error(brain_tree: Path, tmp_path: Path):
    code = brain_ingest.main(
        ["--root", str(brain_tree), "--state", str(tmp_path / "s.json"), "--dry-run", "--group-prefix", "no spaces"]
    )
    assert code == 2


def test_ingest_dry_run_prints_plan_and_writes_nothing(brain_tree: Path, tmp_path: Path, capsys):
    state = tmp_path / "state" / "ingested.json"
    code = brain_ingest.main(["--root", str(brain_tree), "--state", str(state), "--dry-run", "--url", CLOSED])
    out = capsys.readouterr().out
    assert code == 0
    assert "7 to send, 0 to check, 0 unchanged, 2 not ready" in out
    assert "departments/finance/department.md  ->  finance  @ 2026-01-15" in out
    assert "unfilled placeholder" in out
    assert "Dry run" in out
    assert not state.exists()
    assert not (brain_tree / ".brain").exists()


def test_ingest_engine_down_is_exit_3_and_keeps_state_empty(brain_tree: Path, tmp_path: Path, capsys):
    state = tmp_path / "ingested.json"
    code = brain_ingest.main(["--root", str(brain_tree), "--state", str(state), "--url", CLOSED])
    assert code == 3
    assert "scripts/brain up" in capsys.readouterr().err
    assert not state.exists()


def test_scripts_run_as_programs(repo_root: Path, brain_tree: Path, tmp_path: Path):
    done = subprocess.run(
        [sys.executable, str(repo_root / "scripts" / "brain_ingest.py"), "--root", str(brain_tree),
         "--state", str(tmp_path / "s.json"), "--dry-run"],
        capture_output=True, text=True, timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert "7 to send" in done.stdout
