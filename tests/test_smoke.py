"""Smoke tests. Run: .venv/bin/python -m pytest tests/"""
import tempfile
from pathlib import Path

from codeindex_mcp.tools.edit import run_edit
from codeindex_mcp.tools.read_slice import run_read_slice
from codeindex_mcp.tools.search import run_search


def test_search_finds_by_content(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("def foo():\n    pass\n")
    (tmp_path / "b.py").write_text("def bar():\n    pass\n")
    r = run_search(globs=["*.py"], roots=[str(tmp_path)], content_regex="foo")
    assert r["count"] == 1
    assert "a.py" in r["hits"][0]["path"]


def test_edit_exact(tmp_path: Path) -> None:
    f = tmp_path / "x.py"
    f.write_text("hello world\n")
    r = run_edit([{"file_path": str(f), "old_string": "hello", "new_string": "bye"}])
    assert r["applied"] == 1
    assert f.read_text() == "bye world\n"


def test_edit_whitespace_normalized(tmp_path: Path) -> None:
    f = tmp_path / "y.py"
    f.write_text("def   foo(  ):\n    return 1\n")
    r = run_edit([{"file_path": str(f), "old_string": "def foo():\n    return 1", "new_string": "def foo():\n    return 2"}])
    assert r["applied"] == 1
    assert "return 2" in f.read_text()


def test_edit_create_new_file(tmp_path: Path) -> None:
    f = tmp_path / "new.py"
    r = run_edit([{"file_path": str(f), "old_string": "", "new_string": "x = 1\n"}])
    assert r["applied"] == 1
    assert f.read_text() == "x = 1\n"


def test_read_slice_line_range(tmp_path: Path) -> None:
    f = tmp_path / "big.py"
    f.write_text("".join(f"line {i}\n" for i in range(1, 101)))
    r = run_read_slice(file_path=str(f), line_range=[10, 15])
    assert r["total_lines"] == 100
    assert r["start"] == 10 and r["end"] == 15
    assert "line 10\n" in r["content"]
    assert "line 15\n" in r["content"]
    assert "line 16" not in r["content"]


def test_read_slice_regex_anchor(tmp_path: Path) -> None:
    f = tmp_path / "big.py"
    f.write_text("a\nb\ntarget\nd\ne\n")
    r = run_read_slice(file_path=str(f), regex_anchor="target", anchor_context_before=1, anchor_context_after=1)
    assert r["anchor_line"] == 3
    assert "target" in r["content"]
