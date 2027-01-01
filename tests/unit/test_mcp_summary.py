"""Tests for the [MCP] startup line."""

import pytest

from apps.cli.session_factory import format_mcp_summary
from packages.core.settings import MCPServerSettings


def _server(shared: bool = False) -> MCPServerSettings:
    return MCPServerSettings(transport="stdio", command="x", shared=shared)


@pytest.mark.unit
def test_names_each_server_with_its_tool_count() -> None:
    servers = {"things": _server(), "cortex": _server(shared=True), "n8n": _server()}
    line = format_mcp_summary(servers, {"things": 2, "cortex": 4, "n8n": 28})
    assert line == "[MCP] Tools per server: things 2, cortex 4 (shared), n8n 28."


@pytest.mark.unit
def test_tells_a_failed_server_from_one_without_tools() -> None:
    line = format_mcp_summary({"things": _server(), "n8n": _server(shared=True)}, {"things": 0})
    assert line == "[MCP] Tools per server: things 0, n8n failed to connect."
