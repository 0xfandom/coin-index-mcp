"""codeindex-mcp: local MCP server exposing search / edit / read_slice tools."""

from __future__ import annotations

from typing import Literal

from mcp.server.fastmcp import FastMCP

from .tools.edit import run_edit
from .tools.read_slice import run_read_slice
from .tools.search import run_search

mcp = FastMCP("codeindex-mcp")


@mcp.tool()
def search(
    globs: list[str] | None = None,
    roots: list[str] | None = None,
    content_regex: str | None = None,
    output_mode: Literal["file_paths", "file_paths_with_match_count", "file_paths_with_content"] = "file_paths_with_match_count",
    ignore_case: bool = False,
    max_snippets_per_file: int = 5,
    context_lines: int = 2,
    max_files: int = 500,
) -> dict:
    """Combined glob + regex + content search in one call.

    Replaces the Glob → Grep → Read pattern with a single call. Returns
    matching files ranked by match count, with optional content snippets.

    - globs: filename/relpath patterns (e.g. ["**/*.py", "src/**/*.ts"])
    - roots: directories to search under. Defaults to cwd.
    - content_regex: optional regex filter. Only files matching both globs
      AND containing this regex are returned.
    - output_mode:
        - "file_paths": just the list of paths
        - "file_paths_with_match_count": paths + match counts + size (default)
        - "file_paths_with_content": paths + counts + snippets (line + context)
    """
    return run_search(
        globs=globs,
        roots=roots,
        content_regex=content_regex,
        output_mode=output_mode,
        ignore_case=ignore_case,
        max_snippets_per_file=max_snippets_per_file,
        context_lines=context_lines,
        max_files=max_files,
    )


@mcp.tool()
def edit(edits: list[dict]) -> dict:
    """Apply a batch of edits in one call.

    Each edit: {"file_path": str, "old_string": str, "new_string": str}

    Match strategy per edit (tried in order):
    1. Exact unique match
    2. Whitespace-normalized match (tolerates indentation drift)
    3. Fuzzy match via Levenshtein ratio >= 0.85

    Special cases:
    - empty old_string + non-empty new_string → create new file
    - non-empty old_string + empty new_string → delete matched content
    """
    return run_edit(edits)


@mcp.tool()
def read_slice(
    file_path: str,
    line_range: list[int] | None = None,
    regex_anchor: str | None = None,
    anchor_context_before: int = 10,
    anchor_context_after: int = 40,
    max_lines: int = 500,
) -> dict:
    """Read a specific slice of a file instead of dumping the whole thing.

    Exactly one of `line_range` or `regex_anchor` should be provided. If both
    are None, the whole file is returned (up to max_lines).

    - line_range: [start, end] 1-indexed inclusive.
    - regex_anchor: first match becomes the center of the returned slice.
    """
    return run_read_slice(
        file_path=file_path,
        line_range=tuple(line_range) if line_range else None,
        regex_anchor=regex_anchor,
        anchor_context_before=anchor_context_before,
        anchor_context_after=anchor_context_after,
        max_lines=max_lines,
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
