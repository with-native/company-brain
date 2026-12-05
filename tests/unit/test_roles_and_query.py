"""Role filtering and query output shaping. No engine."""

from __future__ import annotations

from pathlib import Path

import pytest

import brain_mcp
import brain_query as query

ROLES = {
    "executive": "*",
    "finance": ["company", "decisions", "finance"],
    "support": ["company", "customer_support"],
    "single": "finance",
}
ALL = ["company", "decisions", "customer_support", "finance"]


def test_shipped_roles_file_loads(repo_root: Path):
    roles = query.load_roles(repo_root / "scripts" / "roles.yaml")
    assert roles["executive"] == "*"
    assert roles["finance"] == ["company", "decisions", "finance"]
    assert roles["operations"] == ["company", "decisions", "operations"]


def test_shipped_roles_file_says_it_is_not_security(repo_root: Path):
    text = (repo_root / "scripts" / "roles.yaml").read_text()
    assert "not security" in text


def test_role_gets_only_its_groups():
    assert query.groups_for_role(ROLES, "finance", ALL) == ["company", "decisions", "finance"]
    assert query.groups_for_role(ROLES, "support", ALL) == ["company", "customer_support"]
    assert query.groups_for_role(ROLES, "single", ALL) == ["finance"]


def test_star_role_gets_every_known_group():
    assert query.groups_for_role(ROLES, "executive", ALL) == ALL
    assert query.groups_for_role({"all": ["*"]}, "all", ALL) == ALL


def test_role_never_reaches_an_unlisted_group():
    groups = query.groups_for_role(ROLES, "finance", ALL)
    assert "customer_support" not in groups


def test_prefix_is_applied_to_listed_groups():
    assert query.groups_for_role(ROLES, "support", [], prefix="t1_") == ["t1_company", "t1_customer_support"]


def test_unknown_role_is_a_usage_error():
    with pytest.raises(brain_mcp.UsageError, match="unknown role 'intern'"):
        query.groups_for_role(ROLES, "intern", ALL)


def test_malformed_role_is_a_usage_error():
    with pytest.raises(brain_mcp.UsageError):
        query.groups_for_role({"odd": {"a": 1}}, "odd", ALL)


def test_missing_or_empty_roles_file(tmp_path: Path):
    with pytest.raises(brain_mcp.UsageError, match="not found"):
        query.load_roles(tmp_path / "none.yaml")
    empty = tmp_path / "roles.yaml"
    empty.write_text("# nothing\n")
    with pytest.raises(brain_mcp.UsageError, match="no `roles:`"):
        query.load_roles(empty)
    empty.write_text("roles: [unclosed\n")
    with pytest.raises(brain_mcp.UsageError, match="not valid YAML"):
        query.load_roles(empty)


def test_only_allowed_drops_facts_from_other_groups():
    facts = [
        {"uuid": "1", "group_id": "finance", "fact": "a"},
        {"uuid": "2", "group_id": "customer_support", "fact": "b"},
        {"uuid": "3", "fact": "no group"},
    ]
    assert [f["uuid"] for f in query.only_allowed(facts, ["finance", "company"])] == ["1"]
    assert query.only_allowed(facts, []) == []


def test_known_groups_from_folders_and_state(brain_tree: Path):
    assert brain_mcp.known_groups(brain_tree) == ["company", "decisions", "customer_support", "finance"]
    assert brain_mcp.known_groups(brain_tree, ["finance", "retired_team"]) == [
        "company", "decisions", "customer_support", "finance", "retired_team",
    ]
    prefixed = brain_mcp.known_groups(brain_tree, ["t1_finance", "other_team"], prefix="t1_")
    assert prefixed == ["t1_company", "t1_decisions", "t1_customer_support", "t1_finance"]


def test_group_prefix_validation(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("BRAIN_GROUP_PREFIX", raising=False)
    assert brain_mcp.group_prefix() == ""
    assert brain_mcp.group_prefix("t1_") == "t1_"
    monkeypatch.setenv("BRAIN_GROUP_PREFIX", "env_")
    assert brain_mcp.group_prefix() == "env_"
    with pytest.raises(brain_mcp.UsageError):
        brain_mcp.group_prefix("bad prefix!")


def test_merge_ranked_interleaves_dedupes_and_puts_current_first():
    a = [{"uuid": "a1"}, {"uuid": "a2", "invalid_at": "2026-03-02T00:00:00Z"}, {"uuid": "a3"}]
    b = [{"uuid": "b1"}, {"uuid": "a1"}]
    merged = query.merge_ranked([a, b], limit=10)
    assert [f["uuid"] for f in merged] == ["a1", "b1", "a3", "a2"]
    assert [f["uuid"] for f in query.merge_ranked([a, b], limit=2)] == ["a1", "b1"]
    assert query.merge_ranked([], limit=5) == []


def test_is_current():
    assert query.is_current({"valid_at": "2026-01-15T00:00:00Z", "invalid_at": None})
    assert not query.is_current({"invalid_at": "2026-03-02T00:00:00Z"})
    assert not query.is_current({"expired_at": "2026-03-02T00:00:00Z"})


EPISODES = {
    "ep1": {
        "uuid": "ep1",
        "name": "departments/finance/department.md",
        "source_description": "departments/finance/department.md@abc1234 | owner: Finance Director | "
        "source: Handbook | verified_on: 2026-01-15 | hash:0123456789ab",
    },
    "ep2": {"uuid": "ep2", "name": "note written by an agent", "source_description": "chat"},
}


def test_shape_fact_looks_up_the_source_page():
    fact = {
        "uuid": "f1",
        "name": "LEADS",
        "fact": "Dana Okafor leads the Finance department",
        "group_id": "t1_finance",
        "valid_at": "2026-01-15T00:00:00Z",
        "invalid_at": None,
        "expired_at": None,
        "episodes": ["ep1", "ep2", "gone"],
    }
    shaped = query.shape_fact(fact, EPISODES, prefix="t1_")
    assert shaped["group"] == "finance"
    assert shaped["current"] is True
    assert shaped["sources"][0] == {
        "path": "departments/finance/department.md",
        "verified_on": "2026-01-15",
        "owner": "Finance Director",
        "source": "Handbook",
        "git_ref": "abc1234",
    }
    assert shaped["sources"][1]["path"] == "note written by an agent"
    assert len(shaped["sources"]) == 2


def test_format_text_shows_validity_and_source():
    current = query.shape_fact(
        {"fact": "Priya Raman approves invoices", "group_id": "finance",
         "valid_at": "2026-03-02T00:00:00Z", "episodes": ["ep1"]},
        EPISODES,
    )
    old = query.shape_fact(
        {"fact": "Dana Okafor approves invoices", "group_id": "finance",
         "valid_at": "2026-01-15T00:00:00Z", "invalid_at": "2026-03-02T00:00:00Z", "episodes": []},
        EPISODES,
    )
    text = query.format_text("Who approves invoices?", "finance", ["company", "finance"], [current, old])
    assert "Role: finance (groups: company, finance)" in text
    assert "1. Priya Raman approves invoices" in text
    assert "valid from 2026-03-02, current  [group: finance]" in text
    assert "source: departments/finance/department.md (verified_on 2026-01-15, owner Finance Director)" in text
    assert "valid from 2026-01-15 to 2026-03-02, no longer current" in text
    assert "source: not recorded" in text


def test_format_text_with_no_facts():
    assert "No facts found" in query.format_text("q", "finance", ["finance"], [])
