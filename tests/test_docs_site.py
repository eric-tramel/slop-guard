"""Tests for docs-site Markdown mirror publishing."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

_DOCS_SITE_PATH = Path(__file__).resolve().parents[1] / "tools" / "docs_site.py"


def _load_docs_site_module() -> Any:
    """Load the repo-local docs helper module directly from disk."""
    spec = importlib.util.spec_from_file_location("tools.docs_site", _DOCS_SITE_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError(
            f"Unable to load docs helper module from {_DOCS_SITE_PATH}"
        )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


docs_site = _load_docs_site_module()
publish_markdown_mirrors = docs_site.publish_markdown_mirrors


def test_publish_markdown_mirrors_writes_source_bytes_to_all_targets(
    tmp_path: Path,
) -> None:
    """Mirror publishing should copy source Markdown to every exported path."""
    docs_dir = tmp_path / "docs"
    site_dir = tmp_path / "site"
    nested_dir = docs_dir / "guides" / "install"
    nested_dir.mkdir(parents=True)
    guide_path = docs_dir / "guide.md"
    guide_path.write_text("# Guide\n", encoding="utf-8")
    index_path = nested_dir / "index.md"
    index_path.write_text("# Install\n", encoding="utf-8")

    written = publish_markdown_mirrors(docs_dir, site_dir)

    assert written == (
        site_dir / "guide.md",
        site_dir / "guides" / "install" / "index.md",
        site_dir / "guides" / "install.md",
    )
    assert (site_dir / "guide.md").read_text(encoding="utf-8") == "# Guide\n"
    assert (site_dir / "guides" / "install" / "index.md").read_text(
        encoding="utf-8"
    ) == "# Install\n"
    assert (site_dir / "guides" / "install.md").read_text(encoding="utf-8") == (
        "# Install\n"
    )
