"""Batched edits with fuzzy fallback. One call applies N edits across M files."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

try:
    from rapidfuzz import fuzz
except ImportError:
    fuzz = None


MatchMode = Literal["exact", "whitespace_normalized", "fuzzy", "new_file"]


@dataclass
class EditResult:
    file_path: str
    status: Literal["applied", "failed", "created"]
    match_mode: MatchMode | None
    message: str
    lines_added: int = 0
    lines_removed: int = 0


def _normalize_ws(s: str) -> str:
    """Collapse all whitespace runs to a single space, preserving structure."""
    return re.sub(r"[ \t]+", " ", s).strip("\n")


def _apply_one(content: str, old: str, new: str) -> tuple[str | None, MatchMode | None, str]:
    """Try exact → whitespace-normalized → fuzzy replacement. Return (new_content, mode, message)."""

    # Exact match
    if content.count(old) == 1:
        return content.replace(old, new, 1), "exact", "exact match"
    if content.count(old) > 1:
        return None, None, f"old_string is not unique ({content.count(old)} occurrences). Provide more context."

    # Whitespace-normalized match
    norm_old = _normalize_ws(old)
    lines = content.splitlines(keepends=True)
    # Slide a window across the file looking for a normalized match
    old_line_count = old.count("\n") + 1
    for i in range(len(lines) - old_line_count + 1):
        window = "".join(lines[i : i + old_line_count])
        if _normalize_ws(window) == norm_old:
            before = "".join(lines[:i])
            after = "".join(lines[i + old_line_count :])
            # Preserve the window's leading indent on new
            leading_indent_match = re.match(r"^[ \t]*", lines[i])
            indent = leading_indent_match.group(0) if leading_indent_match else ""
            # If new already has its own leading indent, keep as-is
            new_rendered = new if new.startswith(indent) or not indent else new
            return before + new_rendered + ("\n" if not new_rendered.endswith("\n") and after else "") + after, "whitespace_normalized", "whitespace-normalized match"

    # Fuzzy fallback (only if rapidfuzz is available)
    if fuzz is None:
        return None, None, "old_string not found; rapidfuzz unavailable for fuzzy fallback"

    best_ratio = 0.0
    best_i = -1
    for i in range(len(lines) - old_line_count + 1):
        window = "".join(lines[i : i + old_line_count])
        ratio = fuzz.ratio(window, old) / 100.0
        if ratio > best_ratio:
            best_ratio = ratio
            best_i = i
    if best_ratio >= 0.85 and best_i >= 0:
        before = "".join(lines[:best_i])
        after = "".join(lines[best_i + old_line_count :])
        return before + new + ("\n" if not new.endswith("\n") and after else "") + after, "fuzzy", f"fuzzy match (ratio={best_ratio:.2f})"

    return None, None, f"old_string not found (best fuzzy ratio={best_ratio:.2f} < 0.85 threshold)"


def run_edit(edits: list[dict]) -> dict:
    """Apply a batch of edits. Each edit: {file_path, old_string, new_string}.

    Empty old_string + non-empty new_string creates a new file.
    Empty new_string + non-empty old_string deletes the matched content.
    """
    results: list[EditResult] = []
    # Group edits by file so we apply them against the latest buffer state
    buffers: dict[str, str] = {}

    for idx, edit in enumerate(edits):
        fp = edit.get("file_path")
        old = edit.get("old_string", "")
        new = edit.get("new_string", "")
        if not fp:
            results.append(EditResult("", "failed", None, f"edit #{idx}: file_path is required"))
            continue
        path = Path(fp).expanduser()

        # New-file creation
        if old == "" and new:
            if path.exists():
                results.append(EditResult(fp, "failed", None, "file already exists; omit old_string to create new only"))
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new, encoding="utf-8")
            results.append(EditResult(fp, "created", "new_file", "new file created", lines_added=new.count("\n") + 1))
            continue

        # Load (or re-use) buffer
        if fp in buffers:
            content = buffers[fp]
        else:
            if not path.exists():
                results.append(EditResult(fp, "failed", None, "file does not exist"))
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except OSError as e:
                results.append(EditResult(fp, "failed", None, f"read error: {e}"))
                continue

        new_content, mode, msg = _apply_one(content, old, new)
        if new_content is None:
            results.append(EditResult(fp, "failed", None, f"edit #{idx}: {msg}"))
            continue
        buffers[fp] = new_content
        results.append(
            EditResult(
                fp,
                "applied",
                mode,
                msg,
                lines_added=new.count("\n"),
                lines_removed=old.count("\n"),
            )
        )

    # Flush buffers
    for fp, content in buffers.items():
        try:
            Path(fp).expanduser().write_text(content, encoding="utf-8")
        except OSError as e:
            results.append(EditResult(fp, "failed", None, f"write error: {e}"))

    return {
        "results": [
            {
                "file_path": r.file_path,
                "status": r.status,
                "match_mode": r.match_mode,
                "message": r.message,
                "lines_added": r.lines_added,
                "lines_removed": r.lines_removed,
            }
            for r in results
        ],
        "applied": sum(1 for r in results if r.status in ("applied", "created")),
        "failed": sum(1 for r in results if r.status == "failed"),
    }
