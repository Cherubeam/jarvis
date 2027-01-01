"""
Diff computation and formatting for Obsidian vault writes.

UI-agnostic: produces structured diffs that can be rendered for CLI or API.
Uses only stdlib difflib — no new dependencies.
"""

import difflib
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DiffLine:
    """A single line in a diff."""

    type: str  # "unchanged", "added", "removed"
    content: str
    line_number: int | None = None  # Line number in the original or proposed file


@dataclass
class VaultDiff:
    """A computed diff between original and proposed vault content."""

    file_path: str  # Relative path within vault
    original_content: str
    proposed_content: str
    diff_lines: list[DiffLine] = field(default_factory=list)
    summary: str = ""
    link_warnings: list[str] = field(default_factory=list)
    kind: str = "vault_write"  # or "outbound_call": file_path is then the tool, the lines its arguments


# URLs, [[wikilinks]] and markdown link targets — the spans a full-file rewrite
# can silently corrupt while "copying" untouched text (e.g. i.ytimg.com → i.yimg.com).
_LINK_PATTERNS = (
    re.compile(r"https?://[^\s<>\"'`)\]]+"),
    re.compile(r"\[\[([^\]]+)\]\]"),
    re.compile(r"\]\(([^)\s]+)\)"),
)


def _extract_links(text: str) -> set[str]:
    links: set[str] = set()
    for pattern in _LINK_PATTERNS:
        links.update(m.group(m.lastindex or 0) for m in pattern.finditer(text))
    return links


def find_link_changes(original: str, proposed: str) -> list[str]:
    """List links present in only one of the two versions, removed first.

    A changed link shows up as one removal plus one addition. The caller shows
    these above the diff so a one-character URL edit can't hide in a long hunk.
    """
    before, after = _extract_links(original), _extract_links(proposed)
    removed = [f"removed or changed: {link}" for link in sorted(before - after)]
    added = [f"new: {link}" for link in sorted(after - before)]
    return removed + added


def compute_diff(
    file_path: str,
    original: str,
    proposed: str,
    context_lines: int = 3,
) -> VaultDiff:
    """Compute a unified diff between original and proposed content.

    Args:
        file_path: Relative path within vault (for display).
        original: Original file content.
        proposed: Proposed file content.
        context_lines: Number of context lines around changes.

    Returns:
        VaultDiff with parsed diff lines and summary.
    """
    original_lines = original.splitlines(keepends=True)
    proposed_lines = proposed.splitlines(keepends=True)

    diff = difflib.unified_diff(
        original_lines,
        proposed_lines,
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
        n=context_lines,
    )

    diff_lines: list[DiffLine] = []
    added_count = 0
    removed_count = 0
    line_num = 0

    for line in diff:
        # Skip the file headers
        if line.startswith("---") or line.startswith("+++"):
            continue
        if line.startswith("@@"):
            # Parse hunk header for line numbers
            diff_lines.append(DiffLine(type="unchanged", content=line.rstrip("\n")))
            continue

        content = line.rstrip("\n")
        if line.startswith("+"):
            diff_lines.append(DiffLine(type="added", content=content[1:]))
            added_count += 1
        elif line.startswith("-"):
            diff_lines.append(DiffLine(type="removed", content=content[1:]))
            removed_count += 1
        else:
            diff_lines.append(DiffLine(type="unchanged", content=content[1:] if content else ""))
            line_num += 1

    # Build summary
    parts = []
    if added_count:
        parts.append(f"+{added_count} line{'s' if added_count != 1 else ''}")
    if removed_count:
        parts.append(f"-{removed_count} line{'s' if removed_count != 1 else ''}")
    summary = ", ".join(parts) if parts else "No changes"

    return VaultDiff(
        file_path=file_path,
        original_content=original,
        proposed_content=proposed,
        diff_lines=diff_lines,
        summary=summary,
        link_warnings=find_link_changes(original, proposed) if original else [],
    )


_ANSI_GREEN = "\033[32m"
_ANSI_RED = "\033[31m"
_ANSI_CYAN = "\033[36m"
_ANSI_YELLOW = "\033[33m"
_ANSI_RESET = "\033[0m"


def format_diff_for_cli(diff: VaultDiff) -> str:
    """Format a VaultDiff for colored terminal output.

    Uses ANSI escape codes for coloring.
    """
    if not diff.diff_lines:
        return f"  {diff.file_path}: No changes"

    lines = [f"  {diff.file_path} ({diff.summary})", ""]
    if diff.link_warnings:
        lines.append(f"  {_ANSI_YELLOW}⚠ Links changed — check these before approving:{_ANSI_RESET}")
        lines.extend(f"  {_ANSI_YELLOW}  {w}{_ANSI_RESET}" for w in diff.link_warnings)
        lines.append("")

    for dl in diff.diff_lines:
        if dl.type == "added":
            lines.append(f"  {_ANSI_GREEN}+ {dl.content}{_ANSI_RESET}")
        elif dl.type == "removed":
            lines.append(f"  {_ANSI_RED}- {dl.content}{_ANSI_RESET}")
        elif dl.content.startswith("@@"):
            lines.append(f"  {_ANSI_CYAN}{dl.content}{_ANSI_RESET}")
        else:
            lines.append(f"    {dl.content}")

    return "\n".join(lines)


def format_diff_for_api(diff: VaultDiff) -> dict[str, Any]:
    """Format a VaultDiff as a JSON-serializable dictionary for GUI/API use."""
    return {
        "file_path": diff.file_path,
        "summary": diff.summary,
        "has_changes": bool(diff.diff_lines),
        "link_warnings": diff.link_warnings,
        "lines": [{"type": dl.type, "content": dl.content} for dl in diff.diff_lines],
    }
