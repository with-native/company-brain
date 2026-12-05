"""Shared test setup.

Unit tests (tests/unit) need no network and no engine.
Integration tests (tests/integration) carry the `engine` marker and talk to the
live engine. They skip themselves when Docker, the engine or the key is missing.

    uv run pytest tests/unit
    uv run pytest -m engine
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
FIXTURES = REPO_ROOT / "tests" / "fixtures"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "engine: needs the live engine (Docker, FalkorDB, the MCP server) and a model API key; "
        "skipped with a message when any of them is missing",
    )


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture
def brain_tree(tmp_path: Path) -> Path:
    """A private copy of the fixture knowledge tree."""
    target = tmp_path / "brain"
    shutil.copytree(FIXTURES / "brain", target)
    return target
