"""Unit tests for tools/check_links.py."""

from __future__ import annotations

from pathlib import Path

from tools import check_links

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_negative_links_fixture_detects_file_uri_and_missing_relative_target() -> None:
    broken_map = check_links.load_broken_adk_urls()
    errors = check_links.check_file(FIXTURES_DIR / "bad_markdown.md", broken_map, online=False)
    joined = "\n".join(errors)
    assert "file:///usr/local/google/home/developer/secret.md" in joined
    assert "does_not_exist_anywhere.md" in joined


def test_stale_adk_url_detected() -> None:
    broken_map = check_links.load_broken_adk_urls()
    md = "Read the [ADK Docs](https://adk.dev/agents/multi-agent/#sequentialagent) for details."
    errors = check_links.check_markdown_links(md, Path("workshops/google-adk-intermediate/README.md"), broken_map)
    assert len(errors) == 1
    assert "https://adk.dev/workflows/" in errors[0]
