"""Snapshot of every agent's tools, with what each can do (suite threat model TM-12, TM-17).

Everything that can add a tool is switched on. A diff here means an agent gained or lost
a capability: change the snapshot only when that is intended.

Flags: A = reads untrusted text, B = reads private data, C = sends data out or changes
something; C! = the user confirms each call.
"""

from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

import pytest

from apps.cli import session_factory
from apps.cli.session_factory import assemble_agent_tools, build_session, instantiate_agent, make_agent_vault_tools
from packages.agents.registry import discover_agents
from packages.core.settings import MCPServerSettings, Settings
from packages.core.tools.base import Capability, ToolDefinition
from packages.core.tools.card_search import make_card_search_tool
from packages.integrations.mcp.bridge import server_capabilities

SHARED = {
    "mcp_cortex__search_conversations": "AB",
    "mcp_cortex__search_knowledge": "AB",
    "read_daily_note": "AB",
    "read_note": "AB",
    "recall_outcomes": "AB",
    "search_notes": "AB",
    "track_recommendation": "",
}
WEB = {"fetch_url": "AC!", "web_search": "AC"}  # web_search: accepted unconfirmed, ADR-045
READWISE = {
    "get_document_details": "AB",
    "move_readwise_document": "C!",
    "save_to_reader": "C!",
    "search_highlights": "AB",
    "search_reading_list": "AB",
    "tag_readwise_document": "C!",
}
BLOG = {"create_blog_post": "C!", "edit_blog_post": "C!", "list_blog_posts": "AB", "read_blog_post": "AB"}
VAULT_WRITE = {"create_note": "C!", "edit_note": "C!", "list_notes_in_dir": "AB"}

EXPECTED: dict[str, dict[str, str]] = {
    "JARVIS": {
        **SHARED,
        **WEB,
        **READWISE,
        "career_direction_map": "AB",
        "delegate_to_agent": "",
        "mcp_things__FindItems": "AB",
        "suite_health": "AB",
    },
    "content_reviewer": {**SHARED, **BLOG, "evaluate_content": "", "suggest_improvements": "AB"},
    "navigator": SHARED,
    "obsidian_note_creator": {**SHARED, **VAULT_WRITE},
    "okr_architect": SHARED,
    "pattern_card_generator": {**SHARED, "generate_card": "AB", "generate_deck": "AB", "generate_image_prompts": "AB"},
    "pattern_language_expert": {**SHARED, **VAULT_WRITE},
    "reading_assistant": {**SHARED, **WEB, **READWISE},
    "researcher": {**SHARED, **WEB},
    "simplifier": SHARED,
    "strategyzer": SHARED,
    "substack_image_creator": {**SHARED, **BLOG},
    "substack_publisher": {**SHARED, **BLOG},
    "tactics_coach": {**SHARED, "search_tactics": ""},
    "writer": {**SHARED, **BLOG},
}


def _flags(tool: ToolDefinition) -> str:
    assert tool.capabilities is not None, f"{tool.name} has no capability tags"
    letters = {Capability.UNTRUSTED_INPUT: "A", Capability.PRIVATE_DATA: "B", Capability.OUTBOUND: "C"}
    flags = "".join(letter for capability, letter in letters.items() if capability in tool.capabilities)
    return flags + "!" if tool.confirmed else flags


def _stub(name: str, capabilities: frozenset[Capability] | None) -> ToolDefinition:
    return ToolDefinition(name, "", {"type": "object", "properties": {}}, lambda **_: "", capabilities=capabilities)


class _FakeMCPManager:
    """Offers what the servers offer, tagged the way the real manager tags them."""

    TOOLS = {"cortex": ("search_knowledge", "search_conversations"), "things": ("FindItems",), "n8n": ("run",)}  # noqa: RUF012
    connected_count = 3

    def start(self, servers: dict[str, MCPServerSettings]) -> dict[str, list[ToolDefinition]]:
        return {
            name: [_stub(f"mcp_{name}__{tool}", server_capabilities(name, server)) for tool in self.TOOLS[name]]
            for name, server in servers.items()
        }


@pytest.fixture
def components(tmp_path: Path) -> Any:
    vault = tmp_path / "vault"
    vault.mkdir()
    settings = Settings.model_validate(
        {
            "things3": {"enabled": False},
            "obsidian": {
                "enabled": True,
                "vault_path": str(vault),
                "writing": {
                    "blog_dir": "Blog",
                    "patterns": {"target_dir": "Patterns"},
                    "slip_box": {"target_dir": "Slip Box"},
                },
            },
            "filesystem": {"access_rules": [{"path": str(tmp_path), "access": "read-write"}]},
            "readwise": {"enabled": True},
            "personal_intelligence": {"enabled": True},
            "outcomes": {"enabled": True, "dir": str(tmp_path / "outcomes")},
            "rag": {"enabled": True, "db_path": str(tmp_path / "chroma"), "index_cards": False},
            "mcp": {
                "enabled": True,
                "servers": {
                    "cortex": {"transport": "stdio", "command": "x", "shared": True},
                    "things": {
                        "transport": "stdio",
                        "command": "x",
                        "capabilities": ["untrusted_input", "private_data"],
                    },
                    "n8n": {"transport": "stdio", "command": "x"},
                },
            },
        }
    )
    settings.jarvis_dir = tmp_path
    skill = tmp_path / "packages" / "skills" / "content-evaluator"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("Synthetic skill.")
    with (
        patch.object(session_factory, "collect_api_keys", return_value={"openrouter": "test-key"}),
        patch("packages.core.rag.outcome_indexer.OutcomeIndexer"),
        patch("packages.core.rag.outcome_indexer.OutcomeSearcher"),
        patch("packages.core.tools.readwise_tools.is_cli_available", return_value=True),
        patch("packages.integrations.mcp.MCPManager", _FakeMCPManager),
    ):
        built = build_session(SimpleNamespace(model=None, agent=None), settings, Mock())
    # build_session only adds it when a deck is installed, and decks aren't in the repo
    with patch("packages.core.rag.card_indexer.CardSearcher"):
        built.tool_groups["card_search"] = [make_card_search_tool("unused", "unused")]
    return built


@pytest.mark.unit
def test_every_agents_tools(components: Any) -> None:
    c = components
    actual = {"JARVIS": {t.name: _flags(t) for t in c.active_agent.config.tools}}
    for name, meta in discover_agents().items():
        tools = assemble_agent_tools(meta, c.shared_tools, c.tool_groups)
        tools.extend(make_agent_vault_tools(meta, c.settings, c.vault_config, Mock()))
        agent = instantiate_agent(meta, c.client, c.model_id, tools)  # runs the Rule of Two check
        actual[name] = {t.name: _flags(t) for t in agent.config.tools}
    assert actual == EXPECTED


@pytest.mark.unit
def test_a_server_nobody_described_is_confirmed(components: Any) -> None:
    (tool,) = components.tool_groups["n8n"]
    assert tool.confirmed is True
