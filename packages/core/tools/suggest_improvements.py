"""
Suggest improvements tool — shows a preview diff without writing to disk.

Generic tool that works with any file in the vault's allowed directories.
Uses the closure pattern to capture VaultConfig and ConfirmationHandler.
"""

from packages.core.tools.base import Capability, ToolDefinition
from packages.integrations.obsidian.diff import compute_diff
from packages.integrations.obsidian.vault import STALE_READ_MESSAGE, VaultConfig, changed_since_read, read_note
from packages.integrations.obsidian.writer import ConfirmationHandler


def make_suggest_improvements_tool(
    vault_config: VaultConfig,
    confirmation_handler: ConfirmationHandler,
) -> ToolDefinition:
    """Create a tool that shows suggested improvements as a preview diff.

    Args:
        vault_config: Vault configuration with path validation.
        confirmation_handler: Handler for diff display (present_diff only).

    Returns:
        A ToolDefinition for previewing suggested improvements.
    """

    def _suggest(path: str, improved_content: str, reasoning: str = "") -> str:
        full_path = (vault_config.vault_path / path).resolve()

        if not full_path.exists():
            return f"Error: File not found: {path}"

        try:
            original = read_note(full_path, vault_config)
        except PermissionError as e:
            return f"Error: {e}"

        rel_path = str(full_path.relative_to(vault_config.vault_path))
        if changed_since_read(full_path, original, vault_config):
            return STALE_READ_MESSAGE.format(path=rel_path)
        diff = compute_diff(rel_path, original, improved_content)

        if not diff.diff_lines:
            return "No changes to suggest — the content looks good as-is."

        if reasoning:
            print(f"\n{reasoning}")

        confirmation_handler.present_diff(diff)

        result = (
            f"Suggested improvements displayed to user ({diff.summary}). "
            "The changes have NOT been applied. The user can discuss them, "
            "ask for modifications, or request applying via edit_blog_post."
        )
        if diff.link_warnings:
            result += (
                "\n\nWarning: these links differ from the original. Unless you changed them on purpose, "
                "they were altered by accident; tell the user and fix them before anything is applied:\n"
                + "\n".join(f"- {w}" for w in diff.link_warnings)
            )
        return result

    return ToolDefinition(
        name="suggest_improvements",
        description=(  # pragma: no mutate
            "Show proposed changes to a file as a diff; nothing is written. Use it to discuss "  # pragma: no mutate
            "changes before applying them with an edit tool. Path from the vault root."  # pragma: no mutate
        ),
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file, relative to the vault root.",  # pragma: no mutate
                },
                "improved_content": {
                    "type": "string",
                    "description": "The complete improved content for the file.",  # pragma: no mutate
                },
                "reasoning": {
                    "type": "string",
                    "description": "Explanation of what was changed and why (shown to user before the diff).",  # pragma: no mutate
                },
            },
            "required": ["path", "improved_content"],
        },
        execute=_suggest,
        capabilities=frozenset({Capability.UNTRUSTED_INPUT, Capability.PRIVATE_DATA}),
    )
