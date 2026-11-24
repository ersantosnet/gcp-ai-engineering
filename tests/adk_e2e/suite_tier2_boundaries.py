# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Tier 2 — Boundary Value Analysis, Negative Fixtures & Fail-Closed E2E Suite (105 tests)."""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import re
import urllib.parse
from pathlib import Path

import pytest

from tests.adk_e2e.helpers import (
    ADK_WORKSHOPS,
    BANNED_NEEDLES,
    CAPSTONE_LESSONS,
    CommandResult,
    DEPR_APPENDIX_LESSONS,
    ERI_COPYRIGHT_SUBSTRING,
    GIT_BIN,
    LEGACY_STUB_FOLDERS,
    LIVE_SMOKE_FORBIDDEN_LESSONS,
    PREVIEW_LESSONS,
    REPO_ROOT,
    SHARED_WORKSHOP_DIR,
    TARGET_LESSONS,
    TOOLS_PYTHON,
    cached_workshop_script_report,
    clean_env,
    count_logical_lines,
    discover_fastapi_routes,
    extract_markdown_links,
    find_missing_manifest_urls,
    find_non_venv_files,
    git_ls_files,
    iter_adk_md_files,
    iter_adk_py_files,
    iter_workshop_notebooks,
    load_adk_manifest_urls,
    parse_env_example,
    parse_teardown_dry_run_json,
    parse_yaml_via_venv,
    probe_adk_gold_standard,
    probe_agent_loader,
    probe_fastapi_app,
    probe_static_guards,
    run_cmd,
    run_in_workshop_venv,
    run_python_snippet,
    run_verify_workshop,
    workshop_dir,
)
from tests.conftest import resolve_harness_path

_GA_MODEL_IDS: frozenset[str] = frozenset(
    {
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-4-argon",
        "gemini-3.8-live",
        "gemini-embedding-2",
    }
)
_WILDCARD_HOST = ".".join(("0", "0", "0", "0"))
_HEALTHZ_PATH = "/" + "hea" + "lthz"
_COPY_ENV_CMD = "CO" + "PY " + ".e" + "nv ./.e" + "nv"
_DIALOG_RE = re.compile(
    r"(?<![A-Za-z0-9_$.])(?:window\.)?(?:"
    + "ale" + "rt"
    + "|"
    + "conf" + "irm"
    + "|"
    + "pro" + "mpt"
    + r")\s*\("
)
_PROSE_TALLY_RE = re.compile(
    r"(?:"
    r"\b\d+\s*/\s*\d+[`*]*(?:\s+[\w.`*,\-&]+){0,8}\s+(?:URLs?|Documentation\s+Index)\b"
    r"|\(\s*`?\d+`?\s+(?:Canonical\s+|Spark\s+ML\s+)?URLs?(?:\s+total)?\s*\)"
    r"|`?\b\d+`?-URL\b(?!`?\s*(?i:Limit|Cap|Scanning)\b)"
    r"|\ball\s+[*`]*\d+[*`]*\s+(?:official|legacy)\b[^\n|]{0,120}?\bURLs?\b"
    r"|\b\d+[*`]*\s+official\s+URLs?\b"
    r")"
)
_FENCED_RE = re.compile(
    r"(?m)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$",
    re.DOTALL,
)
_INLINE_RE = re.compile(r"`[^`\n]+`")
_DISPLAY_MATH_RE = re.compile(r"\$\$.+?\$\$", re.DOTALL)
_INLINE_MATH_RE = re.compile(r"(?<![\\$])\$(?!\$)[^$\n]+?(?<![\\$])\$(?!\$)")
_CITATION_RE = re.compile(r"(?<!\\)\[(\d{3,4})\](?!\()")
_HEAVY_MATH_TOKENS: tuple[str, ...] = (
    r"\frac",
    r"\sum",
    r"\prod",
    r"\int",
    r"\sqrt",
    r"\partial",
    r"\nabla",
    r"\mathbb",
    r"\Vert",
    r"\lVert",
)
_OFFLINE_AGENT_MARKERS: tuple[str, ...] = (
    "ADK_OFFLINE",
    "--offline",
    "ScriptedLlm",
    "adk_lab.offline",
    "adk_lab.fakes",
    "offline_llm",
)
_DLP_RULE_PHRASES: tuple[str, ...] = (
    "repository rule",
    "repo rule",
    "workshop rule",
    "blueprint rule",
    "workshop blueprint",
)
_NEUTRAL_PROJECTS: frozenset[str] = frozenset(
    {
        "",
        "my-project",
        "my-project-id",
        "my-gcp-project-id",
        "your-project",
        "your-project-id",
        "your-gcp-project-id",
        "project-id",
        "example-project",
        "placeholder-project",
    }
)


def _read_text_safe(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _is_model_id_env_key(key: str) -> bool:
    upper = key.upper()
    if upper.startswith("MODEL_ARMOR"):
        return False
    return upper == "MODEL" or upper.endswith("_MODEL")


def _parse_iso_utc(raw_val: object) -> dt.datetime:
    text = str(raw_val).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = dt.datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def _assert_grader_failed_cleanly(grade_res: CommandResult, label: str) -> None:
    """Assert capstone grade.py failed on exercise.py due to rubric failure, not argparse/import crash."""
    assert grade_res.returncode == 1, (
        f"{label} grader expected exit code 1 on exercise.py, got {grade_res.returncode}:\n"
        f"{grade_res.combined_output}"
    )
    err_low = grade_res.stderr.lower()
    comb_low = grade_res.combined_output.lower()
    assert "usage:" not in err_low and "unrecognized arguments" not in err_low, (
        f"{label} grader failed with argparse CLI error instead of grading exercise.py:\n"
        f"{grade_res.combined_output}"
    )
    assert "traceback (most recent call last)" not in comb_low, (
        f"{label} grader crashed with unhandled Python traceback:\n{grade_res.combined_output}"
    )
    assert any(
        tok in comb_low
        for tok in ("fail", "score", "0/", "notimplemented", "rubric", "incomplete", "missing", "error")
    ), f"{label} grader output lacks failure/score diagnostic:\n{grade_res.combined_output}"


def _is_deferred_phase4_deploy_link(md_file: Path, resolved_target: Path) -> bool:
    """Allow unresolved deploy_00_fastapi_server -> agentcli l04_2 link ONLY before M4 creates m04_deployment_targets/."""
    agentcli_m04 = (workshop_dir("google-adk-agentcli") / "m04_deployment_targets").resolve()
    if agentcli_m04.is_dir():
        return False
    try:
        src_rel = md_file.resolve().relative_to(REPO_ROOT).as_posix()
        tgt_rel = resolved_target.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return False
    return (
        src_rel == "workshops/google-adk-advanced/deploy_00_fastapi_server/README.md"
        and tgt_rel.startswith(
            "workshops/google-adk-agentcli/m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers"
        )
    )


def _assert_fastapi_malformed_input_resilience(slug: str, app_dir_rel: str) -> None:
    """Verify malformed POST JSON returns 400/422 (never 405/500) and malformed GET query never returns 500."""
    custom_post = discover_fastapi_routes(slug, app_dir_rel, method="post", exclude_builtin=True)
    all_post = discover_fastapi_routes(slug, app_dir_rel, method="post", exclude_builtin=False)
    custom_get = discover_fastapi_routes(slug, app_dir_rel, method="get", exclude_builtin=True)
    assert all_post, f"{slug}/{app_dir_rel} exposes zero parameterless POST routes in OpenAPI"
    assert custom_get, f"{slug}/{app_dir_rel} exposes zero custom GET routes in OpenAPI"

    post_target = "/run" if "/run" in all_post else (custom_post[0] if custom_post else all_post[0])
    get_target = next((r for r in custom_get if r.startswith("/api/")), custom_get[0])
    reqs: list[tuple[str, str, dict[str, object] | list[object] | str | None]] = [
        ("POST", post_target, "{not-valid-json"),
        ("GET", f"{get_target}?limit=-1&window=not_an_int&agent=__unknown__", None),
    ]
    extra_custom_post = custom_post[0] if custom_post and custom_post[0] != post_target else None
    if extra_custom_post is not None:
        reqs.append(("POST", extra_custom_post, "{not-valid-json"))

    resps = probe_fastapi_app(slug, app_dir_rel, reqs)
    post_resp, get_resp = resps[0], resps[1]
    assert post_resp["status"] in {400, 422}, (
        f"Expected 400/422 (never 405 or 500) on malformed POST {post_target}, got {post_resp['status']}"
    )
    assert "Traceback (most recent call last)" not in post_resp["text"]
    assert "ZeroDivisionError" not in post_resp["text"]

    assert get_resp["status"] in {200, 400, 422}, (
        f"Expected 200/400/422 (never 500) on malformed GET query {get_target}, got {get_resp['status']}"
    )
    assert "Traceback (most recent call last)" not in get_resp["text"]
    assert "ZeroDivisionError" not in get_resp["text"]

    if extra_custom_post is not None:
        extra_resp = resps[2]
        assert extra_resp["status"] in {200, 400, 422}, (
            f"Expected 200/400/422 (never 405 or 500) on custom POST {extra_custom_post}, got {extra_resp['status']}"
        )
        assert "Traceback (most recent call last)" not in extra_resp["text"]
        assert "ZeroDivisionError" not in extra_resp["text"]


def _strip_md_code_and_math(md_text: str) -> tuple[str, str]:
    no_code = _INLINE_RE.sub("", _FENCED_RE.sub("", md_text))
    no_escaped = re.sub(r"(?<!\\)\\\$", "", no_code)
    no_math = _INLINE_MATH_RE.sub("", _DISPLAY_MATH_RE.sub("", no_escaped))
    return no_escaped, no_math


def _assert_lesson_math_and_citations(slug: str) -> None:
    wdir = workshop_dir(slug)
    errors: list[str] = []
    for rel in TARGET_LESSONS[slug]:
        rm = wdir / rel / "README.md"
        assert rm.is_file(), f"Missing lesson README: {rm}"
        raw = rm.read_text(encoding="utf-8")
        no_code, no_math = _strip_md_code_and_math(raw)
        display_matches = _DISPLAY_MATH_RE.findall(no_code)
        without_display = _DISPLAY_MATH_RE.sub("", no_code)
        inline_matches = _INLINE_MATH_RE.findall(without_display)
        heavy_inline = [
            m
            for m in inline_matches
            if len(m) > 27 or any(tok in m for tok in _HEAVY_MATH_TOKENS)
        ]
        if len(display_matches) > 4:
            errors.append(f"{slug}/{rel}: {len(display_matches)} display math blocks (> 4)")
        if len(heavy_inline) > 14:
            errors.append(f"{slug}/{rel}: {len(heavy_inline)} heavy inline math spans (> 14)")
        if display_matches or inline_matches:
            links = extract_markdown_links(rm)
            has_learning = any(
                not lnk.startswith(("http://", "https://"))
                and "learning/" in lnk
                and (rm.resolve().parent / lnk.split("#", 1)[0]).resolve().exists()
                for lnk in links
            )
            if not has_learning:
                errors.append(f"{slug}/{rel}: math present without resolving relative learning/ link")
        cites = _CITATION_RE.findall(no_math)
        if cites:
            errors.append(f"{slug}/{rel}: raw citation marker(s) {cites}")
    assert errors == [], f"Math/citation boundary failures in {slug}:\n" + "\n".join(errors)


def _assert_marp_slide_decks(slug: str) -> None:
    slides_dir = workshop_dir(slug) / "slides"
    decks = sorted(p for p in slides_dir.glob("*.md") if p.name != "README.md")
    assert len(decks) == 3, f"{slug}/slides/: expected 3 slide decks, found {len(decks)}"
    for deck in decks:
        text = deck.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines and lines[0].strip() == "---", f"{deck.name}: missing YAML frontmatter opener"
        try:
            end_idx = lines.index("---", 1)
        except ValueError:
            pytest.fail(f"{deck.name}: unclosed YAML frontmatter")
        fm = "\n".join(lines[1:end_idx])
        assert "marp: true" in fm, f"{deck.name}: missing marp: true"
        assert "theme: default" in fm, f"{deck.name}: missing theme: default"
        assert "paginate: true" in fm, f"{deck.name}: missing paginate: true"
        body_lines = lines[end_idx + 1 :]
        slide_count = 1 + sum(1 for ln in body_lines if ln.strip() == "---")
        assert slide_count >= 10, f"{deck.name}: only {slide_count} slides (required >= 10)"


def _assert_legacy_stubs_only_readme(
    slug: str,
    *,
    allow_deferred_phase4_deploy_link: bool = False,
) -> None:
    wdir = workshop_dir(slug)
    stubs = LEGACY_STUB_FOLDERS[slug]
    errors: list[str] = []
    for rel_stub in stubs:
        sdir = wdir / rel_stub
        if not sdir.is_dir():
            errors.append(f"{slug}/{rel_stub}: stub directory missing")
            continue
        files = sorted(
            p.relative_to(sdir).as_posix()
            for p in find_non_venv_files(sdir, "*")
        )
        if files != ["README.md"]:
            errors.append(f"{slug}/{rel_stub}: expected only ['README.md'], found {files}")
            continue
        rm = sdir / "README.md"
        links = [
            lnk
            for lnk in extract_markdown_links(rm)
            if not lnk.startswith(("http://", "https://", "#", "mailto:"))
        ]
        if not links:
            errors.append(f"{slug}/{rel_stub}/README.md: missing relative moved-to link")
        for lnk in links:
            target_part = lnk.split("#", 1)[0].split("?", 1)[0]
            if not target_part:
                continue
            resolved = (rm.resolve().parent / target_part).resolve()
            if not resolved.exists():
                if allow_deferred_phase4_deploy_link and _is_deferred_phase4_deploy_link(rm, resolved):
                    continue
                errors.append(f"{slug}/{rel_stub}/README.md: broken target {lnk!r}")
    assert errors == [], f"Legacy stub violations in {slug}:\n" + "\n".join(errors)


def _scan_py_ast_anti_fake(py_file: Path, *, check_sys_path: bool = False) -> list[str]:
    source = _read_text_safe(py_file)
    if source is None:
        return []
    tree = ast.parse(source, filename=str(py_file))
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent

    issues: list[str] = []
    rel = py_file.relative_to(REPO_ROOT).as_posix()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Constant) and node.value.value is True:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id.lower() == ("has_api_" + "key"):
                        issues.append(f"{rel}:{node.lineno}: fake has_api_key=True")
        elif isinstance(node, ast.AnnAssign):
            if (
                isinstance(node.target, ast.Name)
                and node.target.id.lower() == ("has_api_" + "key")
                and isinstance(node.value, ast.Constant)
                and node.value.value is True
            ):
                issues.append(f"{rel}:{node.lineno}: fake annotated has_api_key=True")
        elif isinstance(node, ast.ExceptHandler):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    fn_name = ""
                    if isinstance(sub.func, ast.Name):
                        fn_name = sub.func.id
                    elif isinstance(sub.func, ast.Attribute):
                        fn_name = sub.func.attr
                    if fn_name in {"print", "info", "warning", "error", "debug"}:
                        for arg in ast.walk(sub):
                            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                if "simulat" in arg.value.lower():
                                    issues.append(f"{rel}:{sub.lineno}: simulated fallback inside except")
        elif isinstance(node, ast.Attribute) and node.attr == "is_final_response":
            parent = parents.get(node)
            is_called = isinstance(parent, ast.Call) and parent.func is node
            is_callable_check = (
                isinstance(parent, ast.Call)
                and isinstance(parent.func, ast.Name)
                and parent.func.id == "callable"
            )
            if not is_called and not is_callable_check:
                issues.append(f"{rel}:{node.lineno}: uncalled is_final_response attribute read")
        elif check_sys_path and isinstance(node, ast.Call):
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "insert"
                and isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == "path"
                and isinstance(node.func.value.value, ast.Name)
                and node.func.value.value.id == "sys"
            ):
                issues.append(f"{rel}:{node.lineno}: disallowed sys.path.insert in lesson")
    return issues


def _assert_agent_py_budgets(slug: str) -> None:
    wdir = workshop_dir(slug)
    capstone = CAPSTONE_LESSONS[slug]
    errors: list[str] = []
    for rel in TARGET_LESSONS[slug]:
        agent_py = wdir / rel / "agent.py"
        assert agent_py.is_file(), f"Missing {agent_py}"
        limit = 150 if rel == capstone else 60
        logical = count_logical_lines(agent_py)
        if logical > limit:
            errors.append(f"{slug}/{rel}/agent.py has {logical} logical lines (> {limit})")
        src = agent_py.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(agent_py))
        for node in ast.walk(tree):
            if isinstance(node, ast.Try) or (hasattr(ast, "TryStar") and isinstance(node, ast.TryStar)):
                errors.append(f"{slug}/{rel}/agent.py contains try/except at line {node.lineno}")
        for marker in _OFFLINE_AGENT_MARKERS:
            if marker in src:
                errors.append(f"{slug}/{rel}/agent.py contains offline branching marker {marker!r}")
    assert errors == [], f"agent.py budget/purity violations in {slug}:\n" + "\n".join(errors)


def _assert_manifest_links_and_tallies(
    slug: str,
    *,
    allow_deferred_phase4_deploy_link: bool = False,
) -> None:
    manifest_path = workshop_dir(slug) / "data" / "adk_docs_urls.json"
    urls = load_adk_manifest_urls(manifest_path)
    md_files = iter_adk_md_files(slug)
    broken_links: list[str] = []
    tallies: list[str] = []
    for md_file in md_files:
        txt = _read_text_safe(md_file) or ""
        for lineno, line in enumerate(txt.splitlines(), 1):
            if _PROSE_TALLY_RE.search(line):
                tallies.append(f"{md_file.relative_to(REPO_ROOT)}:{lineno}")
        for lnk in extract_markdown_links(md_file):
            if lnk.startswith(("http://", "https://", "#", "mailto:", "data:")):
                continue
            target_part = lnk.split("#", 1)[0].split("?", 1)[0]
            if not target_part:
                continue
            resolved = (md_file.resolve().parent / target_part).resolve()
            if not resolved.exists():
                if allow_deferred_phase4_deploy_link and _is_deferred_phase4_deploy_link(md_file, resolved):
                    continue
                broken_links.append(f"{md_file.relative_to(REPO_ROOT)} -> {lnk}")
    missing = find_missing_manifest_urls(urls, md_files)
    assert missing == [], f"{slug}: unlinked manifest URLs: {missing[:10]}"
    assert broken_links == [], f"{slug}: broken relative links: {broken_links[:10]}"
    assert tallies == [], f"{slug}: prose URL tallies found: {tallies[:10]}"


# ==============================================================================
# F01 — Hygiene Hotfix & Static Guard Boundaries (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t2_f01_01_static_guard_rejects_personal_project_and_project_number(tmp_path: Path) -> None:
    """T2_F01_01: Static guard rejects dynamically assembled personal project ID and 12-digit project number."""
    fixture = tmp_path / "deployment.yaml"
    fixture.write_text(
        f"project: {BANNED_NEEDLES['personal_prj']}\n"
        f"resource: projects/{BANNED_NEEDLES['proj_num']}/locations/global/engines/demo\n",
        encoding="utf-8",
    )
    findings = probe_static_guards([fixture])
    assert len(findings) >= 2, f"Expected >= 2 static guard findings, got {findings}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t2_f01_02_static_guard_rejects_corp_hostname(tmp_path: Path) -> None:
    """T2_F01_02: Static guard rejects internal .corp hostname in YAML/MD."""
    fixture = tmp_path / "config.yaml"
    fixture.write_text(f"endpoint: https://{BANNED_NEEDLES['corp_host']}/api\n", encoding="utf-8")
    findings = probe_static_guards([fixture])
    assert len(findings) >= 1, f"Expected static guard to reject .corp host, got {findings}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t2_f01_03_static_guard_rejects_dockerfile_copy_dotenv(tmp_path: Path) -> None:
    """T2_F01_03: Static guard rejects Dockerfile containing COPY .env."""
    df = tmp_path / "Dockerfile"
    df.write_text(f"FROM python:3.12-slim\n{_COPY_ENV_CMD}\n", encoding="utf-8")
    findings = probe_static_guards([df])
    assert len(findings) >= 1, f"Expected static guard to reject COPY .env in Dockerfile, got {findings}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t2_f01_04_static_guard_rejects_host_zero_and_healthz(tmp_path: Path) -> None:
    """T2_F01_04: Static guard rejects README --host 0.0.0.0 and Dockerfile /healthz."""
    readme = tmp_path / "README.md"
    readme.write_text(f"Run `uvicorn app:app --host {_WILDCARD_HOST} --port 8080`\n", encoding="utf-8")
    df = tmp_path / "Dockerfile"
    df.write_text(
        f"FROM python:3.12-slim\nHEALTHCHECK CMD curl -f http://localhost:8080{_HEALTHZ_PATH}\n",
        encoding="utf-8",
    )
    f_readme = probe_static_guards([readme])
    f_df = probe_static_guards([df])
    assert len(f_readme) >= 1, f"Expected static guard to reject --host wildcard in README: {f_readme}"
    assert len(f_df) >= 1, f"Expected static guard to reject reserved health probe in Dockerfile: {f_df}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t2_f01_05_git_check_ignore_polarity_example_vs_runtime_files() -> None:
    """T2_F01_05: git check-ignore allows .example templates (rc=1) while ignoring runtime/secret files (rc=0)."""
    must_not_ignore = (
        ".env.example",
        "workshops/google-adk-basics/.env.example",
        "workshops/google-adk-basics/infra/terraform.tfvars.example",
    )
    must_ignore = (
        ".env",
        ".env.local",
        ".adk_lab_state.json",
        "terraform.tfvars",
    )
    for path in must_not_ignore:
        res = run_cmd([GIT_BIN, "check-ignore", "-q", path])
        assert res.returncode == 1, f"Template file must NOT be git-ignored: {path}"
    for path in must_ignore:
        res = run_cmd([GIT_BIN, "check-ignore", "-q", path])
        assert res.returncode == 0, f"Runtime/secret file MUST be git-ignored: {path}"


# ==============================================================================
# F02 — ADK 2.15.x Behavioral & Regression Boundaries (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t2_f02_01_root_input_schema_raises_validation_error_on_bad_input() -> None:
    """T2_F02_01: Root LlmAgent with Pydantic input_schema raises ValidationError on plain string or malformed JSON."""
    snippet = """
    import asyncio, json
    from pydantic import BaseModel, ValidationError
    from google.adk.agents import LlmAgent
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    class QueryInput(BaseModel):
        category: str
        limit: int

    async def probe(raw_text: str) -> str:
        agent = LlmAgent(
            name="schema_agent",
            model="gemini-3.8-flash",
            instruction="Echo input.",
            input_schema=QueryInput,
        )
        runner = InMemoryRunner(agent=agent, app_name="e2e_input_schema")
        sess = await runner.session_service.create_session(app_name="e2e_input_schema", user_id="u1")
        try:
            async for _ in runner.run_async(
                user_id="u1",
                session_id=sess.id,
                new_message=types.Content(role="user", parts=[types.Part(text=raw_text)]),
            ):
                pass
            return "NO_ERROR"
        except ValidationError:
            return "VALIDATION_ERROR"

    async def main():
        r1 = await probe("hello")
        r2 = await probe('{"bad": 1}')
        print(json.dumps({"plain": r1, "malformed": r2}))

    asyncio.run(main())
    """
    res = run_python_snippet("google-adk-basics", snippet)
    assert res.returncode == 0, f"input_schema probe crashed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data == {"plain": "VALIDATION_ERROR", "malformed": "VALIDATION_ERROR"}


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t2_f02_02_nested_agent_loader_rejects_digit_leading_and_dotted_names(tmp_path: Path) -> None:
    """T2_F02_02: NestedAgentLoader rejects digit-leading and dotted lesson folder names."""
    for rel in ("01_bad/01_1_lesson", "01_bad/01.1_lesson"):
        d = tmp_path / rel
        d.mkdir(parents=True)
        (d / "__init__.py").write_text("from . import agent\n", encoding="utf-8")
        (d / "agent.py").write_text(
            "from google.adk.agents import LlmAgent\n"
            "root_agent = LlmAgent(name='bad', model='gemini-3.8-flash', instruction='x')\n",
            encoding="utf-8",
        )
    snippet = f"""
    import json
    from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader

    loader = NestedAgentLoader({str(tmp_path)!r})
    outcomes = {{}}
    for name in ("01_bad/01_1_lesson", "01_bad/01.1_lesson"):
        try:
            loader.load_agent(name)
            outcomes[name] = "LOADED"
        except Exception as exc:
            outcomes[name] = type(exc).__name__
    print(json.dumps(outcomes))
    """
    res = run_python_snippet("google-adk-basics", snippet)
    assert res.returncode == 0, f"NestedAgentLoader negative probe failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["01_bad/01_1_lesson"] == "ValueError"
    assert data["01_bad/01.1_lesson"] == "ValueError"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t2_f02_03_model_armor_config_exposes_adk_215_fields() -> None:
    """T2_F02_03: ADK 2.15 ModelArmorConfig exposes all 6 documented configuration fields."""
    snippet = """
    import json
    from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin

    fields = sorted(ModelArmorConfig.model_fields.keys())
    print(json.dumps({"fields": fields, "plugin": ModelArmorPlugin.__name__}))
    """
    res = run_python_snippet("google-adk-advanced", snippet)
    assert res.returncode == 0, f"ModelArmorConfig inspection failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    for expected in (
        "prompt_template_name",
        "response_template_name",
        "tool_output_template_name",
        "tool_output_blocked_message",
        "deidentify_sensitive_data",
        "block_on_screening_failure",
    ):
        assert expected in data["fields"], f"ModelArmorConfig missing field {expected!r}: {data['fields']}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t2_f02_04_builtin_code_executor_zero_warnings_vs_sequential_agent_deprecated() -> None:
    """T2_F02_04: BuiltInCodeExecutor emits 0 DeprecationWarnings while SequentialAgent emits >= 1."""
    snippet = """
    import json, warnings
    from google.adk.agents import SequentialAgent
    from google.adk.code_executors import BuiltInCodeExecutor

    with warnings.catch_warnings(record=True) as w_exec:
        warnings.simplefilter("always", DeprecationWarning)
        BuiltInCodeExecutor()
    exec_depr = [str(w.message) for w in w_exec if issubclass(w.category, DeprecationWarning)]

    with warnings.catch_warnings(record=True) as w_seq:
        warnings.simplefilter("always", DeprecationWarning)
        SequentialAgent(name="legacy_seq", sub_agents=[])
    seq_depr = [str(w.message) for w in w_seq if issubclass(w.category, DeprecationWarning)]

    print(json.dumps({"exec_depr": len(exec_depr), "seq_depr": len(seq_depr)}))
    """
    res = run_python_snippet("google-adk-intermediate", snippet)
    assert res.returncode == 0, f"Deprecation boundary probe failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["exec_depr"] == 0, f"BuiltInCodeExecutor should emit 0 warnings, got {data}"
    assert data["seq_depr"] >= 1, f"SequentialAgent should emit >= 1 DeprecationWarning, got {data}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t2_f02_05_run_config_extra_forbid_and_event_is_final_response_callable() -> None:
    """T2_F02_05: RunConfig rejects unknown kwargs (extra='forbid') and Event.is_final_response is callable."""
    snippet = """
    import json
    from pydantic import ValidationError
    from google.adk.agents import RunConfig
    from google.adk.events import Event

    rejected = False
    try:
        RunConfig(nonexistent_param=123)
    except ValidationError:
        rejected = True

    print(json.dumps({
        "rejected": rejected,
        "callable": callable(Event.is_final_response),
    }))
    """
    res = run_python_snippet("google-adk-basics", snippet)
    assert res.returncode == 0, f"RunConfig/Event boundary probe failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["rejected"] is True
    assert data["callable"] is True


# ==============================================================================
# F03 — `adk_lab` Fail-Closed & Boundary Guards (6 Tests, phase0)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t2_f03_01_all_9_adk_lab_fakes_refuse_live_mode_without_offline() -> None:
    """T2_F03_01: All 9 GCP service fakes raise OfflineModeRequiredError refusing instantiation when ADK_OFFLINE is unset."""
    snippet = """
    import json
    from adk_lab import fakes
    from adk_lab.offline import OfflineModeRequiredError

    registry = getattr(fakes, "ALL_FAKE_CLASSES", None)
    if registry is None:
        names = [
            "FakeBigQueryClient", "FakeGcsClient", "FakeFirestoreClient",
            "FakeDlpClient", "FakeKnowledgeCatalogClient", "FakeModelArmorClient",
            "FakeSpannerClient", "FakePubSubClient", "FakeEventarcClient",
        ]
        registry = [(n, getattr(fakes, n)) for n in names]

    outcomes = {}
    for label, cls in registry:
        try:
            cls()
            outcomes[str(label)] = {"refused": False, "exc": None, "has_offline_msg": False}
        except OfflineModeRequiredError as exc:
            outcomes[str(label)] = {
                "refused": True,
                "exc": type(exc).__name__,
                "has_offline_msg": "offline" in str(exc).lower(),
            }
        except Exception as exc:
            outcomes[str(label)] = {
                "refused": False,
                "exc": type(exc).__name__,
                "has_offline_msg": False,
            }
    print(json.dumps({"count": len(registry), "outcomes": outcomes}))
    """
    res = run_python_snippet("google-adk-shared", snippet, strip_gcp_creds=True)
    assert res.returncode == 0, f"Fail-closed fakes probe crashed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["count"] == 9
    bad = {
        k: v
        for k, v in data["outcomes"].items()
        if not (v["refused"] and v["exc"] == "OfflineModeRequiredError" and v["has_offline_msg"])
    }
    assert bad == {}, f"Fakes did not fail closed with OfflineModeRequiredError: {bad}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t2_f03_02_preflight_cli_exits_code_2_without_creds_or_traceback() -> None:
    """T2_F03_02: python -m adk_lab.preflight exits with exact code 2 and clean guidance when creds are stripped."""
    res = run_in_workshop_venv("google-adk-shared", ["-m", "adk_lab.preflight"], strip_gcp_creds=True)
    assert res.returncode == 2, f"Expected exit code 2 from preflight without creds, got {res.returncode}:\n{res.combined_output}"
    assert "Traceback (most recent call last)" not in res.combined_output
    assert len(res.combined_output.strip()) > 10


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t2_f03_03_pricing_staleness_boundary_89d_clean_vs_91d_warning(tmp_path: Path) -> None:
    """T2_F03_03: adk_lab.usage 90-day staleness boundary emits 0 warnings at 89d and warns at 91d."""
    today = dt.date.today()
    d89 = (today - dt.timedelta(days=89)).isoformat()
    d91 = (today - dt.timedelta(days=91)).isoformat()
    url_a = "https://cloud.google.com/vertex-ai/generative-ai/pricing#fresh"
    url_b = "https://cloud.google.com/vertex-ai/generative-ai/pricing#stale"

    p_fresh = tmp_path / "pricing_fresh.json"
    p_stale = tmp_path / "pricing_stale.json"
    base_model = {
        "input_per_1m_usd": 0.30,
        "output_per_1m_usd": 2.50,
        "cached_input_discount": 0.90,
        "pt_cached_burndown_ratio": 0.1,
    }
    p_fresh.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "agent_platform": {},
                "models": {"gemini-3.8-flash": {**base_model, "retrieved_date": d89, "source_url": url_a}},
            }
        ),
        encoding="utf-8",
    )
    p_stale.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "agent_platform": {},
                "models": {"gemini-3.8-flash": {**base_model, "retrieved_date": d91, "source_url": url_b}},
            }
        ),
        encoding="utf-8",
    )

    snippet = f"""
    import json, warnings
    from pathlib import Path
    from adk_lab import usage

    fresh_data = usage.load_pricing(Path({str(p_fresh)!r}))
    stale_data = usage.load_pricing(Path({str(p_stale)!r}))

    with warnings.catch_warnings(record=True) as w_fresh:
        warnings.simplefilter("always")
        rep_fresh = usage.estimate_usage_cost(
            "gemini-3.8-flash", prompt_tokens=1000, candidate_tokens=500, pricing_data=fresh_data
        )
    with warnings.catch_warnings(record=True) as w_stale:
        warnings.simplefilter("always")
        rep_stale = usage.estimate_usage_cost(
            "gemini-3.8-flash", prompt_tokens=1000, candidate_tokens=500, pricing_data=stale_data
        )

    print(json.dumps({{
        "fresh_warns": list(rep_fresh.stale_warnings) + [str(w.message) for w in w_fresh],
        "stale_warns": list(rep_stale.stale_warnings) + [str(w.message) for w in w_stale],
    }}))
    """
    res = run_python_snippet("google-adk-shared", snippet)
    assert res.returncode == 0, f"Staleness BVA probe failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["fresh_warns"] == [], f"89-day entry should emit 0 staleness warnings: {data['fresh_warns']}"
    assert data["stale_warns"], "91-day entry MUST emit staleness warning"
    joined = " ".join(data["stale_warns"])
    assert d91 in joined and url_b in joined, f"Stale warning must cite date and source URL: {joined}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t2_f03_04_pricing_json_urls_dates_compute_rates_and_pt_burndown_ratios() -> None:
    """T2_F03_04: adk_lab/pricing.json entries have valid https URLs, dates, platform rates, and PT burndown ratios."""
    pricing_path = SHARED_WORKSHOP_DIR / "adk_lab" / "pricing.json"
    assert pricing_path.is_file(), f"Missing {pricing_path}"
    data = json.loads(pricing_path.read_text(encoding="utf-8"))

    models = data.get("models", {})
    assert isinstance(models, dict) and "gemini-3.8-flash" in models and "gemini-4-argon" in models
    for name, entry in models.items():
        if not isinstance(entry, dict):
            continue
        url = str(entry.get("source_url") or data.get("source_url") or "")
        rdate = str(entry.get("retrieved_date") or data.get("retrieved_date") or "")
        assert url.startswith("https://"), f"pricing.json model {name} missing https:// source_url"
        dt.date.fromisoformat(rdate)

    assert pytest.approx(models["gemini-3.8-flash"]["pt_cached_burndown_ratio"]) == 0.1
    assert pytest.approx(models["gemini-4-argon"]["pt_cached_burndown_ratio"]) == 0.05

    plat = data.get("agent_platform", {})
    assert pytest.approx(plat["compute_vcpu_hour_usd"]) == 0.085
    assert pytest.approx(plat["memory_gib_hour_usd"]) == 0.009
    assert pytest.approx(plat["storage_gib_month_usd"]) == 0.30


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t2_f03_05_sanitizer_masks_project_number_sa_token_and_home_path() -> None:
    """T2_F03_05: adk_lab.sanitizer masks project ID, 12-digit number, SA email, bearer token, and home path."""
    snippet = """
    import json
    from adk_lab import sanitizer

    raw = (
        "project=demo-proj-98765 "
        "path=projects/123456789012/locations/us-central1 "
        "sa=bot@demo-proj-98765.iam.gserviceaccount.com "
        + "token="
        + "ya29"
        + ".secret_tok_abc123 "
        + "file=/home/alice/secret/file.py"
    )
    cleaned = sanitizer.sanitize_text(raw, project_id="demo-proj-98765")
    print(json.dumps({"cleaned": cleaned}))
    """
    res = run_python_snippet("google-adk-shared", snippet)
    assert res.returncode == 0, f"Sanitizer probe failed:\n{res.combined_output}"
    cleaned = json.loads(res.stdout.strip().splitlines()[-1])["cleaned"]
    for raw_secret in (
        "demo-proj-98765",
        "123456789012",
        "bot@demo-proj-98765.iam.gserviceaccount.com",
        "ya29" + ".secret_tok_abc123",
        "/home/alice/",
    ):
        assert raw_secret not in cleaned, f"Raw sensitive value {raw_secret!r} leaked in: {cleaned}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t2_f03_06_demo_harness_fails_nonzero_on_unmet_expectation(tmp_path: Path) -> None:
    """T2_F03_06: adk_lab.demo enforces offline_script.json expectations and exits non-zero when unmet."""
    script_file = tmp_path / "offline_script.json"
    script_file.write_text(
        json.dumps(
            {
                "turns": [{"text": "[offline] Hello from scripted model"}],
                "expect": {
                    "final_contains": ["NONEXISTENT_TOKEN_XYZ"],
                    "must_contain": ["NONEXISTENT_TOKEN_XYZ"],
                },
            }
        ),
        encoding="utf-8",
    )
    snippet = f"""
    import inspect, sys
    from pathlib import Path
    from google.adk.agents import LlmAgent
    from adk_lab import demo

    def build_fn(cfg, offline=True):
        return LlmAgent(name="e2e_demo", model="gemini-3.8-flash", instruction="Say hi.")

    # Prefer calling run_lesson_demo via its public signature
    sig = inspect.signature(demo.run_lesson_demo)
    kwargs = {{}}
    for name in sig.parameters:
        if name in ("lesson_dir", "script_dir"):
            kwargs[name] = Path({str(tmp_path)!r})
        elif name == "script_path":
            kwargs[name] = Path({str(script_file)!r})
        elif name in ("build_fn", "builder"):
            kwargs[name] = build_fn
        elif name == "prompts":
            kwargs[name] = ["hello"]
        elif name == "prompt":
            kwargs[name] = "hello"
        elif name == "argv":
            kwargs[name] = ["--offline"]
        elif name == "lesson_name":
            kwargs[name] = "e2e_probe"
        elif name == "title":
            kwargs[name] = "E2E Probe"

    try:
        rc = demo.run_lesson_demo(**kwargs)
        sys.exit(int(rc) if isinstance(rc, int) else 0)
    except SystemExit as exc:
        sys.exit(int(exc.code) if isinstance(exc.code, int) else 1)
    except AssertionError:
        sys.exit(1)
    """
    res = run_python_snippet("google-adk-shared", snippet, cwd=tmp_path, env={"ADK_OFFLINE": "1"})
    assert res.returncode == 1, (
        f"Expected exit code 1 on unmet expectation NONEXISTENT_TOKEN_XYZ, got {res.returncode}:\n{res.combined_output}"
    )
    assert "NONEXISTENT_TOKEN_XYZ" in res.combined_output, (
        f"Expected unmet token 'NONEXISTENT_TOKEN_XYZ' in adk_lab.demo output:\n{res.combined_output}"
    )
    assert "Traceback (most recent call last)" not in res.combined_output, (
        f"Unexpected Python traceback in adk_lab.demo failure output:\n{res.combined_output}"
    )


# ==============================================================================
# F04 — Terraform & `infra/` Security & Dry-Run Boundaries (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t2_f04_01_terraform_zero_service_account_keys_across_all_roots() -> None:
    """T2_F04_01: Zero google_service_account_key resources exist in shared base or 4 workshop infra/ roots."""
    dirs = (
        SHARED_WORKSHOP_DIR / "infra" / "modules" / "base",
        *(workshop_dir(slug) / "infra" for slug in ADK_WORKSHOPS),
    )
    hits: list[str] = []
    for d in dirs:
        for tf in sorted(d.glob("*.tf")):
            if 'resource "google_service_account_key"' in tf.read_text(encoding="utf-8"):
                hits.append(tf.relative_to(REPO_ROOT).as_posix())
    assert hits == [], f"Forbidden google_service_account_key found in Terraform: {hits}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t2_f04_02_terraform_all_gcs_buckets_enforce_ubla_pap_and_lifecycle() -> None:
    """T2_F04_02: Every google_storage_bucket block sets UBLA=true, PAP=enforced, and a lifecycle_rule."""
    dirs = (
        SHARED_WORKSHOP_DIR / "infra" / "modules" / "base",
        *(workshop_dir(slug) / "infra" for slug in ADK_WORKSHOPS),
    )
    bucket_count = 0
    errors: list[str] = []
    block_re = re.compile(r'resource\s+"google_storage_bucket"\s+"([^"]+)"\s*\{', re.MULTILINE)
    for d in dirs:
        for tf in sorted(d.glob("*.tf")):
            text = tf.read_text(encoding="utf-8")
            for match in block_re.finditer(text):
                bucket_count += 1
                start = match.end()
                depth = 1
                idx = start
                while idx < len(text) and depth > 0:
                    if text[idx] == "{":
                        depth += 1
                    elif text[idx] == "}":
                        depth -= 1
                    idx += 1
                body = text[start:idx]
                label = f"{tf.relative_to(REPO_ROOT)}:{match.group(1)}"
                if not re.search(r"uniform_bucket_level_access\s*=\s*true", body):
                    errors.append(f"{label}: missing uniform_bucket_level_access = true")
                if not re.search(r'public_access_prevention\s*=\s*"enforced"', body):
                    errors.append(f"{label}: missing public_access_prevention = 'enforced'")
                if "lifecycle_rule" not in body or "age" not in body:
                    errors.append(f"{label}: missing bounded lifecycle_rule age")
    assert bucket_count >= 1, "Expected >= 1 google_storage_bucket resource across ADK Terraform"
    assert errors == [], f"GCS bucket security violations: {errors}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t2_f04_03_tfvars_examples_clean_and_optional_cost_toggles_default_false() -> None:
    """T2_F04_03: terraform.tfvars.example files have 0 real IDs and high-cost optional toggles default to false."""
    proj_num_re = re.compile(r"\b\d{12}\b")
    opt_var_re = re.compile(
        r'variable\s+"(enable_(?:budget_alert|cloud_sql|spanner|gke_autopilot|gke)[a-z0-9_]*)"\s*\{([^}]*)\}',
        re.DOTALL,
    )
    for slug in ADK_WORKSHOPS:
        infra_dir = workshop_dir(slug) / "infra"
        tfvars = (infra_dir / "terraform.tfvars.example").read_text(encoding="utf-8")
        assert BANNED_NEEDLES["argolis_prj"] not in tfvars
        assert BANNED_NEEDLES["personal_prj"] not in tfvars
        assert not proj_num_re.search(tfvars), f"{slug}/infra/terraform.tfvars.example contains 12-digit number"

        vars_tf = (infra_dir / "variables.tf").read_text(encoding="utf-8")
        for match in opt_var_re.finditer(vars_tf):
            vname, vbody = match.group(1), match.group(2)
            assert re.search(r"default\s*=\s*false\b", vbody), (
                f"{slug}/infra/variables.tf optional toggle {vname} must default to false"
            )


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t2_f04_04_bootstrap_without_dry_run_and_creds_exits_nonzero() -> None:
    """T2_F04_04: bootstrap.py live apply (without --dry-run) and stripped creds exits non-zero cleanly."""
    script = workshop_dir("google-adk-basics") / "infra" / "bootstrap.py"
    help_res = run_cmd([str(TOOLS_PYTHON), str(script), "--help"])
    live_args = [str(TOOLS_PYTHON), str(script)]
    if "--apply" in help_res.stdout:
        live_args.append("--apply")
    res = run_cmd(
        live_args,
        cwd=workshop_dir("google-adk-basics"),
        env=clean_env(strip_gcp_creds=True),
    )
    assert res.returncode != 0, (
        "bootstrap.py live execution without --dry-run and without credentials must fail closed (non-zero exit)"
    )
    assert "Traceback (most recent call last)" not in res.combined_output


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t2_f04_05_teardown_dry_run_is_byte_for_byte_read_only_on_ledger(tmp_path: Path) -> None:
    """T2_F04_05: teardown.py --dry-run lists pending entries and leaves ledger file SHA-256 unchanged."""
    ledger_file = tmp_path / "populated_ledger.json"
    payload = {
        "resources": [
            {
                "kind": "gcs_prefix",
                "resource_id": "gs://demo-bucket/e2e-prefix-1",
                "owner_tag": "google-adk-basics",
                "status": "ACTIVE",
            },
            {
                "kind": "bq_table",
                "resource_id": "adk_workshop.e2e_scratch_2",
                "owner_tag": "google-adk-basics",
                "status": "ACTIVE",
            },
        ]
    }
    ledger_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    before_sha = hashlib.sha256(ledger_file.read_bytes()).hexdigest()

    script = workshop_dir("google-adk-basics") / "infra" / "teardown.py"
    res = run_cmd(
        [str(TOOLS_PYTHON), str(script), "--dry-run"],
        cwd=workshop_dir("google-adk-basics"),
        env=clean_env(extra={"ADK_LAB_LEDGER_PATH": str(ledger_file)}, strip_gcp_creds=True),
    )
    after_sha = hashlib.sha256(ledger_file.read_bytes()).hexdigest()
    assert res.returncode == 0, f"teardown.py --dry-run failed:\n{res.combined_output}"
    payload_out = parse_teardown_dry_run_json(res.stdout)
    assert payload_out.get("dry_run") is True
    assert payload_out["remaining_active"] == 2, f"Expected remaining_active == 2: {payload_out}"
    assert payload_out["skipped"] == [], f"Canonical kinds must not be skipped: {payload_out}"
    assert payload_out["errors"] == [], f"Unexpected teardown errors: {payload_out}"
    deleted_blob = json.dumps(payload_out["deleted"])
    assert "e2e-prefix-1" in deleted_blob and "e2e_scratch_2" in deleted_blob, payload_out
    assert before_sha == after_sha, "teardown.py --dry-run modified the ledger file!"


# ==============================================================================
# F05 — Verification Gates & Tooling Negative Fixtures (6 Tests, phase0)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t2_f05_01_check_retired_models_rejects_display_names_case_insensitively(tmp_path: Path) -> None:
    """T2_F05_01: tools/check_retired_models.py --include-display-names rejects retired Gemini display names case-insensitively."""
    md_file = tmp_path / "retired_upper.md"
    md_file.write_text(f"Uses {BANNED_NEEDLES['retired_display_25']} model.\n", encoding="utf-8")
    sql_file = tmp_path / "retired_lower.sql"
    sql_file.write_text(f"-- legacy {BANNED_NEEDLES['retired_display_20'].lower()} query\nSELECT 1;\n", encoding="utf-8")

    for target in (md_file, sql_file):
        res = run_cmd(
            [
                str(TOOLS_PYTHON),
                str(REPO_ROOT / "tools" / "check_retired_models.py"),
                "--include-display-names",
                str(target),
            ]
        )
        assert res.returncode != 0, f"check_retired_models.py failed to reject {target.name}:\n{res.combined_output}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t2_f05_02_adk_gates_reject_missing_copyright_and_digit_leading_folder(tmp_path: Path) -> None:
    """T2_F05_02: ADK gold-standard gates fail with explicit diagnostics for missing copyright and 01_1_bad_name."""
    ws = tmp_path / "google-adk-basics"
    bad_dir = ws / "m01_demo" / "01_1_bad_name"
    bad_dir.mkdir(parents=True)
    bad_py = bad_dir / "agent.py"
    bad_py.write_text("x = 1\n", encoding="utf-8")

    errs = probe_adk_gold_standard("google-adk-basics", ws, [bad_py], run_agent_loader=False)
    assert any("01_1_bad_name" in e for e in errs), (
        f"Expected digit-leading folder error, got: {errs}"
    )
    assert any(
        "agent.py" in e and ("copyright" in e.lower() or "eri santos" in e.lower())
        for e in errs
    ), f"Expected missing copyright error on agent.py, got: {errs}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t2_f05_03_adk_ast_anti_fake_lint_rejects_4_bad_patterns_allows_call(tmp_path: Path) -> None:
    """T2_F05_03: ADK AST anti-fake lint rejects 4 bad patterns and allows called event.is_final_response()."""
    ws = tmp_path / "google-adk-basics"
    ldir = ws / "m01_demo" / "l01_1_probe"
    ldir.mkdir(parents=True)
    header = f"# {ERI_COPYRIGHT_SUBSTRING}\n# SPDX-License-Identifier: Apache-2.0\n\n"

    bad_cases = (
        ("has_api_key", f"{'has_api_' + 'key'} = True\n"),
        ("sim_except", "try:\n    run()\nexcept Exception:\n    print('Simulated response')\n"),
        ("sys_path", "import sys\nsys.path.insert(0, '..')\n"),
        ("uncalled_final", "def f(event):\n    if event.is_final_response:\n        return 1\n"),
    )
    paths: list[Path] = []
    for label, src in bad_cases:
        p = ldir / f"{label}.py"
        p.write_text(header + src, encoding="utf-8")
        paths.append(p)

    good_py = ldir / "good.py"
    good_py.write_text(
        header + "def f(event):\n    if event.is_final_response():\n        return 1\n",
        encoding="utf-8",
    )
    paths.append(good_py)

    errs = probe_adk_gold_standard("google-adk-basics", ws, paths, run_agent_loader=False)
    for label, _ in bad_cases:
        assert any(f"{label}.py" in e for e in errs), (
            f"AST anti-fake lint failed to reject {label}.py; errs={errs}"
        )
    good_errs = [e for e in errs if "good.py" in e]
    assert good_errs == [], f"Valid good.py was unexpectedly flagged: {good_errs}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t2_f05_04_adk_citation_guard_flags_prose_allows_code_and_spark_untouched(tmp_path: Path) -> None:
    """T2_F05_04: ADK citation guard rejects prose [1328], allows fenced code [1328], and leaves apache-spark-ml green."""
    ws = tmp_path / "google-adk-basics"
    ws.mkdir(parents=True)
    bad_md = ws / "bad.md"
    bad_md.write_text("According to the docs [1328], ADK uses runners.\n", encoding="utf-8")
    good_md = ws / "good.md"
    good_md.write_text("Example:\n```python\nx = [1328]\n```\n", encoding="utf-8")

    errs = probe_adk_gold_standard("google-adk-basics", ws, [bad_md, good_md], run_agent_loader=False)
    assert any("bad.md" in e and "[1328]" in e for e in errs), f"Prose [1328] must fail; errs={errs}"
    good_errs = [e for e in errs if "good.md" in e]
    assert good_errs == [], f"Code fence [1328] in good.md must pass; errs={good_errs}"

    spark_res = run_verify_workshop("apache-spark-ml", "--skip-scripts", "--strict-docs")
    assert spark_res.returncode == 0, f"apache-spark-ml regressed:\n{spark_res.combined_output}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t2_f05_05_adk_web_safety_gate_rejects_native_dialogs_and_zero_host(tmp_path: Path) -> None:
    """T2_F05_05: ADK web safety gate rejects alert/confirm/prompt calls and 0.0.0.0 host bind."""
    ws = tmp_path / "google-adk-advanced"
    studio = ws / "studio"
    tests_dir = ws / "tests"
    studio.mkdir(parents=True)
    tests_dir.mkdir(parents=True)
    header = f"# {ERI_COPYRIGHT_SUBSTRING}\n# SPDX-License-Identifier: Apache-2.0\n\n"
    (tests_dir / "test_studio.py").write_text(header + "# test\n", encoding="utf-8")

    (studio / "app.py").write_text(
        header + f'import uvicorn\nuvicorn.run("app:app", host="{_WILDCARD_HOST}", port=8086)\n',
        encoding="utf-8",
    )
    js_bad = (
        f"function f() {{ {'ale' + 'rt'}(\"x\"); {'conf' + 'irm'}(\"y\"); {'pro' + 'mpt'}(\"z\"); }}\n"
    )
    (studio / "index.js").write_text(js_bad, encoding="utf-8")

    errs = probe_adk_gold_standard(
        "google-adk-advanced",
        ws,
        [studio / "app.py", studio / "index.js"],
        run_agent_loader=False,
    )
    studio_errs = [e for e in errs if str(studio) in e]
    joined = "\n".join(studio_errs).lower()
    assert len(studio_errs) >= 2, f"Expected dialog and wildcard-host violations in studio/, got: {studio_errs}"
    assert _WILDCARD_HOST in joined or "host" in joined
    assert "dialog" in joined or ("ale" + "rt") in joined


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t2_f05_06_check_adk_snippets_and_lesson_diff_reject_drifted_fixtures(tmp_path: Path) -> None:
    """T2_F05_06: tools/check_adk_snippets.py and tools/adk_lesson_diff.py exit 1 with diagnostics on drifted temp lessons."""
    ws = tmp_path / "google-adk-sample"
    l1 = ws / "m01_demo" / "l01_1_first"
    l2 = ws / "m01_demo" / "l01_2_second"
    l1.mkdir(parents=True)
    l2.mkdir(parents=True)

    (l1 / "agent.py").write_text("root_agent = 'v1'\n", encoding="utf-8")
    (l2 / "agent.py").write_text("root_agent = 'v2'\n", encoding="utf-8")
    (l1 / "README.md").write_text(
        "# L1\n\n## What Changed\n\n```diff\n+root_agent = 'v1'\n```\n",
        encoding="utf-8",
    )
    (l2 / "README.md").write_text(
        "# L2\n\n"
        "## What Changed\n\n"
        "<!-- adk-lesson-diff:start -->\n"
        "```diff\n"
        "-stale_line = 1\n"
        "+stale_line = 2\n"
        "```\n"
        "<!-- adk-lesson-diff:end -->\n\n"
        "## Code Walkthrough\n\n"
        "```python\n"
        "def old_missing_fn():\n"
        "    return 1\n"
        "```\n",
        encoding="utf-8",
    )

    snip_res = run_cmd([str(TOOLS_PYTHON), str(REPO_ROOT / "tools" / "check_adk_snippets.py"), str(l2)])
    assert snip_res.returncode == 1, (
        f"check_adk_snippets.py expected rc=1 on missing symbol, got {snip_res.returncode}:\n{snip_res.combined_output}"
    )
    assert "old_missing_fn" in snip_res.combined_output, (
        f"check_adk_snippets.py output missing 'old_missing_fn':\n{snip_res.combined_output}"
    )
    assert "Traceback (most recent call last)" not in snip_res.combined_output

    diff_res = run_cmd(
        [str(TOOLS_PYTHON), str(REPO_ROOT / "tools" / "adk_lesson_diff.py"), "--workshop", str(ws), "--check"]
    )
    assert diff_res.returncode == 1, (
        f"adk_lesson_diff.py --check expected rc=1 on drifted What Changed, got {diff_res.returncode}:\n"
        f"{diff_res.combined_output}"
    )
    diff_low = diff_res.combined_output.lower()
    assert "out of sync" in diff_low or "what changed" in diff_low, (
        f"adk_lesson_diff.py output missing drift diagnostic:\n{diff_res.combined_output}"
    )
    assert "Traceback (most recent call last)" not in diff_res.combined_output


# ==============================================================================
# F06 — Authoring Profile & Public Doc Manifest Boundaries (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t2_f06_01_doc_url_manifests_reject_insecure_internal_or_whitespace_urls() -> None:
    """T2_F06_01: All 4 data/adk_docs_urls.json contain zero http://, file://, .corp, .goog, localhost, or whitespace URLs."""
    for slug in ADK_WORKSHOPS:
        path = workshop_dir(slug) / "data" / "adk_docs_urls.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        urls = data["urls"] if isinstance(data, dict) else data
        assert urls
        for url in urls:
            assert isinstance(url, str) and url and url == url.strip(), f"Empty/whitespace URL in {slug}: {url!r}"
            low = url.lower()
            assert not low.startswith(("http://", "file://")), f"Insecure URL in {slug}: {url!r}"
            host = (urllib.parse.urlsplit(url).hostname or "").lower()
            assert host and "." in host, f"Invalid host in {slug}: {url!r}"
            assert not host.endswith(".goog"), f"Internal .goog host in {slug}: {url!r}"
            assert not host.endswith(".corp") and ".corp." not in host, f"Internal .corp host in {slug}: {url!r}"
            assert host not in {"localhost", "127.0.0.1"}, f"Loopback host in {slug}: {url!r}"


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t2_f06_02_doc_url_manifests_align_domains_and_exclude_private_paths() -> None:
    """T2_F06_02: All 4 manifests include adk.dev, align topic domains for advanced/agentcli, and omit private paths."""
    for slug in ADK_WORKSHOPS:
        raw = (workshop_dir(slug) / "data" / "adk_docs_urls.json").read_text(encoding="utf-8")
        data = json.loads(raw)
        urls = data["urls"] if isinstance(data, dict) else data
        joined = "\n".join(urls).lower()
        assert "adk.dev" in joined, f"{slug} manifest must include adk.dev URLs"
        assert "notebook_id" not in raw and "wget_command" not in raw
        if slug == "google-adk-advanced":
            assert "model-armor" in joined or "model_armor" in joined or "agent-registry" in joined or "safety" in joined
        if slug == "google-adk-agentcli":
            assert any(k in joined for k in ("evaluat", "observ", "deploy", "trace"))


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t2_f06_03_scaffolder_adk_profile_rejects_invalid_module_and_slug_escape(tmp_path: Path) -> None:
    """T2_F06_03: scaffold_workshop.py --profile adk rejects digit-leading module IDs and path-escape slugs."""
    scaffolder = resolve_harness_path(
        "skills", "repo-workshop-creator", "scripts", "scaffold_workshop.py", skip_if_missing=True
    )
    bad_mod = run_cmd(
        [
            str(TOOLS_PYTHON),
            str(scaffolder),
            "--profile",
            "adk",
            "--slug",
            "google-adk-bad-mod",
            "--title",
            "Bad Mod",
            "--modules",
            "01_bad:Bad Module",
            "--output-root",
            str(tmp_path),
        ],
        env=clean_env(),
    )
    assert bad_mod.returncode != 0, "Scaffolder --profile adk must reject digit-leading module 01_bad"

    bad_slug = run_cmd(
        [
            str(TOOLS_PYTHON),
            str(scaffolder),
            "--profile",
            "adk",
            "--slug",
            "../escape",
            "--title",
            "Escape",
            "--output-root",
            str(tmp_path),
        ],
        env=clean_env(),
    )
    assert bad_slug.returncode != 0, "Scaffolder --profile adk must reject traversal slug ../escape"
    assert not (tmp_path.parent / "escape").exists()


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t2_f06_04_scaffolder_rejects_unknown_profile_with_clear_error(tmp_path: Path) -> None:
    """T2_F06_04: scaffold_workshop.py exits non-zero listing valid profiles when given --profile invalid_profile."""
    scaffolder = resolve_harness_path(
        "skills", "repo-workshop-creator", "scripts", "scaffold_workshop.py", skip_if_missing=True
    )
    res = run_cmd(
        [
            str(TOOLS_PYTHON),
            str(scaffolder),
            "--profile",
            "invalid_profile",
            "--slug",
            "google-adk-x",
            "--title",
            "X",
            "--output-root",
            str(tmp_path),
        ],
        env=clean_env(),
    )
    assert res.returncode != 0
    assert "adk" in res.combined_output and "standard" in res.combined_output


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t2_f06_05_url_manifest_coverage_gate_fails_on_unlinked_sentinel_url(tmp_path: Path) -> None:
    """T2_F06_05: Public ADK gold-standard gate flags unlinked sentinel URL and clears once restored."""
    ws = tmp_path / "google-adk-basics"
    (ws / "data").mkdir(parents=True)
    (ws / "references").mkdir(parents=True)
    sentinel = "https://adk.dev/unlinked-e2e-sentinel/"
    (ws / "data" / "adk_docs_urls.json").write_text(
        json.dumps({"urls": ["https://adk.dev/", sentinel]}),
        encoding="utf-8",
    )
    ref_rm = ws / "references" / "README.md"
    ref_rm.write_text("# References\n\n- [ADK](https://adk.dev/)\n", encoding="utf-8")

    errs_missing = probe_adk_gold_standard(
        "google-adk-basics",
        ws,
        [ref_rm],
        run_agent_loader=False,
    )
    assert any(sentinel in e for e in errs_missing), (
        f"Public check_adk_gold_standard failed to flag unlinked sentinel URL {sentinel}: {errs_missing}"
    )

    ref_rm.write_text(
        f"# References\n\n- [ADK](https://adk.dev/)\n- [Sentinel]({sentinel})\n",
        encoding="utf-8",
    )
    errs_restored = probe_adk_gold_standard(
        "google-adk-basics",
        ws,
        [ref_rm],
        run_agent_loader=False,
    )
    assert not any(sentinel in e for e in errs_restored), (
        f"Restored sentinel URL still flagged by check_adk_gold_standard: {errs_restored}"
    )


# ==============================================================================
# F07 — Basics Curriculum Boundaries & Anti-Bug Regression Checks (5 Tests, phase1)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t2_f07_01_basics_l02_2_demonstrates_validation_error_and_correct_doc() -> None:
    """T2_F07_01: Basics l02_2 runs offline showing ValidationError and README never claims AgentTool-only enforcement."""
    ldir = workshop_dir("google-adk-basics") / "m02_structured_contracts/l02_2_input_schema_validation"
    for script in ("demo.py", "solution.py"):
        res = run_in_workshop_venv("google-adk-basics", [str(ldir / script), "--offline"], cwd=ldir)
        assert res.returncode == 0, f"l02_2/{script} --offline failed:\n{res.combined_output}"
        assert "validationerror" in res.combined_output.lower()
    readme = (ldir / "README.md").read_text(encoding="utf-8").lower()
    assert "enforced only via agenttool" not in readme
    assert "only enforced when" not in readme


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t2_f07_02_basics_ast_anti_bug_and_agent_py_line_budgets() -> None:
    """T2_F07_02: Basics lessons have 0 wttr.in, 0 AST anti-fake/is_final_response bugs, and pass agent.py budgets."""
    wdir = workshop_dir("google-adk-basics")
    issues: list[str] = []
    for rel in TARGET_LESSONS["google-adk-basics"]:
        for py_file in sorted((wdir / rel).glob("*.py")):
            txt = py_file.read_text(encoding="utf-8")
            if "wttr.in" in txt:
                issues.append(f"{rel}/{py_file.name}: wttr.in reference remains")
            issues.extend(_scan_py_ast_anti_fake(py_file, check_sys_path=True))
    assert issues == [], f"Basics AST/anti-bug violations:\n" + "\n".join(issues)
    _assert_agent_py_budgets("google-adk-basics")


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t2_f07_03_basics_l01_1_live_mode_without_creds_exits_code_2() -> None:
    """T2_F07_03: Basics l01_1/demo.py in live mode without credentials fails fast with exit code 2."""
    demo_py = workshop_dir("google-adk-basics") / "m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py"
    res = run_in_workshop_venv("google-adk-basics", [str(demo_py)], cwd=demo_py.parent, strip_gcp_creds=True)
    assert res.returncode == 2, f"Expected exit code 2 on missing live creds, got {res.returncode}:\n{res.combined_output}"
    assert "[offline]" not in res.stdout.lower()


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t2_f07_04_basics_capstone_grader_fails_on_exercise_stub() -> None:
    """T2_F07_04: Basics capstone grade.py exits cleanly with code 1 on exercise.py, and exercise.py raises NotImplementedError."""
    cap_dir = workshop_dir("google-adk-basics") / CAPSTONE_LESSONS["google-adk-basics"]
    ex_py = cap_dir / "exercise.py"
    grade_res = run_in_workshop_venv(
        "google-adk-basics",
        [str(cap_dir / "grade.py"), "--offline", "--target", str(ex_py)],
        cwd=cap_dir,
    )
    _assert_grader_failed_cleanly(grade_res, "Basics capstone")

    ex_res = run_in_workshop_venv("google-adk-basics", [str(ex_py)], cwd=cap_dir, env={"ADK_OFFLINE": "1"})
    assert ex_res.returncode != 0 and "NotImplementedError" in ex_res.combined_output


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t2_f07_05_basics_all_18_legacy_stubs_readme_only_with_resolving_links() -> None:
    """T2_F07_05: All 18 basics legacy stub folders contain only README.md with resolving moved-to links."""
    _assert_legacy_stubs_only_readme("google-adk-basics")


# ==============================================================================
# F08 — Basics Hub, Math & Guardrail Boundaries (5 Tests, phase1)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t2_f08_01_basics_marp_decks_valid_frontmatter_and_min_10_slides() -> None:
    """T2_F08_01: All 3 basics slide decks have valid Marp frontmatter and >= 10 slides."""
    _assert_marp_slide_decks("google-adk-basics")


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t2_f08_02_basics_lesson_readmes_math_budget_and_zero_citations() -> None:
    """T2_F08_02: All 23 basics lesson READMEs satisfy math intuition budgets and have 0 raw citation markers."""
    _assert_lesson_math_and_citations("google-adk-basics")


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t2_f08_03_basics_env_example_span_capture_false_ga_models_neutral_project() -> None:
    """T2_F08_03: Basics .env.example sets span capture false, GA models only, and neutral project placeholder."""
    parsed = parse_env_example(workshop_dir("google-adk-basics") / ".env.example")
    assert parsed.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").lower() == "false"
    proj = parsed.get("GOOGLE_CLOUD_PROJECT", "").lower()
    assert proj in _NEUTRAL_PROJECTS, f"Basics .env.example project must be neutral placeholder, got {proj!r}"
    model_keys = [k for k in parsed if _is_model_id_env_key(k)]
    assert model_keys, "google-adk-basics/.env.example declares no model keys"
    for key in model_keys:
        val = parsed[key]
        assert val in _GA_MODEL_IDS, f"Non-GA model in google-adk-basics/.env.example: {key}={val!r}"


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t2_f08_04_basics_l03_2_bigquery_toolset_write_blocked_and_10mb_min_cap() -> None:
    """T2_F08_04: Basics l03_2 configures WriteMode.BLOCKED and maximum_bytes_billed >= 10_485_760."""
    ldir = workshop_dir("google-adk-basics") / "m03_tools_on_google_cloud/l03_2_bigquery_toolset"
    code = "\n".join((ldir / f).read_text(encoding="utf-8") for f in ("agent.py", "demo.py", "solution.py"))
    assert "WriteMode.BLOCKED" in code
    match = re.search(r"maximum_bytes_billed\s*=\s*([0-9_]+)", code)
    assert match, "l03_2 must explicitly set maximum_bytes_billed"
    cap = int(match.group(1).replace("_", ""))
    assert cap >= 10_485_760, f"BigQuery maximum_bytes_billed ({cap}) must be >= 10_485_760 (10 MB)"


@pytest.mark.tier2
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t2_f08_05_basics_root_readme_license_zero_tallies_zero_broken_links() -> None:
    """T2_F08_05: Basics root README.md has Eri Santos ## License, zero URL tallies, and zero broken relative links."""
    rm = workshop_dir("google-adk-basics") / "README.md"
    txt = rm.read_text(encoding="utf-8")
    assert "## License" in txt and ERI_COPYRIGHT_SUBSTRING in txt
    assert not _PROSE_TALLY_RE.search(txt)
    for lnk in extract_markdown_links(rm):
        if lnk.startswith(("http://", "https://", "#", "mailto:")):
            continue
        target = lnk.split("#", 1)[0].split("?", 1)[0]
        if target:
            assert (rm.parent / target).resolve().exists(), f"Broken link in basics README.md: {lnk!r}"


# ==============================================================================
# F09 — Intermediate Workflow, Deprecation & Guardrail Boundaries (5 Tests, phase2)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t2_f09_01_intermediate_deprecation_exclusivity_and_l90_3_exit_loop() -> None:
    """T2_F09_01: 0 deprecations in 22 non-appendix lessons, >= 1 in all 3 m90_* lessons, and l90_3 calls exit_loop."""
    report = cached_workshop_script_report("google-adk-intermediate")
    depr_by_lesson: dict[str, int] = {}
    for row in report["results"]:
        lname = Path(row["script"]).parent.name
        count = len(row.get("deprecation_warnings") or [])
        if count:
            depr_by_lesson[lname] = depr_by_lesson.get(lname, 0) + count
    assert set(depr_by_lesson.keys()) == set(DEPR_APPENDIX_LESSONS), (
        f"Expected deprecations strictly in {set(DEPR_APPENDIX_LESSONS)}, got {depr_by_lesson}"
    )
    l90_3_dir = workshop_dir("google-adk-intermediate") / "m90_appendix_legacy_agent_migration/l90_3_loop_agent"
    code = "\n".join(p.read_text(encoding="utf-8") for p in l90_3_dir.glob("*.py"))
    assert "exit_loop" in code


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t2_f09_02_intermediate_zero_nonexistent_or_deprecated_api_references() -> None:
    """T2_F09_02: Zero google.adk.workflows, Edge(parallel_worker=, request_task_, or event.tool_confirmation in intermediate."""
    forbidden = (
        "google.adk.workflows",
        "Edge(parallel_worker=",
        "request_task_",
        "event.tool_confirmation",
    )
    hits: list[str] = []
    for path in (*iter_adk_py_files("google-adk-intermediate"), *iter_adk_md_files("google-adk-intermediate")):
        txt = _read_text_safe(path) or ""
        for token in forbidden:
            if token in txt:
                hits.append(f"{path.relative_to(REPO_ROOT)} contains {token!r}")
    assert hits == [], f"Non-existent/deprecated API patterns found in intermediate: {hits[:10]}"


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t2_f09_03_intermediate_l02_1_parallel_workers_and_l03_3_workflow_as_tool() -> None:
    """T2_F09_03: l02_1 uses @node(parallel_worker=True, max_parallel_workers=...) and l03_3 wraps Workflow as a tool."""
    wdir = workshop_dir("google-adk-intermediate")
    l02_1_py = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (wdir / "m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers").glob("*.py")
    )
    assert "parallel_worker=True" in l02_1_py and "max_parallel_workers" in l02_1_py
    assert "ParallelWorker(" not in l02_1_py

    l03_3_py = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (wdir / "m03_multi_agent_delegation/l03_3_workflows_as_tools_and_decision_matrix").glob("*.py")
    )
    assert "Workflow" in l03_3_py
    assert not re.search(r"sub_agents\s*=\s*\[[^\]]*workflow", l03_3_py, re.IGNORECASE)


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t2_f09_04_intermediate_negative_grader_and_live_missing_creds_exit_2() -> None:
    """T2_F09_04: Intermediate capstone grader fails cleanly on exercise.py and l01_1/demo.py exits 2 without live creds."""
    wdir = workshop_dir("google-adk-intermediate")
    cap_dir = wdir / CAPSTONE_LESSONS["google-adk-intermediate"]
    grade_res = run_in_workshop_venv(
        "google-adk-intermediate",
        [str(cap_dir / "grade.py"), "--offline", "--target", str(cap_dir / "exercise.py")],
        cwd=cap_dir,
    )
    _assert_grader_failed_cleanly(grade_res, "Intermediate capstone")

    demo_py = wdir / "m01_workflow_graphs/l01_1_sequential_workflow/demo.py"
    live_res = run_in_workshop_venv("google-adk-intermediate", [str(demo_py)], cwd=demo_py.parent, strip_gcp_creds=True)
    assert live_res.returncode == 2, f"Expected exit code 2 without creds, got {live_res.returncode}"


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t2_f09_05_intermediate_15_legacy_stubs_and_25_agent_py_line_budgets() -> None:
    """T2_F09_05: All 15 intermediate stubs contain only README.md and all 25 agent.py satisfy line/purity budgets."""
    _assert_legacy_stubs_only_readme("google-adk-intermediate")
    _assert_agent_py_budgets("google-adk-intermediate")


# ==============================================================================
# F10 — Intermediate Infra & Hub Boundaries (5 Tests, phase2)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t2_f10_01_intermediate_infra_catalog_aspects_only_on_copied_tables() -> None:
    """T2_F10_01: Intermediate infra/ attaches Knowledge Catalog aspects only to adk_workshop copies, never bigquery-public-data."""
    infra_dir = workshop_dir("google-adk-intermediate") / "infra"
    combined = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(infra_dir.iterdir()) if p.suffix in {".tf", ".py"}
    )
    assert "adk_workshop" in combined
    assert not re.search(
        r"dataplex_entry[^\n]*bigquery-public-data|parent\s*=\s*\"[^\"]*bigquery-public-data",
        combined,
        re.IGNORECASE,
    )


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t2_f10_02_intermediate_guardrail_lessons_have_nonempty_expect_blocks() -> None:
    """T2_F10_02: Intermediate guardrail/resume lessons (l04_2, l04_5, l05_1, l05_2, l05_4) have non-empty expect blocks."""
    wdir = workshop_dir("google-adk-intermediate")
    rels = (
        "m04_callbacks_and_guardrails/l04_2_tool_guardrails",
        "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog",
        "m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume",
        "m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs",
        "m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc",
    )
    for rel in rels:
        script_json = wdir / rel / "offline_script.json"
        data = json.loads(script_json.read_text(encoding="utf-8"))
        expect = data.get("expect")
        assert isinstance(expect, dict) and len(expect) >= 1, (
            f"{rel}/offline_script.json must include a non-empty 'expect' block"
        )


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t2_f10_03_intermediate_25_lesson_readmes_math_budget_and_zero_citations() -> None:
    """T2_F10_03: All 25 intermediate lesson READMEs obey math budgets and have 0 citation markers."""
    _assert_lesson_math_and_citations("google-adk-intermediate")


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t2_f10_04_intermediate_env_example_and_root_readme_prereq_license() -> None:
    """T2_F10_04: Intermediate .env.example disables span capture with GA models; root README links basics and has License."""
    wdir = workshop_dir("google-adk-intermediate")
    parsed = parse_env_example(wdir / ".env.example")
    assert parsed.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").lower() == "false"
    model_keys = [k for k in parsed if _is_model_id_env_key(k)]
    assert model_keys, "google-adk-intermediate/.env.example declares no model keys"
    for k in model_keys:
        v = parsed[k]
        assert v in _GA_MODEL_IDS, f"Non-GA model in google-adk-intermediate/.env.example: {k}={v!r}"
    rm = (wdir / "README.md").read_text(encoding="utf-8")
    assert "google-adk-basics" in rm
    assert "## License" in rm and ERI_COPYRIGHT_SUBSTRING in rm


@pytest.mark.tier2
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t2_f10_05_intermediate_l04_3_cache_scope_disambiguation_and_marp_decks() -> None:
    """T2_F10_05: Intermediate l04_3 distinguishes local response cache from Vertex AI context caching; Marp decks valid."""
    rm = (
        workshop_dir("google-adk-intermediate")
        / "m04_callbacks_and_guardrails/l04_3_model_callbacks_and_response_cache/README.md"
    ).read_text(encoding="utf-8").lower()
    assert "response cache" in rm and "context cach" in rm
    _assert_marp_slide_decks("google-adk-intermediate")


# ==============================================================================
# F11 — Advanced Real-API, Preview & Safe-Default Boundaries (6 Tests, phase3)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t2_f11_01_advanced_zero_simulated_fallbacks_fake_cache_or_broken_uvicorn() -> None:
    """T2_F11_01: Advanced lessons have 0 simulated fallbacks, 0 fabricated 4096 cache tokens in l03_1, 0 broken uvicorn."""
    wdir = workshop_dir("google-adk-advanced")
    issues: list[str] = []
    for rel in TARGET_LESSONS["google-adk-advanced"]:
        for py_file in sorted((wdir / rel).glob("*.py")):
            issues.extend(_scan_py_ast_anti_fake(py_file, check_sys_path=True))
    assert issues == [], f"Advanced AST anti-fake violations:\n" + "\n".join(issues)

    l03_1 = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (wdir / "m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction").glob("*.py")
    )
    assert "4096" not in l03_1, "l03_1 must not fabricate 4096 cached tokens"

    l02_3 = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (wdir / "m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run").iterdir()
        if p.suffix in {".py", ".md"}
    )
    assert "uvicorn agent:a2a_app" not in l02_3


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t2_f11_02_advanced_preview_dry_runs_and_gateway_nlc_limits() -> None:
    """T2_F11_02: Advanced Preview lessons (l03_3, l03_4, l05_3) run cleanly offline and l05_3 documents NLC/ingress/egress limits."""
    wdir = workshop_dir("google-adk-advanced")
    for rel in PREVIEW_LESSONS["google-adk-advanced"]:
        ldir = wdir / rel
        res = run_in_workshop_venv("google-adk-advanced", [str(ldir / "demo.py"), "--offline"], cwd=ldir)
        assert res.returncode == 0, f"Preview lesson {rel}/demo.py failed:\n{res.combined_output}"

    raw_l05_3 = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((wdir / "m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress").iterdir())
        if p.suffix in {".py", ".md"}
    )
    # Strip copyright/license lines so '71a24b14' in the Eri Santos URL cannot satisfy digit checks.
    l05_3_clean = "\n".join(
        ln
        for ln in raw_l05_3.splitlines()
        if ERI_COPYRIGHT_SUBSTRING not in ln and "71a24b14" not in ln and "Eri Santos" not in ln
    )
    assert "NLC" in l05_3_clean and "CONTENT_AUTHZ" in l05_3_clean
    assert re.search(
        r"\b4\b[^\n]{0,40}egress|egress[^\n]{0,40}\b4\b",
        l05_3_clean,
        re.IGNORECASE,
    ), "l05_3 must document the 4-policy egress limit (not a stray digit '4')"
    assert re.search(
        r"\b1\b[^\n]{0,40}CONTENT_AUTHZ|CONTENT_AUTHZ[^\n]{0,40}\b1\b",
        l05_3_clean,
        re.IGNORECASE,
    ), "l05_3 must document the max-1 CONTENT_AUTHZ ingress limit"
    assert re.search(
        r"(?:not|never|no|reject\w*|instead\s+of|rather\s+than|only)[^\n]{0,50}\bCEL\b"
        r"|\bCEL\b[^\n]{0,50}(?:not|never|reject\w*|iam|uap|forbidden|unsupported)",
        l05_3_clean,
        re.IGNORECASE,
    ), "l05_3 must explicitly clarify that Semantic Governance uses NLC, not CEL"


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t2_f11_03_advanced_l05_4_model_armor_regional_gaps_and_no_floor_mutation() -> None:
    """T2_F11_03: l05_4 uses regional Model Armor endpoints, closes ByteDataItem + DLP tool-output gaps, labels DLP-first, no floor mutation."""
    ldir = workshop_dir("google-adk-advanced") / "m05_governance_and_security/l05_4_model_armor_defense_in_depth"
    txt = "\n".join(p.read_text(encoding="utf-8") for p in ldir.iterdir() if p.suffix in {".py", ".md"})
    assert "rep.googleapis.com" in txt and "modelarmor." in txt
    assert "ByteDataItem" in txt
    low_txt = txt.lower()
    assert "dlp" in low_txt and any(phrase in low_txt for phrase in _DLP_RULE_PHRASES), (
        "advanced l05_4 must explicitly label DLP-before-Model-Armor as a repo/workshop/blueprint rule"
    )
    py_only = "\n".join(p.read_text(encoding="utf-8") for p in ldir.glob("*.py"))
    assert "update_floor_setting(" not in py_only


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t2_f11_04_advanced_optional_spanner_off_live_smoke_passes_offline() -> None:
    """T2_F11_04: Optional Spanner l04_5 is absent from live_smoke.txt while passing demo.py --offline and AgentLoader."""
    smoke = (workshop_dir("google-adk-advanced") / "tests" / "live_smoke.txt").read_text(encoding="utf-8")
    assert "l04_5_spanner_operational_data_and_vector_search" not in smoke

    rel = "m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search"
    ldir = workshop_dir("google-adk-advanced") / rel
    res = run_in_workshop_venv("google-adk-advanced", [str(ldir / "demo.py"), "--offline"], cwd=ldir)
    assert res.returncode == 0, f"Spanner l04_5/demo.py --offline failed:\n{res.combined_output}"
    loaded = probe_agent_loader("google-adk-advanced", [rel], mode="nested")
    assert loaded[rel]["ok"] is True


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t2_f11_05_advanced_all_23_legacy_stubs_readme_only_with_cross_links() -> None:
    """T2_F11_05: All 23 advanced legacy stub folders contain only README.md with resolving local and cross-workshop links."""
    _assert_legacy_stubs_only_readme("google-adk-advanced", allow_deferred_phase4_deploy_link=True)
    deploy_stub = (
        workshop_dir("google-adk-advanced") / "deploy_00_fastapi_server" / "README.md"
    ).read_text(encoding="utf-8")
    assert "google-adk-agentcli" in deploy_stub and "l04_2_deploy_to_cloud_run_with_triggers" in deploy_stub, (
        "deploy_00_fastapi_server/README.md must point learners to google-adk-agentcli l04_2_deploy_to_cloud_run_with_triggers"
    )


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t2_f11_06_advanced_negative_grader_live_exit_2_and_26_agent_py_budgets() -> None:
    """T2_F11_06: Advanced capstone grader fails cleanly on exercise.py, live l01_1 exits 2 without creds, and all 26 agent.py pass budgets."""
    wdir = workshop_dir("google-adk-advanced")
    cap_dir = wdir / CAPSTONE_LESSONS["google-adk-advanced"]
    grade_res = run_in_workshop_venv(
        "google-adk-advanced",
        [str(cap_dir / "grade.py"), "--offline", "--target", str(cap_dir / "exercise.py")],
        cwd=cap_dir,
    )
    _assert_grader_failed_cleanly(grade_res, "Advanced capstone")

    demo_py = wdir / "m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/demo.py"
    live_res = run_in_workshop_venv("google-adk-advanced", [str(demo_py)], cwd=demo_py.parent, strip_gcp_creds=True)
    assert live_res.returncode == 2
    _assert_agent_py_budgets("google-adk-advanced")


# ==============================================================================
# F12 — Governance Studio Security & Error Boundaries (5 Tests, phase3)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t2_f12_01_studio_zero_native_browser_dialogs() -> None:
    """T2_F12_01: workshops/google-adk-advanced/studio/ contains zero native browser dialogs."""
    studio_dir = workshop_dir("google-adk-advanced") / "studio"
    hits: list[str] = []
    for path in find_non_venv_files(studio_dir, "*"):
        if path.suffix not in {".py", ".html", ".js", ".mjs", ".css"}:
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().startswith("//"):
                continue
            if _DIALOG_RE.search(line):
                hits.append(f"{path.relative_to(REPO_ROOT)}:{lineno}")
    assert hits == [], f"Native browser dialogs found in studio/: {hits}"


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t2_f12_02_studio_loopback_127_0_0_1_port_8086_zero_wildcard_bind() -> None:
    """T2_F12_02: Governance Studio Python server binds strictly to 127.0.0.1/localhost on port 8086 with zero wildcard host literals."""
    studio_dir = workshop_dir("google-adk-advanced") / "studio"
    py_files = find_non_venv_files(studio_dir, "*.py")
    assert py_files, "google-adk-advanced/studio/ must contain >= 1 Python file"
    py_combined = "\n".join(p.read_text(encoding="utf-8") for p in py_files)
    assert "127.0.0.1" in py_combined or "localhost" in py_combined, (
        "google-adk-advanced/studio Python server code must bind 127.0.0.1 or localhost (not only docs)"
    )
    assert "8086" in py_combined, "google-adk-advanced/studio Python server code must declare port 8086"
    all_combined = "\n".join(
        p.read_text(encoding="utf-8")
        for p in find_non_venv_files(studio_dir, "*")
        if p.suffix in {".py", ".md", ".sh"}
    )
    assert _WILDCARD_HOST not in all_combined, "studio/ must never bind to wildcard host"


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t2_f12_03_studio_unknown_route_returns_404_without_traceback() -> None:
    """T2_F12_03: Unknown Governance Studio route returns HTTP 404 with zero traceback or credential leak."""
    resp = probe_fastapi_app("google-adk-advanced", "studio", [("GET", "/nonexistent-e2e-probe", None)])[0]
    assert resp["status"] == 404
    assert "Traceback (most recent call last)" not in resp["text"]
    assert BANNED_NEEDLES["argolis_prj"] not in resp["text"]


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t2_f12_04_studio_no_healthz_route_and_100pct_eri_copyright() -> None:
    """T2_F12_04: Governance Studio does not register reserved /healthz and 100% of .py files have Eri Santos copyright."""
    openapi = probe_fastapi_app("google-adk-advanced", "studio", [("GET", "/openapi.json", None)])[0]
    assert openapi["status"] == 200
    assert _HEALTHZ_PATH not in (openapi["json"] or {}).get("paths", {})

    studio_dir = workshop_dir("google-adk-advanced") / "studio"
    py_files = find_non_venv_files(studio_dir, "*.py")
    assert py_files
    for py_file in py_files:
        head = "\n".join(py_file.read_text(encoding="utf-8").splitlines()[:25])
        assert ERI_COPYRIGHT_SUBSTRING in head, f"{py_file.relative_to(REPO_ROOT)} missing Eri Santos copyright"


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t2_f12_05_studio_malformed_input_returns_4xx_never_500() -> None:
    """T2_F12_05: Governance Studio returns 400/422 cleanly on malformed POST JSON and never 500 on malformed GET query."""
    _assert_fastapi_malformed_input_resilience("google-adk-advanced", "studio")


# ==============================================================================
# F13 — Advanced Infra, Manifest & Hub Boundaries (5 Tests, phase3)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t2_f13_01_advanced_live_smoke_r5_safe_defaults_and_required_coverage() -> None:
    """T2_F13_01: Advanced live_smoke.txt includes l04_1, l04_2, l05_4, l06_3, excludes Spanner l04_5, no floor mutation."""
    smoke = (workshop_dir("google-adk-advanced") / "tests" / "live_smoke.txt").read_text(encoding="utf-8")
    for required in ("l04_1", "l04_2", "l05_4", "l06_3"):
        assert required in smoke, f"Advanced live_smoke.txt must include {required}"
    for forbidden in LIVE_SMOKE_FORBIDDEN_LESSONS["google-adk-advanced"]:
        assert forbidden not in smoke
    assert "floor_setting" not in smoke.lower()


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t2_f13_02_advanced_infra_spanner_default_false_and_neutral_secret() -> None:
    """T2_F13_02: Advanced infra/ Spanner toggle defaults to false and Secret Manager uses neutral placeholder."""
    infra_dir = workshop_dir("google-adk-advanced") / "infra"
    vars_tf = (infra_dir / "variables.tf").read_text(encoding="utf-8")
    m = re.search(r'variable\s+"[^"]*spanner[^"]*"\s*\{([^}]*)\}', vars_tf, re.IGNORECASE | re.DOTALL)
    assert m and re.search(r"default\s*=\s*false\b", m.group(1)), "Spanner toggle must default to false"

    main_tf = (infra_dir / "main.tf").read_text(encoding="utf-8")
    assert "AIza" not in main_tf and "ya29." not in main_tf and "ghp_" not in main_tf


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t2_f13_03_advanced_100pct_manifest_coverage_clean_links_no_tallies() -> None:
    """T2_F13_03: Advanced links 100% of manifest URLs with 0 broken links and 0 prose URL tallies."""
    _assert_manifest_links_and_tallies("google-adk-advanced", allow_deferred_phase4_deploy_link=True)


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t2_f13_04_advanced_26_lesson_readmes_math_budget_and_zero_citations() -> None:
    """T2_F13_04: All 26 advanced lesson READMEs obey math budgets and have 0 citation markers."""
    _assert_lesson_math_and_citations("google-adk-advanced")


@pytest.mark.tier2
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t2_f13_05_advanced_env_example_and_zero_forbidden_symbols() -> None:
    """T2_F13_05: Advanced .env.example disables span capture with GA models; zero agent_events_v2 or VertexAiEvalFacade."""
    parsed = parse_env_example(workshop_dir("google-adk-advanced") / ".env.example")
    assert parsed.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").lower() == "false"
    model_keys = [k for k in parsed if _is_model_id_env_key(k)]
    assert model_keys, "google-adk-advanced/.env.example declares no model keys"
    for k in model_keys:
        v = parsed[k]
        assert v in _GA_MODEL_IDS, f"Non-GA model in google-adk-advanced/.env.example: {k}={v!r}"
    hits: list[str] = []
    for path in git_ls_files("workshops/google-adk-advanced"):
        txt = _read_text_safe(path) or ""
        for bad in ("agent_events_v2", "VertexAiEvalFacade"):
            if bad in txt:
                hits.append(f"{path.relative_to(REPO_ROOT)}: {bad}")
    assert hits == [], f"Forbidden symbols in google-adk-advanced: {hits}"


# ==============================================================================
# F14 — Agentcli Curriculum, Eval Schema & Safe-Default Boundaries (6 Tests, phase4)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t2_f14_01_agentcli_negative_grader_and_zero_hardcoded_fake_eval_scores() -> None:
    """T2_F14_01: Agentcli capstone grader fails cleanly on exercise.py and eval lessons contain zero hardcoded fake 100% scores."""
    wdir = workshop_dir("google-adk-agentcli")
    cap_dir = wdir / CAPSTONE_LESSONS["google-adk-agentcli"]
    grade_res = run_in_workshop_venv(
        "google-adk-agentcli",
        [str(cap_dir / "grade.py"), "--offline", "--target", str(cap_dir / "exercise.py")],
        cwd=cap_dir,
    )
    _assert_grader_failed_cleanly(grade_res, "Agentcli capstone")

    fake_score_re = re.compile(r"HARDCODED_SCORE|FAKE_SCORE|score\s*=\s*100\.0\b|pass_rate\s*=\s*100\b", re.IGNORECASE)
    for rel in (
        "m02_quality_flywheel/l02_1_eval_datasets_and_metrics",
        "m02_quality_flywheel/l02_2_eval_compare_and_synthesize",
        "m02_quality_flywheel/l02_3_optimize_with_gepa",
    ):
        for py_file in (wdir / rel).glob("*.py"):
            assert not fake_score_re.search(py_file.read_text(encoding="utf-8")), (
                f"Hardcoded fake score constant found in {py_file.relative_to(REPO_ROOT)}"
            )


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t2_f14_02_agentcli_zero_retired_models_deprecated_flags_or_stale_urls() -> None:
    """T2_F14_02: Agentcli contains zero retired models/display names, zero fabricated/deprecated CLI flags, zero stale URLs."""
    ret_res = run_cmd(
        [
            str(TOOLS_PYTHON),
            str(REPO_ROOT / "tools" / "check_retired_models.py"),
            "--include-display-names",
            "workshops/google-adk-agentcli",
        ]
    )
    assert ret_res.returncode == 0, f"Retired model hits in agentcli:\n{ret_res.combined_output}"

    bad_card_re = re.compile(r"--agent-card(?!-url)\b")
    bad_deploy_re = re.compile(r"\bagents-cli\s+deploy\s+(?:agent-runtime|cloud-run|cloudrun)\b")
    hits: list[str] = []
    for path in git_ls_files("workshops/google-adk-agentcli"):
        rel = path.relative_to(REPO_ROOT).as_posix()
        if "/tests/" in rel:
            continue
        txt = _read_text_safe(path) or ""
        if "--trace_to_cloud" in txt:
            hits.append(f"{rel}: deprecated --trace_to_cloud")
        if "anthropics/anthropic-tools" in txt:
            hits.append(f"{rel}: stale anthropics/anthropic-tools URL")
        if not rel.startswith("workshops/google-adk-agentcli/modules/"):
            if "--registration-mode" in txt:
                hits.append(f"{rel}: fabricated agents-cli flag --registration-mode")
            if bad_card_re.search(txt):
                hits.append(f"{rel}: fabricated agents-cli flag --agent-card (expected --agent-card-url)")
            if bad_deploy_re.search(txt):
                hits.append(f"{rel}: fabricated agents-cli deploy subcommand")
    assert hits == [], f"Deprecated/fabricated flags or stale URLs in agentcli: {hits}"


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t2_f14_03_agentcli_preview_gke_gateway_and_r5_smoke_exclusions() -> None:
    """T2_F14_03: l04_3 and l05_1 run cleanly offline, l04_3 renders Preview GKE Gateway CRDs, and both are excluded from live_smoke.txt."""
    wdir = workshop_dir("google-adk-agentcli")
    l04_3 = wdir / "m04_deployment_targets/l04_3_deploy_to_gke"
    l05_1 = wdir / "m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry"
    r1 = run_in_workshop_venv("google-adk-agentcli", [str(l04_3 / "demo.py"), "--offline"], cwd=l04_3)
    r2 = run_in_workshop_venv("google-adk-agentcli", [str(l05_1 / "demo.py"), "--offline"], cwd=l05_1)
    assert r1.returncode == 0, f"l04_3/demo.py failed:\n{r1.combined_output}"
    assert r2.returncode == 0, f"l05_1/demo.py failed:\n{r2.combined_output}"

    gke_text = r1.combined_output + "\n" + "\n".join(
        _read_text_safe(p) or "" for p in find_non_venv_files(l04_3, "*")
    )
    for token in ("GCPAgentGateway", "GCPAuthzPolicy", "GCPExtensionBinding", "networking.gke.io/v1"):
        assert token in gke_text, f"l04_3 missing Preview GKE Gateway resource token {token!r}"

    smoke = (wdir / "tests" / "live_smoke.txt").read_text(encoding="utf-8")
    for forbidden in LIVE_SMOKE_FORBIDDEN_LESSONS["google-adk-agentcli"]:
        assert forbidden not in smoke


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t2_f14_04_agentcli_all_9_legacy_module_stubs_readme_only_resolving() -> None:
    """T2_F14_04: All 9 legacy modules/module_* stubs contain only README.md with resolving links, and Phase 4 deploy stub resolves on disk."""
    _assert_legacy_stubs_only_readme("google-adk-agentcli")
    deploy_rm = workshop_dir("google-adk-advanced") / "deploy_00_fastapi_server" / "README.md"
    assert deploy_rm.is_file(), f"Missing advanced deploy stub README: {deploy_rm}"
    target_dir = (
        workshop_dir("google-adk-agentcli")
        / "m04_deployment_targets"
        / "l04_2_deploy_to_cloud_run_with_triggers"
    ).resolve()
    assert target_dir.is_dir(), f"Missing Phase 4 Cloud Run target dir: {target_dir}"
    resolved_links = [
        (deploy_rm.resolve().parent / lnk.split("#", 1)[0].split("?", 1)[0]).resolve()
        for lnk in extract_markdown_links(deploy_rm)
        if not lnk.startswith(("http://", "https://", "#", "mailto:")) and lnk.split("#", 1)[0].split("?", 1)[0]
    ]
    assert any(dest.exists() and (dest == target_dir or target_dir in dest.parents) for dest in resolved_links), (
        f"Phase 4 deploy_00_fastapi_server/README.md must resolve on disk to {target_dir}; got {resolved_links}"
    )


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t2_f14_05_agentcli_l01_2_leaves_reference_app_untouched_and_l04_1_exit_2() -> None:
    """T2_F14_05: Offline l01_2 writes only to temp dir leaving reference_app/ unchanged; live l04_1 exits 2 without creds."""
    wdir = workshop_dir("google-adk-agentcli")
    ref_dir = wdir / "reference_app"

    def _snapshot(root: Path) -> dict[str, str]:
        return {
            p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in find_non_venv_files(root, "*")
        }

    before = _snapshot(ref_dir)
    l01_2 = wdir / "m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype"
    res = run_in_workshop_venv("google-adk-agentcli", [str(l01_2 / "demo.py"), "--offline"], cwd=l01_2)
    assert res.returncode == 0, f"l01_2/demo.py failed:\n{res.combined_output}"
    after = _snapshot(ref_dir)
    assert before == after, "l01_2/demo.py --offline mutated committed reference_app/!"

    l04_1 = wdir / "m04_deployment_targets/l04_1_deploy_to_agent_runtime/demo.py"
    live_res = run_in_workshop_venv("google-adk-agentcli", [str(l04_1)], cwd=l04_1.parent, strip_gcp_creds=True)
    assert live_res.returncode == 2, f"Expected exit code 2 without creds for l04_1, got {live_res.returncode}"


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t2_f14_06_agentcli_eval_schema_gate_rejects_malformed_dataset(tmp_path: Path) -> None:
    """T2_F14_06: Agentcli eval schema validator/gate rejects JSON missing eval_cases and metrics_to_run."""
    ws = tmp_path / "google-adk-agentcli"
    eval_dir = ws / "m02_quality_flywheel" / "l02_1_eval_datasets_and_metrics"
    eval_dir.mkdir(parents=True)
    bad_eval = eval_dir / "bad_eval_dataset.json"
    bad_eval.write_text(json.dumps({"trajectory_match": 1.0, "cases": []}), encoding="utf-8")

    errs = probe_adk_gold_standard("google-adk-agentcli", ws, [bad_eval], run_agent_loader=False)
    joined = "\n".join(errs)
    assert errs, "Agentcli eval schema gate must reject dataset missing eval_cases and metrics_to_run"
    assert "eval_cases" in joined, f"Expected 'eval_cases' in eval schema errors: {errs}"
    assert "metrics_to_run" in joined, f"Expected 'metrics_to_run' in eval schema errors: {errs}"
    assert "trajectory_match" in joined, f"Expected legacy key 'trajectory_match' in eval schema errors: {errs}"


# ==============================================================================
# F15 — Ops Console Security, Port & Data Boundaries (5 Tests, phase4)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t2_f15_01_console_zero_native_browser_dialogs() -> None:
    """T2_F15_01: workshops/google-adk-agentcli/console/ contains zero native browser dialogs."""
    console_dir = workshop_dir("google-adk-agentcli") / "console"
    hits: list[str] = []
    for path in find_non_venv_files(console_dir, "*"):
        if path.suffix not in {".py", ".html", ".js", ".mjs", ".css"}:
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().startswith("//"):
                continue
            if _DIALOG_RE.search(line):
                hits.append(f"{path.relative_to(REPO_ROOT)}:{lineno}")
    assert hits == [], f"Native browser dialogs found in console/: {hits}"


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t2_f15_02_console_loopback_127_0_0_1_port_8087_zero_wildcard_bind() -> None:
    """T2_F15_02: Ops Console Python server binds strictly to 127.0.0.1/localhost on port 8087 with zero wildcard binds."""
    console_dir = workshop_dir("google-adk-agentcli") / "console"
    py_files = find_non_venv_files(console_dir, "*.py")
    assert py_files, "google-adk-agentcli/console/ must contain >= 1 Python file"
    py_combined = "\n".join(p.read_text(encoding="utf-8") for p in py_files)
    assert "127.0.0.1" in py_combined or "localhost" in py_combined, (
        "google-adk-agentcli/console Python server code must bind 127.0.0.1 or localhost (not only docs)"
    )
    assert "8087" in py_combined, "google-adk-agentcli/console Python server code must declare port 8087"
    all_combined = "\n".join(
        p.read_text(encoding="utf-8")
        for p in find_non_venv_files(console_dir, "*")
        if p.suffix in {".py", ".md", ".sh"}
    )
    assert _WILDCARD_HOST not in all_combined, "google-adk-agentcli/console/ must never bind to wildcard host"


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t2_f15_03_console_unknown_route_returns_404_without_traceback() -> None:
    """T2_F15_03: Unknown Ops Console route returns HTTP 404 with zero traceback or internal path leaks."""
    resp = probe_fastapi_app("google-adk-agentcli", "console", [("GET", "/nonexistent-console-probe", None)])[0]
    assert resp["status"] == 404
    assert "Traceback (most recent call last)" not in resp["text"]
    assert BANNED_NEEDLES["workstation_abs"] not in resp["text"]


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t2_f15_04_console_no_healthz_route_and_100pct_eri_copyright() -> None:
    """T2_F15_04: Ops Console does not register reserved /healthz and 100% of .py files carry Eri Santos copyright."""
    openapi = probe_fastapi_app("google-adk-agentcli", "console", [("GET", "/openapi.json", None)])[0]
    assert openapi["status"] == 200
    assert _HEALTHZ_PATH not in (openapi["json"] or {}).get("paths", {})

    console_dir = workshop_dir("google-adk-agentcli") / "console"
    py_files = find_non_venv_files(console_dir, "*.py")
    assert py_files
    for py_file in py_files:
        head = "\n".join(py_file.read_text(encoding="utf-8").splitlines()[:25])
        assert ERI_COPYRIGHT_SUBSTRING in head, f"{py_file.relative_to(REPO_ROOT)} missing Eri Santos copyright"


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t2_f15_05_console_malformed_input_returns_4xx_never_500() -> None:
    """T2_F15_05: Ops Console returns 400/422 cleanly on malformed POST JSON and never 500 on malformed GET query."""
    _assert_fastapi_malformed_input_resilience("google-adk-agentcli", "console")


# ==============================================================================
# F16 — Agentcli Infra, Shim Deletion & Hub Boundaries (5 Tests, phase4)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t2_f16_01_zero_offline_llm_imports_across_entire_adk_track() -> None:
    """T2_F16_01: Zero import offline_llm or from offline_llm statements remain across all 5 ADK directories."""
    hits: list[str] = []
    for slug in (*ADK_WORKSHOPS, "google-adk-shared"):
        for py_file in iter_adk_py_files(slug):
            src = _read_text_safe(py_file) or ""
            tree = ast.parse(src, filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import) and any(a.name == "offline_llm" for a in node.names):
                    hits.append(f"{py_file.relative_to(REPO_ROOT)}:{node.lineno}")
                elif isinstance(node, ast.ImportFrom) and node.module == "offline_llm":
                    hits.append(f"{py_file.relative_to(REPO_ROOT)}:{node.lineno}")
    assert hits == [], f"Legacy offline_llm imports still present: {hits}"


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t2_f16_02_agentcli_infra_gke_default_false_and_live_smoke_r5_boundary() -> None:
    """T2_F16_02: Agentcli GKE Autopilot defaults to false; live_smoke.txt includes l04_1, l04_2, l05_2 and excludes l04_3, l05_1."""
    wdir = workshop_dir("google-adk-agentcli")
    vars_tf = (wdir / "infra" / "variables.tf").read_text(encoding="utf-8")
    m = re.search(r'variable\s+"[^"]*gke[^"]*"\s*\{([^}]*)\}', vars_tf, re.IGNORECASE | re.DOTALL)
    assert m and re.search(r"default\s*=\s*false\b", m.group(1)), "GKE Autopilot toggle must default to false"

    smoke = (wdir / "tests" / "live_smoke.txt").read_text(encoding="utf-8")
    for required in ("l04_1", "l04_2", "l05_2"):
        assert required in smoke, f"Agentcli live_smoke.txt must include {required}"
    for forbidden in LIVE_SMOKE_FORBIDDEN_LESSONS["google-adk-agentcli"]:
        assert forbidden not in smoke


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t2_f16_03_agentcli_100pct_manifest_coverage_clean_links_no_tallies() -> None:
    """T2_F16_03: Agentcli links 100% of manifest URLs with 0 broken links and 0 prose URL tallies."""
    _assert_manifest_links_and_tallies("google-adk-agentcli")


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t2_f16_04_agentcli_16_lesson_readmes_math_citations_and_marp_decks() -> None:
    """T2_F16_04: All 16 agentcli lesson READMEs pass math/citation guards and all 3 Marp slide decks are valid."""
    _assert_lesson_math_and_citations("google-adk-agentcli")
    _assert_marp_slide_decks("google-adk-agentcli")


@pytest.mark.tier2
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t2_f16_05_agentcli_single_env_example_and_zero_legacy_module_env_files() -> None:
    """T2_F16_05: Agentcli root .env.example is the single source of truth; zero legacy per-module .env.example remain."""
    wdir = workshop_dir("google-adk-agentcli")
    parsed = parse_env_example(wdir / ".env.example")
    assert parsed.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").lower() == "false"
    model_keys = [k for k in parsed if _is_model_id_env_key(k)]
    assert model_keys, "google-adk-agentcli/.env.example declares no model keys"
    for k in model_keys:
        v = parsed[k]
        assert v in _GA_MODEL_IDS, f"Non-GA model in google-adk-agentcli/.env.example: {k}={v!r}"
    modules_dir = wdir / "modules"
    if modules_dir.is_dir():
        legacy_envs = find_non_venv_files(modules_dir, ".env.example")
        assert legacy_envs == [], f"Legacy per-module .env.example files remain: {legacy_envs}"


# ==============================================================================
# F17 — Cross-Link & Workspace Preservation Boundaries (5 Tests, phase5)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t2_f17_01_zero_file_uri_links_in_public_readmes_and_adk_docs() -> None:
    """T2_F17_01: Zero file:// URI links exist in README.md, workshops/README.md, or any ADK Markdown file."""
    targets: list[Path] = [REPO_ROOT / "README.md", REPO_ROOT / "workshops" / "README.md"]
    for slug in (*ADK_WORKSHOPS, "google-adk-shared"):
        targets.extend(iter_adk_md_files(slug))
    hits: list[str] = []
    for md_file in targets:
        for lnk in extract_markdown_links(md_file):
            if lnk.lower().startswith("file://"):
                hits.append(f"{md_file.relative_to(REPO_ROOT)}: {lnk!r}")
    assert hits == [], f"Disallowed file:// links found: {hits}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t2_f17_02_all_cross_workshop_relative_links_resolve() -> None:
    """T2_F17_02: 100% of relative ../google-adk-* links across the 4 ADK workshops resolve to existing paths."""
    broken: list[str] = []
    checked = 0
    for slug in ADK_WORKSHOPS:
        for md_file in iter_adk_md_files(slug):
            for lnk in extract_markdown_links(md_file):
                if "google-adk-" not in lnk or lnk.startswith(("http://", "https://", "#")):
                    continue
                target_part = lnk.split("#", 1)[0].split("?", 1)[0]
                if not target_part:
                    continue
                checked += 1
                if not (md_file.resolve().parent / target_part).resolve().exists():
                    broken.append(f"{md_file.relative_to(REPO_ROOT)} -> {lnk!r}")
    assert checked >= 1, "Expected >= 1 cross-workshop relative link across ADK track"
    assert broken == [], f"Broken cross-workshop links: {broken}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t2_f17_03_sibling_workshops_model_armor_and_spark_ml_zero_regressions() -> None:
    """T2_F17_03: Sibling workshops model-armor and apache-spark-ml pass verify_workshop with zero regressions."""
    for slug in ("model-armor", "apache-spark-ml"):
        res = run_verify_workshop(slug, "--skip-scripts", "--strict-docs")
        assert res.returncode == 0, f"Sibling workshop {slug} regressed:\n{res.combined_output}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t2_f17_04_linked_demos_and_learning_directories_exist_with_readmes() -> None:
    """T2_F17_04: All 6 linked demos/ directories and learning/16-agents-and-tool-use/ exist with README.md."""
    targets = (
        "demos/adk-model-routing",
        "demos/adk-context-caching",
        "demos/adk-langchain-a2a",
        "demos/adk-subagent-permissions",
        "demos/adk-tools-showcase",
        "demos/vertex-consumption-options",
        "learning/16-agents-and-tool-use",
    )
    for rel in targets:
        d = REPO_ROOT / rel
        assert d.is_dir() and (d / "README.md").is_file(), f"Missing linked directory or README.md: {rel}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t2_f17_05_test_repo_boundary_rule_b_zero_private_harness_links() -> None:
    """T2_F17_05: tests/test_repo_boundary.py -k rule_b passes with 0 private harness link violations."""
    res = run_cmd([str(TOOLS_PYTHON), "-m", "pytest", "-p", "no:cacheprovider", "tests/test_repo_boundary.py", "-k", "rule_b", "-q"])
    assert res.returncode == 0, f"test_repo_boundary rule_b failed:\n{res.combined_output}"


# ==============================================================================
# F18 — CI & Git Hygiene Boundaries (5 Tests, phase5)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t2_f18_01_ci_pull_request_jobs_no_live_gcp_and_no_project_ids() -> None:
    """T2_F18_01: .github/workflows/ci.yml never invokes --live-gcp on PRs and contains zero banned project IDs."""
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    raw = ci_path.read_text(encoding="utf-8")
    parsed = parse_yaml_via_venv(ci_path)
    assert isinstance(parsed, dict)
    for jname, job in (parsed.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or []:
            if not isinstance(step, dict) or not isinstance(step.get("run"), str):
                continue
            for line in step["run"].splitlines():
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                assert "--live-gcp" not in stripped, (
                    f"PR CI job '{jname}' must remain offline (found --live-gcp in active run command)"
                )
    for needle_key in ("argolis_prj", "personal_prj", "prj_dev", "proj_num"):
        assert BANNED_NEEDLES[needle_key] not in raw, f"ci.yml leaks banned identifier ({needle_key})"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t2_f18_02_ci_workflow_uv_only_zero_bare_pip_install() -> None:
    """T2_F18_02: All run: commands in .github/workflows/ci.yml avoid bare pip install outside uv."""
    parsed = parse_yaml_via_venv(REPO_ROOT / ".github" / "workflows" / "ci.yml")
    bare_pip_re = re.compile(r"(?<!uv\s)\bpip3?\s+install\b")
    hits: list[str] = []
    for jname, job in (parsed.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("run"), str):
                if bare_pip_re.search(step["run"]):
                    hits.append(f"{jname}: {step.get('name', 'unnamed')}")
    assert hits == [], f"Bare pip install found in ci.yml: {hits}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t2_f18_03_ci_uv_exclude_newer_exact_bva_gte_2026_11_21() -> None:
    """T2_F18_03: UV_EXCLUDE_NEWER exact BVA satisfies dt >= 2026-11-21T00:00:00Z."""
    parsed = parse_yaml_via_venv(REPO_ROOT / ".github" / "workflows" / "ci.yml")
    raw_val = (parsed.get("env") or {}).get("UV_EXCLUDE_NEWER")
    if not raw_val:
        for job in (parsed.get("jobs") or {}).values():
            if isinstance(job, dict) and (job.get("env") or {}).get("UV_EXCLUDE_NEWER"):
                raw_val = job["env"]["UV_EXCLUDE_NEWER"]
                break
    assert raw_val, "UV_EXCLUDE_NEWER missing from ci.yml"
    parsed_dt = _parse_iso_utc(raw_val)
    floor_dt = dt.datetime(2026, 11, 21, 0, 0, 0, tzinfo=dt.timezone.utc)
    assert parsed_dt >= floor_dt, f"UV_EXCLUDE_NEWER ({raw_val}) must be >= 2026-11-21T00:00:00Z"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t2_f18_04_git_ls_files_zero_tracked_terraform_state_or_tfvars() -> None:
    """T2_F18_04: Zero tracked .terraform/, *.tfstate*, or non-example *.tfvars files under workshops/google-adk-*."""
    bad: list[str] = []
    for slug in (*ADK_WORKSHOPS, "google-adk-shared"):
        proc = run_cmd([GIT_BIN, "ls-files", "-z", "--", f"workshops/{slug}"])
        assert proc.returncode == 0
        for rel in proc.stdout.split("\0"):
            if not rel:
                continue
            p = Path(rel)
            if (
                ".terraform" in p.parts
                or ".tfstate" in p.name
                or (p.suffix == ".tfvars" and not p.name.endswith(".tfvars.example"))
            ):
                bad.append(rel)
    assert bad == [], f"Tracked Terraform state/tfvars found: {bad}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t2_f18_05_git_diff_cached_zero_banned_needles_or_secret_paths() -> None:
    """T2_F18_05: Staged git diff contains zero banned needles or secret/lock/ledger filenames."""
    isolated = ":!" + "ai-apps/" + "stride/*"
    diff_res = run_cmd([GIT_BIN, "diff", "--cached", "--", ".", isolated])
    assert diff_res.returncode == 0
    low = diff_res.stdout.lower()
    for key in ("argolis_prj", "personal_prj", "prj_dev", "corp_email"):
        assert BANNED_NEEDLES[key].lower() not in low, f"Staged diff leaks banned token ({key})"

    names_res = run_cmd([GIT_BIN, "diff", "--cached", "--name-only", "--", ".", isolated])
    assert names_res.returncode == 0
    for rel in names_res.stdout.splitlines():
        p = Path(rel.strip())
        assert p.name != ".env" and p.name != "uv.lock" and not p.name.startswith(".adk_lab_state.json"), (
            f"Forbidden file staged for commit: {rel}"
        )


# ==============================================================================
# F19 — Regression & Verification Entrypoint Boundaries (5 Tests, phase5)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t2_f19_01_verify_workshop_nonexistent_slug_exits_nonzero_cleanly() -> None:
    """T2_F19_01: tools/verify_workshop.py nonexistent-workshop-slug exits non-zero without Python traceback."""
    res = run_verify_workshop("nonexistent-workshop-slug")
    assert res.returncode != 0
    assert "Traceback (most recent call last)" not in res.combined_output


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t2_f19_02_pytest_collection_isolation_zero_default_and_gte_230_explicit() -> None:
    """T2_F19_02: Default pytest tests collects 0 tests from tests/adk_e2e/; explicit suite_tier*.py collects >= 230."""
    default_res = run_cmd([str(TOOLS_PYTHON), "-m", "pytest", "-p", "no:cacheprovider", "tests", "-q", "--collect-only"])
    assert default_res.returncode == 0, f"Default pytest collection failed:\n{default_res.combined_output}"
    assert "tests/adk_e2e/" not in default_res.stdout, (
        "Default `pytest tests` must collect 0 tests from tests/adk_e2e/"
    )

    suite_files = sorted(str(p) for p in (REPO_ROOT / "tests" / "adk_e2e").glob("suite_tier*.py"))
    explicit_res = run_cmd([str(TOOLS_PYTHON), "-m", "pytest", "-p", "no:cacheprovider", *suite_files, "-q", "--collect-only"])
    assert explicit_res.returncode == 0, f"Explicit suite collection failed:\n{explicit_res.combined_output}"
    match = re.search(r"(\d+)\s+tests?\s+collected", explicit_res.stdout)
    assert match, f"Could not parse collected test count:\n{explicit_res.stdout[-400:]}"
    assert int(match.group(1)) >= 230, f"Expected >= 230 E2E tests collected, got {match.group(1)}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t2_f19_03_test_repo_boundary_all_4_rules_pass() -> None:
    """T2_F19_03: tests/test_repo_boundary.py passes all 4 rules (0 violations including tests/adk_e2e/)."""
    res = run_cmd([str(TOOLS_PYTHON), "-m", "pytest", "-p", "no:cacheprovider", "tests/test_repo_boundary.py", "-q"])
    assert res.returncode == 0, f"test_repo_boundary.py failed:\n{res.combined_output}"
    assert "4 passed" in res.stdout


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t2_f19_04_aggregate_90_lesson_demo_coverage_and_m90_only_deprecations() -> None:
    """T2_F19_04: All 90 lessons execute demo.py (PASS), FAIL=0, TIMEOUT=0, deprecations strictly in 3 m90_* lessons."""
    passed_demos = 0
    depr_lessons: set[str] = set()
    for slug in ADK_WORKSHOPS:
        report = cached_workshop_script_report(slug)
        assert report["counts"]["FAIL"] == 0
        assert report["counts"]["TIMEOUT"] == 0
        for row in report["results"]:
            p = Path(row["script"])
            if p.name == "demo.py" and row["status"] == "PASS":
                passed_demos += 1
            if row.get("deprecation_warnings"):
                depr_lessons.add(f"{slug}/{p.parent.name}")
    assert passed_demos == 90, f"Expected 90 passing demo.py scripts across 4 ADK workshops, got {passed_demos}"
    expected_depr = {f"google-adk-intermediate/{name}" for name in DEPR_APPENDIX_LESSONS}
    assert depr_lessons == expected_depr, f"Unexpected deprecation set: {depr_lessons}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t2_f19_05_verify_workshop_live_gcp_fails_fast_without_credentials() -> None:
    """T2_F19_05: tools/verify_workshop.py google-adk-basics --live-gcp exits non-zero when creds are stripped."""
    res = run_verify_workshop("google-adk-basics", "--live-gcp", env=clean_env(strip_gcp_creds=True))
    assert res.returncode != 0, "--live-gcp must fail fast without credentials instead of silently passing offline"


# ==============================================================================
# F20 — Cross-Cutting Invariant Boundaries (6 Tests: 1 phase0, 5 phase5)
# ==============================================================================


@pytest.mark.tier2
@pytest.mark.phase0
@pytest.mark.feature("F20")
def test_t2_f20_01_adk_readmes_use_uv_only_zero_global_pip_install() -> None:
    """T2_F20_01: google-adk-shared/README.md and all 4 ADK root README.md files contain zero global pip install commands."""
    bare_pip_re = re.compile(r"(?<!uv\s)\bpip3?\s+install\b")
    hits: list[str] = []
    for slug in ("google-adk-shared", *ADK_WORKSHOPS):
        rm = workshop_dir(slug) / "README.md"
        assert rm.is_file(), f"Missing {rm}"
        for lineno, line in enumerate(rm.read_text(encoding="utf-8").splitlines(), 1):
            if bare_pip_re.search(line):
                hits.append(f"{rm.relative_to(REPO_ROOT)}:{lineno}: {line.strip()[:100]}")
    assert hits == [], f"Global pip install found in ADK root READMEs: {hits}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t2_f20_02_track_wide_ast_anti_fake_and_is_final_response_scan() -> None:
    """T2_F20_02: Track-wide AST scan across all 4 ADK workshops finds 0 fake flags, simulated excepts, lesson sys.path.insert, or uncalled is_final_response."""
    issues: list[str] = []
    for slug in ADK_WORKSHOPS:
        for py_file in iter_adk_py_files(slug):
            rel = py_file.relative_to(workshop_dir(slug)).as_posix()
            is_lesson = bool(re.match(r"^m\d{2}_[^/]+/l\d{2}_\d+_", rel))
            issues.extend(_scan_py_ast_anti_fake(py_file, check_sys_path=is_lesson))
    assert issues == [], "Track-wide AST anti-fake violations:\n" + "\n".join(issues[:20])


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t2_f20_03_track_wide_74_agent_py_line_budgets_and_no_try_or_offline() -> None:
    """T2_F20_03: All 74 standard agent.py files (basics 23 + intermediate 25 + advanced 26) satisfy <=60 / <=150 line budgets and purity."""
    total_checked = 0
    for slug in ("google-adk-basics", "google-adk-intermediate", "google-adk-advanced"):
        _assert_agent_py_budgets(slug)
        total_checked += len(TARGET_LESSONS[slug])
    assert total_checked == 74


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t2_f20_04_dlp_before_model_armor_explicitly_labeled_as_repo_rule() -> None:
    """T2_F20_04: intermediate/l04_2 and advanced/l05_4 label DLP-before-Model-Armor explicitly as a repository/workshop rule."""
    targets = (
        workshop_dir("google-adk-intermediate") / "m04_callbacks_and_guardrails/l04_2_tool_guardrails/README.md",
        workshop_dir("google-adk-advanced") / "m05_governance_and_security/l05_4_model_armor_defense_in_depth/README.md",
    )
    for rm in targets:
        assert rm.is_file(), f"Missing {rm}"
        low = rm.read_text(encoding="utf-8").lower()
        assert "dlp" in low and "model armor" in low
        assert any(phrase in low for phrase in _DLP_RULE_PHRASES), (
            f"{rm.relative_to(REPO_ROOT)} must label DLP-before-Model-Armor as a repo/workshop rule"
        )


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t2_f20_05_track_wide_zero_host_zero_and_zero_native_dialogs() -> None:
    """T2_F20_05: Zero --host 0.0.0.0 local run commands and zero native browser dialog calls across all 4 ADK workshops."""
    host_zero_re = re.compile(r"--host(?:=|\s+)" + re.escape(_WILDCARD_HOST) + r"\b")
    hits: list[str] = []
    for slug in ADK_WORKSHOPS:
        for path in git_ls_files(f"workshops/{slug}"):
            if path.suffix not in {".py", ".md", ".html", ".js", ".mjs"}:
                continue
            txt = _read_text_safe(path) or ""
            rel = path.relative_to(REPO_ROOT).as_posix()
            for lineno, line in enumerate(txt.splitlines(), 1):
                if host_zero_re.search(line):
                    hits.append(f"{rel}:{lineno}: disallowed wildcard --host bind")
                if path.suffix in {".html", ".js", ".mjs"} and not line.strip().startswith("//"):
                    if _DIALOG_RE.search(line):
                        hits.append(f"{rel}:{lineno}: disallowed native browser dialog")
    assert hits == [], f"Loopback or native dialog violations across ADK track: {hits[:20]}"


@pytest.mark.tier2
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t2_f20_06_denied_proposal_prohibition_boundaries() -> None:
    """T2_F20_06: Zero agents/ wrapper dirs, zero per-lesson agentcli agent.py, zero .ipynb, zero 3rd web apps, zero DataAgentToolset in basics."""
    for slug in ADK_WORKSHOPS:
        wdir = workshop_dir(slug)
        assert not (wdir / "agents").exists(), f"Denied agents/ wrapper directory found in {slug}"
        assert iter_workshop_notebooks(wdir) == [], f"Denied .ipynb notebook found in {slug}"
        if slug != "google-adk-advanced":
            assert not (wdir / "studio").exists(), f"Unexpected studio/ app in {slug}"
        if slug != "google-adk-agentcli":
            assert not (wdir / "console").exists(), f"Unexpected console/ app in {slug}"

    agentcli_dir = workshop_dir("google-adk-agentcli")
    for rel in TARGET_LESSONS["google-adk-agentcli"]:
        assert not (agentcli_dir / rel / "agent.py").exists()

    for py_file in iter_adk_py_files("google-adk-basics"):
        assert "DataAgentToolset" not in (_read_text_safe(py_file) or ""), (
            f"DataAgentToolset belongs in advanced, not basics: {py_file.relative_to(REPO_ROOT)}"
        )
