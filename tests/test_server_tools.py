"""Tests for the MCP tools exposed by the slop-guard server."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from mcp.server.fastmcp.exceptions import ToolError


def test_text_and_file_tools_score_prose_without_echoing_the_input(
    write_text_file,
    run_mcp_tool,
) -> None:
    """Both tools return the score payload and leave out the source text and path."""
    target = write_text_file("sample.txt", "Hello world")

    for name, arguments in (
        ("check_slop", {"text": "Hello world"}),
        ("check_slop_file", {"file_path": str(target)}),
    ):
        content, structured = run_mcp_tool(name, arguments)

        assert len(content) == 1
        assert structured["score"] == 100
        assert structured["band"] == "clean"
        assert structured["word_count"] == 2
        assert "source" not in structured
        assert "file" not in structured


@pytest.mark.parametrize("kind", ("empty", "missing", "directory", "binary"))
def test_file_tool_reports_unreadable_paths_as_tool_errors(
    kind: str,
    tmp_path: Path,
    write_bytes_file,
    mcp_tool,
) -> None:
    """A bad path reaches the client as a tool error, not a server crash."""
    file_path = {
        "empty": "",
        "missing": str(tmp_path / "does-not-exist.txt"),
        "directory": str(tmp_path),
        "binary": str(write_bytes_file("binary.bin", b"\xff\xfe\xfa")),
    }[kind]
    tool = mcp_tool("check_slop_file")

    with pytest.raises(ToolError):
        asyncio.run(tool.run({"file_path": file_path}, convert_result=True))
