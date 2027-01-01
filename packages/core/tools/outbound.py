"""
Outbound tools: approval per call, and the Rule of Two check (ADR-045).

An agent that reads untrusted text and private data must not also be able to send
data out on its own: a poisoned page could make it put private text into a URL.
So each outbound call is shown to the user and runs only if they approve it, and an
agent whose tools break the rule is not built (suite threat model TM-12).
"""

import json
from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Any

from packages.core.tools.base import Capability, ToolDefinition
from packages.integrations.obsidian.diff import DiffLine, VaultDiff
from packages.integrations.obsidian.writer import ConfirmationHandler

# Outbound tools that run without approval. web_search: only search engines see the query,
# so a page can't collect what it made the model search for. Open: Marco decides whether
# this stays a residual risk or is confirmed too (ADR-045).
ACCEPTED_UNCONFIRMED = frozenset({"web_search"})


class CapabilityViolationError(RuntimeError):
    """A tool set holds untrusted input, private data and an unconfirmed outbound tool."""


def _can(tool: ToolDefinition, capability: Capability) -> bool:
    return tool.capabilities is None or capability in tool.capabilities


def _needs_approval(tool: ToolDefinition) -> bool:
    return _can(tool, Capability.OUTBOUND) and not tool.confirmed and tool.name not in ACCEPTED_UNCONFIRMED


def check_rule_of_two(tools: Iterable[ToolDefinition]) -> None:
    """Refuse a tool set with all three capabilities when an outbound tool is unconfirmed.

    A tool without tags counts as having all three.
    """
    tools = list(tools)
    unconfirmed = sorted(t.name for t in tools if _needs_approval(t))
    if (
        unconfirmed
        and any(_can(t, Capability.UNTRUSTED_INPUT) for t in tools)
        and any(_can(t, Capability.PRIVATE_DATA) for t in tools)
    ):
        raise CapabilityViolationError(
            f"Tool set refused: it reads untrusted text and private data, and these tools "
            f"send data out without confirmation: {', '.join(unconfirmed)}"
        )


def _visible(value: Any) -> str:
    """The exact value on one line, with invisible and control characters spelled out."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode("ascii") for c in text)


def _ask_first(tool: ToolDefinition, handler: ConfirmationHandler) -> Callable[..., str]:
    def execute(**kwargs: Any) -> str:
        arguments = [f"{name}: {_visible(value)}" for name, value in kwargs.items()] or ["(no arguments)"]
        handler.present_diff(
            VaultDiff(
                file_path=tool.name,
                original_content="",
                proposed_content="",
                diff_lines=[DiffLine(type="added", content=line) for line in arguments],
                summary="leaves JARVIS",
                kind="outbound_call",
            )
        )
        if not handler.get_confirmation("Allow this call?"):
            return (
                f"Error: {tool.name} was not run: the user did not approve this call. "
                "Don't repeat it; continue without it or ask the user."
            )
        return tool.execute(**kwargs)

    return execute


def confirm_outbound(tools: Iterable[ToolDefinition], handler: ConfirmationHandler) -> list[ToolDefinition]:
    """Make every outbound tool ask the user before each call; other tools pass through.

    Fails closed: the handlers answer "no" on a timeout, a closed session, end of input or
    Ctrl-C, and a handler that raises stops the call too.
    """
    return [replace(t, execute=_ask_first(t, handler), confirmed=True) if _needs_approval(t) else t for t in tools]
