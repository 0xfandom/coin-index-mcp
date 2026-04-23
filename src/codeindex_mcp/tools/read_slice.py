"""Read a specific slice of a file by line range or regex anchor. Avoids full-file dumps."""

from __future__ import annotations

import re
from pathlib import Path


def run_read_slice(
    file_path: str,
    line_range: tuple[int, int] | list[int] | None = None,
    regex_anchor: str | None = None,
    anchor_context_before: int = 10,
    anchor_context_after: int = 40,
    max_lines: int = 500,
) -> dict:
    """Read a slice of a file.

    Exactly one of `line_range` or `regex_anchor` should be provided. If both
    are None, the whole file is returned (up to max_lines).

    - line_range: [start, end] 1-indexed inclusive.
    - regex_anchor: first match of this regex becomes the center of the slice;
      returns `anchor_context_before` lines before + `anchor_context_after` lines after.
    """
    path = Path(file_path).expanduser()
    if not path.exists():
        return {"error": f"file not found: {file_path}"}
    if not path.is_file():
        return {"error": f"not a regular file: {file_path}"}

    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError as e:
        return {"error": f"read error: {e}"}

    total_lines = len(lines)

    if line_range:
        start, end = int(line_range[0]), int(line_range[1])
        start = max(1, start)
        end = min(total_lines, end)
        slice_lines = lines[start - 1 : end]
        return {
            "path": str(path),
            "total_lines": total_lines,
            "start": start,
            "end": end,
            "content": "".join(slice_lines[:max_lines]),
            "truncated": len(slice_lines) > max_lines,
        }

    if regex_anchor:
        try:
            pat = re.compile(regex_anchor)
        except re.error as e:
            return {"error": f"invalid regex: {e}"}
        for i, line in enumerate(lines, start=1):
            if pat.search(line):
                start = max(1, i - anchor_context_before)
                end = min(total_lines, i + anchor_context_after)
                slice_lines = lines[start - 1 : end]
                return {
                    "path": str(path),
                    "total_lines": total_lines,
                    "anchor_line": i,
                    "start": start,
                    "end": end,
                    "content": "".join(slice_lines[:max_lines]),
                    "truncated": len(slice_lines) > max_lines,
                }
        return {
            "path": str(path),
            "total_lines": total_lines,
            "error": f"regex_anchor {regex_anchor!r} did not match any line",
        }

    # Whole-file (bounded by max_lines)
    return {
        "path": str(path),
        "total_lines": total_lines,
        "start": 1,
        "end": min(total_lines, max_lines),
        "content": "".join(lines[:max_lines]),
        "truncated": total_lines > max_lines,
    }
