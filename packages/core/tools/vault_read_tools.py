"""
Vault read tools for JARVIS.

Factory function that creates read-only tools for accessing Obsidian vault
notes. Uses the closure pattern to capture VaultConfig.
"""

from datetime import datetime

from packages.core.tools.base import Capability, ToolDefinition
from packages.integrations.obsidian.vault import (
    VaultConfig,
    get_daily_note_path,
    list_notes,
    read_note,
    record_read,
)

MAX_CONTENT_SIZE = 50_000  # 50KB cap for note content
MAX_SEARCH_RESULTS = 100


def make_vault_read_tools(vault_config: VaultConfig) -> list[ToolDefinition]:
    """Create read-only vault tools scoped to the given vault.

    Args:
        vault_config: Vault configuration with path validation.

    Returns:
        List of 3 ToolDefinitions: read_note, search_notes, read_daily_note.
    """

    # --- read_note ---

    def _read_note(path: str) -> str:
        full_path = (vault_config.vault_path / path).resolve()
        try:
            content = read_note(full_path, vault_config)
        except PermissionError as e:
            return f"Error: {e}"
        except FileNotFoundError:
            return f"Error: File not found: {path}"
        record_read(full_path, content, vault_config)

        if len(content) > MAX_CONTENT_SIZE:
            content = content[:MAX_CONTENT_SIZE] + "\n\n[Truncated — content exceeds 50KB]"
        return content

    read_tool = ToolDefinition(
        name="read_note",
        description="Read a note from the Obsidian vault in full. Find its path with search_notes first.",  # pragma: no mutate
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path from the vault root, e.g. 'Folder/Note.md'.",  # pragma: no mutate
                },
            },
            "required": ["path"],
        },
        execute=_read_note,
        capabilities=frozenset({Capability.UNTRUSTED_INPUT, Capability.PRIVATE_DATA}),
    )

    # --- search_notes ---

    def _search_notes(
        directory: str = "",
        pattern: str = "**/*.md",
        sort_by: str = "name",
        limit: int = MAX_SEARCH_RESULTS,
    ) -> str:
        target = vault_config.vault_path / directory if directory else vault_config.vault_path
        target = target.resolve()
        try:
            notes = list_notes(target, vault_config, pattern=pattern)
        except PermissionError as e:
            return f"Error: {e}"

        if not notes:
            return "No notes found."

        limit = max(1, min(limit, MAX_SEARCH_RESULTS))

        if sort_by == "modified":
            notes.sort(key=lambda p: p.stat().st_mtime, reverse=True)

        lines = []
        for note in notes[:limit]:
            rel = note.relative_to(vault_config.vault_path)
            if sort_by == "modified":
                mtime = datetime.fromtimestamp(note.stat().st_mtime)
                lines.append(f"{mtime:%Y-%m-%d %H:%M}  {rel}")
            else:
                lines.append(str(rel))

        result = "\n".join(lines)
        if len(notes) > limit:
            result += f"\n\n[Showing {limit} of {len(notes)} results]"
        return result

    search_tool = ToolDefinition(
        name="search_notes",
        description=(  # pragma: no mutate
            "Find notes by file name or folder with a glob; it doesn't search inside notes. Returns "  # pragma: no mutate
            "paths from the vault root, ready for read_note."  # pragma: no mutate
        ),
        parameters={
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Directory to search in, relative to vault root. Defaults to the vault root.",  # pragma: no mutate
                },
                "pattern": {
                    "type": "string",
                    "description": "Glob from `directory` (default '**/*.md'). Start with '**/' to include subfolders, e.g. '**/*Pricing*.md'.",  # pragma: no mutate
                },
                "sort_by": {
                    "type": "string",
                    "enum": ["name", "modified"],
                    "description": "Sort order: 'name' (alphabetical, default) or 'modified' (most recent first, includes timestamps).",  # pragma: no mutate
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return (default: 100, clamped 1–100).",  # pragma: no mutate
                },
            },
            "required": [],
        },
        execute=_search_notes,
        capabilities=frozenset({Capability.UNTRUSTED_INPUT, Capability.PRIVATE_DATA}),
    )

    # --- read_daily_note ---

    def _read_daily_note(date: str = "") -> str:
        target_date = date if date else None
        try:
            note_path = get_daily_note_path(vault_config, target_date)
        except ValueError:
            return f"Error: Invalid date format: {date}. Use YYYY-MM-DD."

        try:
            content = read_note(note_path, vault_config)
        except PermissionError as e:
            return f"Error: {e}"
        except FileNotFoundError:
            display_date = date if date else "today"
            return f"Error: Daily note not found for {display_date}."
        record_read(note_path, content, vault_config)

        if len(content) > MAX_CONTENT_SIZE:
            content = content[:MAX_CONTENT_SIZE] + "\n\n[Truncated — content exceeds 50KB]"
        return content

    daily_tool = ToolDefinition(
        name="read_daily_note",
        description="Read today's daily note (or a specific date's note) from the Obsidian vault.",  # pragma: no mutate
        parameters={
            "type": "object",
            "properties": {
                "date": {
                    "type": "string",
                    "description": "Date in YYYY-MM-DD format. Defaults to today if omitted.",  # pragma: no mutate
                },
            },
            "required": [],
        },
        execute=_read_daily_note,
        capabilities=frozenset({Capability.UNTRUSTED_INPUT, Capability.PRIVATE_DATA}),
    )

    return [read_tool, search_tool, daily_tool]
