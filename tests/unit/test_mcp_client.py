"""Tests for MCP client connection lifecycle and MCPManager."""

import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from mcp import types

from packages.core.settings import MCPServerSettings
from packages.integrations.mcp.client import MCPConnection, MCPManager


def _make_stdio_settings(**overrides) -> MCPServerSettings:
    defaults = dict(
        transport="stdio",
        tool_group="",
        timeout_seconds=30.0,
        command="echo",
        args=["hello"],
    )
    defaults.update(overrides)
    return MCPServerSettings(**defaults)


def _make_sse_settings(**overrides) -> MCPServerSettings:
    defaults = dict(
        transport="sse",
        tool_group="",
        timeout_seconds=30.0,
        url="http://localhost:3000/sse",
    )
    defaults.update(overrides)
    return MCPServerSettings(**defaults)


def _make_mock_session(tools: list[types.Tool] | None = None):
    """Create a mock ClientSession."""
    session = AsyncMock()
    session.initialize = AsyncMock()
    session.list_tools = AsyncMock(
        return_value=types.ListToolsResult(
            tools=tools
            or [
                types.Tool(
                    name="echo",
                    description="Echo input",
                    inputSchema={"type": "object", "properties": {"text": {"type": "string"}}},
                ),
            ],
        )
    )
    session.call_tool = AsyncMock(
        return_value=types.CallToolResult(
            content=[types.TextContent(type="text", text="result")],
            isError=False,
        )
    )
    return session


@pytest.mark.unit
class TestMCPConnection:
    """Tests for MCPConnection."""

    @pytest.mark.asyncio
    async def test_connect_stdio_populates_tools(self):
        settings = _make_stdio_settings()
        conn = MCPConnection("testserver", settings)

        mock_session = _make_mock_session()
        mock_read = MagicMock()
        mock_write = MagicMock()

        with patch(
            "packages.integrations.mcp.client.stdio_client",
        ) as mock_stdio:
            # Make stdio_client an async context manager yielding (read, write)
            mock_cm = AsyncMock()
            mock_cm.__aenter__ = AsyncMock(return_value=(mock_read, mock_write))
            mock_cm.__aexit__ = AsyncMock(return_value=False)
            mock_stdio.return_value = mock_cm

            with patch(
                "packages.integrations.mcp.client.ClientSession",
            ) as mock_session_cls:
                session_cm = AsyncMock()
                session_cm.__aenter__ = AsyncMock(return_value=mock_session)
                session_cm.__aexit__ = AsyncMock(return_value=False)
                mock_session_cls.return_value = session_cm

                await conn.connect()

        assert conn.connected is True
        assert len(conn.tools) == 1
        assert conn.tools[0].name == "echo"
        assert conn.session is mock_session

    @pytest.mark.asyncio
    async def test_connect_failure_cleans_up(self):
        settings = _make_stdio_settings()
        conn = MCPConnection("testserver", settings)

        with patch(
            "packages.integrations.mcp.client.stdio_client",
        ) as mock_stdio:
            mock_stdio.side_effect = ConnectionError("server down")

            with pytest.raises(ConnectionError, match="server down"):
                await conn.connect()

        assert conn.connected is False
        assert conn.session is None

    @pytest.mark.asyncio
    async def test_call_tool_when_not_connected(self):
        settings = _make_stdio_settings()
        conn = MCPConnection("testserver", settings)

        with pytest.raises(RuntimeError, match="is not connected"):
            await conn.call_tool("echo", {"text": "hello"})

    @pytest.mark.asyncio
    async def test_disconnect_exits_contexts_in_the_task_that_entered_them(self):
        """anyio cancel scopes must be exited by the task that entered them."""
        import asyncio

        tasks: dict[str, object] = {}

        class TaskCheckingCM:
            async def __aenter__(self):
                tasks["enter"] = asyncio.current_task()
                return (MagicMock(), MagicMock())

            async def __aexit__(self, *exc):
                tasks["exit"] = asyncio.current_task()
                return False

        session_cm = AsyncMock()
        session_cm.__aenter__ = AsyncMock(return_value=_make_mock_session())
        session_cm.__aexit__ = AsyncMock(return_value=False)

        conn = MCPConnection("testserver", _make_stdio_settings())
        with (
            patch("packages.integrations.mcp.client.stdio_client", return_value=TaskCheckingCM()),
            patch("packages.integrations.mcp.client.ClientSession", return_value=session_cm),
        ):
            # connect() and disconnect() run in different tasks, as in MCPManager.
            await asyncio.create_task(conn.connect())
            assert conn.connected is True
            await asyncio.create_task(conn.disconnect())

        assert tasks["enter"] is tasks["exit"]
        assert conn.connected is False
        assert conn.session is None

    @pytest.mark.asyncio
    async def test_disconnect_resets_state(self):
        settings = _make_stdio_settings()
        conn = MCPConnection("testserver", settings)

        # Simulate connected state
        conn._connected = True
        conn.session = _make_mock_session()

        await conn.disconnect()

        assert conn.connected is False
        assert conn.session is None


# A real stdio MCP server, so the allowlist is checked against the actual protocol.
_SERVER_SOURCE = """
from mcp.server.fastmcp import FastMCP

server = FastMCP("fake-things")


@server.tool()
def FindItems(query: str) -> str:
    return f"found {query}"


@server.tool()
def DeleteItems(ids: str) -> str:
    return f"deleted {ids}"


server.run()
"""


@pytest.mark.unit
class TestAllowedTools:
    """``allowed_tools`` decides which of a server's tools JARVIS can see and call."""

    @pytest.fixture
    def start(self, tmp_path):
        script = tmp_path / "fake_server.py"
        script.write_text(_SERVER_SOURCE)
        managers: list[MCPManager] = []

        def _start(**overrides):
            manager = MCPManager()
            managers.append(manager)
            settings = _make_stdio_settings(command=sys.executable, args=[str(script)], **overrides)
            groups = manager.start({"things": settings})
            return manager, {tool.name: tool for tool in groups.get("things", [])}

        yield _start
        for manager in managers:
            manager.shutdown()

    def test_unset_loads_every_tool(self, start):
        _, tools = start()
        assert set(tools) == {"mcp_things__FindItems", "mcp_things__DeleteItems"}

    def test_only_listed_tools_load_and_work(self, start, caplog):
        manager, tools = start(allowed_tools=["FindItems"])
        assert set(tools) == {"mcp_things__FindItems"}
        assert manager.tool_counts == {"things": 1}
        assert tools["mcp_things__FindItems"].execute(query="milk") == "found milk"
        assert "doesn't offer" not in caplog.text

    def test_empty_list_loads_nothing(self, start):
        manager, tools = start(allowed_tools=[])
        assert tools == {}
        assert manager.tool_counts == {"things": 0}

    def test_call_to_unlisted_tool_is_refused(self, start):
        manager, _ = start(allowed_tools=["FindItems"])
        result = manager.call_tool_sync("things", "DeleteItems", {"ids": "1"})
        assert result.startswith("Error")
        assert "'DeleteItems' is not in allowed_tools for MCP server 'things'" in result

    def test_unknown_names_are_reported_and_match_is_exact(self, start, caplog):
        _, tools = start(allowed_tools=["finditems", "FindItems"])
        assert set(tools) == {"mcp_things__FindItems"}
        assert "MCP server 'things' doesn't offer these allowed_tools: finditems" in caplog.text


@pytest.mark.unit
class TestMCPManager:
    """Tests for MCPManager."""

    def test_call_tool_sync_unknown_server(self):
        manager = MCPManager()
        result = manager.call_tool_sync("nonexistent", "tool", {})
        assert result.startswith("Error:")
        assert "nonexistent" in result
        assert "not connected" in result

    def test_call_tool_sync_disconnected_server(self):
        manager = MCPManager()
        conn = MCPConnection("testserver", _make_stdio_settings())
        conn._connected = False
        manager._connections["testserver"] = conn

        result = manager.call_tool_sync("testserver", "tool", {})
        assert result.startswith("Error:")
        assert "not connected" in result

    def test_start_with_failing_server_returns_partial(self):
        """If one server fails to connect, others still work."""
        servers = {
            "good": _make_stdio_settings(tool_group="good_tools"),
            "bad": _make_stdio_settings(tool_group="bad_tools"),
        }

        manager = MCPManager()

        with patch(
            "packages.integrations.mcp.client.MCPConnection",
        ) as MockConn:

            def side_effect(name, settings):
                conn = MagicMock()
                if name == "good":
                    conn.connect = AsyncMock()
                    conn.tools = [
                        types.Tool(
                            name="tool_a",
                            description="Tool A",
                            inputSchema={"type": "object", "properties": {}},
                        ),
                    ]
                    conn.connected = True
                else:
                    conn.connect = AsyncMock(side_effect=ConnectionError("down"))
                conn.name = name
                conn.settings = settings
                return conn

            MockConn.side_effect = side_effect

            result = manager.start(servers)

        assert "good_tools" in result
        assert "bad_tools" not in result
        assert len(result["good_tools"]) == 1
        assert manager.tool_counts == {"good": 1}

        manager.shutdown()

    def test_shutdown_idempotent(self):
        manager = MCPManager()
        # Should not raise even without start()
        manager.shutdown()
        manager.shutdown()

    def test_shutdown_after_start(self):
        manager = MCPManager()
        manager._start_loop()
        assert manager._loop is not None
        assert manager._thread is not None
        assert manager._thread.is_alive()

        manager.shutdown()

        assert manager._loop is None
        assert manager._thread is None

    def test_make_call_fn_binds_server_name(self):
        manager = MCPManager()
        manager.call_tool_sync = MagicMock(return_value="result")

        call_fn = manager._make_call_fn("myserver")
        result = call_fn("my_tool", {"key": "val"})

        manager.call_tool_sync.assert_called_once_with("myserver", "my_tool", {"key": "val"})
        assert result == "result"
