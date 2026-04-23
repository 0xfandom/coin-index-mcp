# codeindex-mcp

A tiny local MCP server that gives Claude Code three higher-leverage tools:

- **`search`** — glob + regex + content + snippets in one call (replaces Glob → Grep → Read)
- **`edit`** — batched edits across multiple files with fuzzy fallback (exact → whitespace-normalized → Levenshtein ≥ 0.85)
- **`read_slice`** — read a specific line range or regex-anchored window instead of dumping whole files

100% local. No network calls. No auth. No quota. No telemetry.

## Why

Built after benchmarking a commercial plugin (WozCode) and finding its measured savings often *lost* to vanilla Claude Code on exploration-heavy tasks, while its genuine wins (batched Edit + combined Search+Read) were ~600 lines of Python. This is that subset, self-hosted.

## Install

Requires Python 3.10+.

```bash
git clone <this repo> ~/Desktop/codeindex-mcp
cd ~/Desktop/codeindex-mcp
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Wire into Claude Code

Add to `~/.claude/settings.json` (or a project-level `.mcp.json`):

```json
{
  "mcpServers": {
    "codeindex": {
      "command": "/Users/YOU/Desktop/codeindex-mcp/.venv/bin/python",
      "args": ["-m", "codeindex_mcp.server"]
    }
  }
}
```

Restart Claude Code. Tools should appear as `mcp__codeindex__search`, `mcp__codeindex__edit`, `mcp__codeindex__read_slice`.

## Tools

### `search`

```python
search(
    globs=["src/**/*.py"],
    roots=["/path/to/project"],          # defaults to cwd
    content_regex="def run_.*",          # optional
    output_mode="file_paths_with_content",  # or file_paths, file_paths_with_match_count
    ignore_case=False,
    max_snippets_per_file=5,
    context_lines=2,
    max_files=500,
)
```

Returns files ranked by match count, with optional snippets including context lines.

### `edit`

```python
edit(edits=[
    {"file_path": "src/a.py", "old_string": "foo", "new_string": "bar"},
    {"file_path": "src/b.py", "old_string": "baz", "new_string": "qux"},
])
```

- Tries exact unique match, then whitespace-normalized, then fuzzy (ratio ≥ 0.85).
- Empty `old_string` + non-empty `new_string` → create new file.
- Multiple edits on the same file apply against the latest in-memory buffer.

### `read_slice`

```python
read_slice(file_path="src/big.py", line_range=[100, 150])
# or
read_slice(file_path="src/big.py", regex_anchor="class MyClass", anchor_context_after=60)
```

Avoids loading 10k-line files when you only need 50 lines of context.


