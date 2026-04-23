"""Combined glob + regex + content search. One call replaces Glob+Grep+Read."""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal

OutputMode = Literal["file_paths", "file_paths_with_match_count", "file_paths_with_content"]

DEFAULT_IGNORE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", ".cache", ".pytest_cache"}


@dataclass
class SearchHit:
    path: str
    match_count: int
    size: int
    mtime: float
    snippets: list[tuple[int, str]]  # (line_no, line)


def _iter_files(roots: list[str], globs: list[str]) -> Iterable[Path]:
    """Yield files matching any glob under any root, skipping ignored dirs."""
    seen: set[Path] = set()
    for root in roots:
        root_path = Path(root).expanduser().resolve()
        if root_path.is_file():
            if _matches_any_glob(root_path, globs, root_path.parent):
                if root_path not in seen:
                    seen.add(root_path)
                    yield root_path
            continue
        for dirpath, dirnames, filenames in os.walk(root_path):
            dirnames[:] = [d for d in dirnames if d not in DEFAULT_IGNORE_DIRS]
            for name in filenames:
                p = Path(dirpath) / name
                if _matches_any_glob(p, globs, root_path) and p not in seen:
                    seen.add(p)
                    yield p


def _matches_any_glob(path: Path, globs: list[str], base: Path) -> bool:
    if not globs:
        return True
    try:
        rel = path.relative_to(base).as_posix()
    except ValueError:
        rel = path.as_posix()
    name = path.name
    for g in globs:
        if fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(name, g):
            return True
    return False


def _grep_file(path: Path, pattern: re.Pattern, max_snippets: int, context: int) -> tuple[int, list[tuple[int, str]]]:
    """Return (total match count, snippets up to max_snippets)."""
    count = 0
    snippets: list[tuple[int, str]] = []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError:
        return 0, []
    for i, line in enumerate(lines, start=1):
        if pattern.search(line):
            count += 1
            if len(snippets) < max_snippets:
                lo = max(0, i - 1 - context)
                hi = min(len(lines), i + context)
                chunk = "".join(lines[lo:hi]).rstrip("\n")
                snippets.append((i, chunk))
    return count, snippets


def run_search(
    globs: list[str] | None = None,
    roots: list[str] | None = None,
    content_regex: str | None = None,
    output_mode: OutputMode = "file_paths_with_match_count",
    ignore_case: bool = False,
    max_snippets_per_file: int = 5,
    context_lines: int = 2,
    max_files: int = 500,
) -> dict:
    """Run a combined glob + regex search.

    One call replaces Glob+Grep+Read. Returns matching files with optional
    per-file match counts and content snippets.
    """
    roots = roots or [os.getcwd()]
    globs = globs or []

    pattern: re.Pattern | None = None
    if content_regex:
        flags = re.IGNORECASE if ignore_case else 0
        try:
            pattern = re.compile(content_regex, flags)
        except re.error as e:
            return {"error": f"Invalid regex: {e}", "hits": []}

    hits: list[SearchHit] = []
    for path in _iter_files(roots, globs):
        if len(hits) >= max_files:
            break
        try:
            stat = path.stat()
        except OSError:
            continue
        if pattern is None:
            hits.append(SearchHit(str(path), 0, stat.st_size, stat.st_mtime, []))
            continue
        match_count, snippets = _grep_file(
            path, pattern, max_snippets_per_file if output_mode == "file_paths_with_content" else 0, context_lines
        )
        if match_count > 0:
            hits.append(SearchHit(str(path), match_count, stat.st_size, stat.st_mtime, snippets))

    # Rank: by match count desc, then mtime desc
    hits.sort(key=lambda h: (-h.match_count, -h.mtime))

    result: dict = {"count": len(hits), "hits": []}
    for h in hits:
        entry: dict = {"path": h.path}
        if output_mode != "file_paths":
            entry["match_count"] = h.match_count
            entry["size"] = h.size
        if output_mode == "file_paths_with_content":
            entry["snippets"] = [{"line": ln, "text": txt} for ln, txt in h.snippets]
        result["hits"].append(entry)
    return result
