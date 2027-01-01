"""
Blog post tools for the Writing Agent.

Factory function that creates scoped tools for reading, creating, and editing
blog posts in the Obsidian vault. Uses the closure pattern (like outcome_recall)
to capture VaultConfig and ConfirmationHandler.
"""

from typing import Any

from packages.core.tools.base import Capability, ToolDefinition
from packages.core.tools.text_edits import EditError, apply_edits
from packages.integrations.obsidian.vault import (
    STALE_READ_MESSAGE,
    VaultConfig,
    changed_since_read,
    list_notes,
    read_note,
    record_read,
    validate_write,
)
from packages.integrations.obsidian.writer import ConfirmationHandler, WriteResult, write_note


def make_blog_tools(
    vault_config: VaultConfig,
    confirmation_handler: ConfirmationHandler,
    blog_dir: str,
    template_path: str,
) -> list[ToolDefinition]:
    """Create blog post tools scoped to the given vault and blog directory.

    Args:
        vault_config: Vault configuration with path validation.
        confirmation_handler: Handler for diff display and write confirmation.
        blog_dir: Blog directory relative to vault root (e.g. "03 – Areas/02 – Substack").
        template_path: Template file path relative to vault root.

    Returns:
        List of 4 ToolDefinitions: list, read, create, edit.
    """
    blog_path = vault_config.vault_path / blog_dir
    template_full_path = vault_config.vault_path / template_path
    # Named in list_blog_posts so the model doesn't guess folder names (read once per session)
    subfolders = sorted(p.name for p in blog_path.iterdir() if p.is_dir()) if blog_path.is_dir() else []
    subfolder_hint = f" One of: {', '.join(repr(name) for name in subfolders)}." if subfolders else ""

    # --- list_blog_posts ---

    def _list_blog_posts(subfolder: str = "") -> str:
        target = blog_path / subfolder if subfolder else blog_path
        try:
            notes = list_notes(target, vault_config, pattern="**/*.md")
        except PermissionError as e:
            return f"Error: {e}"

        if not notes:
            return "No blog posts found."

        lines = []
        for note in notes:
            rel = note.relative_to(vault_config.vault_path)
            lines.append(str(rel))
        return "\n".join(lines)

    list_tool = ToolDefinition(
        name="list_blog_posts",
        description=(  # pragma: no mutate
            f"List the blog's markdown files (everything under '{blog_dir}'). Returns paths from the "  # pragma: no mutate
            "vault root, ready for read_blog_post and edit_blog_post."  # pragma: no mutate
        ),
        parameters={
            "type": "object",
            "properties": {
                "subfolder": {
                    "type": "string",
                    "description": "Folder inside the blog folder; omit to list all."
                    + subfolder_hint,  # pragma: no mutate
                },
            },
            "required": [],
        },
        execute=_list_blog_posts,
        capabilities=frozenset({Capability.UNTRUSTED_INPUT, Capability.PRIVATE_DATA}),
    )

    # --- read_blog_post ---

    def _read_blog_post(path: str) -> str:
        full_path = (vault_config.vault_path / path).resolve()
        try:
            content = read_note(full_path, vault_config)
        except PermissionError as e:
            return f"Error: {e}"
        except FileNotFoundError:
            return f"Error: File not found: {path}"
        record_read(full_path, content, vault_config)
        return content

    read_tool = ToolDefinition(
        name="read_blog_post",
        description=(  # pragma: no mutate
            "Read a blog post or the blog template in full. Take the path from list_blog_posts; "  # pragma: no mutate
            "don't build it from a title."  # pragma: no mutate
        ),
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": f"Path from the vault root; blog posts start with '{blog_dir}/'.",  # pragma: no mutate
                },
            },
            "required": ["path"],
        },
        execute=_read_blog_post,
        capabilities=frozenset({Capability.UNTRUSTED_INPUT, Capability.PRIVATE_DATA}),
    )

    # --- create_blog_post ---

    def _create_blog_post(filename: str, content: str, use_template: bool = True) -> str:
        target_path = (blog_path / filename).resolve()

        if target_path.exists():
            return f"Error: File already exists: {filename}. Use edit_blog_post to modify it."

        if use_template and template_full_path.is_file():
            try:
                template_content = read_note(template_full_path, vault_config)
                # Prepend template, then append provided content
                full_content = template_content.rstrip("\n") + "\n\n" + content
            except (PermissionError, FileNotFoundError) as e:
                return f"Error reading template: {e}. Creating without template."
        else:
            full_content = content

        result: WriteResult = write_note(
            target_path,
            full_content,
            vault_config,
            confirmation_handler,
        )
        return result.message

    create_tool = ToolDefinition(
        name="create_blog_post",
        description=(  # pragma: no mutate
            f"Create a new blog post under '{blog_dir}'. "  # pragma: no mutate
            "Set use_template=true to prepend the blog post template. "  # pragma: no mutate
            "The user will see a diff and must confirm before the file is written."  # pragma: no mutate
        ),
        parameters={
            "type": "object",
            "properties": {
                "filename": {
                    "type": "string",
                    "description": "Path inside the blog folder, e.g. 'My New Post.md'; existing subfolders allowed.",  # pragma: no mutate
                },
                "content": {
                    "type": "string",
                    "description": "Full markdown content for the blog post.",  # pragma: no mutate
                },
                "use_template": {
                    "type": "boolean",
                    "description": "Prepend the blog post template (default: true).",  # pragma: no mutate
                    "default": True,
                },
            },
            "required": ["filename", "content"],
        },
        execute=_create_blog_post,
        capabilities=frozenset({Capability.OUTBOUND}),
        confirmed=True,  # write_note() asks with the diff
    )

    # --- edit_blog_post ---

    def _edit_blog_post(path: str, edits: list[dict[str, Any]], reasoning: str = "") -> str:
        full_path = (vault_config.vault_path / path).resolve()

        # Write guard: reject edits to paths without write access
        if not validate_write(full_path, vault_config):
            return "Error: Cannot edit this file (read-only)."

        try:
            original = read_note(full_path, vault_config)
        except PermissionError as e:
            return f"Error: {e}"
        except FileNotFoundError:
            return f"Error: File not found: {path}. Use create_blog_post for new files."
        # Before matching: a stale read explains a failed match better than "not found".
        if changed_since_read(full_path, original, vault_config):
            return STALE_READ_MESSAGE.format(path=path)

        try:
            new_content = apply_edits(original, edits)
        except EditError as e:
            return str(e)

        result: WriteResult = write_note(
            full_path,
            new_content,
            vault_config,
            confirmation_handler,
            reasoning=reasoning,
        )
        return result.message

    edit_tool = ToolDefinition(
        name="edit_blog_post",
        description=(  # pragma: no mutate
            "Edit an existing blog post by replacing passages: each edit swaps old_text for new_text. "  # pragma: no mutate
            "Send only the passages that change, never the whole post. "  # pragma: no mutate
            "old_text must match the current file once; include enough surrounding text to be unique. "  # pragma: no mutate
            "To insert, use a nearby passage as old_text and repeat it in new_text. "  # pragma: no mutate
            "The user sees a diff and must confirm. Cannot edit template files (read-only)."  # pragma: no mutate
        ),
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": f"Path from the vault root, as list_blog_posts returns it ('{blog_dir}/…').",  # pragma: no mutate
                },
                "edits": {
                    "type": "array",
                    "description": "Replacements, applied in order.",  # pragma: no mutate
                    "minItems": 1,
                    "items": {
                        "type": "object",
                        "properties": {
                            "old_text": {
                                "type": "string",
                                "description": "Exact text from the current file to replace.",  # pragma: no mutate
                            },
                            "new_text": {
                                "type": "string",
                                "description": "Replacement text (empty string deletes old_text).",  # pragma: no mutate
                            },
                        },
                        "required": ["old_text", "new_text"],
                    },
                },
                "reasoning": {
                    "type": "string",
                    "description": "Explanation of what changed and why (shown to user before diff).",  # pragma: no mutate
                },
            },
            "required": ["path", "edits"],
        },
        execute=_edit_blog_post,
        capabilities=frozenset({Capability.OUTBOUND}),
        confirmed=True,  # write_note() asks with the diff
    )

    return [list_tool, read_tool, create_tool, edit_tool]
