"""Client helpers that do not need a server."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import brain_mcp


def test_health_url_from_mcp_url():
    assert brain_mcp.health_url("http://localhost:8000/mcp/") == "http://localhost:8000/health"
    assert brain_mcp.health_url("http://localhost:8000/mcp") == "http://localhost:8000/health"
    assert brain_mcp.health_url("http://127.0.0.1:9000") == "http://127.0.0.1:9000/health"


def test_filter_tool_args_drops_none_and_unknown():
    schema = {"properties": {"name": {}, "episode_body": {}, "group_id": {}}}
    args = {"name": "a", "episode_body": "b", "group_id": None, "reference_time": "2026-01-01T00:00:00Z"}
    assert brain_mcp.filter_tool_args(args, schema) == {"name": "a", "episode_body": "b"}
    assert brain_mcp.filter_tool_args({"a": 1, "b": None}, None) == {"a": 1}
    assert brain_mcp.filter_tool_args({"a": 1}, {}) == {"a": 1}


def test_parse_tool_result_structured():
    result = SimpleNamespace(structured_content={"message": "ok", "facts": []}, is_error=False, content=[])
    assert brain_mcp.parse_tool_result(result) == {"message": "ok", "facts": []}


def test_parse_tool_result_unwraps_result_key():
    result = SimpleNamespace(structured_content={"result": {"message": "ok"}}, is_error=False, content=[])
    assert brain_mcp.parse_tool_result(result) == {"message": "ok"}


def test_parse_tool_result_text_json():
    block = SimpleNamespace(text='{"message": "queued"}')
    result = SimpleNamespace(structuredContent=None, isError=False, content=[block])
    assert brain_mcp.parse_tool_result(result) == {"message": "queued"}


def test_parse_tool_result_plain_text():
    result = SimpleNamespace(content=[SimpleNamespace(text="hello")])
    assert brain_mcp.parse_tool_result(result) == {"message": "hello"}


def test_parse_tool_result_error_payload_raises():
    result = SimpleNamespace(structured_content={"error": "Invalid reference_time"}, is_error=False, content=[])
    with pytest.raises(brain_mcp.ToolError, match="Invalid reference_time"):
        brain_mcp.parse_tool_result(result)


def test_parse_tool_result_error_flag_raises():
    result = SimpleNamespace(is_error=True, content=[SimpleNamespace(text="boom")])
    with pytest.raises(brain_mcp.ToolError, match="boom"):
        brain_mcp.parse_tool_result(result)


def test_check_health_raises_when_nothing_listens():
    with pytest.raises(brain_mcp.EngineUnreachable):
        brain_mcp.check_health("http://127.0.0.1:1/mcp/", timeout=2)
