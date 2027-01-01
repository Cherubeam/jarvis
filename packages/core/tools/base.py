"""
Tool interface and registry for JARVIS function calling.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class Capability(StrEnum):
    """What a tool can do to private data (suite threat model §7, Agents Rule of Two)."""

    UNTRUSTED_INPUT = "untrusted_input"  # [A] returns text that someone else can write
    PRIVATE_DATA = "private_data"  # [B] reads the vault, the archive or the data homes
    OUTBOUND = "outbound"  # [C] sends data out or changes something outside JARVIS's own store


@dataclass
class ToolDefinition:
    """Defines a callable tool that can be invoked by the LLM."""

    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema for the tool's arguments
    execute: Callable[..., str]
    terminal: bool = False  # If True, skip streaming after this tool fires
    # None = nobody said: check_rule_of_two() then assumes all three
    capabilities: frozenset[Capability] | None = None
    confirmed: bool = False  # A person approves each call, so OUTBOUND doesn't count as [C]

    def to_litellm_format(self) -> dict[str, Any]:
        """Convert to LiteLLM/OpenAI function-calling format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """Registry of available tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """Register a tool by name."""
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition | None:
        """Look up a tool by name. Returns None if not found."""
        return self._tools.get(name)

    def to_litellm_format(self) -> list[dict[str, Any]]:
        """Return all tools in LiteLLM/OpenAI format."""
        return [t.to_litellm_format() for t in self._tools.values()]

    def is_empty(self) -> bool:
        """Return True if no tools are registered."""
        return len(self._tools) == 0
