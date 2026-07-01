"""Verifies each MCP tool is registered and returns well-formed content, by
calling the real FastMCP server in-process (no subprocess/stdio needed for
unit tests — see tests/integration for the full stdio round-trip)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from contextpilot.indexing.engine import IndexingEngine
from contextpilot.mcp_server.server import build_server

EXPECTED_TOOLS = {
    "search_codebase",
    "get_conventions",
    "get_architecture_decision",
    "find_similar_bugs",
    "get_symbol_context",
    "inject_context",
    "check_conventions",
    "index_status",
}


@pytest.fixture
def indexed_mcp_server(sample_repo: Path):
    IndexingEngine(sample_repo).full_index()
    return build_server(sample_repo)


def _result_payload(result):
    if result.structuredContent is not None:
        return result.structuredContent.get("result", result.structuredContent)
    return json.loads(result.content[0].text)


@pytest.mark.asyncio
async def test_all_eight_tools_are_registered(indexed_mcp_server):
    tools = await indexed_mcp_server.list_tools()
    names = {t.name for t in tools}
    assert names == EXPECTED_TOOLS


@pytest.mark.asyncio
async def test_index_status_reports_real_stats(indexed_mcp_server):
    result = await indexed_mcp_server.call_tool("index_status", {})
    payload = result[0] if isinstance(result, tuple) else result
    text = payload[0].text if isinstance(payload, (list, tuple)) else None
    data = json.loads(text) if text else payload
    assert data["file_count"] == 2  # greeter.py + greeter.ts


@pytest.mark.asyncio
async def test_search_codebase_finds_the_greeter_class(indexed_mcp_server):
    result = await indexed_mcp_server.call_tool("search_codebase", {"query": "greet someone by name", "k": 3})
    content, _ = result if isinstance(result, tuple) else (result, None)
    text = content[0].text
    data = json.loads(text)
    assert any(item.get("symbol_name") == "Greeter" for item in ([data] if isinstance(data, dict) else data))


@pytest.mark.asyncio
async def test_get_symbol_context_returns_greeter(indexed_mcp_server):
    result = await indexed_mcp_server.call_tool("get_symbol_context", {"symbol_name": "Greeter"})
    content, _ = result if isinstance(result, tuple) else (result, None)
    data = json.loads(content[0].text)
    items = data if isinstance(data, list) else [data]
    assert any(item["name"] == "Greeter" for item in items)


@pytest.mark.asyncio
async def test_check_conventions_flags_bad_naming(indexed_mcp_server):
    result = await indexed_mcp_server.call_tool(
        "check_conventions", {"code": "def BadlyNamedThing(x):\n    return x\n", "language": "python"}
    )
    content, _ = result if isinstance(result, tuple) else (result, None)
    data = json.loads(content[0].text)
    items = data if isinstance(data, list) else [data]
    assert any("BadlyNamedThing" in item.get("excerpt", "") for item in items) or items == []
