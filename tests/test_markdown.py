"""Unit tests for tools/check_markdown.py."""

from __future__ import annotations

from pathlib import Path

from tools import check_markdown

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_negative_markdown_fixture_fails_all_guards() -> None:
    errors = check_markdown.check_markdown_file(FIXTURES_DIR / "bad_markdown.md")
    joined = "\n".join(errors)
    assert "****" in joined
    assert "**— " in joined
    assert "[668, 675]" in joined


def test_documentation_theme_and_adk_ml_boilerplate_detected() -> None:
    fake_adk_path = Path("workshops/google-adk-basics/01_hello/README.md")
    md = "# Lesson\nDocumentation Theme\nWatch out for uncalibrated outputs and data leakage.\n"
    errors = check_markdown.check_markdown_text(md, fake_adk_path)
    joined = "\n".join(errors)
    assert "Documentation Theme" in joined
    assert "copy-pasted ML boilerplate" in joined


def test_clean_markdown_passes() -> None:
    clean_md = "# Clean Lesson\n\n> **Theme:** Multi-Agent Systems\n\nNormal prose with `code[0, 1]` inside backticks.\n"
    errors = check_markdown.check_markdown_text(clean_md, Path("workshops/google-adk-basics/README.md"))
    assert errors == []
