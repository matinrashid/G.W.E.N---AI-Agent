import os

import pytest

import tools


@pytest.fixture
def root(tmp_path):
    """Bygger en liten testmapp i en tillfällig katalog som pytest städar bort efteråt."""
    folder = tmp_path / "files"
    folder.mkdir()
    (folder / "notes.txt").write_text("Meeting on Thursday at 14:00", encoding="utf-8")
    (folder / ".env").write_text("SECRET=123", encoding="utf-8")
    (folder / "image.png").write_bytes(b"\x89PNG")
    (tmp_path / "outside.txt").write_text("top secret", encoding="utf-8")   # UTANFÖR sandlådan
    return folder


def test_list_files_shows_only_allowed_files(root):
    result = tools.list_files(root=root)
    assert "notes.txt" in result
    assert ".env" not in result
    assert "image.png" not in result


def test_read_file_returns_content_in_file_tags(root):
    result = tools.read_file("notes.txt", root=root)
    assert "Thursday" in result
    assert result.startswith('<file name="notes.txt">')


@pytest.mark.parametrize("name", ["../outside.txt", ".env", "image.png", "missing.txt"])
def test_read_file_rejects_forbidden_or_missing(root, name):
    with pytest.raises(tools.ToolError):
        tools.read_file(name, root=root)


def test_read_file_rejects_absolute_path(root):
    with pytest.raises(tools.ToolError):
        tools.read_file(str(root.parent / "outside.txt"), root=root)


def test_read_file_rejects_symlink_escape(root):
    os.symlink(root.parent / "outside.txt", root / "link.txt")   # en genväg som pekar utanför
    with pytest.raises(tools.ToolError):
        tools.read_file("link.txt", root=root)


def test_read_file_rejects_large_files(root, monkeypatch):
    (root / "big.txt").write_text("x" * 100, encoding="utf-8")
    monkeypatch.setattr(tools, "MAX_BYTES", 10)                  # sänk gränsen tillfälligt
    with pytest.raises(tools.ToolError):
        tools.read_file("big.txt", root=root)


def test_run_tool_returns_error_string_instead_of_raising(root):
    result = tools.run_tool("read_file", {"name": "../outside.txt"}, root=root)
    assert result.startswith("Error:")
    assert "top secret" not in result


def test_run_tool_unknown_tool(root):
    assert tools.run_tool("delete_everything", {}, root=root).startswith("Error:")


def test_run_tool_model_cannot_override_root(root):
    result = tools.run_tool("read_file", {"name": "outside.txt", "root": str(root.parent)}, root=root)
    assert result.startswith("Error:")
    assert "top secret" not in result