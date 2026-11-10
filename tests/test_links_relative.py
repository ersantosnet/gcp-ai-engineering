"""Unit tests for tools/check_links.py."""

from __future__ import annotations

import email.message
import json
import urllib.error
from pathlib import Path

import pytest

from tests.conftest import make_unittest_loader, resolve_harness_path
from tools import check_links

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
REPO_ROOT = Path(__file__).resolve().parent.parent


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


def test_html_href_and_img_src_links_checked_outside_code_blocks(tmp_path: Path) -> None:
    existing_doc = tmp_path / "guide.md"
    existing_doc.write_text("# Guide\n", encoding="utf-8")
    existing_img = tmp_path / "logo.svg"
    existing_img.write_text("<svg/>", encoding="utf-8")
    source_md = tmp_path / "README.md"

    md = (
        '<a href="guide.md"><img src="logo.svg" alt="ok"></a>\n'
        '<a href="missing_page.md">Broken HTML href</a>\n'
        '<img width="32px" src="missing_icon.png" alt="broken">\n'
        'Inline `<a href="ignored_in_inline.md">x</a>` and fenced:\n'
        "```html\n"
        '<a href="ignored_in_fence.md"><img src="ignored_fence.svg"></a>\n'
        "```\n"
    )
    errors = check_links.check_markdown_links(md, source_md, broken_adk_map={}, online=False)
    joined = "\n".join(errors)
    assert len(errors) == 2
    assert "missing_page.md" in joined
    assert "missing_icon.png" in joined
    assert "ignored_in_" not in joined


def test_file_uri_rejected_in_gemini_skills_but_allowed_in_gemini_rules() -> None:
    readme_uri = f"file://{REPO_ROOT / 'README.md'}"
    md = f"See [Root README]({readme_uri})."

    skill_path = resolve_harness_path("skills", "repo-notebook-creator", "SKILL.md")
    skill_errors = check_links.check_markdown_links(md, skill_path, broken_adk_map={}, online=False)
    assert len(skill_errors) == 1
    assert "Prohibited or non-portable `file://` link" in skill_errors[0]

    rule_path = resolve_harness_path("rules", "01-agentic-workflow-and-planning.md")
    rule_errors = check_links.check_markdown_links(md, rule_path, broken_adk_map={}, online=False)
    assert rule_errors == []


def test_directory_argument_expands_md_and_ipynb_while_skipping_venv(tmp_path: Path) -> None:
    nested = tmp_path / "sub"
    nested.mkdir(parents=True)
    (nested / "ok.md").write_text("See [self](ok.md).\n", encoding="utf-8")
    nb_payload = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {
                "id": "cell-0",
                "cell_type": "markdown",
                "metadata": {},
                "source": ['<a href="missing_from_nb.md">bad</a>'],
            }
        ],
    }
    (nested / "broken.ipynb").write_text(json.dumps(nb_payload), encoding="utf-8")

    venv_md = tmp_path / ".venv" / "ignored.md"
    venv_md.parent.mkdir(parents=True)
    venv_md.write_text("[broken](nope.md)\n", encoding="utf-8")

    rc = check_links.main([str(tmp_path)])
    assert rc == 1
    expanded = check_links.expand_targets([str(tmp_path)])
    assert (nested / "ok.md") in expanded
    assert (nested / "broken.ipynb") in expanded
    assert venv_md not in expanded


def test_online_mode_head_fallback_dedup_and_linkedin_http_999(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls: list[tuple[str, str]] = []

    class _FakeResp:
        def __init__(self, status: int) -> None:
            self.status = status

        def __enter__(self) -> _FakeResp:
            return self

        def __exit__(self, *_: object) -> None:
            return None

    def _fake_urlopen(req: urllib.request.Request, timeout: int = 10) -> _FakeResp:
        assert timeout > 0
        method = req.get_method()
        url = req.full_url
        calls.append((method, url))
        hdrs = email.message.Message()
        if "linkedin.com/in/eri-santos" in url:
            raise urllib.error.HTTPError(url, 999, "Request denied", hdrs, None)
        if "linkedin.com/in/not-found" in url:
            raise urllib.error.HTTPError(url, 404, "Not Found", hdrs, None)
        if url == "https://docs.example.com/head-405":
            if method == "HEAD":
                raise urllib.error.HTTPError(url, 405, "Method Not Allowed", hdrs, None)
            return _FakeResp(200)
        if url == "https://other.example.com/999":
            raise urllib.error.HTTPError(url, 999, "Custom error", hdrs, None)
        return _FakeResp(200)

    monkeypatch.setattr(check_links.urllib.request, "urlopen", _fake_urlopen)

    src = tmp_path / "doc.md"
    md = (
        "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n"
        "Duplicate [Eri](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/#about)\n"
        "[Fallback OK](https://docs.example.com/head-405)\n"
        "[Fallback Dup](https://docs.example.com/head-405#sec)\n"
        "[LinkedIn 404](https://www.linkedin.com/in/not-found)\n"
        "[Non-LinkedIn 999](https://other.example.com/999)\n"
    )
    seen: dict[str, str | None] = {}
    errors = check_links.check_markdown_links(md, src, broken_adk_map={}, online=True, seen_external=seen)
    joined = "\n".join(errors)

    assert len(errors) == 2
    assert "linkedin.com/in/not-found" in joined
    assert "other.example.com/999" in joined
    assert "eri-santos-mba-pmp-71a24b14" not in joined
    assert ("HEAD", "https://docs.example.com/head-405") in calls
    assert ("GET", "https://docs.example.com/head-405") in calls
    assert sum(1 for _, u in calls if "eri-santos-mba-pmp-71a24b14" in u) == 1
    assert sum(1 for m, u in calls if m == "GET" and u == "https://docs.example.com/head-405") == 1


def test_adv_default_zero_arg_and_learning_walk_skip_templates() -> None:
    assert check_links.main(["--relative-only"]) == 0
    assert check_links.main(["--workshop", "machine-learning", "--relative-only"]) == 0
    assert check_links.main([str(REPO_ROOT / "learning")]) == 0


def test_adv_url_encoded_relative_link_resolves(tmp_path: Path) -> None:
    (tmp_path / "Architecture Overview.md").write_text("# Architecture\n", encoding="utf-8")
    readme = tmp_path / "README.md"
    readme.write_text(
        "Read [Arch](Architecture%20Overview.md#architecture) and "
        '<a href="Architecture%20Overview.md?view=1">HTML</a>.\n',
        encoding="utf-8",
    )
    assert check_links.check_file(readme, broken_adk_map={}, online=False) == []


def test_adv_governance_broken_file_uri_invalid_ipynb_and_online_500_urlerror(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # 1. Broken file:// target inside a governance file (AGENTS.md)
    missing_target = tmp_path / "does_not_exist_gov.md"
    gov_errors = check_links.check_markdown_links(
        f"See [Missing](file://{missing_target}).\n",
        REPO_ROOT / "AGENTS.md",
        broken_adk_map={},
        online=False,
    )
    assert len(gov_errors) == 1
    assert "Broken file:// target does not exist" in gov_errors[0]

    # 2. Missing file & invalid .ipynb JSON handling in check_file()
    missing_err = check_links.check_file(tmp_path / "missing.md", broken_adk_map={}, online=False)
    assert any("File does not exist" in e for e in missing_err)

    bad_nb = tmp_path / "corrupt.ipynb"
    bad_nb.write_text("{not-json", encoding="utf-8")
    nb_err = check_links.check_file(bad_nb, broken_adk_map={}, online=False)
    assert any("Invalid notebook JSON" in e for e in nb_err)

    # 3. Online HTTP 500, URLError on HEAD->GET, and HEAD 405 -> GET 999 on LinkedIn
    class _Resp:
        def __init__(self, status: int) -> None:
            self.status = status

        def __enter__(self) -> _Resp:
            return self

        def __exit__(self, *_: object) -> None:
            return None

    def _fake_urlopen(req: urllib.request.Request, timeout: int = 10) -> _Resp:
        assert timeout > 0
        method = req.get_method()
        url = req.full_url
        hdrs = email.message.Message()
        if url == "https://api.example.com/err500":
            return _Resp(500)
        if url == "https://api.example.com/head405-get502":
            if method == "HEAD":
                return _Resp(405)
            return _Resp(502)
        if url == "https://www.linkedin.com/in/head405-get999/":
            if method == "HEAD":
                raise urllib.error.HTTPError(url, 405, "Method Not Allowed", hdrs, None)
            raise urllib.error.HTTPError(url, 999, "Request denied", hdrs, None)
        if url == "https://unreachable.example.invalid/doc":
            raise urllib.error.URLError("DNS lookup failed")
        return _Resp(200)

    monkeypatch.setattr(check_links.urllib.request, "urlopen", _fake_urlopen)
    doc = tmp_path / "online.md"
    md = (
        "[Err500](https://api.example.com/err500)\n"
        "[Get502](https://api.example.com/head405-get502)\n"
        "[LinkedIn999After405](https://www.linkedin.com/in/head405-get999/)\n"
        "[DNSFail](https://unreachable.example.invalid/doc)\n"
    )
    errs = check_links.check_markdown_links(md, doc, broken_adk_map={}, online=True, seen_external={})
    joined = "\n".join(errs)
    assert len(errs) == 3
    assert "HTTP 500 for https://api.example.com/err500" in joined
    assert "HTTP 502 for https://api.example.com/head405-get502" in joined
    assert "HTTP request failed:" in joined
    assert "head405-get999" not in joined


load_tests = make_unittest_loader(__file__)

