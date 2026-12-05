"""Pure ingest logic: frontmatter, placeholder skip, mapping, hashing, episodes, plan."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

import pytest

import brain_ingest as ingest
import brain_mcp

PROCESS = "departments/finance/workflows/accounts-payable/processes/invoice-approval.md"


# ---- frontmatter -----------------------------------------------------------


def test_split_frontmatter_returns_block_and_body():
    raw, body = ingest.split_frontmatter("---\nowner: A\nstatus: current\n---\n\n# Title\n\nText.\n")
    assert raw == "owner: A\nstatus: current"
    assert body.strip() == "# Title\n\nText."


def test_split_frontmatter_without_block():
    raw, body = ingest.split_frontmatter("# Title\n\n---\n\nnot frontmatter\n")
    assert raw is None
    assert body.startswith("# Title")


def test_raw_fields_reads_values_as_written():
    fields = ingest.raw_fields("owner: {{owner}}\nreview_every: 90d   # <n>[dwmy]\n  nested: x\nstatus: current")
    assert fields == {"owner": "{{owner}}", "review_every": "90d", "status": "current"}


def test_load_page_reads_fact_frontmatter(fixtures_dir: Path):
    data = (fixtures_dir / "brain" / PROCESS).read_bytes()
    page = ingest.load_page(PROCESS, data)
    assert isinstance(page, ingest.Page)
    assert page.owner == "Finance Director"
    assert page.source == "Finance team handbook, section 4"
    assert page.reference_date == "2026-01-15"
    assert page.status == "current"
    assert page.group == "finance"
    assert page.body.startswith("# Invoice approval")
    assert "verified_on" not in page.body


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (date(2026, 1, 15), "2026-01-15"),
        ("2026-01-15", "2026-01-15"),
        (" 2026-01-15 ", "2026-01-15"),
        ("15 January 2026", None),
        ("", None),
        (None, None),
        (20260115, None),
    ],
)
def test_parse_date(value, expected):
    assert ingest.parse_date(value) == expected


def test_page_without_frontmatter_is_skipped():
    result = ingest.load_page("company-wiki/company/notes.md", b"# Notes\n\nSome text.\n")
    assert isinstance(result, ingest.Skipped)
    assert result.reason == "no frontmatter"


def test_page_with_missing_required_field_is_skipped():
    text = b"---\nowner: A\nsource: B\nstatus: current\n---\n\nBody.\n"
    result = ingest.load_page("company-wiki/company/notes.md", text)
    assert isinstance(result, ingest.Skipped)
    assert "verified_on" in result.reason


def test_page_with_bad_date_is_skipped():
    text = b"---\nowner: A\nsource: B\nverified_on: last spring\n---\n\nBody.\n"
    result = ingest.load_page("company-wiki/company/notes.md", text)
    assert isinstance(result, ingest.Skipped)
    assert "verified_on is not" in result.reason


def test_page_with_empty_body_is_skipped():
    text = b"---\nowner: A\nsource: B\nverified_on: 2026-01-01\n---\n\n   \n"
    result = ingest.load_page("company-wiki/company/notes.md", text)
    assert isinstance(result, ingest.Skipped)
    assert "no content" in result.reason


# ---- placeholders ----------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    ["[Name or role]", "{{owner}}", '"[YYYY-MM-DD]"', "'{{verified_on}}'", "  [x]", ["Name"], {"a": 1}],
)
def test_is_placeholder_true(value):
    assert ingest.is_placeholder(value) is True


@pytest.mark.parametrize("value", ["Finance Director", "2026-01-15", "a [note] inside", "", None, 90])
def test_is_placeholder_false(value):
    assert ingest.is_placeholder(value) is False


@pytest.mark.parametrize("name", ["expenses.md", "travel.md"])
def test_placeholder_pages_are_skipped(fixtures_dir: Path, name: str):
    rel = f"company-wiki/policies/{name}"
    result = ingest.load_page(rel, (fixtures_dir / "brain" / rel).read_bytes())
    assert isinstance(result, ingest.Skipped)
    assert result.reason == "unfilled placeholder in: owner, source, verified_on"


def test_one_placeholder_field_is_enough_to_skip():
    text = b"---\nowner: Finance Director\nsource: Handbook\nverified_on: [YYYY-MM-DD]\n---\n\nBody.\n"
    result = ingest.load_page("company-wiki/company/notes.md", text)
    assert isinstance(result, ingest.Skipped)
    assert result.reason == "unfilled placeholder in: verified_on"


# ---- path -> group ---------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "group"),
    [
        ("company-wiki/company/overview.md", "company"),
        ("company-wiki/policies/expenses.md", "company"),
        ("decisions/2026-02-03-pay-suppliers-weekly.md", "decisions"),
        ("departments/finance/department.md", "finance"),
        ("departments/customer-support/workflows/x/processes/y.md", "customer_support"),
        ("departments/a-b-c/department.md", "a_b_c"),
        ("departments/loose-file.md", None),
        ("raw/notes.md", None),
        ("archive/old.md", None),
        ("README.md", None),
    ],
)
def test_group_for_path(path, group):
    assert brain_mcp.group_for_path(path) == group


@pytest.mark.parametrize("slug", ["Finance", "customer support", "ops_team", "-ops", ""])
def test_bad_department_slug_is_rejected(slug):
    with pytest.raises(ValueError):
        brain_mcp.department_group(slug)


def test_page_in_bad_department_folder_is_skipped_not_fatal():
    text = b"---\nowner: A\nsource: B\nverified_on: 2026-01-01\n---\n\nBody.\n"
    result = ingest.load_page("departments/Bad Name/department.md", text)
    assert isinstance(result, ingest.Skipped)
    assert "not a valid slug" in result.reason


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("company-wiki/company/overview.md", True),
        ("departments/finance/department.md", True),
        ("decisions/2026-02-03-x.md", True),
        ("company-wiki/company/README.md", False),
        ("decisions/guide.md", False),
        ("departments/_template/department.md", False),
        ("departments/finance/workflows/_template/workflow.md", False),
        ("company-wiki/policies/_template.md", False),
        ("departments/finance/notes.txt", False),
        ("departments/finance/.hidden.md", False),
        ("raw/2026-01-01-call.md", False),
        ("archive/old.md", False),
        ("README.md", False),
    ],
)
def test_is_candidate(path, expected):
    assert ingest.is_candidate(path) is expected


# ---- walk ------------------------------------------------------------------


def test_discover_finds_pages_and_reports_skips(brain_tree: Path):
    pages, skipped = ingest.discover(brain_tree)
    assert [p.path for p in pages] == [
        "company-wiki/company/overview.md",
        "decisions/2026-02-03-pay-suppliers-weekly.md",
        "departments/customer-support/department.md",
        "departments/customer-support/workflows/ticket-handling/processes/refund-requests.md",
        "departments/finance/department.md",
        PROCESS,
        "departments/finance/workflows/accounts-payable/workflow.md",
    ]
    assert sorted(s.path for s in skipped) == [
        "company-wiki/policies/expenses.md",
        "company-wiki/policies/travel.md",
    ]
    assert {p.group for p in pages} == {"company", "decisions", "finance", "customer_support"}


def test_discover_ignores_raw_and_archive(brain_tree: Path):
    for name in ("raw", "archive"):
        (brain_tree / name).mkdir()
        (brain_tree / name / "note.md").write_text(
            "---\nowner: A\nsource: B\nverified_on: 2026-01-01\n---\n\nBody.\n"
        )
    pages, _ = ingest.discover(brain_tree)
    assert not [p for p in pages if p.path.startswith(("raw/", "archive/"))]


def test_discover_limited_to_given_paths(brain_tree: Path):
    pages, _ = ingest.discover(brain_tree, ["departments/finance"])
    assert {p.group for p in pages} == {"finance"}
    pages, _ = ingest.discover(brain_tree, [PROCESS])
    assert [p.path for p in pages] == [PROCESS]


def test_discover_resolves_paths_relative_to_cwd(brain_tree: Path):
    pages, _ = ingest.discover(brain_tree, ["finance"], cwd=brain_tree / "departments")
    assert {p.group for p in pages} == {"finance"}


def test_discover_rejects_missing_and_outside_paths(brain_tree: Path, tmp_path: Path):
    with pytest.raises(brain_mcp.UsageError, match="not found"):
        ingest.discover(brain_tree, ["departments/nope"])
    outside = tmp_path / "elsewhere.md"
    outside.write_text("x")
    with pytest.raises(brain_mcp.UsageError, match="outside the repo"):
        ingest.discover(brain_tree, [str(outside)])
    (brain_tree / "raw").mkdir()
    with pytest.raises(brain_mcp.UsageError, match="never ingested"):
        ingest.discover(brain_tree, ["raw"])


def test_decision_date_comes_from_the_filename(brain_tree: Path):
    pages, _ = ingest.discover(brain_tree, ["decisions"])
    assert len(pages) == 1
    assert pages[0].reference_date == "2026-02-03"
    assert pages[0].group == "decisions"


def test_decision_without_a_date_is_skipped():
    result = ingest.load_page("decisions/pay-suppliers-weekly.md", b"# Decision\n\nText.\n")
    assert isinstance(result, ingest.Skipped)
    assert "YYYY-MM-DD" in result.reason


# ---- hash and idempotency --------------------------------------------------


def test_hash_is_stable_and_content_sensitive():
    assert ingest.content_hash(b"abc") == ingest.content_hash(b"abc")
    assert ingest.content_hash(b"abc") != ingest.content_hash(b"abd")
    assert len(ingest.content_hash(b"abc")) == 64


def _confirm_all(pages, state, prefix=""):
    for page in pages:
        ingest.record(state, page, prefix, "confirmed", "worktree")


def test_plan_first_run_sends_everything(brain_tree: Path):
    pages, _ = ingest.discover(brain_tree)
    actions = ingest.plan(pages, {"version": 1, "files": {}})
    assert {a.kind for a in actions} == {"new"}
    assert all(a.sends for a in actions)


def test_plan_second_run_sends_nothing(brain_tree: Path, tmp_path: Path):
    state_file = tmp_path / "state" / "ingested.json"
    pages, _ = ingest.discover(brain_tree)
    state = ingest.load_state(state_file)
    _confirm_all(pages, state)
    ingest.save_state(state_file, state)

    again, _ = ingest.discover(brain_tree)
    actions = ingest.plan(again, ingest.load_state(state_file))
    assert {a.kind for a in actions} == {"unchanged"}
    assert not any(a.sends for a in actions)


def test_plan_changed_file_is_sent_again_and_only_that_file(brain_tree: Path, fixtures_dir: Path):
    pages, _ = ingest.discover(brain_tree)
    state = {"version": 1, "files": {}}
    _confirm_all(pages, state)

    shutil.copyfile(fixtures_dir / "changed" / PROCESS, brain_tree / PROCESS)
    again, _ = ingest.discover(brain_tree)
    actions = ingest.plan(again, state)
    assert [(a.page.path, a.kind) for a in actions if a.sends] == [(PROCESS, "changed")]
    changed = next(a.page for a in actions if a.sends)
    assert changed.reference_date == "2026-03-02"
    assert changed.owner == "Controller"


def test_plan_sent_but_not_confirmed_is_checked_not_resent(brain_tree: Path):
    pages, _ = ingest.discover(brain_tree)
    state = {"version": 1, "files": {}}
    for page in pages:
        ingest.record(state, page, "", "sent", "worktree")
    actions = ingest.plan(pages, state)
    assert {a.kind for a in actions} == {"unconfirmed"}
    assert not any(a.sends for a in actions)


def test_plan_other_group_prefix_counts_as_changed(brain_tree: Path):
    pages, _ = ingest.discover(brain_tree)
    state = {"version": 1, "files": {}}
    _confirm_all(pages, state)
    assert {a.kind for a in ingest.plan(pages, state, prefix="t1_")} == {"changed"}


def test_state_round_trip_and_bad_state(tmp_path: Path):
    state_file = tmp_path / "nested" / "ingested.json"
    assert ingest.load_state(state_file) == {"version": 1, "files": {}}
    ingest.save_state(state_file, {"version": 1, "files": {"a.md": {"hash": "x"}}})
    assert ingest.load_state(state_file)["files"]["a.md"]["hash"] == "x"
    state_file.write_text("not json")
    with pytest.raises(brain_mcp.UsageError):
        ingest.load_state(state_file)
    state_file.write_text("[]")
    with pytest.raises(brain_mcp.UsageError):
        ingest.load_state(state_file)


# ---- episode building ------------------------------------------------------


def _page(fixtures_dir: Path, rel: str = PROCESS) -> ingest.Page:
    page = ingest.load_page(rel, (fixtures_dir / "brain" / rel).read_bytes())
    assert isinstance(page, ingest.Page)
    return page


def test_build_episode_fields(fixtures_dir: Path):
    page = _page(fixtures_dir)
    episode = ingest.build_episode(page, "abc1234")
    assert episode["name"] == PROCESS
    assert episode["group_id"] == "finance"
    assert episode["source"] == "text"
    assert episode["reference_time"] == "2026-01-15T00:00:00Z"
    assert episode["source_description"] == (
        f"{PROCESS}@abc1234 | owner: Finance Director | "
        "source: Finance team handbook, section 4 | verified_on: 2026-01-15 | "
        f"hash:{page.content_hash[:12]}"
    )
    assert episode["episode_body"].startswith(f"Company knowledge page: {PROCESS} (owner: Finance Director")
    assert "Dana Okafor" in episode["episode_body"]
    assert "review_every" not in episode["episode_body"]
    assert set(episode) == {
        "name", "episode_body", "group_id", "source", "source_description", "reference_time",
    }


def test_build_episode_defaults_to_worktree_and_applies_prefix(fixtures_dir: Path):
    episode = ingest.build_episode(_page(fixtures_dir), prefix="t1_")
    assert episode["source_description"].startswith(f"{PROCESS}@worktree | ")
    assert episode["group_id"] == "t1_finance"


def test_build_episode_for_a_decision(fixtures_dir: Path):
    rel = "decisions/2026-02-03-pay-suppliers-weekly.md"
    episode = ingest.build_episode(_page(fixtures_dir, rel))
    assert episode["group_id"] == "decisions"
    assert episode["reference_time"] == "2026-02-03T00:00:00Z"
    assert "decided_on: 2026-02-03" in episode["source_description"]
    assert "owner:" not in episode["source_description"]


def test_source_description_round_trip(fixtures_dir: Path):
    page = _page(fixtures_dir)
    info = ingest.parse_source_description(ingest.build_episode(page, "abc1234")["source_description"])
    assert info == {
        "path": PROCESS,
        "git_ref": "abc1234",
        "owner": "Finance Director",
        "source": "Finance team handbook, section 4",
        "verified_on": "2026-01-15",
        "hash": page.content_hash[:12],
    }
    assert ingest.parse_source_description("") == {}
    assert ingest.parse_source_description("written by an agent") == {}


def test_episode_present_matches_name_and_hash(fixtures_dir: Path):
    page = _page(fixtures_dir)
    episode = ingest.build_episode(page)
    stored = {"name": episode["name"], "source_description": episode["source_description"]}
    assert ingest.episode_present([stored], page)
    older = dict(stored, source_description=stored["source_description"].replace(page.content_hash[:12], "0" * 12))
    assert not ingest.episode_present([older], page)
    assert not ingest.episode_present([dict(stored, name="other.md")], page)
    assert not ingest.episode_present([], page)


def test_git_refs_outside_a_repo_is_worktree(brain_tree: Path):
    assert ingest.git_refs(brain_tree, [PROCESS]) == {PROCESS: "worktree"}
