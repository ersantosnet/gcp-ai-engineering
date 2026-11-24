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
"""Tier 1 — Category-Partition Feature Coverage E2E Suite (105 tests across F01–F20)."""

from __future__ import annotations

import ast
import datetime as dt
import json
import re
import shutil
import tomllib
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.adk_e2e.helpers import (
    ADK_WORKSHOPS,
    BANNED_NEEDLES,
    CAPSTONE_LESSONS,
    COPY_ENV_RE,
    DEPR_APPENDIX_LESSONS,
    ERI_COPYRIGHT_SUBSTRING,
    EXPECTED_HUB_COUNTS,
    EXPECTED_LESSON_COUNTS,
    GIT_BIN,
    LEGACY_STUB_FOLDERS,
    LESSON_DIR_RE,
    LIVE_SMOKE_FORBIDDEN_LESSONS,
    MODULE_DIR_RE,
    REPO_ROOT,
    SHARED_WORKSHOP_DIR,
    TARGET_LESSONS,
    TOOLS_PYTHON,
    cached_workshop_script_report,
    catalog_count_pattern,
    clean_env,
    discover_fastapi_routes,
    extract_markdown_links,
    find_missing_manifest_urls,
    find_non_venv_files,
    git_ls_files,
    iter_adk_md_files,
    iter_adk_py_files,
    iter_workshop_notebooks,
    parse_env_example,
    parse_teardown_dry_run_json,
    parse_yaml_via_venv,
    probe_adk_gold_standard_flags,
    probe_agent_loader,
    probe_discover_workshop_scripts,
    probe_fastapi_app,
    run_cmd,
    run_in_workshop_venv,
    run_python_snippet,
    run_verify_workshop,
    terraform_validate,
    workshop_dir,
    workshop_python,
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
_PROJ_NUM_RE = re.compile(r"\bprojects/(?!0{12}(?:/|\b))\d{12}(?:/|\b)")
_CORP_HOST_RE = re.compile(
    r"(?:\b[a-z0-9][a-z0-9_-]*\.co"
    + r"rp(?![a-z0-9_-])(?!\.example\.(?:com|org|net)(?![a-z0-9_-]|\.[a-z0-9_-]))(?:\.[a-z0-9_.-]+)?"
    + r"|\bco"
    + r"rp\.goo"
    + r"gle\.com\b)",
    re.IGNORECASE,
)
_COPY_DOTENV_RE = COPY_ENV_RE
_HEALTHZ_PATH: str = "/" + "hea" + "lthz"
_CLOUD_RUN_HEALTHZ_RE = re.compile(
    r"(?:@(?:app|router)\.(?:get|post|route)\(\s*[\"']"
    + re.escape(_HEALTHZ_PATH)
    + r"\b"
    r"|add_api_route\(\s*[\"']"
    + re.escape(_HEALTHZ_PATH)
    + r"\b"
    r"|https?://[^\s\"'`<>]+"
    + re.escape(_HEALTHZ_PATH)
    + r"\b"
    r"|\b(?:GET|POST|HEAD)\s+"
    + re.escape(_HEALTHZ_PATH)
    + r"\b"
    r"|path:\s*[\"']?"
    + re.escape(_HEALTHZ_PATH)
    + r"\b"
    r"|HEALTHCHECK[^\n]*"
    + re.escape(_HEALTHZ_PATH)
    + r"\b)"
)
_DLP_RULE_PHRASES: tuple[str, ...] = (
    "repository rule",
    "repo rule",
    "workshop rule",
    "blueprint rule",
    "workshop blueprint",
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
_STD_LESSON_FILES: tuple[str, ...] = (
    "__init__.py",
    "agent.py",
    "demo.py",
    "exercise.py",
    "solution.py",
    "offline_script.json",
    "README.md",
)
_AGENTCLI_LESSON_FILES: tuple[str, ...] = (
    "demo.py",
    "exercise.py",
    "solution.py",
    "offline_script.json",
    "README.md",
)
_ALLOWED_TOP_DIRS: frozenset[str] = frozenset(
    {
        "lectures",
        "architectures",
        "cheatsheets",
        "slides",
        "references",
        "infra",
        "tests",
        "data",
        "assets",
        "studio",
        "console",
        "reference_app",
        "modules",
        ".venv",
        "venv",
        ".adk",
        ".terraform",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
    }
)


def _read_text_safe(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _is_dockerfile(path: Path) -> bool:
    name = path.name.lower()
    return name == "dockerfile" or name.startswith("dockerfile.") or path.suffix.lower() == ".dockerfile"


def _assert_teardown_zero_orphans(stdout: str, slug: str) -> None:
    payload = parse_teardown_dry_run_json(stdout)
    assert payload.get("dry_run") is True, f"Expected dry_run=True ({slug}): {payload}"
    rem = payload["remaining_active"]
    assert type(rem) is int and rem == 0, (
        f"Expected integer remaining_active == 0 ({slug}): {payload}"
    )
    assert payload["deleted"] == [], f"Expected deleted == [] ({slug}): {payload}"
    assert payload["skipped"] == [], f"Expected skipped == [] ({slug}): {payload}"
    assert payload["errors"] == [], f"Expected errors == [] ({slug}): {payload}"


def _is_model_id_env_key(key: str) -> bool:
    upper = key.upper()
    if upper.startswith("MODEL_ARMOR"):
        return False
    return upper == "MODEL" or upper.endswith("_MODEL")


def _parse_iso_utc(raw_val: object) -> dt.datetime:
    if isinstance(raw_val, dt.datetime):
        parsed = raw_val
    elif isinstance(raw_val, dt.date):
        parsed = dt.datetime(raw_val.year, raw_val.month, raw_val.day, tzinfo=dt.timezone.utc)
    else:
        text = str(raw_val).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        parsed = dt.datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def _env_without_force_gold() -> dict[str, str]:
    env = clean_env()
    env.pop("ADK_FORCE_GOLD_STANDARD", None)
    return env


def _load_manifest_urls(slug: str) -> list[str]:
    manifest_path = workshop_dir(slug) / "data" / "adk_docs_urls.json"
    assert manifest_path.is_file(), f"Missing doc URL manifest: {manifest_path}"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        urls = data
    elif isinstance(data, dict) and isinstance(data.get("urls"), list):
        urls = data["urls"]
    else:
        pytest.fail(f"Unexpected manifest JSON structure in {manifest_path}")
    return [str(u).strip() for u in urls if str(u).strip()]


def _assert_hub_structure_and_minimums(slug: str) -> None:
    wdir = workshop_dir(slug)
    expected = EXPECTED_HUB_COUNTS[slug]

    for hub_name, min_lines in (
        ("lectures", 450),
        ("architectures", 140),
        ("cheatsheets", 120),
        ("slides", 140),
    ):
        hub_dir = wdir / hub_name
        assert hub_dir.is_dir(), f"{slug}: missing hub directory {hub_name}/"
        assert (hub_dir / "README.md").is_file(), f"{slug}: missing {hub_name}/README.md"
        md_files = sorted(p for p in hub_dir.glob("*.md") if p.name != "README.md")
        assert len(md_files) == expected[hub_name], (
            f"{slug}/{hub_name}: expected {expected[hub_name]} files, found {len(md_files)}"
        )
        for p in md_files:
            line_count = len(p.read_text(encoding="utf-8").splitlines())
            threshold = 150 if (hub_name == "architectures" and p.name.startswith("00_")) else min_lines
            assert line_count >= threshold, (
                f"{p.relative_to(REPO_ROOT)} has {line_count} lines (required >= {threshold})"
            )

    assert (wdir / "references" / "README.md").is_file(), f"{slug}: missing references/README.md"
    guide = wdir / "INSTRUCTOR_GUIDE.md"
    assert guide.is_file(), f"{slug}: missing INSTRUCTOR_GUIDE.md"
    guide_lines = len(guide.read_text(encoding="utf-8").splitlines())
    assert guide_lines >= 220, f"{slug}/INSTRUCTOR_GUIDE.md has {guide_lines} lines (< 220)"

    modules = sorted(
        d
        for d in wdir.iterdir()
        if d.is_dir() and MODULE_DIR_RE.match(d.name) and not d.name.startswith("m00_")
    )
    assert len(modules) == expected["modules"], (
        f"{slug}: expected {expected['modules']} curriculum modules, found {len(modules)}"
    )
    for mod in modules:
        mod_rm = mod / "README.md"
        assert mod_rm.is_file(), f"Missing module README: {mod_rm}"
        lines = len(mod_rm.read_text(encoding="utf-8").splitlines())
        assert lines >= 100, f"{mod_rm.relative_to(REPO_ROOT)} has {lines} lines (< 100)"

    for rel_lesson in TARGET_LESSONS[slug]:
        l_rm = wdir / rel_lesson / "README.md"
        assert l_rm.is_file(), f"Missing lesson README: {l_rm}"
        lines = len(l_rm.read_text(encoding="utf-8").splitlines())
        assert lines >= 150, f"{l_rm.relative_to(REPO_ROOT)} has {lines} lines (< 150)"

    assets_dir = wdir / "assets"
    assert assets_dir.is_dir(), f"{slug}: missing assets/"
    charts = [
        p
        for p in find_non_venv_files(assets_dir, "*")
        if p.suffix.lower() in {".png", ".svg", ".webp", ".jpg", ".jpeg"}
    ]
    assert len(charts) >= 1, f"{slug}/assets/: expected >= 1 chart asset, found 0"


def _select_matching_route(routes: Sequence[str], keywords: Sequence[str], label: str) -> str:
    for route in routes:
        lower = route.lower()
        if any(kw in lower for kw in keywords):
            return route
    pytest.fail(f"No OpenAPI GET route matching {label} ({keywords}); discovered routes: {routes}")


def _read_live_smoke_entries(slug: str) -> list[str]:
    smoke_path = workshop_dir(slug) / "tests" / "live_smoke.txt"
    assert smoke_path.is_file(), f"Missing live smoke manifest: {smoke_path}"
    entries = [
        line.strip()
        for line in smoke_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert entries, f"{smoke_path} is empty"
    return entries


def _resolve_smoke_demo(wdir: Path, entry: str) -> Path:
    target = (wdir / entry).resolve()
    return target / "demo.py" if target.is_dir() else target


def _check_header_ok(py_file: Path) -> tuple[bool, str]:
    text = _read_text_safe(py_file)
    if text is None:
        return False, "unreadable UTF-8"
    head_lines = text.splitlines()[:25]
    head = "\n".join(head_lines)
    if BANNED_NEEDLES["google_llc"].lower() in head.lower():
        return False, "contains disallowed corporate copyright"
    if ERI_COPYRIGHT_SUBSTRING not in head:
        return False, "missing Eri Santos copyright line in first 25 lines"
    if "Apache-2.0" not in head and "Apache License, Version 2.0" not in head:
        return False, "missing Apache-2.0 notice in first 25 lines"
    return True, ""


def _read_hcl_bundle(infra_dir: Path) -> str:
    tf_files = sorted(infra_dir.glob("*.tf"))
    assert tf_files, f"No .tf files found in {infra_dir}"
    return "\n".join(p.read_text(encoding="utf-8") for p in tf_files)


# ==============================================================================
# F01 — Phase 0 Hygiene Hotfix & Static Guards (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t1_f01_01_no_personal_or_argolis_project_ids_in_workshops() -> None:
    """T1_F01_01: Zero personal, dev-project, or Argolis project IDs anywhere under workshops/."""
    needles = (
        BANNED_NEEDLES["personal_prj"],
        BANNED_NEEDLES["prj_dev"],
        BANNED_NEEDLES["argolis_prj"],
    )
    hits: list[str] = []
    for path in git_ls_files("workshops"):
        text = _read_text_safe(path)
        if text is None:
            continue
        low = text.lower()
        for needle in needles:
            if needle.lower() in low:
                hits.append(f"{path.relative_to(REPO_ROOT)} contains disallowed project identifier")
    assert hits == [], f"Found forbidden project identifiers in workshops/: {hits[:10]}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t1_f01_02_no_project_numbers_or_corp_hosts_in_adk_workshops() -> None:
    """T1_F01_02: Zero 12-digit project numbers or .corp hostnames under workshops/google-adk-*."""
    hits: list[str] = []
    for slug in (*ADK_WORKSHOPS, "google-adk-shared"):
        for path in git_ls_files(f"workshops/{slug}"):
            text = _read_text_safe(path)
            if text is None:
                continue
            rel = path.relative_to(REPO_ROOT).as_posix()
            if BANNED_NEEDLES["proj_num"] in text or _PROJ_NUM_RE.search(text):
                hits.append(f"{rel}: 12-digit project number")
            if BANNED_NEEDLES["corp_host"].lower() in text.lower() or _CORP_HOST_RE.search(text):
                hits.append(f"{rel}: internal corp hostname")
    assert hits == [], f"Found project numbers or corp hostnames in ADK workshops: {hits[:10]}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t1_f01_03_no_copy_dotenv_or_healthz_in_adk_dockerfiles() -> None:
    """T1_F01_03: Zero COPY .env lines and zero reserved health probes in ADK Dockerfiles and upgraded Cloud Run apps."""
    cloud_run_app_dirs = (
        workshop_dir("google-adk-agentcli") / "reference_app",
        workshop_dir("google-adk-agentcli") / "m04_deployment_targets" / "l04_2_deploy_to_cloud_run_with_triggers",
        workshop_dir("google-adk-advanced") / "studio",
        workshop_dir("google-adk-agentcli") / "console",
    )
    hits: list[str] = []
    for slug in (*ADK_WORKSHOPS, "google-adk-shared"):
        for path in git_ls_files(f"workshops/{slug}"):
            if not _is_dockerfile(path):
                continue
            text = _read_text_safe(path) or ""
            rel = path.relative_to(REPO_ROOT).as_posix()
            for lineno, line in enumerate(text.splitlines(), 1):
                if _COPY_DOTENV_RE.search(line):
                    hits.append(f"{rel}:{lineno}: COPY .env disallowed")
                if _HEALTHZ_PATH in line:
                    hits.append(f"{rel}:{lineno}: reserved health path disallowed")

    for app_dir in cloud_run_app_dirs:
        for py_file in find_non_venv_files(app_dir, "*.py"):
            text = _read_text_safe(py_file) or ""
            rel = py_file.relative_to(REPO_ROOT).as_posix()
            for lineno, line in enumerate(text.splitlines(), 1):
                if _CLOUD_RUN_HEALTHZ_RE.search(line):
                    hits.append(f"{rel}:{lineno}: reserved Cloud Run health route disallowed")

    assert hits == [], f"Dockerfile or Cloud Run app hygiene violations found: {hits}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t1_f01_04_git_check_ignore_runtime_and_secret_paths() -> None:
    """T1_F01_04: .gitignore ignores ledgers, lock files, .env, .adk/, sqlite DBs, and uv.lock."""
    paths = (
        ".adk_lab_state.json",
        "workshops/google-adk-basics/.adk_lab_state.json.lock",
        ".env",
        ".adk/x",
        "foo.db",
        "uv.lock",
    )
    not_ignored: list[str] = []
    for candidate in paths:
        res = run_cmd([GIT_BIN, "check-ignore", "-q", candidate])
        if res.returncode != 0:
            not_ignored.append(candidate)
    assert not_ignored == [], f"Expected git check-ignore to ignore runtime/secret paths: {not_ignored}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F01")
def test_t1_f01_05_verify_workshop_gate1_static_guards_pass() -> None:
    """T1_F01_05: tools/verify_workshop.py <slug> --skip-scripts --strict-docs passes Gate 1 for all 4 ADK slugs."""
    for slug in ADK_WORKSHOPS:
        res = run_verify_workshop(slug, "--skip-scripts", "--strict-docs")
        assert res.returncode == 0, f"verify_workshop failed for {slug}:\n{res.combined_output}"
        assert "[PASS]" in res.combined_output, f"Expected [PASS] gate status for {slug}:\n{res.combined_output}"


# ==============================================================================
# F02 — ADK 2.15.x Version, Symbol, CLI & Conformance Spike (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t1_f02_01_pyproject_pins_adk_215_and_required_deps() -> None:
    """T1_F02_01: All 4 ADK pyproject.toml pin google-adk 2.15.*, editable adk-lab, and GCP direct deps."""
    for slug in ADK_WORKSHOPS:
        pyproject = workshop_dir(slug) / "pyproject.toml"
        assert pyproject.is_file(), f"Missing {pyproject}"
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        deps = [str(d) for d in data.get("project", {}).get("dependencies", [])]
        adk_specs = [d for d in deps if d.startswith("google-adk")]
        assert adk_specs, f"{slug}/pyproject.toml missing google-adk dependency"
        assert any("==2.15." in spec or "==2.15.*" in spec for spec in adk_specs), (
            f"{slug}/pyproject.toml must pin google-adk to 2.15.* (found {adk_specs})"
        )
        assert any(d.startswith("adk-lab") for d in deps), f"{slug}/pyproject.toml missing adk-lab dependency"
        uv_sources = data.get("tool", {}).get("uv", {}).get("sources", {})
        adk_src = uv_sources.get("adk-lab", {})
        assert adk_src.get("path") == "../google-adk-shared", (
            f"{slug}/pyproject.toml [tool.uv.sources] adk-lab path mismatch: {adk_src}"
        )
        if slug == "google-adk-basics":
            assert any(d.startswith("google-cloud-firestore") for d in deps), (
                "google-adk-basics/pyproject.toml must declare google-cloud-firestore"
            )
        if slug in ("google-adk-intermediate", "google-adk-advanced"):
            assert any(d.startswith("google-cloud-dlp") for d in deps), (
                f"{slug}/pyproject.toml must declare google-cloud-dlp"
            )
        if slug == "google-adk-agentcli":
            assert any(d.startswith("google-agents-cli") for d in deps), (
                "google-adk-agentcli/pyproject.toml must declare google-agents-cli"
            )


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t1_f02_02_workshop_venvs_run_python312_and_adk_215() -> None:
    """T1_F02_02: All 4 ADK workshop virtualenvs run Python 3.12 with google-adk 2.15.x (and google-agents-cli in agentcli)."""
    snippet = """
    import importlib.metadata, json, sys
    try:
        agents_cli_ver = importlib.metadata.version("google-agents-cli")
    except importlib.metadata.PackageNotFoundError:
        agents_cli_ver = None
    print(json.dumps({
        "py": list(sys.version_info[:2]),
        "adk": importlib.metadata.version("google-adk"),
        "agents_cli": agents_cli_ver,
    }))
    """
    for slug in ADK_WORKSHOPS:
        res = run_python_snippet(slug, snippet)
        assert res.returncode == 0, f"Version probe failed in {slug}:\n{res.combined_output}"
        info = json.loads(res.stdout.strip().splitlines()[-1])
        assert tuple(info["py"]) == (3, 12), f"{slug} venv Python version is {info['py']} (expected 3.12)"
        assert str(info["adk"]).startswith("2.15."), f"{slug} google-adk version is {info['adk']} (expected 2.15.*)"
        if slug == "google-adk-agentcli":
            assert info["agents_cli"], (
                "google-adk-agentcli venv is missing installed google-agents-cli package"
            )


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t1_f02_03_adk_215_public_symbols_import_cleanly() -> None:
    """T1_F02_03: All required ADK 2.15.x public symbols import cleanly in advanced and basics venvs."""
    adv_snippet = """
    from google.adk.agents import LlmAgent, BaseAgent, RunConfig
    from google.adk.agents.run_config import StreamingMode
    from google.adk.apps import App
    from google.adk.artifacts import GcsArtifactService
    from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
    from google.adk.evaluation.agent_evaluator import AgentEvaluator
    from google.adk.events import RequestInput
    from google.adk.integrations.bigquery import BigQueryToolset
    from google.adk.integrations.model_armor import ModelArmorPlugin
    from google.adk.optimization.gepa_root_agent_optimizer import GEPARootAgentOptimizer
    from google.adk.plugins import (
        BigQueryAgentAnalyticsPlugin,
        ReflectAndRetryToolPlugin,
        ToolCallIntegrityPlugin,
    )
    from google.adk.runners import Runner
    from google.adk.telemetry import TelemetryConfig
    from google.adk.workflow import JoinNode, Workflow

    symbols = [
        LlmAgent, BaseAgent, App, Runner, RunConfig, Workflow, JoinNode, RequestInput,
        BigQueryToolset, GcsArtifactService, ModelArmorPlugin, BigQueryAgentAnalyticsPlugin,
        ToolCallIntegrityPlugin, ReflectAndRetryToolPlugin, StreamingMode, AgentEvaluator,
        GEPARootAgentOptimizer, TelemetryConfig, NestedAgentLoader,
    ]
    assert all(sym is not None for sym in symbols)
    print(f"OK:{len(symbols)}")
    """
    res_adv = run_python_snippet("google-adk-advanced", adv_snippet)
    assert res_adv.returncode == 0 and "OK:19" in res_adv.stdout, (
        f"Advanced ADK 2.15 symbol import check failed:\n{res_adv.combined_output}"
    )

    basics_snippet = """
    from google.adk.integrations.firestore import FirestoreSessionService
    assert FirestoreSessionService is not None
    print("OK_FIRESTORE")
    """
    res_basics = run_python_snippet("google-adk-basics", basics_snippet)
    assert res_basics.returncode == 0 and "OK_FIRESTORE" in res_basics.stdout, (
        f"Basics FirestoreSessionService import failed:\n{res_basics.combined_output}"
    )


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t1_f02_04_adk_cli_subcommands_help_exit_zero() -> None:
    """T1_F02_04: ADK 2.15 `adk` and `agents-cli` subcommand --help calls exit 0 and print usage."""
    adk_bin = workshop_dir("google-adk-basics") / ".venv" / "bin" / "adk"
    py_bin = workshop_python("google-adk-basics")
    assert adk_bin.is_file(), f"Missing adk CLI binary: {adk_bin}"
    subcommands = (
        ("--help",),
        ("deploy", "agent_engine", "--help"),
        ("deploy", "cloud_run", "--help"),
        ("deploy", "gke", "--help"),
        ("optimize", "--help"),
        ("test", "--help"),
        ("generate_agent_card", "--help"),
        ("telemetry", "--help"),
        ("conformance", "--help"),
    )
    for args in subcommands:
        res = run_cmd([str(py_bin), str(adk_bin), *args], timeout=45)
        assert res.returncode == 0, f"adk {' '.join(args)} failed (rc={res.returncode}):\n{res.combined_output}"
        assert "Usage:" in res.stdout or "usage:" in res.stdout.lower(), (
            f"Expected usage help from `adk {' '.join(args)}`; got:\n{res.stdout[:300]}"
        )

    agents_cli_bin = workshop_dir("google-adk-agentcli") / ".venv" / "bin" / "agents-cli"
    assert agents_cli_bin.is_file(), f"Missing agents-cli binary in agentcli venv: {agents_cli_bin}"
    isolated_env = clean_env(strip_gcp_creds=True)
    ver_res = run_cmd([str(agents_cli_bin), "--version"], env=isolated_env, timeout=45)
    assert ver_res.returncode == 0 and "agents-cli" in ver_res.stdout.lower(), (
        f"agents-cli --version failed (rc={ver_res.returncode}):\n{ver_res.combined_output}"
    )
    for cli_args in (
        ("--help",),
        ("scaffold", "--help"),
        ("eval", "--help"),
        ("deploy", "--help"),
        ("publish", "--help"),
    ):
        res = run_cmd([str(agents_cli_bin), *cli_args], env=isolated_env, timeout=45)
        assert res.returncode == 0, (
            f"agents-cli {' '.join(cli_args)} failed (rc={res.returncode}):\n{res.combined_output}"
        )
        assert "usage:" in res.stdout.lower(), (
            f"Expected usage help from `agents-cli {' '.join(cli_args)}`; got:\n{res.stdout[:300]}"
        )


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F02")
def test_t1_f02_05_nested_agent_loader_discovers_lessons_ignores_hubs(tmp_path: Path) -> None:
    """T1_F02_05: NestedAgentLoader loads mNN/lNN_M lessons cleanly and ignores lectures/ and infra/."""
    lesson_dir = tmp_path / "m01_probe" / "l01_1_probe"
    lesson_dir.mkdir(parents=True)
    (tmp_path / "lectures").mkdir()
    (tmp_path / "lectures" / "README.md").write_text("# Lectures\n", encoding="utf-8")
    (tmp_path / "infra").mkdir()
    (tmp_path / "infra" / "main.tf").write_text("# tf\n", encoding="utf-8")
    (lesson_dir / "__init__.py").write_text("from . import agent\n", encoding="utf-8")
    (lesson_dir / "agent.py").write_text(
        "from google.adk.agents import LlmAgent\n"
        "root_agent = LlmAgent(name='probe_agent', model='gemini-3.8-flash', instruction='Hi')\n",
        encoding="utf-8",
    )

    snippet = f"""
    import json
    from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader

    loader = NestedAgentLoader({str(tmp_path)!r})
    listed = sorted(loader.list_agents())
    agent = loader.load_agent("m01_probe.l01_1_probe")
    print(json.dumps({{"listed": listed, "name": getattr(agent, "name", None)}}))
    """
    res = run_python_snippet("google-adk-basics", snippet)
    assert res.returncode == 0, f"NestedAgentLoader probe failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["name"] == "probe_agent"
    assert "m01_probe.l01_1_probe" in data["listed"], (
        f"NestedAgentLoader.list_agents() did not discover 'm01_probe.l01_1_probe': {data['listed']}"
    )
    assert not any("lectures" in item or "infra" in item for item in data["listed"]), (
        f"Non-agent hubs leaked into NestedAgentLoader.list_agents(): {data['listed']}"
    )


# ==============================================================================
# F03 — Installable `adk_lab` Shared Package (6 Tests, phase0)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t1_f03_01_adk_lab_modules_and_pricing_json_importable() -> None:
    """T1_F03_01: All 10 adk_lab Python modules import cleanly and pricing.json parses as non-empty JSON."""
    snippet = """
    import importlib, importlib.resources, json

    modules = (
        "adk_lab",
        "adk_lab.config",
        "adk_lab.preflight",
        "adk_lab.offline",
        "adk_lab.fakes",
        "adk_lab.demo",
        "adk_lab.events",
        "adk_lab.usage",
        "adk_lab.ledger",
        "adk_lab.teardown",
        "adk_lab.sanitizer",
    )
    for mod in modules:
        importlib.import_module(mod)

    pricing_raw = importlib.resources.files("adk_lab").joinpath("pricing.json").read_text(encoding="utf-8")
    pricing = json.loads(pricing_raw)
    assert isinstance(pricing, dict) and len(pricing) > 0
    print(f"OK:{len(modules)}:{len(pricing)}")
    """
    res = run_python_snippet("google-adk-shared", snippet)
    assert res.returncode == 0 and "OK:11:" in res.stdout, (
        f"adk_lab module/pricing import check failed:\n{res.combined_output}"
    )


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t1_f03_02_shared_pytest_suite_passes_under_5s() -> None:
    """T1_F03_02: workshops/google-adk-shared unit test suite passes in under 5 seconds."""
    res = run_in_workshop_venv(
        "google-adk-shared",
        ["-m", "pytest", "-p", "no:cacheprovider", str(SHARED_WORKSHOP_DIR / "tests"), "-q"],
        cwd=SHARED_WORKSHOP_DIR,
        timeout=30,
    )
    assert res.returncode == 0, f"google-adk-shared pytest failed:\n{res.combined_output}"
    assert "passed" in res.stdout, f"Expected passing tests summary:\n{res.combined_output}"
    assert res.elapsed_sec < 5.0, (
        f"google-adk-shared pytest took {res.elapsed_sec:.2f}s (budget < 5.0s)"
    )


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t1_f03_03_adk_lab_config_defaults_secure_and_ga() -> None:
    """T1_F03_03: adk_lab.config resolves GA default model, us-central1, enterprise/vertex, and span capture false."""
    snippet = """
    import json
    from adk_lab import config as cfg_mod

    cfg = cfg_mod.AdkLabConfig.from_env(environ={})
    print(json.dumps({
        "gemini_model": cfg.gemini_model,
        "location": cfg.location,
        "use_enterprise": getattr(cfg, "use_enterprise", getattr(cfg, "use_vertexai", True)),
        "capture": cfg.capture_message_content_in_spans,
    }))
    """
    res = run_python_snippet("google-adk-shared", snippet, strip_gcp_creds=True)
    assert res.returncode == 0, f"adk_lab.config default check failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["gemini_model"] == "gemini-3.8-flash"
    assert data["location"] == "us-central1"
    assert data["use_enterprise"] is True
    assert data["capture"] is False


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t1_f03_04_scripted_llm_v2_turns_and_zero_fake_cache_tokens() -> None:
    """T1_F03_04: ScriptedLlm v2 executes scripted tool/transfer/confirmation/JSON turns with 0 fake cache tokens."""
    snippet = """
    import asyncio, json
    from pydantic import BaseModel
    from google.adk.agents import LlmAgent
    from google.adk.apps import App, ResumabilityConfig
    from google.adk.runners import InMemoryRunner
    from google.adk.tools import FunctionTool
    from google.genai import types
    from adk_lab.offline import ScriptedLlm, activate_offline_mode, patch_agent_models

    activate_offline_mode(True)

    def lookup_kpi(metric: str) -> dict:
        return {"metric": metric, "value": 42}

    def approve_export(target: str) -> dict:
        return {"exported": target}

    class MetricOut(BaseModel):
        metric: str
        value: int

    async def main():
        # 1. Tool call + final answer + cache token check
        agent1 = LlmAgent(
            name="tool_agent",
            model="gemini-3.8-flash",
            instruction="Use lookup_kpi.",
            tools=[FunctionTool(lookup_kpi)],
        )
        llm1 = ScriptedLlm(script_data={
            "turns": [
                {"function_call": {"name": "lookup_kpi", "args": {"metric": "gmv"}}},
                {"text": "[offline] GMV is 42"},
            ]
        })
        patch_agent_models(agent1, llm1)
        r1 = InMemoryRunner(agent=agent1, app_name="e2e_tool")
        s1 = await r1.session_service.create_session(app_name="e2e_tool", user_id="u1")
        cached_counts = []
        final_texts = []
        async for ev in r1.run_async(
            user_id="u1",
            session_id=s1.id,
            new_message=types.Content(role="user", parts=[types.Part(text="Check GMV")]),
        ):
            um = getattr(ev, "usage_metadata", None)
            if um is not None:
                cached_counts.append(getattr(um, "cached_content_token_count", 0))
            if ev.is_final_response() and ev.content and ev.content.parts:
                final_texts.append("".join(p.text or "" for p in ev.content.parts))

        # 2. Transfer to sub-agent
        sub = LlmAgent(name="specialist", model="gemini-3.8-flash", instruction="Answer directly.")
        coord = LlmAgent(
            name="coordinator",
            model="gemini-3.8-flash",
            instruction="Route to specialist.",
            sub_agents=[sub],
        )
        llm2 = ScriptedLlm(script_data={
            "turns": [
                {"transfer_to_agent": "specialist"},
                {"text": "[offline] specialist handled"},
            ]
        })
        patch_agent_models(coord, llm2)
        r2 = InMemoryRunner(agent=coord, app_name="e2e_xfer")
        s2 = await r2.session_service.create_session(app_name="e2e_xfer", user_id="u1")
        authors = []
        async for ev in r2.run_async(
            user_id="u1",
            session_id=s2.id,
            new_message=types.Content(role="user", parts=[types.Part(text="Transfer please")]),
        ):
            authors.append(ev.author)

        # 3. Confirmation request
        conf_agent = LlmAgent(
            name="conf_agent",
            model="gemini-3.8-flash",
            instruction="Request approval.",
            tools=[FunctionTool(approve_export, require_confirmation=True)],
        )
        llm3 = ScriptedLlm(script_data={
            "turns": [{"function_call": {"name": "approve_export", "args": {"target": "bq"}}}]
        })
        app3 = App(
            name="e2e_conf",
            root_agent=conf_agent,
            resumability_config=ResumabilityConfig(is_resumable=True),
        )
        patch_agent_models(app3, llm3)
        r3 = InMemoryRunner(app=app3)
        s3 = await r3.session_service.create_session(app_name="e2e_conf", user_id="u1")
        got_confirmation = False
        async for ev in r3.run_async(
            user_id="u1",
            session_id=s3.id,
            new_message=types.Content(role="user", parts=[types.Part(text="Export")]),
        ):
            if ev.actions and getattr(ev.actions, "requested_tool_confirmations", None):
                got_confirmation = True

        # 4. Structured JSON output
        json_agent = LlmAgent(
            name="json_agent",
            model="gemini-3.8-flash",
            instruction="Emit JSON.",
            output_schema=MetricOut,
        )
        llm4 = ScriptedLlm(script_data={
            "turns": [{"json": {"metric": "orders", "value": 7}}],
            "schema_response": {"metric": "orders", "value": 7},
        })
        patch_agent_models(json_agent, llm4)
        r4 = InMemoryRunner(agent=json_agent, app_name="e2e_json")
        s4 = await r4.session_service.create_session(app_name="e2e_json", user_id="u1")
        json_out = ""
        async for ev in r4.run_async(
            user_id="u1",
            session_id=s4.id,
            new_message=types.Content(role="user", parts=[types.Part(text="Orders")]),
        ):
            if ev.is_final_response() and ev.content and ev.content.parts:
                json_out = "".join(p.text or "" for p in ev.content.parts)

        print(json.dumps({
            "final_texts": final_texts,
            "cached_counts": cached_counts,
            "authors": authors,
            "got_confirmation": got_confirmation,
            "parsed_json": json.loads(json_out),
        }))

    asyncio.run(main())
    """
    res = run_python_snippet("google-adk-shared", snippet, env={"ADK_OFFLINE": "1"})
    assert res.returncode == 0, f"ScriptedLlm v2 exercise failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert any("GMV is 42" in t for t in data["final_texts"]), f"Unexpected tool response: {data}"
    assert all(c in (0, None) for c in data["cached_counts"]), (
        f"Fabricated non-zero cached_content_token_count detected: {data['cached_counts']}"
    )
    assert "specialist" in data["authors"], f"Expected transfer to specialist: {data['authors']}"
    assert data["got_confirmation"] is True, "Expected confirmation request event"
    assert data["parsed_json"] == {"metric": "orders", "value": 7}


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t1_f03_05_all_9_adk_lab_fakes_return_offline_labeled_outputs() -> None:
    """T1_F03_05: All 9 GCP service fakes return deterministic [offline]-labeled outputs when enabled."""
    snippet = """
    import asyncio, json
    from adk_lab import fakes
    from adk_lab.offline import activate_offline_mode

    activate_offline_mode(True)
    registry = getattr(fakes, "ALL_FAKE_CLASSES", None)
    if registry is None:
        names = [
            "FakeBigQueryClient", "FakeGcsClient", "FakeFirestoreClient",
            "FakeDlpClient", "FakeKnowledgeCatalogClient", "FakeModelArmorClient",
            "FakeSpannerClient", "FakePubSubClient", "FakeEventarcClient",
        ]
        registry = [(n, getattr(fakes, n)) for n in names]

    checked = {}
    for label, cls in registry:
        inst = cls()
        out_text = ""
        if hasattr(inst, "format_rows") and hasattr(inst, "query"):
            rows = inst.query("SELECT * FROM orders")
            out_text = str(inst.format_rows(rows))
        elif hasattr(inst, "download_text") and hasattr(inst, "upload_text"):
            out_text = str(inst.upload_text("b", "k.txt", "hello"))
        elif hasattr(inst, "set_doc") and hasattr(inst, "format_usage"):
            out_text = str(inst.set_doc("sessions", "s1", {"ok": True}))
        elif hasattr(inst, "deidentify_text"):
            res = inst.deidentify_text("Email a@example.com")
            out_text = str(res["formatted"] if isinstance(res, dict) and "formatted" in res else res)
        elif hasattr(inst, "format_aspects"):
            out_text = str(inst.format_aspects("adk_workshop.thelook_users_copy"))
        elif hasattr(inst, "sanitize_user_prompt"):
            res = asyncio.run(
                inst.sanitize_user_prompt({"name": "tpl-1", "user_prompt_data": {"text": "hello world"}})
            )
            out_text = str(getattr(getattr(res, "sanitization_result", res), "summary", res))
        elif hasattr(inst, "execute_sql") and hasattr(inst, "format_rows"):
            rows = inst.execute_sql("SELECT * FROM orders")
            out_text = str(inst.format_rows(rows))
        elif hasattr(inst, "publish") and hasattr(inst, "pull"):
            inst.publish("orders", "ping")
            pulled = inst.pull("orders-sub")
            out_text = str(inst.format_messages(pulled) if hasattr(inst, "format_messages") else pulled)
        elif hasattr(inst, "publish_event"):
            inst.publish_event("bus", event_type="order.created", source="thelook", data={"id": 1})
            out_text = str(inst.format_events() if hasattr(inst, "format_events") else inst.published_events)
        else:
            out_text = repr(inst)
        checked[str(label)] = "[offline]" in out_text.lower()

    print(json.dumps({"count": len(registry), "checked": checked}))
    """
    res = run_python_snippet("google-adk-shared", snippet, env={"ADK_OFFLINE": "1"})
    assert res.returncode == 0, f"adk_lab.fakes offline exercise failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["count"] == 9, f"Expected 9 GCP service fakes, found {data['count']}"
    assert all(data["checked"].values()), f"Some fakes omitted [offline] label: {data['checked']}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t1_f03_06_ledger_and_teardown_dry_run_cover_all_10_categories(tmp_path: Path) -> None:
    """T1_F03_06: adk_lab.ledger + teardown dry-run handle all 10 resource categories under isolated ledger."""
    ledger_file = tmp_path / "e2e_ledger.json"
    snippet = f"""
    import json
    from pathlib import Path
    from adk_lab import ledger, teardown

    lpath = Path({str(ledger_file)!r})
    default_kinds = (
        "agent_runtime_engine",
        "cloud_run_service",
        "pubsub_topic",
        "eventarc_trigger",
        "model_armor_template",
        "agent_registry_entry",
        "vertex_context_cache",
        "gcs_prefix",
        "bq_table",
        "firestore_session_doc",
    )
    kinds = list(getattr(teardown, "SUPPORTED_RESOURCE_KINDS", default_kinds))
    assert len(kinds) >= 10, f"Expected >= 10 supported teardown kinds, got {{len(kinds)}}: {{kinds}}"
    for idx, kind in enumerate(kinds):
        ledger.record_resource(
            kind,
            f"e2e-res-{{idx}}",
            "e2e-owner",
            {{"category": kind, "purge_sessions_and_memory": True}},
            ledger_path=lpath,
        )

    listed = ledger.list_resources(owner_tag="e2e-owner", ledger_path=lpath)
    summary = teardown.teardown_owner("e2e-owner", ledger_path=lpath, dry_run=True)
    raw = json.loads(lpath.read_text(encoding="utf-8"))
    print(json.dumps({{
        "kinds_count": len(kinds),
        "listed_count": len(listed),
        "raw_valid": isinstance(raw, (dict, list)),
        "summary": summary,
    }}, default=str))
    """
    res = run_python_snippet(
        "google-adk-shared",
        snippet,
        env={"ADK_LAB_LEDGER_PATH": str(ledger_file)},
    )
    assert res.returncode == 0, f"Ledger/teardown 10-category test failed:\n{res.combined_output}"
    data = json.loads(res.stdout.strip().splitlines()[-1])
    assert data["kinds_count"] >= 10
    assert data["listed_count"] == data["kinds_count"]
    assert data["raw_valid"] is True
    summary = data["summary"]
    assert isinstance(summary, dict), f"Expected teardown summary dict, got {type(summary).__name__}"
    assert summary.get("dry_run") is True, f"Expected dry_run=True in teardown summary: {summary}"
    assert summary.get("errors") == [], f"Teardown dry-run reported errors: {summary}"
    assert summary.get("skipped") == [], f"Teardown dry-run skipped canonical kinds: {summary}"
    deleted = summary.get("deleted")
    assert isinstance(deleted, list) and len(deleted) == data["kinds_count"], (
        f"Expected {data['kinds_count']} dry-run deletions, got "
        f"{len(deleted) if isinstance(deleted, list) else deleted!r}: {summary}"
    )
    assert "agent_runtime_engine" in json.dumps(deleted).lower(), (
        f"Expected 'agent_runtime_engine' in deleted entries: {summary}"
    )


# ==============================================================================
# F04 — Shared Terraform Base Module & 4 Workshop `infra/` Roots (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t1_f04_01_shared_terraform_base_module_declares_core_resources() -> None:
    """T1_F04_01: Shared Terraform base module contains all 4 .tf files and required core resources."""
    base_dir = SHARED_WORKSHOP_DIR / "infra" / "modules" / "base"
    for fname in ("main.tf", "variables.tf", "outputs.tf", "versions.tf"):
        assert (base_dir / fname).is_file(), f"Missing shared base Terraform file: {base_dir / fname}"
    hcl = _read_hcl_bundle(base_dir)
    assert 'resource "google_project_service"' in hcl
    assert "disable_on_destroy" in hcl and "false" in hcl
    assert 'resource "google_storage_bucket"' in hcl
    assert "uniform_bucket_level_access" in hcl
    assert "public_access_prevention" in hcl
    assert "lifecycle_rule" in hcl
    assert 'resource "google_bigquery_dataset"' in hcl
    assert "adk_workshop" in hcl and "agent_analytics" in hcl
    assert "default_table_expiration_ms" in hcl
    assert 'resource "google_artifact_registry_repository"' in hcl
    assert 'resource "google_service_account"' in hcl
    assert 'resource "google_billing_budget"' in hcl
    assert 'workshop' in hcl and '"google-adk"' in hcl


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t1_f04_02_four_workshop_infra_roots_reference_base_module() -> None:
    """T1_F04_02: All 4 ADK workshop infra/ roots exist, wire shared base module, and provide CLIs."""
    required = (
        "main.tf",
        "variables.tf",
        "outputs.tf",
        "terraform.tfvars.example",
        "bootstrap.py",
        "teardown.py",
    )
    for slug in ADK_WORKSHOPS:
        infra_dir = workshop_dir(slug) / "infra"
        assert infra_dir.is_dir(), f"Missing infra/ directory for {slug}"
        for fname in required:
            assert (infra_dir / fname).is_file(), f"Missing {infra_dir / fname}"
        main_tf = (infra_dir / "main.tf").read_text(encoding="utf-8")
        assert "../../google-adk-shared/infra/modules/base" in main_tf, (
            f"{slug}/infra/main.tf must reference ../../google-adk-shared/infra/modules/base"
        )


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t1_f04_03_terraform_validate_passes_for_all_4_adk_roots() -> None:
    """T1_F04_03: terraform validate exits 0 with Success! on all 4 ADK infra/ roots."""
    for slug in ADK_WORKSHOPS:
        res = terraform_validate(workshop_dir(slug) / "infra")
        assert res.returncode == 0, f"terraform validate failed for {slug}:\n{res.combined_output}"
        assert "Success!" in res.stdout, f"Expected 'Success!' from terraform validate ({slug}):\n{res.stdout}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t1_f04_04_bootstrap_dry_run_succeeds_without_cloud_calls() -> None:
    """T1_F04_04: bootstrap.py --dry-run exits 0 with non-empty plan and stripped credentials."""
    for slug in ADK_WORKSHOPS:
        script = workshop_dir(slug) / "infra" / "bootstrap.py"
        res = run_cmd(
            [str(TOOLS_PYTHON), str(script), "--dry-run"],
            cwd=workshop_dir(slug),
            env=clean_env(strip_gcp_creds=True),
        )
        assert res.returncode == 0, f"bootstrap.py --dry-run failed for {slug}:\n{res.combined_output}"
        assert res.stdout.strip(), f"bootstrap.py --dry-run printed empty output for {slug}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F04")
def test_t1_f04_05_teardown_dry_run_reports_zero_remaining_active_on_empty_ledger(tmp_path: Path) -> None:
    """T1_F04_05: teardown.py --dry-run exits 0 reporting remaining_active == 0 on empty temp ledger."""
    empty_ledger = tmp_path / "empty_state.json"
    for slug in ADK_WORKSHOPS:
        script = workshop_dir(slug) / "infra" / "teardown.py"
        res = run_cmd(
            [str(TOOLS_PYTHON), str(script), "--dry-run"],
            cwd=workshop_dir(slug),
            env=clean_env(extra={"ADK_LAB_LEDGER_PATH": str(empty_ledger)}, strip_gcp_creds=True),
        )
        assert res.returncode == 0, f"teardown.py --dry-run failed for {slug}:\n{res.combined_output}"
        _assert_teardown_zero_orphans(res.stdout, slug)


# ==============================================================================
# F05 — Opt-in ADK Verification Gates & Supporting Tooling (6 Tests, phase0)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t1_f05_01_adk_gates_unit_test_suite_passes() -> None:
    """T1_F05_01: tools/.venv/bin/pytest tests/test_adk_gates.py -q passes all fixture tests."""
    test_file = REPO_ROOT / "tests" / "test_adk_gates.py"
    assert test_file.is_file(), f"Missing ADK gates test suite: {test_file}"
    res = run_cmd([str(TOOLS_PYTHON), "-m", "pytest", "-p", "no:cacheprovider", str(test_file), "-q"])
    assert res.returncode == 0, f"tests/test_adk_gates.py failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t1_f05_02_adk_link_map_has_valid_deep_https_targets() -> None:
    """T1_F05_02: tools/adk_link_map.json maps every key to a specific deep https:// target (not root)."""
    link_map_path = REPO_ROOT / "tools" / "adk_link_map.json"
    assert link_map_path.is_file(), f"Missing {link_map_path}"
    data = json.loads(link_map_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and len(data) >= 10
    bad_targets: list[str] = []
    for src, dst in data.items():
        if not isinstance(dst, str) or not dst.startswith("https://"):
            bad_targets.append(f"{src} -> {dst!r} (not https)")
            continue
        if dst.rstrip("/") == "https://adk.dev":
            bad_targets.append(f"{src} -> {dst!r} (remapped to bare root)")
    assert bad_targets == [], f"Invalid adk_link_map.json targets: {bad_targets}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t1_f05_03_check_retired_models_covers_slugs_and_display_names() -> None:
    """T1_F05_03: check_retired_models.py passes on google-adk-shared and retired_models.txt covers slugs & display names."""
    retired_txt = REPO_ROOT / "tools" / "retired_models.txt"
    assert retired_txt.is_file(), f"Missing {retired_txt}"
    txt_content = retired_txt.read_text(encoding="utf-8")
    for prefix_parts in (("gemini", "1.0"), ("gemini", "1.5"), ("gemini", "2.0"), ("gemini", "2.5")):
        expected_prefix = "-".join((*prefix_parts, ""))
        assert expected_prefix in txt_content, f"retired_models.txt missing prefix {expected_prefix!r}"
    assert BANNED_NEEDLES["retired_display_25"].lower() in txt_content.lower(), (
        "retired_models.txt must include retired display name entries"
    )
    res = run_cmd(
        [
            str(TOOLS_PYTHON),
            str(REPO_ROOT / "tools" / "check_retired_models.py"),
            "--include-display-names",
            str(SHARED_WORKSHOP_DIR),
        ]
    )
    assert res.returncode == 0, f"check_retired_models failed on google-adk-shared:\n{res.combined_output}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t1_f05_04_adk_lesson_diff_and_check_adk_snippets_cli_help() -> None:
    """T1_F05_04: tools/adk_lesson_diff.py and tools/check_adk_snippets.py have Eri Santos headers and --help."""
    for script_name in ("adk_lesson_diff.py", "check_adk_snippets.py"):
        script_path = REPO_ROOT / "tools" / script_name
        assert script_path.is_file(), f"Missing {script_path}"
        ok, reason = _check_header_ok(script_path)
        assert ok, f"{script_path} license header failure: {reason}"
        res = run_cmd([str(TOOLS_PYTHON), str(script_path), "--help"])
        assert res.returncode == 0, f"{script_name} --help failed:\n{res.combined_output}"
        assert "usage:" in res.stdout.lower()


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t1_f05_05_verify_workshop_help_advertises_adk_flags() -> None:
    """T1_F05_05: tools/verify_workshop.py --help advertises --strict-docs, --skip-scripts, --live-gcp, --force-adk-gold-standard."""
    res = run_verify_workshop("--help")
    assert res.returncode == 0, f"verify_workshop.py --help failed:\n{res.combined_output}"
    for flag in ("--strict-docs", "--skip-scripts", "--live-gcp", "--force-adk-gold-standard"):
        assert flag in res.stdout, f"Missing expected CLI flag {flag} in verify_workshop.py --help"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F05")
def test_t1_f05_06_run_workshop_scripts_discovery_exclusions_and_stub_mode(tmp_path: Path) -> None:
    """T1_F05_06: tools/run_workshop_scripts.py behaviorally excludes all 6 support dirs, injects --offline, and allows EXERCISE_STUB."""
    help_res = run_cmd([str(TOOLS_PYTHON), str(REPO_ROOT / "tools" / "run_workshop_scripts.py"), "--help"])
    assert help_res.returncode == 0 and "--workshop" in help_res.stdout and "--json-report" in help_res.stdout

    # 1. Build a self-contained disposable git repo so the public CLI executes behaviorally
    # without host imports, monkeypatching, or raw source substring checks.
    (tmp_path / "tools").mkdir()
    shutil.copy2(REPO_ROOT / "tools" / "run_workshop_scripts.py", tmp_path / "tools" / "run_workshop_scripts.py")
    probe_ws = tmp_path / "workshops" / "google-adk-probe"
    excluded_dirs = ("adk_lab", "infra", "tests", "studio", "console", "reference_app")
    for excluded in excluded_dirs:
        excl_dir = probe_ws / excluded
        excl_dir.mkdir(parents=True)
        (excl_dir / "demo.py").write_text("raise SystemExit(99)\n", encoding="utf-8")

    ldir = probe_ws / "m01_demo" / "l01_1_hello"
    ldir.mkdir(parents=True)
    (ldir / "demo.py").write_text("import sys\nassert '--offline' in sys.argv\nprint('OK_DEMO')\n", encoding="utf-8")
    (ldir / "solution.py").write_text("import sys\nassert '--offline' in sys.argv\nprint('OK_SOL')\n", encoding="utf-8")
    (ldir / "exercise.py").write_text("raise NotImplementedError('TODO')\n", encoding="utf-8")

    init_res = run_cmd([GIT_BIN, "init", "-q"], cwd=tmp_path)
    assert init_res.returncode == 0, f"git init failed in temp probe repo:\n{init_res.combined_output}"

    report_path = tmp_path / "probe_report.json"
    cli_res = run_cmd(
        [
            str(TOOLS_PYTHON),
            str(tmp_path / "tools" / "run_workshop_scripts.py"),
            "--workshop",
            "google-adk-probe",
            "--json-report",
            str(report_path),
        ],
        cwd=tmp_path,
    )
    assert cli_res.returncode == 0, f"run_workshop_scripts.py behavioral probe failed:\n{cli_res.combined_output}"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["total_scripts"] == 3, f"Excluded support dir leaked into execution: {report}"
    assert report["counts"] == {"PASS": 2, "EXERCISE_STUB": 1, "FAIL": 0, "TIMEOUT": 0}, report
    by_name = {Path(r["script"]).name: r for r in report["results"]}
    assert set(by_name) == {"demo.py", "solution.py", "exercise.py"}
    assert "--offline" in by_name["demo.py"]["args"] and by_name["demo.py"]["status"] == "PASS"
    assert "--offline" in by_name["solution.py"]["args"] and by_name["solution.py"]["status"] == "PASS"
    assert by_name["exercise.py"]["status"] == "EXERCISE_STUB"

    # 2. Verify live repo discovery via isolated TOOLS_PYTHON subprocess across all 5 ADK dirs.
    shared_items = probe_discover_workshop_scripts("google-adk-shared")
    assert shared_items == [], f"Expected 0 runnable scripts in google-adk-shared, got {shared_items}"
    for slug in ADK_WORKSHOPS:
        discovered = probe_discover_workshop_scripts(slug)
        for item in discovered:
            rel = str(item["rel"])
            for excluded in excluded_dirs:
                assert f"/{excluded}/" not in rel, f"Excluded path discovered by run_workshop_scripts: {rel}"
            if item["name"] == "exercise.py":
                assert item["allow_stub"] is True, f"exercise.py should allow EXERCISE_STUB: {rel}"
            if item["name"] == "demo.py":
                assert "--offline" in item["args"], f"demo.py should receive --offline: {rel}"


# ==============================================================================
# F06 — Authoring Kit ADK Profile & Public Doc Manifests (5 Tests, phase0)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t1_f06_01_four_adk_docs_url_manifests_exist_and_non_empty() -> None:
    """T1_F06_01: All 4 ADK workshops provide data/adk_docs_urls.json with >= 10 curated URLs."""
    for slug in ADK_WORKSHOPS:
        urls = _load_manifest_urls(slug)
        assert len(urls) >= 10, f"{slug}/data/adk_docs_urls.json has only {len(urls)} URLs (< 10)"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t1_f06_02_adk_docs_url_manifests_unique_https_public_domains() -> None:
    """T1_F06_02: Every URL in all 4 manifests is unique, https://, and on a public documentation domain."""
    for slug in ADK_WORKSHOPS:
        urls = _load_manifest_urls(slug)
        assert len(urls) == len(set(urls)), f"{slug}/data/adk_docs_urls.json contains duplicate URLs"
        for url in urls:
            assert url.startswith("https://"), f"{slug} manifest URL must use https://: {url!r}"
            host = url.split("://", 1)[1].split("/", 1)[0].lower()
            assert "." in host and not host.endswith(".corp") and not host.endswith(".goog"), (
                f"{slug} manifest URL uses non-public host: {url!r}"
            )


def _run_adk_scaffolder(tmp_path: Path, slug: str = "google-adk-e2e-sample") -> Path:
    scaffolder = resolve_harness_path(
        "skills", "repo-workshop-creator", "scripts", "scaffold_workshop.py", skip_if_missing=True
    )
    res = run_cmd(
        [
            str(TOOLS_PYTHON),
            str(scaffolder),
            "--profile",
            "adk",
            "--slug",
            slug,
            "--title",
            "E2E Sample ADK Workshop",
            "--modules",
            "m01_foundations:Foundations",
            "--lessons-per-module",
            "1",
            "--output-root",
            str(tmp_path),
        ],
        env=clean_env(),
    )
    assert res.returncode == 0, f"scaffold_workshop.py --profile adk failed:\n{res.combined_output}"
    return tmp_path / slug


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t1_f06_03_scaffold_workshop_adk_profile_naming_and_zero_ipynb(tmp_path: Path) -> None:
    """T1_F06_03: scaffold_workshop.py --profile adk emits mNN/lNN_M directories and zero .ipynb files."""
    out_dir = _run_adk_scaffolder(tmp_path)
    assert iter_workshop_notebooks(out_dir) == [], "ADK profile must emit 0 .ipynb files"
    mod_dirs = [d for d in out_dir.iterdir() if d.is_dir() and MODULE_DIR_RE.match(d.name)]
    assert mod_dirs, f"Expected module dir matching MODULE_DIR_RE under {out_dir}"
    lesson_dirs = [c for m in mod_dirs for c in m.iterdir() if c.is_dir() and LESSON_DIR_RE.match(c.name)]
    assert lesson_dirs, f"Expected lesson dir matching LESSON_DIR_RE under {mod_dirs}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t1_f06_04_scaffold_workshop_adk_profile_hubs_and_copyright(tmp_path: Path) -> None:
    """T1_F06_04: ADK scaffolder creates all Reference Hub index files, INSTRUCTOR_GUIDE, and Eri Santos headers."""
    out_dir = _run_adk_scaffolder(tmp_path)
    for rel in (
        "lectures/README.md",
        "architectures/README.md",
        "cheatsheets/README.md",
        "slides/README.md",
        "references/README.md",
        "INSTRUCTOR_GUIDE.md",
    ):
        assert (out_dir / rel).is_file(), f"Scaffolded ADK workshop missing {rel}"
    py_files = find_non_venv_files(out_dir, "*.py")
    assert py_files, "Scaffolded ADK workshop emitted 0 .py files"
    for py_file in py_files:
        ok, reason = _check_header_ok(py_file)
        assert ok, f"Scaffolded {py_file.relative_to(out_dir)} header error: {reason}"


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F06")
def test_t1_f06_05_scaffold_workshop_adk_profile_lesson_bundle_valid(tmp_path: Path) -> None:
    """T1_F06_05: ADK scaffolder generates complete 7-file lesson bundle with valid JSON, AST, and >= 150L README."""
    out_dir = _run_adk_scaffolder(tmp_path)
    lesson_dirs = [
        c
        for m in out_dir.iterdir()
        if m.is_dir() and MODULE_DIR_RE.match(m.name)
        for c in m.iterdir()
        if c.is_dir() and LESSON_DIR_RE.match(c.name)
    ]
    assert lesson_dirs
    ldir = lesson_dirs[0]
    for fname in _STD_LESSON_FILES:
        assert (ldir / fname).is_file(), f"Scaffolded lesson missing {fname}"
    script_data = json.loads((ldir / "offline_script.json").read_text(encoding="utf-8"))
    assert isinstance(script_data, dict)
    readme_lines = len((ldir / "README.md").read_text(encoding="utf-8").splitlines())
    assert readme_lines >= 150, f"Scaffolded lesson README.md has {readme_lines} lines (< 150)"
    for py_file in ldir.glob("*.py"):
        ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))


# ==============================================================================
# F07 — Basics Curriculum & Correctness Fixes (5 Tests, phase1)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t1_f07_01_basics_23_lesson_bundles_and_clean_layout() -> None:
    """T1_F07_01: google-adk-basics has m00_setup/verify_environment.py, 23 7-file lessons, 0 .ipynb, no start-here md."""
    wdir = workshop_dir("google-adk-basics")
    assert (wdir / "m00_setup" / "verify_environment.py").is_file()
    assert not (wdir / "start-here-scaffolding-agents.md").exists()
    assert iter_workshop_notebooks(wdir) == []
    lessons = TARGET_LESSONS["google-adk-basics"]
    assert len(lessons) == EXPECTED_LESSON_COUNTS["google-adk-basics"] == 23
    for rel in lessons:
        ldir = wdir / rel
        assert ldir.is_dir(), f"Missing basics lesson directory: {rel}"
        for fname in _STD_LESSON_FILES:
            assert (ldir / fname).is_file(), f"Missing {rel}/{fname}"


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t1_f07_02_basics_offline_script_run_zero_failures_and_deprecations() -> None:
    """T1_F07_02: basics offline script execution has 0 FAIL, 0 TIMEOUT, 0 deprecations, >= 47 PASS, 23 EXERCISE_STUB."""
    report = cached_workshop_script_report("google-adk-basics")
    counts = report["counts"]
    assert counts["FAIL"] == 0, f"Basics script failures: {[r for r in report['results'] if r['status'] == 'FAIL']}"
    assert counts["TIMEOUT"] == 0
    assert report["lesson_deprecation_warnings"] == 0
    assert counts["PASS"] >= 47, f"Expected >= 47 PASS in basics, got {counts}"
    assert counts["EXERCISE_STUB"] == 23, f"Expected 23 EXERCISE_STUB in basics, got {counts}"


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t1_f07_03_basics_all_23_lessons_load_via_nested_agent_loader() -> None:
    """T1_F07_03: All 23/23 basics lessons load cleanly via ADK NestedAgentLoader."""
    results = probe_agent_loader("google-adk-basics", TARGET_LESSONS["google-adk-basics"], mode="nested")
    failed = {k: v for k, v in results.items() if not v["ok"] or not v["name"]}
    assert failed == {}, f"Basics NestedAgentLoader failures: {failed}"
    assert len(results) == 23


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t1_f07_04_basics_capstone_thelook_analyst_passes_offline_and_grader() -> None:
    """T1_F07_04: Basics capstone l06_4 demo.py, solution.py, and grade.py pass offline referencing TheLook."""
    cap_dir = workshop_dir("google-adk-basics") / CAPSTONE_LESSONS["google-adk-basics"]
    for script in ("demo.py", "solution.py", "grade.py"):
        res = run_in_workshop_venv("google-adk-basics", [str(cap_dir / script), "--offline"], cwd=cap_dir)
        assert res.returncode == 0, f"Basics capstone {script} --offline failed:\n{res.combined_output}"
    cap_text = "\n".join(p.read_text(encoding="utf-8") for p in cap_dir.glob("*.py"))
    assert "bigquery-public-data.thelook_ecommerce" in cap_text


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F07")
def test_t1_f07_05_basics_corrected_api_lessons_match_adk_215_contracts() -> None:
    """T1_F07_05: Basics corrected lessons (l02_1, l03_5, l04_1, l04_3, l05_3, l06_1) enforce ADK 2.15 contracts."""
    wdir = workshop_dir("google-adk-basics")

    def _bundle_text(rel: str) -> str:
        ldir = wdir / rel
        return "\n".join(
            _read_text_safe(p) or "" for p in sorted(ldir.iterdir()) if p.suffix in {".py", ".md", ".yaml", ".yml"}
        )

    l02_1 = _bundle_text("m02_structured_contracts/l02_1_output_schema_and_output_key")
    assert "output_schema" in l02_1 and "tools" in l02_1

    l03_5 = _bundle_text("m03_tools_on_google_cloud/l03_5_code_execution")
    assert "BuiltInCodeExecutor" in l03_5
    assert "VertexAiCodeExecutor" not in "\n".join(
        p.read_text(encoding="utf-8")
        for p in (wdir / "m03_tools_on_google_cloud/l03_5_code_execution").glob("*.py")
    )

    l04_1 = _bundle_text("m04_state_sessions_artifacts/l04_1_session_state_and_templating")
    assert "?}" in l04_1 and "get_session" in l04_1 and ".session.id" in l04_1
    assert "ReadonlyContext.session_id" not in l04_1

    l04_3 = _bundle_text("m04_state_sessions_artifacts/l04_3_persistent_sessions")
    assert "FirestoreSessionService" in l04_3 and "db_url" in l04_3
    assert "db_uri" not in l04_3

    l05_3 = _bundle_text("m05_model_context_protocol/l05_3_google_cloud_managed_mcp")
    assert "roles/mcp.toolUser" in l05_3

    yaml_path = wdir / "m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/root_agent.yaml"
    assert yaml_path.is_file(), f"Missing {yaml_path}"
    parsed = parse_yaml_via_venv(yaml_path, slug="google-adk-basics")
    assert isinstance(parsed, dict)
    assert "module:" not in yaml_path.read_text(encoding="utf-8")


# ==============================================================================
# F08 — Basics Reference Hubs, `infra/`, Tests & Live Smoke (5 Tests, phase1)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t1_f08_01_basics_verify_workshop_gold_standard_passes() -> None:
    """T1_F08_01: verify_workshop.py google-adk-basics --strict-docs passes with gold-standard gates active."""
    flags = probe_adk_gold_standard_flags()
    assert flags.get("google-adk-basics") is True, f"ADK_GOLD_STANDARD['google-adk-basics'] is False: {flags}"
    res = run_verify_workshop("google-adk-basics", "--strict-docs", env=_env_without_force_gold())
    assert res.returncode == 0, f"Basics verify_workshop failed:\n{res.combined_output}"
    assert "[PASS] 4." in res.stdout and "gold-standard" in res.stdout.lower(), (
        f"ADK_GOLD_STANDARD['google-adk-basics'] did not execute gold-standard Gate 4:\n{res.stdout}"
    )


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t1_f08_02_basics_reference_hubs_counts_and_line_minimums() -> None:
    """T1_F08_02: Basics Reference Hubs meet exact file counts, line minimums, and chart asset floor."""
    _assert_hub_structure_and_minimums("google-adk-basics")


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t1_f08_03_basics_workshop_pytest_suite_passes() -> None:
    """T1_F08_03: workshops/google-adk-basics/.venv/bin/pytest passes."""
    res = run_in_workshop_venv("google-adk-basics", ["-m", "pytest", "-p", "no:cacheprovider", "tests", "-q"], timeout=180)
    assert res.returncode == 0, f"Basics pytest suite failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t1_f08_04_basics_infra_firestore_search_and_synthetic_policies() -> None:
    """T1_F08_04: Basics infra/ validates, dry-runs cleanly, and declares Firestore, Cloud SQL toggle, and Search over data/."""
    wdir = workshop_dir("google-adk-basics")
    infra_dir = wdir / "infra"
    assert terraform_validate(infra_dir).returncode == 0
    boot = run_cmd([str(TOOLS_PYTHON), str(infra_dir / "bootstrap.py"), "--dry-run"], env=clean_env(strip_gcp_creds=True))
    assert boot.returncode == 0
    hcl = _read_hcl_bundle(infra_dir).lower()
    assert "firestore" in hcl, "Basics infra/ must declare Firestore database"
    assert "sql" in hcl, "Basics infra/ must declare optional Cloud SQL toggle"
    assert "discovery_engine" in hcl or "search" in hcl, "Basics infra/ must declare Vertex AI Search data store"
    policy_files = [
        p
        for p in find_non_venv_files(wdir / "data", "*")
        if p.name != "adk_docs_urls.json"
    ]
    assert policy_files, "Basics data/ must include synthetic TheLook policy files for Vertex AI Search"


@pytest.mark.tier1
@pytest.mark.phase1
@pytest.mark.feature("F08")
def test_t1_f08_05_basics_url_manifest_coverage_and_live_smoke_list() -> None:
    """T1_F08_05: 100% of basics manifest URLs appear in Markdown and live_smoke.txt points to valid demo.py files."""
    manifest_urls = _load_manifest_urls("google-adk-basics")
    missing = find_missing_manifest_urls(manifest_urls, iter_adk_md_files("google-adk-basics"))
    assert missing == [], f"Unlinked URLs in google-adk-basics: {missing[:10]}"

    wdir = workshop_dir("google-adk-basics")
    for entry in _read_live_smoke_entries("google-adk-basics"):
        demo_path = _resolve_smoke_demo(wdir, entry)
        assert demo_path.is_file(), f"Basics live_smoke.txt target missing: {entry} -> {demo_path}"


# ==============================================================================
# F09 — Intermediate Curriculum & Correctness Fixes (5 Tests, phase2)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t1_f09_01_intermediate_25_lesson_bundles_including_m90_and_task_mode() -> None:
    """T1_F09_01: google-adk-intermediate has 6 modules + m90 appendix, 25 7-file lessons, 0 .ipynb."""
    wdir = workshop_dir("google-adk-intermediate")
    assert iter_workshop_notebooks(wdir) == []
    lessons = TARGET_LESSONS["google-adk-intermediate"]
    assert len(lessons) == EXPECTED_LESSON_COUNTS["google-adk-intermediate"] == 25
    assert "m03_multi_agent_delegation/l03_2_task_mode_delegation" in lessons
    for rel in lessons:
        ldir = wdir / rel
        assert ldir.is_dir(), f"Missing intermediate lesson: {rel}"
        for fname in _STD_LESSON_FILES:
            assert (ldir / fname).is_file(), f"Missing {rel}/{fname}"


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t1_f09_02_intermediate_offline_run_and_exact_m90_deprecations() -> None:
    """T1_F09_02: Intermediate offline run has 0 FAIL/TIMEOUT and deprecations exclusively in the 3 m90_* lessons."""
    report = cached_workshop_script_report("google-adk-intermediate")
    counts = report["counts"]
    assert counts["FAIL"] == 0, f"Intermediate failures: {[r for r in report['results'] if r['status'] == 'FAIL']}"
    assert counts["TIMEOUT"] == 0
    depr_lessons = {
        Path(r["script"]).parent.name
        for r in report["results"]
        if r.get("deprecation_warnings")
    }
    assert depr_lessons == set(DEPR_APPENDIX_LESSONS), (
        f"Expected deprecations strictly from {set(DEPR_APPENDIX_LESSONS)}, got {depr_lessons}"
    )


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t1_f09_03_intermediate_all_25_lessons_load_via_nested_agent_loader() -> None:
    """T1_F09_03: All 25/25 intermediate lessons load cleanly via ADK NestedAgentLoader."""
    results = probe_agent_loader("google-adk-intermediate", TARGET_LESSONS["google-adk-intermediate"], mode="nested")
    failed = {k: v for k, v in results.items() if not v["ok"] or not v["name"]}
    assert failed == {}, f"Intermediate NestedAgentLoader failures: {failed}"
    assert len(results) == 25


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t1_f09_04_intermediate_hitl_and_lro_resume_lessons_pass_offline() -> None:
    """T1_F09_04: HITL/LRO resume lessons (l02_3, l05_1, l05_2) pass offline using canonical FunctionResponse resume."""
    wdir = workshop_dir("google-adk-intermediate")
    targets = (
        "m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input",
        "m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume",
        "m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs",
    )
    for rel in targets:
        ldir = wdir / rel
        for script in ("demo.py", "solution.py"):
            res = run_in_workshop_venv("google-adk-intermediate", [str(ldir / script), "--offline"], cwd=ldir)
            assert res.returncode == 0, f"{rel}/{script} --offline failed:\n{res.combined_output}"

    l05_1_code = "\n".join(p.read_text(encoding="utf-8") for p in (wdir / targets[1]).glob("*.py"))
    assert "adk_request_confirmation" in l05_1_code or "requested_tool_confirmations" in l05_1_code
    assert "FunctionResponse" in l05_1_code
    assert "event.tool_confirmation" not in l05_1_code

    l05_2_code = "\n".join(p.read_text(encoding="utf-8") for p in (wdir / targets[2]).glob("*.py"))
    assert "LongRunningFunctionTool" in l05_2_code and "FunctionResponse" in l05_2_code


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F09")
def test_t1_f09_05_intermediate_delegation_guardrails_events_and_capstone() -> None:
    """T1_F09_05: Intermediate l01_5, l03_2, l04_2, l04_5, l05_4, and capstone l06_1 pass offline & contract checks."""
    wdir = workshop_dir("google-adk-intermediate")
    rels = (
        "m01_workflow_graphs/l01_5_loops_and_self_correction",
        "m03_multi_agent_delegation/l03_2_task_mode_delegation",
        "m04_callbacks_and_guardrails/l04_2_tool_guardrails",
        "m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog",
        "m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc",
        CAPSTONE_LESSONS["google-adk-intermediate"],
    )
    for rel in rels:
        ldir = wdir / rel
        for script in ("demo.py", "solution.py"):
            res = run_in_workshop_venv("google-adk-intermediate", [str(ldir / script), "--offline"], cwd=ldir)
            assert res.returncode == 0, f"{rel}/{script} --offline failed:\n{res.combined_output}"

    cap_dir = wdir / CAPSTONE_LESSONS["google-adk-intermediate"]
    grade_res = run_in_workshop_venv("google-adk-intermediate", [str(cap_dir / "grade.py"), "--offline"], cwd=cap_dir)
    assert grade_res.returncode == 0, f"Intermediate capstone grade.py failed:\n{grade_res.combined_output}"

    assert "output_key" in "\n".join(p.read_text(encoding="utf-8") for p in (wdir / rels[0]).glob("*.py"))
    l03_2_py = "\n".join(p.read_text(encoding="utf-8") for p in (wdir / rels[1]).glob("*.py"))
    assert "task" in l03_2_py and "finish_task" in l03_2_py
    l04_2_all = "\n".join(p.read_text(encoding="utf-8") for p in (wdir / rels[2]).iterdir() if p.suffix in {".py", ".md"})
    l04_2_low = l04_2_all.lower()
    assert "after_tool_callback" in l04_2_all and "dlp" in l04_2_low
    assert any(phrase in l04_2_low for phrase in _DLP_RULE_PHRASES), (
        "intermediate l04_2 must explicitly label DLP-before-Model-Armor as a repo/workshop/blueprint rule"
    )
    l04_5_py = "\n".join(p.read_text(encoding="utf-8") for p in (wdir / rels[3]).glob("*.py"))
    assert "aspect" in l04_5_py.lower() or "catalog" in l04_5_py.lower()
    l05_4_all = "\n".join(p.read_text(encoding="utf-8") for p in (wdir / rels[4]).iterdir() if p.suffix in {".py", ".md"})
    assert "PubSubToolset" in l05_4_all and "EventarcToolset" in l05_4_all


# ==============================================================================
# F10 — Intermediate Reference Hubs, `infra/`, Tests & Live Smoke (5 Tests, phase2)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t1_f10_01_intermediate_verify_workshop_gold_standard_passes() -> None:
    """T1_F10_01: verify_workshop.py google-adk-intermediate --strict-docs passes with gold-standard active."""
    flags = probe_adk_gold_standard_flags()
    assert flags.get("google-adk-intermediate") is True, (
        f"ADK_GOLD_STANDARD['google-adk-intermediate'] is False: {flags}"
    )
    res = run_verify_workshop("google-adk-intermediate", "--strict-docs", env=_env_without_force_gold())
    assert res.returncode == 0, f"Intermediate verify_workshop failed:\n{res.combined_output}"
    assert "[PASS] 4." in res.stdout and "gold-standard" in res.stdout.lower(), (
        f"ADK_GOLD_STANDARD['google-adk-intermediate'] did not execute gold-standard Gate 4:\n{res.stdout}"
    )


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t1_f10_02_intermediate_reference_hubs_counts_and_line_minimums() -> None:
    """T1_F10_02: Intermediate Reference Hubs meet exact file counts, line minimums, and asset floor."""
    _assert_hub_structure_and_minimums("google-adk-intermediate")


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t1_f10_03_intermediate_workshop_pytest_suite_passes() -> None:
    """T1_F10_03: workshops/google-adk-intermediate/.venv/bin/pytest passes."""
    res = run_in_workshop_venv("google-adk-intermediate", ["-m", "pytest", "-p", "no:cacheprovider", "tests", "-q"], timeout=180)
    assert res.returncode == 0, f"Intermediate pytest suite failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t1_f10_04_intermediate_infra_thelook_copies_catalog_dlp_pubsub_eventarc() -> None:
    """T1_F10_04: Intermediate infra/ validates and declares copied TheLook tables, catalog aspect, DLP, Pub/Sub, Eventarc."""
    infra_dir = workshop_dir("google-adk-intermediate") / "infra"
    assert terraform_validate(infra_dir).returncode == 0
    boot = run_cmd([str(TOOLS_PYTHON), str(infra_dir / "bootstrap.py"), "--dry-run"], env=clean_env(strip_gcp_creds=True))
    assert boot.returncode == 0
    hcl = _read_hcl_bundle(infra_dir).lower()
    assert "thelook" in hcl and ("expiration" in hcl or "adk_workshop" in hcl)
    assert "dataplex" in hcl or "aspect" in hcl
    assert "data_loss_prevention" in hcl or "deidentify" in hcl
    assert "google_pubsub_topic" in hcl and "google_pubsub_subscription" in hcl
    assert "eventarc" in hcl


@pytest.mark.tier1
@pytest.mark.phase2
@pytest.mark.feature("F10")
def test_t1_f10_05_intermediate_url_manifest_coverage_and_live_smoke_excludes_m90() -> None:
    """T1_F10_05: 100% of intermediate manifest URLs linked and live_smoke.txt excludes m90_* appendix."""
    manifest_urls = _load_manifest_urls("google-adk-intermediate")
    missing = find_missing_manifest_urls(manifest_urls, iter_adk_md_files("google-adk-intermediate"))
    assert missing == [], f"Unlinked URLs in google-adk-intermediate: {missing[:10]}"

    wdir = workshop_dir("google-adk-intermediate")
    for entry in _read_live_smoke_entries("google-adk-intermediate"):
        assert "m90_" not in entry, f"Deprecated appendix lesson should not be in live_smoke.txt: {entry}"
        demo_path = _resolve_smoke_demo(wdir, entry)
        assert demo_path.is_file(), f"Intermediate live_smoke.txt target missing: {entry}"


# ==============================================================================
# F11 — Advanced Curriculum & Real-API Replacements (6 Tests, phase3)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t1_f11_01_advanced_26_lesson_bundles_and_fabricated_files_removed() -> None:
    """T1_F11_01: google-adk-advanced has 7 modules, 26 7-file lessons, 0 .ipynb, and no fabricated deployment.yaml/app.py."""
    wdir = workshop_dir("google-adk-advanced")
    assert iter_workshop_notebooks(wdir) == []
    assert not (wdir / "agent_platform_00_gemini_enterprise" / "deployment.yaml").exists()
    assert not (wdir / "agent_platform_00_gemini_enterprise" / "app.py").exists()
    lessons = TARGET_LESSONS["google-adk-advanced"]
    assert len(lessons) == EXPECTED_LESSON_COUNTS["google-adk-advanced"] == 26
    for rel in lessons:
        ldir = wdir / rel
        assert ldir.is_dir(), f"Missing advanced lesson: {rel}"
        for fname in _STD_LESSON_FILES:
            assert (ldir / fname).is_file(), f"Missing {rel}/{fname}"


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t1_f11_02_advanced_offline_script_run_zero_failures_and_deprecations() -> None:
    """T1_F11_02: Advanced offline run reports 0 FAIL, 0 TIMEOUT, and 0 lesson deprecation warnings."""
    report = cached_workshop_script_report("google-adk-advanced")
    counts = report["counts"]
    assert counts["FAIL"] == 0, f"Advanced failures: {[r for r in report['results'] if r['status'] == 'FAIL']}"
    assert counts["TIMEOUT"] == 0
    assert report["lesson_deprecation_warnings"] == 0


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t1_f11_03_advanced_all_26_lessons_load_via_nested_agent_loader() -> None:
    """T1_F11_03: All 26/26 advanced lessons (including l02_2 MCP server and l02_3 A2A server) load via NestedAgentLoader."""
    results = probe_agent_loader("google-adk-advanced", TARGET_LESSONS["google-adk-advanced"], mode="nested")
    failed = {k: v for k, v in results.items() if not v["ok"] or not v["name"]}
    assert failed == {}, f"Advanced NestedAgentLoader failures: {failed}"
    assert len(results) == 26
    assert results["m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server"]["ok"] is True
    assert results["m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run"]["ok"] is True


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t1_f11_04_advanced_real_api_replacement_lessons_run_offline() -> None:
    """T1_F11_04: Advanced real-API replacement lessons run cleanly offline and reference real ADK 2.15 APIs."""
    wdir = workshop_dir("google-adk-advanced")
    checks = (
        (
            "m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution",
            ("AgentEngineSandboxCodeExecutor", "CloudRunSandboxCodeExecutor"),
        ),
        (
            "m05_governance_and_security/l05_1_agent_identity_and_least_privilege",
            ("AGENT_IDENTITY", "SecretManagerClient"),
        ),
        (
            "m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress",
            ("Agent Gateway", "NLC"),
        ),
        (
            "m05_governance_and_security/l05_4_model_armor_defense_in_depth",
            ("ModelArmorPlugin",),
        ),
        (
            "m06_multimodal_and_event_driven_agents/l06_3_ambient_agents_pubsub_eventarc",
            ("--trigger_sources", "--trigger_oidc_audience"),
        ),
        (
            "m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions",
            ("VertexAiSessionService",),
        ),
        (
            "m04_state_memory_and_knowledge/l04_2_memory_bank",
            ("VertexAiMemoryBankService",),
        ),
        (
            "m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics",
            ("BigQueryAgentAnalyticsPlugin", "agent_events"),
        ),
    )
    for rel, required_tokens in checks:
        ldir = wdir / rel
        res = run_in_workshop_venv("google-adk-advanced", [str(ldir / "demo.py"), "--offline"], cwd=ldir)
        assert res.returncode == 0, f"{rel}/demo.py --offline failed:\n{res.combined_output}"
        bundle_txt = "\n".join(
            _read_text_safe(p) or "" for p in ldir.iterdir() if p.suffix in {".py", ".md", ".yaml", ".yml"}
        )
        for token in required_tokens:
            assert token in bundle_txt, f"{rel} missing required real-API token {token!r}"


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t1_f11_05_advanced_consumption_tiers_paygo_headers_and_traffic_type() -> None:
    """T1_F11_05: l03_5 runs offline and teaches service_tier vs X-Vertex-AI-LLM-Shared-Request-Type, Flex global, trafficType."""
    ldir = workshop_dir("google-adk-advanced") / "m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing"
    for script in ("demo.py", "solution.py"):
        res = run_in_workshop_venv("google-adk-advanced", [str(ldir / script), "--offline"], cwd=ldir)
        assert res.returncode == 0, f"l03_5/{script} --offline failed:\n{res.combined_output}"
    content = "\n".join(p.read_text(encoding="utf-8") for p in ldir.iterdir() if p.suffix in {".py", ".md"})
    for token in (
        "service_tier",
        "X-Vertex-AI-LLM-Shared-Request-Type",
        "global",
        "trafficType",
        "ON_DEMAND_FLEX",
    ):
        assert token in content, f"l03_5 missing required consumption-tier concept {token!r}"


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F11")
def test_t1_f11_06_advanced_evaluation_and_capstone_governed_agent_pass() -> None:
    """T1_F11_06: l07_1 uses AgentEvaluator (no VertexAiEvalFacade) and capstone l07_2 passes demo/solution/grade offline."""
    wdir = workshop_dir("google-adk-advanced")
    l07_1 = wdir / "m07_quality_and_capstone/l07_1_agent_evaluation_with_adk"
    res1 = run_in_workshop_venv("google-adk-advanced", [str(l07_1 / "demo.py"), "--offline"], cwd=l07_1)
    assert res1.returncode == 0, f"l07_1/demo.py failed:\n{res1.combined_output}"
    l07_1_txt = "\n".join(p.read_text(encoding="utf-8") for p in l07_1.iterdir() if p.suffix in {".py", ".md"})
    assert "AgentEvaluator" in l07_1_txt
    assert "VertexAiEvalFacade" not in l07_1_txt

    cap_dir = wdir / CAPSTONE_LESSONS["google-adk-advanced"]
    for script in ("demo.py", "solution.py", "grade.py"):
        res = run_in_workshop_venv("google-adk-advanced", [str(cap_dir / script), "--offline"], cwd=cap_dir)
        assert res.returncode == 0, f"Advanced capstone {script} --offline failed:\n{res.combined_output}"


# ==============================================================================
# F12 — Governance Studio (`studio/` on `127.0.0.1:8086`) (5 Tests, phase3)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t1_f12_01_governance_studio_pytest_suite_passes() -> None:
    """T1_F12_01: workshops/google-adk-advanced/tests/test_studio.py passes."""
    res = run_in_workshop_venv("google-adk-advanced", ["-m", "pytest", "-p", "no:cacheprovider", "tests/test_studio.py", "-q"], timeout=120)
    assert res.returncode == 0, f"test_studio.py failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t1_f12_02_governance_studio_root_ui_built_on_get_fast_api_app() -> None:
    """T1_F12_02: Governance Studio serves HTTP 200 HTML at / and builds via get_fast_api_app."""
    studio_dir = workshop_dir("google-adk-advanced") / "studio"
    py_text = "\n".join(p.read_text(encoding="utf-8") for p in find_non_venv_files(studio_dir, "*.py"))
    assert "get_fast_api_app" in py_text, "studio/ must build its FastAPI server via ADK get_fast_api_app"
    resp = probe_fastapi_app("google-adk-advanced", "studio", [("GET", "/", None)])[0]
    assert resp["status"] == 200
    assert len(resp["text"].strip()) > 20


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t1_f12_03_governance_studio_view1_policy_decisions_http_200() -> None:
    """T1_F12_03: Governance Studio View 1 (policy decisions) returns HTTP 200 with structured entries offline."""
    routes = discover_fastapi_routes("google-adk-advanced", "studio", method="get", exclude_builtin=True)
    route = _select_matching_route(routes, ("polic", "armor", "dlp", "decision"), "Studio View 1 policy decisions")
    resp = probe_fastapi_app("google-adk-advanced", "studio", [("GET", route, None)])[0]
    assert resp["status"] == 200
    assert resp["json"] is not None or len(resp["text"].strip()) > 20


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t1_f12_04_governance_studio_view2_identity_and_registry_bindings_http_200() -> None:
    """T1_F12_04: Governance Studio View 2 (identity & registry bindings) returns HTTP 200 with structured records."""
    routes = discover_fastapi_routes("google-adk-advanced", "studio", method="get", exclude_builtin=True)
    route = _select_matching_route(routes, ("identit", "registr", "binding"), "Studio View 2 identity/registry")
    resp = probe_fastapi_app("google-adk-advanced", "studio", [("GET", route, None)])[0]
    assert resp["status"] == 200
    assert resp["json"] is not None or len(resp["text"].strip()) > 20


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F12")
def test_t1_f12_05_governance_studio_view3_agent_events_timeline_and_inline_banners() -> None:
    """T1_F12_05: Governance Studio View 3 (agent_events timeline) returns HTTP 200 and UI uses inline status banners."""
    routes = discover_fastapi_routes("google-adk-advanced", "studio", method="get", exclude_builtin=True)
    route = _select_matching_route(routes, ("event", "timeline", "analytic"), "Studio View 3 agent_events timeline")
    responses = probe_fastapi_app("google-adk-advanced", "studio", [("GET", route, None), ("GET", "/", None)])
    assert responses[0]["status"] == 200
    assert responses[0]["json"] is not None or len(responses[0]["text"].strip()) > 20

    studio_dir = workshop_dir("google-adk-advanced") / "studio"
    ui_text = responses[1]["text"] + "\n" + "\n".join(
        _read_text_safe(p) or "" for p in find_non_venv_files(studio_dir, "*") if p.suffix in {".html", ".js", ".py"}
    )
    assert 'role="status"' in ui_text or 'role="alert"' in ui_text or "role='status'" in ui_text or "role='alert'" in ui_text


# ==============================================================================
# F13 — Advanced Reference Hubs, `infra/`, Tests & Live Smoke (5 Tests, phase3)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t1_f13_01_advanced_verify_workshop_gold_standard_passes() -> None:
    """T1_F13_01: verify_workshop.py google-adk-advanced --strict-docs passes with gold-standard active."""
    flags = probe_adk_gold_standard_flags()
    assert flags.get("google-adk-advanced") is True, f"ADK_GOLD_STANDARD['google-adk-advanced'] is False: {flags}"
    res = run_verify_workshop("google-adk-advanced", "--strict-docs", env=_env_without_force_gold())
    assert res.returncode == 0, f"Advanced verify_workshop failed:\n{res.combined_output}"
    assert "[PASS] 4." in res.stdout and "gold-standard" in res.stdout.lower(), (
        f"ADK_GOLD_STANDARD['google-adk-advanced'] did not execute gold-standard Gate 4:\n{res.stdout}"
    )


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t1_f13_02_advanced_reference_hubs_counts_and_line_minimums() -> None:
    """T1_F13_02: Advanced Reference Hubs meet exact file counts, line minimums, and asset floor."""
    _assert_hub_structure_and_minimums("google-adk-advanced")


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t1_f13_03_advanced_workshop_pytest_suite_passes() -> None:
    """T1_F13_03: workshops/google-adk-advanced/.venv/bin/pytest passes (AgentLoader + Preview + Studio)."""
    res = run_in_workshop_venv("google-adk-advanced", ["-m", "pytest", "-p", "no:cacheprovider", "tests", "-q"], timeout=180)
    assert res.returncode == 0, f"Advanced pytest suite failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t1_f13_04_advanced_infra_model_armor_rag_secrets_and_optional_spanner() -> None:
    """T1_F13_04: Advanced infra/ validates and declares regional Model Armor, Pub/Sub, Eventarc, RAG, Secret Manager, Spanner toggle."""
    infra_dir = workshop_dir("google-adk-advanced") / "infra"
    assert terraform_validate(infra_dir).returncode == 0
    boot = run_cmd([str(TOOLS_PYTHON), str(infra_dir / "bootstrap.py"), "--dry-run"], env=clean_env(strip_gcp_creds=True))
    assert boot.returncode == 0
    hcl = _read_hcl_bundle(infra_dir).lower()
    for label, aliases in (
        ("Model Armor", ("model_armor", "modelarmor")),
        ("Pub/Sub", ("pubsub",)),
        ("Eventarc", ("eventarc",)),
        ("Secret Manager", ("secret_manager", "secretmanager")),
        ("Spanner", ("spanner",)),
    ):
        assert any(alias in hcl for alias in aliases), (
            f"Advanced infra/ missing expected resource declaration for {label} ({aliases})"
        )


@pytest.mark.tier1
@pytest.mark.phase3
@pytest.mark.feature("F13")
def test_t1_f13_05_advanced_hub_content_pt_burndown_integrity_spiffe_and_gateway() -> None:
    """T1_F13_05: Advanced lectures, architectures, and cheatsheets cover PT burndown, ToolCallIntegrityPlugin, APIHub, SPIFFE/mTLS/DPoP."""
    wdir = workshop_dir("google-adk-advanced")
    lec_03 = "\n".join(p.read_text(encoding="utf-8") for p in (wdir / "lectures").glob("03*.md"))
    assert "ToolCallIntegrityPlugin" in lec_03
    assert ("10:1" in lec_03 or "0.1" in lec_03) and ("20:1" in lec_03 or "0.05" in lec_03)

    hub_02 = "\n".join(
        p.read_text(encoding="utf-8")
        for folder in ("lectures", "cheatsheets")
        for p in (wdir / folder).glob("02*.md")
    )
    assert "APIHubToolset" in hub_02 and "ApiRegistry" in hub_02

    hub_05 = "\n".join(
        p.read_text(encoding="utf-8")
        for folder in ("lectures", "architectures")
        for p in (wdir / folder).glob("05*.md")
    )
    for term in ("SPIFFE", "mTLS", "DPoP"):
        assert term in hub_05, f"Advanced Module 05 lecture/architecture missing {term}"


# ==============================================================================
# F14 — Agentcli Curriculum & `reference_app/` (6 Tests, phase4)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t1_f14_01_agentcli_16_lessons_reference_app_and_zero_per_lesson_agent_py() -> None:
    """T1_F14_01: google-adk-agentcli has reference_app/, 5 modules, 16 lessons, 0 per-lesson agent.py, 0 .ipynb."""
    wdir = workshop_dir("google-adk-agentcli")
    assert (wdir / "reference_app").is_dir()
    assert iter_workshop_notebooks(wdir) == []
    lessons = TARGET_LESSONS["google-adk-agentcli"]
    assert len(lessons) == EXPECTED_LESSON_COUNTS["google-adk-agentcli"] == 16
    for rel in lessons:
        ldir = wdir / rel
        assert ldir.is_dir(), f"Missing agentcli lesson: {rel}"
        assert not (ldir / "agent.py").exists(), f"Per-lesson agent.py forbidden in agentcli: {rel}"
        for fname in _AGENTCLI_LESSON_FILES:
            assert (ldir / fname).is_file(), f"Missing {rel}/{fname}"


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t1_f14_02_agentcli_offline_script_run_zero_failures_and_deprecations() -> None:
    """T1_F14_02: Agentcli offline script run reports 0 FAIL, 0 TIMEOUT, and 0 lesson deprecation warnings."""
    report = cached_workshop_script_report("google-adk-agentcli")
    counts = report["counts"]
    assert counts["FAIL"] == 0, f"Agentcli failures: {[r for r in report['results'] if r['status'] == 'FAIL']}"
    assert counts["TIMEOUT"] == 0
    assert report["lesson_deprecation_warnings"] == 0


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t1_f14_03_agentcli_reference_app_loads_and_dockerfile_clean() -> None:
    """T1_F14_03: reference_app/ loads via AgentLoader, has pyproject.toml, clean Dockerfile/Python, valid manifest, and runnable agents-cli."""
    ref_dir = workshop_dir("google-adk-agentcli") / "reference_app"
    assert (ref_dir / "pyproject.toml").is_file()
    loader_res = probe_agent_loader("google-adk-agentcli", ["reference_app"], mode="nested")
    assert loader_res["reference_app"]["ok"] is True, f"reference_app AgentLoader failed: {loader_res}"

    dockerfiles = [p for p in find_non_venv_files(ref_dir, "*") if _is_dockerfile(p)]
    assert dockerfiles, "reference_app/ must include a Dockerfile"
    for df in dockerfiles:
        text = df.read_text(encoding="utf-8")
        for line in text.splitlines():
            assert not _COPY_DOTENV_RE.search(line), f"{df} contains COPY .env"
        assert _HEALTHZ_PATH not in text, f"{df} contains reserved health path"
        assert "uvicorn agent:root_agent" not in text, f"{df} contains broken uvicorn agent:root_agent"

    for py_file in find_non_venv_files(ref_dir, "*.py"):
        text = _read_text_safe(py_file) or ""
        for lineno, line in enumerate(text.splitlines(), 1):
            assert not _CLOUD_RUN_HEALTHZ_RE.search(line), (
                f"{py_file.relative_to(REPO_ROOT)}:{lineno} registers reserved Cloud Run health path"
            )

    manifest_yaml = ref_dir / "agents-cli-manifest.yaml"
    if manifest_yaml.is_file():
        parsed_manifest = parse_yaml_via_venv(manifest_yaml, slug="google-adk-agentcli")
        assert isinstance(parsed_manifest, dict), f"Invalid agents-cli-manifest.yaml: {parsed_manifest!r}"

    agents_cli_bin = workshop_dir("google-adk-agentcli") / ".venv" / "bin" / "agents-cli"
    assert agents_cli_bin.is_file(), f"Missing agents-cli binary in agentcli venv: {agents_cli_bin}"
    ver_res = run_cmd([str(agents_cli_bin), "--version"], env=clean_env(strip_gcp_creds=True), timeout=45)
    assert ver_res.returncode == 0, f"agents-cli --version failed:\n{ver_res.combined_output}"


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t1_f14_04_agentcli_eval_datasets_canonical_schema_and_gepa_lesson() -> None:
    """T1_F14_04: Agentcli eval JSON files use eval_cases/metrics_to_run and l02_1..l02_3 run offline with GEPA coverage."""
    wdir = workshop_dir("google-adk-agentcli")
    eval_jsons = [
        p
        for p in git_ls_files("workshops/google-adk-agentcli")
        if p.suffix == ".json"
        and "eval" in p.name.lower()
        and p.name not in {"offline_script.json", "adk_docs_urls.json"}
    ]
    assert eval_jsons, "Expected >= 1 eval JSON dataset/config in google-adk-agentcli"
    has_eval_cases = False
    has_metrics_to_run = False
    for path in eval_jsons:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            if isinstance(payload.get("eval_cases"), list) and payload["eval_cases"]:
                has_eval_cases = True
            if isinstance(payload.get("metrics_to_run"), list) and payload["metrics_to_run"]:
                has_metrics_to_run = True
    assert has_eval_cases, f"No eval dataset with non-empty 'eval_cases' found across {eval_jsons}"
    assert has_metrics_to_run, f"No eval config with non-empty 'metrics_to_run' found across {eval_jsons}"

    for rel in (
        "m02_quality_flywheel/l02_1_eval_datasets_and_metrics",
        "m02_quality_flywheel/l02_2_eval_compare_and_synthesize",
        "m02_quality_flywheel/l02_3_optimize_with_gepa",
    ):
        res = run_in_workshop_venv("google-adk-agentcli", [str(wdir / rel / "demo.py"), "--offline"], cwd=wdir / rel)
        assert res.returncode == 0, f"{rel}/demo.py --offline failed:\n{res.combined_output}"

    l02_3_txt = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (wdir / "m02_quality_flywheel/l02_3_optimize_with_gepa").iterdir()
        if p.suffix in {".py", ".md"}
    )
    assert "eval optimize" in l02_3_txt
    assert "GEPARootAgentOptimizer" in l02_3_txt and "SkillToolset" in l02_3_txt


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t1_f14_05_agentcli_sql_agent_events_approx_quantiles_and_synthetic_billing() -> None:
    """T1_F14_05: Gate 3 SQL validation passes on agent_events + APPROX_QUANTILES, --otel_to_cloud used, synthetic billing in data/."""
    res_sql = run_cmd(
        [str(TOOLS_PYTHON), str(REPO_ROOT / "tools" / "bq_dry_run.py"), "--workshop", "google-adk-agentcli"]
    )
    assert res_sql.returncode == 0, f"bq_dry_run.py failed on agentcli:\n{res_sql.combined_output}"

    wdir = workshop_dir("google-adk-agentcli")
    sql_files = [p for p in git_ls_files("workshops/google-adk-agentcli") if p.suffix == ".sql"]
    assert sql_files, "Expected >= 1 .sql file in google-adk-agentcli"
    combined_sql = "\n".join(p.read_text(encoding="utf-8") for p in sql_files)
    assert "agent_events" in combined_sql and "APPROX_QUANTILES" in combined_sql.upper()
    assert "agent_runs" not in combined_sql
    assert "GROUP BY latency_ms" not in combined_sql.upper()

    for rel in (
        "m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics",
        "m05_publish_observe_operate/l05_4_finops_and_teardown",
    ):
        res = run_in_workshop_venv("google-adk-agentcli", [str(wdir / rel / "demo.py"), "--offline"], cwd=wdir / rel)
        assert res.returncode == 0, f"{rel}/demo.py --offline failed:\n{res.combined_output}"

    l05_2_txt = "\n".join(
        p.read_text(encoding="utf-8")
        for p in (wdir / "m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics").iterdir()
        if p.suffix in {".py", ".md"}
    )
    assert "--otel_to_cloud" in l05_2_txt

    billing_files = [
        p
        for p in find_non_venv_files(wdir / "data", "*")
        if p.name != "adk_docs_urls.json" and p.suffix in {".json", ".jsonl", ".csv"}
    ]
    assert billing_files, "Expected synthetic billing export data file in google-adk-agentcli/data/"


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F14")
def test_t1_f14_06_agentcli_cloud_run_absorbed_lesson_and_capstone_pass() -> None:
    """T1_F14_06: l04_2 covers Cloud Run triggers/FastAPI and capstone l05_5 passes demo, solution, and grade offline."""
    wdir = workshop_dir("google-adk-agentcli")
    l04_2 = wdir / "m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers"
    res = run_in_workshop_venv("google-adk-agentcli", [str(l04_2 / "demo.py"), "--offline"], cwd=l04_2)
    assert res.returncode == 0, f"l04_2/demo.py failed:\n{res.combined_output}"
    l04_2_txt = "\n".join(p.read_text(encoding="utf-8") for p in l04_2.iterdir() if p.suffix in {".py", ".md"}).lower()
    assert "cloud run" in l04_2_txt and ("fastapi" in l04_2_txt or "get_fast_api_app" in l04_2_txt)

    cap_dir = wdir / CAPSTONE_LESSONS["google-adk-agentcli"]
    for script in ("demo.py", "solution.py", "grade.py"):
        r = run_in_workshop_venv("google-adk-agentcli", [str(cap_dir / script), "--offline"], cwd=cap_dir)
        assert r.returncode == 0, f"Agentcli capstone {script} --offline failed:\n{r.combined_output}"


# ==============================================================================
# F15 — Ops Console (`console/` on `127.0.0.1:8087`) (5 Tests, phase4)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t1_f15_01_ops_console_pytest_suite_passes() -> None:
    """T1_F15_01: workshops/google-adk-agentcli/tests/test_console.py passes."""
    res = run_in_workshop_venv("google-adk-agentcli", ["-m", "pytest", "-p", "no:cacheprovider", "tests/test_console.py", "-q"], timeout=120)
    assert res.returncode == 0, f"test_console.py failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t1_f15_02_ops_console_root_ui_built_on_get_fast_api_app() -> None:
    """T1_F15_02: Ops Console serves HTTP 200 HTML at / and builds via get_fast_api_app."""
    console_dir = workshop_dir("google-adk-agentcli") / "console"
    py_text = "\n".join(p.read_text(encoding="utf-8") for p in find_non_venv_files(console_dir, "*.py"))
    assert "get_fast_api_app" in py_text, "console/ must build its FastAPI server via ADK get_fast_api_app"
    resp = probe_fastapi_app("google-adk-agentcli", "console", [("GET", "/", None)])[0]
    assert resp["status"] == 200
    assert len(resp["text"].strip()) > 20


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t1_f15_03_ops_console_deployment_status_and_eval_scores_http_200() -> None:
    """T1_F15_03: Ops Console deployment status and latest eval score routes return HTTP 200 offline."""
    routes = discover_fastapi_routes("google-adk-agentcli", "console", method="get", exclude_builtin=True)
    deploy_route = _select_matching_route(
        routes,
        ("deploy", "deployment", "runtime", "cloud_run", "gke", "target"),
        "Console deployments route",
    )
    eval_route = _select_matching_route(routes, ("eval", "score", "quality"), "Console eval scores route")
    assert deploy_route != eval_route, (
        f"Console deployments and eval scores routes collided on {deploy_route!r}; discovered routes: {routes}"
    )
    responses = probe_fastapi_app(
        "google-adk-agentcli",
        "console",
        [("GET", deploy_route, None), ("GET", eval_route, None)],
    )
    for resp in responses:
        assert resp["status"] == 200
        assert resp["json"] is not None or len(resp["text"].strip()) > 20


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t1_f15_04_ops_console_cloud_trace_links_route_http_200() -> None:
    """T1_F15_04: Ops Console Cloud Trace links route returns HTTP 200 with structured trace payload."""
    routes = discover_fastapi_routes("google-adk-agentcli", "console", method="get", exclude_builtin=True)
    trace_route = _select_matching_route(routes, ("trace", "span", "observ"), "Console Cloud Trace route")
    resp = probe_fastapi_app("google-adk-agentcli", "console", [("GET", trace_route, None)])[0]
    assert resp["status"] == 200
    assert resp["json"] is not None or len(resp["text"].strip()) > 20


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F15")
def test_t1_f15_05_ops_console_cost_per_agent_and_inline_banners() -> None:
    """T1_F15_05: Ops Console cost-per-agent route returns HTTP 200 from synthetic billing and UI uses inline banners."""
    routes = discover_fastapi_routes("google-adk-agentcli", "console", method="get", exclude_builtin=True)
    cost_route = _select_matching_route(routes, ("cost", "billing", "finops", "spend"), "Console cost route")
    responses = probe_fastapi_app(
        "google-adk-agentcli",
        "console",
        [("GET", cost_route, None), ("GET", "/", None)],
    )
    assert responses[0]["status"] == 200
    assert responses[0]["json"] is not None or len(responses[0]["text"].strip()) > 20

    console_dir = workshop_dir("google-adk-agentcli") / "console"
    ui_text = responses[1]["text"] + "\n" + "\n".join(
        _read_text_safe(p) or "" for p in find_non_venv_files(console_dir, "*") if p.suffix in {".html", ".js", ".py"}
    )
    assert 'role="status"' in ui_text or 'role="alert"' in ui_text or "role='status'" in ui_text or "role='alert'" in ui_text


# ==============================================================================
# F16 — Agentcli Reference Hubs, `infra/`, Tests, Live Smoke & Shim Deletion (5 Tests, phase4)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t1_f16_01_agentcli_verify_workshop_gold_standard_passes() -> None:
    """T1_F16_01: verify_workshop.py google-adk-agentcli --strict-docs passes with gold-standard active."""
    flags = probe_adk_gold_standard_flags()
    assert flags.get("google-adk-agentcli") is True, f"ADK_GOLD_STANDARD['google-adk-agentcli'] is False: {flags}"
    res = run_verify_workshop("google-adk-agentcli", "--strict-docs", env=_env_without_force_gold())
    assert res.returncode == 0, f"Agentcli verify_workshop failed:\n{res.combined_output}"
    assert "[PASS] 4." in res.stdout and "gold-standard" in res.stdout.lower(), (
        f"ADK_GOLD_STANDARD['google-adk-agentcli'] did not execute gold-standard Gate 4:\n{res.stdout}"
    )


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t1_f16_02_agentcli_reference_hubs_counts_line_minimums_and_billing_data() -> None:
    """T1_F16_02: Agentcli Reference Hubs meet exact file counts, line minimums, asset chart, and synthetic billing export."""
    _assert_hub_structure_and_minimums("google-adk-agentcli")
    data_files = [
        p
        for p in find_non_venv_files(workshop_dir("google-adk-agentcli") / "data", "*")
        if p.name != "adk_docs_urls.json"
    ]
    assert data_files, "Agentcli data/ must contain synthetic billing export"


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t1_f16_03_agentcli_workshop_pytest_suite_passes() -> None:
    """T1_F16_03: workshops/google-adk-agentcli/.venv/bin/pytest passes."""
    res = run_in_workshop_venv("google-adk-agentcli", ["-m", "pytest", "-p", "no:cacheprovider", "tests", "-q"], timeout=180)
    assert res.returncode == 0, f"Agentcli pytest suite failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t1_f16_04_agentcli_infra_wif_optional_gke_and_preview_manifests() -> None:
    """T1_F16_04: Agentcli infra/ validates and declares AR/Cloud Build IAM, WIF pool, optional GKE Autopilot, Preview manifests."""
    infra_dir = workshop_dir("google-adk-agentcli") / "infra"
    assert terraform_validate(infra_dir).returncode == 0
    boot = run_cmd([str(TOOLS_PYTHON), str(infra_dir / "bootstrap.py"), "--dry-run"], env=clean_env(strip_gcp_creds=True))
    assert boot.returncode == 0
    hcl = _read_hcl_bundle(infra_dir).lower()
    assert "workload_identity_pool" in hcl or "wif" in hcl
    assert "cloudbuild" in hcl or "artifactregistry" in hcl
    assert "google_container_cluster" in hcl and "enable_autopilot" in hcl
    preview_manifests = [
        p
        for p in find_non_venv_files(workshop_dir("google-adk-agentcli"), "*.y*ml")
        if "gateway" in p.name.lower() or "gke" in p.as_posix().lower()
    ]
    assert preview_manifests or "gcpagentgateway" in "\n".join(
        _read_text_safe(p) or "" for p in (workshop_dir("google-adk-agentcli") / "m04_deployment_targets/l04_3_deploy_to_gke").iterdir() if p.is_file()
    ).lower()


@pytest.mark.tier1
@pytest.mark.phase4
@pytest.mark.feature("F16")
def test_t1_f16_05_post_phase4_legacy_shims_and_diag_venv_deleted() -> None:
    """T1_F16_05: Legacy offline_llm.py, google-adk-shared/__init__.py shim, and /tmp/adk215_diag are removed."""
    assert not (SHARED_WORKSHOP_DIR / "offline_llm.py").exists()
    assert not (SHARED_WORKSHOP_DIR / "__init__.py").exists()
    assert not Path("/tmp/adk215_diag").exists()


# ==============================================================================
# F17 — Catalog, Cross-Links & Workspace Preservation Merge (5 Tests, phase5)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t1_f17_01_workshops_readme_catalog_counts_and_links() -> None:
    """T1_F17_01: workshops/README.md lists all 4 ADK workshops with accurate lesson counts (23, 25, 26, 16) and valid links."""
    ws_readme = REPO_ROOT / "workshops" / "README.md"
    text = ws_readme.read_text(encoding="utf-8")
    lines = text.splitlines()
    for slug, count in EXPECTED_LESSON_COUNTS.items():
        matching_rows = [ln for ln in lines if ln.strip().startswith("|") and slug in ln]
        assert matching_rows, f"workshops/README.md missing catalog table row for {slug}"
        count_re = catalog_count_pattern(count)
        assert any(count_re.search(row) for row in matching_rows), (
            f"workshops/README.md catalog row for {slug} missing lesson count {count}: {matching_rows}"
        )
    links = extract_markdown_links(ws_readme)
    for target in links:
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        clean_target = target.split("#", 1)[0].split("?", 1)[0]
        if clean_target:
            assert (ws_readme.parent / clean_target).resolve().exists(), (
                f"Broken relative link in workshops/README.md: {target!r}"
            )


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t1_f17_02_root_readme_updates_adk_and_preserves_learning_catalog() -> None:
    """T1_F17_02: Root README.md reflects ADK track updates while preserving prior non-ADK notebook/learning updates."""
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for slug in ADK_WORKSHOPS:
        assert slug in text, f"Root README.md missing {slug}"
    assert "00-math-for-ai" in text or "148" in text or "336" in text, (
        "Root README.md must preserve existing learning/00-math-for-ai and notebook catalog updates"
    )


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t1_f17_03_six_demos_linked_as_see_also_across_adk_workshops() -> None:
    """T1_F17_03: All 6 target demos/ directories are linked across ADK Markdown files and exist on disk."""
    target_demos = (
        "demos/adk-model-routing",
        "demos/adk-context-caching",
        "demos/adk-langchain-a2a",
        "demos/adk-subagent-permissions",
        "demos/adk-tools-showcase",
        "demos/vertex-consumption-options",
    )
    resolved_targets: set[str] = set()
    for slug in ADK_WORKSHOPS:
        for md_file in iter_adk_md_files(slug):
            for raw_link in extract_markdown_links(md_file):
                if raw_link.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                target_part = raw_link.split("#", 1)[0].split("?", 1)[0]
                if not target_part:
                    continue
                resolved = (md_file.resolve().parent / target_part).resolve()
                try:
                    rel = resolved.relative_to(REPO_ROOT).as_posix()
                except ValueError:
                    continue
                for demo in target_demos:
                    if rel == demo or rel.startswith(f"{demo}/"):
                        resolved_targets.add(demo)
    missing = [d for d in target_demos if d not in resolved_targets]
    assert missing == [], f"Demos missing See Also links from ADK workshops: {missing}"
    for demo in target_demos:
        assert (REPO_ROOT / demo).is_dir(), f"Linked demo directory missing on disk: {demo}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t1_f17_04_go_deeper_relative_links_into_learning_agents_folder() -> None:
    """T1_F17_04: ADK lesson READMEs include resolving relative Go Deeper links into learning/16-agents-and-tool-use/."""
    hits = 0
    broken: list[str] = []
    for slug in ADK_WORKSHOPS:
        wdir = workshop_dir(slug)
        for rel_lesson in TARGET_LESSONS[slug]:
            rm = wdir / rel_lesson / "README.md"
            if not rm.is_file():
                continue
            for raw_link in extract_markdown_links(rm):
                if "learning/" not in raw_link or raw_link.startswith(("http://", "https://")):
                    continue
                target_part = raw_link.split("#", 1)[0].split("?", 1)[0]
                resolved = (rm.resolve().parent / target_part).resolve()
                if not resolved.exists():
                    broken.append(f"{rm.relative_to(REPO_ROOT)} -> {raw_link}")
                elif "learning/16-agents-and-tool-use" in resolved.as_posix():
                    hits += 1
    assert broken == [], f"Broken relative learning/ links in ADK lesson READMEs: {broken}"
    assert hits >= 4, f"Expected multiple resolving links into learning/16-agents-and-tool-use/, found {hits}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F17")
def test_t1_f17_05_check_links_passes_across_readmes_and_adk_workshops() -> None:
    """T1_F17_05: tools/check_links.py exits 0 across README.md, workshops/README.md, and all 4 ADK workshops."""
    cmd = [
        str(TOOLS_PYTHON),
        str(REPO_ROOT / "tools" / "check_links.py"),
        "README.md",
        "workshops/README.md",
        *(f"workshops/{slug}" for slug in ADK_WORKSHOPS),
    ]
    res = run_cmd(cmd, timeout=180)
    assert res.returncode == 0, f"check_links.py failed:\n{res.combined_output}"


# ==============================================================================
# F18 — CI Workflow Merge, Harness Sync & Per-Phase Commits (5 Tests, phase5)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t1_f18_01_ci_workflow_valid_yaml_with_offline_adk_job() -> None:
    """T1_F18_01: .github/workflows/ci.yml parses as valid YAML and includes an offline ADK verification job."""
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    parsed = parse_yaml_via_venv(ci_path)
    assert isinstance(parsed, dict) and isinstance(parsed.get("jobs"), dict)
    run_blocks = [
        step["run"]
        for job in parsed["jobs"].values()
        if isinstance(job, dict)
        for step in (job.get("steps") or [])
        if isinstance(step, dict) and isinstance(step.get("run"), str)
    ]
    all_runs = "\n".join(run_blocks)
    for slug in ADK_WORKSHOPS:
        assert slug in all_runs, f"ci.yml run steps missing ADK workshop {slug}"
    assert "verify-workshop" in all_runs or "verify_workshop.py" in all_runs, (
        "ci.yml must invoke verify-workshop or verify_workshop.py"
    )


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t1_f18_02_ci_uv_exclude_newer_past_2026_11_20_and_preserves_jobs() -> None:
    """T1_F18_02: UV_EXCLUDE_NEWER in ci.yml is strictly greater than 2026-11-20T00:00:00Z and existing jobs remain."""
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    parsed = parse_yaml_via_venv(ci_path)
    assert len(parsed.get("jobs", {})) >= 2, "ci.yml must preserve existing non-ADK jobs alongside ADK job"

    raw_val = (parsed.get("env") or {}).get("UV_EXCLUDE_NEWER")
    if not raw_val:
        for job in (parsed.get("jobs") or {}).values():
            if isinstance(job, dict) and (job.get("env") or {}).get("UV_EXCLUDE_NEWER"):
                raw_val = job["env"]["UV_EXCLUDE_NEWER"]
                break
    assert raw_val, "UV_EXCLUDE_NEWER not found in .github/workflows/ci.yml"
    parsed_dt = _parse_iso_utc(raw_val)
    cutoff = dt.datetime(2026, 11, 20, 0, 0, 0, tzinfo=dt.timezone.utc)
    assert parsed_dt > cutoff, f"UV_EXCLUDE_NEWER ({raw_val}) must be strictly > 2026-11-20T00:00:00Z"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t1_f18_03_git_ls_files_has_zero_tracked_secrets_locks_or_ledgers() -> None:
    """T1_F18_03: git index contains zero tracked .env, uv.lock, .adk/, *.db, *.sqlite3, or .adk_lab_state.json*."""
    proc = run_cmd([GIT_BIN, "ls-files", "-z"])
    assert proc.returncode == 0
    bad: list[str] = []
    isolated_prefix = "ai-apps/" + "stride/"
    for rel in proc.stdout.split("\0"):
        if not rel or rel.startswith(isolated_prefix):
            continue
        p = Path(rel)
        if (
            p.name == ".env"
            or p.name == "uv.lock"
            or ".adk" in p.parts
            or p.suffix in {".db", ".sqlite3"}
            or p.name.startswith(".adk_lab_state.json")
        ):
            bad.append(rel)
    assert bad == [], f"Forbidden runtime/secret files tracked in git index: {bad}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t1_f18_04_git_status_clean_of_untracked_secrets_and_ledgers() -> None:
    """T1_F18_04: git status --porcelain scoped to ADK/tools/tests shows zero untracked secrets, DBs, or ledgers."""
    cmd = [
        GIT_BIN,
        "status",
        "--porcelain",
        "--",
        *(f"workshops/{s}" for s in (*ADK_WORKSHOPS, "google-adk-shared")),
        "tools",
        "tests",
    ]
    res = run_cmd(cmd)
    assert res.returncode == 0
    bad: list[str] = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        rel = line[3:].strip().split(" -> ")[-1]
        p = Path(rel)
        if (
            p.name == ".env"
            or p.name.startswith(".adk_lab_state.json")
            or p.suffix in {".db", ".sqlite3"}
            or ("credentials" in p.name.lower() and p.suffix == ".json")
        ):
            bad.append(line)
    assert bad == [], f"Untracked secret/ledger/db files found in git status: {bad}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F18")
def test_t1_f18_05_recent_adk_commits_follow_conventional_commits() -> None:
    """T1_F18_05: Recent ADK commits on HEAD conform to Conventional Commits format."""
    res = run_cmd([GIT_BIN, "log", "-n", "10", "--format=%s"])
    assert res.returncode == 0
    conv_re = re.compile(r"^(feat|fix|chore|docs|test|refactor|ci)(?:\([a-z0-9_,/.-]+\))?!?: .+")
    adk_commits = [
        line.strip()
        for line in res.stdout.splitlines()
        if any(tok in line.lower() for tok in ("adk", "google-adk", "workshops"))
    ]
    assert adk_commits, "Expected at least one recent ADK upgrade commit in git log -n 10"
    non_conforming = [subj for subj in adk_commits if not conv_re.match(subj)]
    assert non_conforming == [], f"ADK commits not matching Conventional Commits: {non_conforming}"


# ==============================================================================
# F19 — Full 11-Workshop Regression, Boundary & Combined Live Verification (5 Tests, phase5)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t1_f19_01_verify_workshop_all_11_workshops_pass_no_regressions() -> None:
    """T1_F19_01: tools/verify_workshop.py all --skip-scripts --strict-docs passes across all 11 workshops."""
    res = run_verify_workshop("all", "--skip-scripts", "--strict-docs", timeout=420)
    assert res.returncode == 0, f"11-workshop verify_workshop all failed:\n{res.combined_output}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t1_f19_02_all_4_adk_workshops_gold_standard_enabled_and_passing() -> None:
    """T1_F19_02: ADK_GOLD_STANDARD is True for all 4 ADK workshops and full 6-gate verification passes."""
    flags = probe_adk_gold_standard_flags()
    env_no_force = _env_without_force_gold()
    for slug in ADK_WORKSHOPS:
        assert flags.get(slug) is True, (
            f"ADK_GOLD_STANDARD[{slug!r}] must be True by Phase 5 (got {flags})"
        )
        res = run_verify_workshop(slug, "--strict-docs", env=env_no_force, timeout=420)
        assert res.returncode == 0, f"Full 6-gate verify_workshop failed for {slug}:\n{res.combined_output}"
        assert "[PASS] 4." in res.stdout and "gold-standard" in res.stdout.lower(), (
            f"ADK_GOLD_STANDARD[{slug!r}] did not execute gold-standard Gate 4:\n{res.stdout}"
        )


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t1_f19_03_default_repo_pytest_suite_passes() -> None:
    """T1_F19_03: Default repository pytest suite (`tools/.venv/bin/pytest tests -q`) passes."""
    res = run_cmd([str(TOOLS_PYTHON), "-m", "pytest", "-p", "no:cacheprovider", "tests", "-q"], timeout=300)
    assert res.returncode == 0, f"Default pytest tests -q failed:\n{res.combined_output}"
    assert "passed" in res.stdout


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t1_f19_04_all_4_live_smoke_lists_valid_and_r5_safe() -> None:
    """T1_F19_04: All 4 tests/live_smoke.txt files exist, resolve to real demo.py files, and obey R5 safe defaults."""
    for slug in ADK_WORKSHOPS:
        wdir = workshop_dir(slug)
        entries = _read_live_smoke_entries(slug)
        forbidden = LIVE_SMOKE_FORBIDDEN_LESSONS.get(slug, ())
        for entry in entries:
            for bad in forbidden:
                assert bad not in entry, f"{slug}/tests/live_smoke.txt includes R5-forbidden lesson {bad}"
            demo_path = _resolve_smoke_demo(wdir, entry)
            assert demo_path.is_file(), f"{slug}/tests/live_smoke.txt references nonexistent {entry}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F19")
def test_t1_f19_05_all_4_teardown_dry_runs_report_zero_orphans() -> None:
    """T1_F19_05: Default-ledger teardown.py --dry-run across all 4 ADK workshops exits 0 with 0 orphaned entries."""
    for slug in ADK_WORKSHOPS:
        script = workshop_dir(slug) / "infra" / "teardown.py"
        env = clean_env(strip_gcp_creds=True)
        env.pop("ADK_LAB_LEDGER_PATH", None)
        res = run_cmd(
            [str(TOOLS_PYTHON), str(script), "--dry-run"],
            cwd=workshop_dir(slug),
            env=env,
        )
        assert res.returncode == 0, f"{slug} teardown.py --dry-run failed:\n{res.combined_output}"
        _assert_teardown_zero_orphans(res.stdout, slug)


# ==============================================================================
# F20 — Naming, Copyright, Anti-Fake & Security Invariants (6 Tests: 1 phase0, 5 phase5)
# ==============================================================================


@pytest.mark.tier1
@pytest.mark.phase0
@pytest.mark.feature("F20")
def test_t1_f20_01_phase0_py_files_carry_eri_santos_apache_header() -> None:
    """T1_F20_01: All Phase 0 .py files (google-adk-shared, new ADK tools, tests/adk_e2e) carry Eri Santos Apache-2.0 header."""
    targets: list[Path] = []
    targets.extend(iter_adk_py_files("google-adk-shared"))
    for name in ("adk_lesson_diff.py", "check_adk_snippets.py"):
        p = REPO_ROOT / "tools" / name
        if p.is_file():
            targets.append(p)
    targets.extend(sorted((REPO_ROOT / "tests" / "adk_e2e").glob("*.py")))
    assert targets, "No Phase 0 Python files discovered for copyright scan"

    failures: list[str] = []
    for py_file in targets:
        ok, reason = _check_header_ok(py_file)
        if not ok:
            failures.append(f"{py_file.relative_to(REPO_ROOT)}: {reason}")
    assert failures == [], "Phase 0 copyright header violations:\n" + "\n".join(failures)


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t1_f20_02_all_adk_py_and_readmes_carry_eri_santos_license() -> None:
    """T1_F20_02: 100% of ADK .py files and root/lesson README.md files attribute Eri Santos under Apache-2.0."""
    failures: list[str] = []
    for slug in ADK_WORKSHOPS:
        for py_file in iter_adk_py_files(slug):
            ok, reason = _check_header_ok(py_file)
            if not ok:
                failures.append(f"{py_file.relative_to(REPO_ROOT)}: {reason}")

        wdir = workshop_dir(slug)
        readmes = [wdir / "README.md", *(wdir / rel / "README.md" for rel in TARGET_LESSONS[slug])]
        for rm in readmes:
            if not rm.is_file():
                failures.append(f"{rm.relative_to(REPO_ROOT)}: missing README.md")
                continue
            txt = rm.read_text(encoding="utf-8")
            if not re.search(r"^##\s+.*License\b", txt, re.MULTILINE | re.IGNORECASE):
                failures.append(f"{rm.relative_to(REPO_ROOT)}: missing ## License section")
            elif "Eri Santos" not in txt or "Apache" not in txt:
                failures.append(f"{rm.relative_to(REPO_ROOT)}: License section missing Eri Santos / Apache-2.0")
    assert failures == [], "ADK license/copyright violations:\n" + "\n".join(failures[:20])


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t1_f20_03_all_active_adk_folders_match_identifier_regex() -> None:
    """T1_F20_03: 100% of active module/lesson folders match ^mNN_slug$ / ^lNN_M_slug$ and str.isidentifier()."""
    bad: list[str] = []
    for slug in ADK_WORKSHOPS:
        wdir = workshop_dir(slug)
        stub_tops = {s.split("/", 1)[0] for s in LEGACY_STUB_FOLDERS[slug]}
        for top in sorted(d for d in wdir.iterdir() if d.is_dir()):
            if top.name in _ALLOWED_TOP_DIRS or top.name in stub_tops or top.name.startswith("."):
                continue
            if not MODULE_DIR_RE.match(top.name) or not top.name.isidentifier():
                bad.append(f"{slug}/{top.name} (invalid module folder)")
                continue
            if top.name.startswith("m00_"):
                continue
            for child in sorted(c for c in top.iterdir() if c.is_dir()):
                if child.name.startswith(".") or child.name == "__pycache__":
                    continue
                if not LESSON_DIR_RE.match(child.name) or not child.name.isidentifier():
                    bad.append(f"{slug}/{top.name}/{child.name} (invalid lesson folder)")
    assert bad == [], f"Non-identifier ADK module/lesson folders found: {bad}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t1_f20_04_zero_ipynb_notebooks_across_adk_track() -> None:
    """T1_F20_04: Zero .ipynb files exist anywhere across all 5 workshops/google-adk-* directories."""
    notebooks: list[str] = []
    for slug in (*ADK_WORKSHOPS, "google-adk-shared"):
        for p in git_ls_files(f"workshops/{slug}"):
            if p.suffix == ".ipynb":
                notebooks.append(p.relative_to(REPO_ROOT).as_posix())
    assert notebooks == [], f"Disallowed .ipynb files found in ADK track: {notebooks}"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t1_f20_05_all_env_examples_disable_span_capture_and_use_ga_models() -> None:
    """T1_F20_05: All 4 ADK .env.example files disable trace message content capture and use only GA model IDs."""
    for slug in ADK_WORKSHOPS:
        env_path = workshop_dir(slug) / ".env.example"
        assert env_path.is_file(), f"Missing {env_path}"
        parsed = parse_env_example(env_path)
        assert parsed.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").lower() == "false", (
            f"{slug}/.env.example must set ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false"
        )
        model_keys = [k for k in parsed if _is_model_id_env_key(k)]
        assert model_keys, f"{slug}/.env.example declares no model keys"
        for key in model_keys:
            val = parsed[key]
            assert val in _GA_MODEL_IDS, f"{slug}/.env.example {key}={val!r} is not an approved GA model"


@pytest.mark.tier1
@pytest.mark.phase5
@pytest.mark.feature("F20")
def test_t1_f20_06_full_track_zero_corp_markers_banned_ids_and_url_tallies() -> None:
    """T1_F20_06: Zero corp markers, banned project IDs, or prose URL tallies across ADK workshops, tools/, READMEs, and tests."""
    goog_re = re.compile(r"\b(?!id\.goog\b)[a-z0-9_-]+\.goog\b", re.IGNORECASE)
    shortlink_re = re.compile(r"(?:^|[\s(`\"'])(?:go|b|cl)/[a-z0-9][a-z0-9_-]{1,}\b")
    banned_vals = (
        BANNED_NEEDLES["personal_prj"],
        BANNED_NEEDLES["prj_dev"],
        BANNED_NEEDLES["argolis_prj"],
        BANNED_NEEDLES["proj_num"],
        BANNED_NEEDLES["corp_host"],
        BANNED_NEEDLES["corp_email"],
    )
    test_leak_vals = (
        BANNED_NEEDLES["personal_prj"],
        BANNED_NEEDLES["prj_dev"],
        BANNED_NEEDLES["argolis_prj"],
        BANNED_NEEDLES["corp_email"],
    )
    scan_paths: list[Path] = []
    for slug in (*ADK_WORKSHOPS, "google-adk-shared"):
        scan_paths.extend(git_ls_files(f"workshops/{slug}"))
    scan_paths.extend(git_ls_files("tools"))
    scan_paths.extend(sorted((REPO_ROOT / "tests" / "adk_e2e").glob("*.py")))
    for top_doc in (REPO_ROOT / "README.md", REPO_ROOT / "workshops" / "README.md"):
        if top_doc.is_file():
            scan_paths.append(top_doc)

    violations: list[str] = []
    for path in scan_paths:
        text = _read_text_safe(path)
        if text is None:
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        low = text.lower()
        for needle in banned_vals:
            if needle.lower() in low:
                violations.append(f"{rel}: contains banned identifier")
        if rel.startswith("workshops/google-adk-"):
            if _CORP_HOST_RE.search(text) or goog_re.search(text):
                violations.append(f"{rel}: contains internal .corp/.goog hostname")
            if shortlink_re.search(text):
                violations.append(f"{rel}: contains internal shortlink")
            if path.suffix == ".md":
                for lineno, line in enumerate(text.splitlines(), 1):
                    if _PROSE_TALLY_RE.search(line):
                        violations.append(f"{rel}:{lineno}: prose URL tally violation")

    # Scan non-adk_e2e tests (including tests/test_adk_gates.py) for personal/Argolis/corp-email leaks
    # without tripping on intentional negative-fixture patterns (12-digit number / .corp host) in unit tests.
    for path in git_ls_files("tests"):
        rel = path.relative_to(REPO_ROOT).as_posix()
        if rel.startswith("tests/adk_e2e/"):
            continue
        text = _read_text_safe(path)
        if text is None:
            continue
        low = text.lower()
        for needle in test_leak_vals:
            if needle.lower() in low:
                violations.append(f"{rel}: contains banned project/email identifier")

    assert violations == [], "Full-track hygiene violations:\n" + "\n".join(violations[:20])
