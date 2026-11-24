# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Tier 4 Opaque-Box E2E Suite: Real-World Application Scenarios (T4_01-T4_12).

Executes 12 end-to-end multi-step workload scenarios simulating learners,
instructors, CI gatekeepers, security/privacy auditors, FinOps operators,
concurrent multi-worker operators, bookmark migrators, and workshop authors
across Phases 0-5 of the Google ADK workshops upgrade.
"""

from __future__ import annotations

import ast
import datetime as dt
import difflib
import hashlib
import json
import re
import subprocess
import textwrap
from pathlib import Path
from typing import Any

import pytest

from tests.adk_e2e import helpers
from tests.conftest import resolve_harness_path

# Hygiene-clean dynamically assembled patterns for negative security/UI scans.
_NATIVE_DIALOG_HTML_JS_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:window\.)?(?:al" + r"ert|con" + r"firm|pro" + r"mpt)\s*\(",
)
_NATIVE_DIALOG_PY_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:window\.(?:al" + r"ert|con" + r"firm|pro" + r"mpt)|(?:al" + r"ert|con" + r"firm))\s*\(",
)
_HOST_WILDCARD_RE = re.compile(r"0\.0\.0\.0")
_PROJECT_NUM_PATH_RE = re.compile(r"projects/\d{12}/")
_CORP_DOMAIN_RE = re.compile(
    r"(?:\b[A-Za-z0-9][A-Za-z0-9_-]*\.co"
    + r"rp(?![A-Za-z0-9_-])(?!\.example\.(?:com|org|net)(?![A-Za-z0-9_-]|\.[A-Za-z0-9_-]))(?:\.[A-Za-z0-9_.-]+)?"
    + r"|\bco"
    + r"rp\.goo"
    + r"gle\.com\b)",
    re.IGNORECASE,
)
_COPY_ENV_RE = helpers.COPY_ENV_RE
_HEALTHZ_RE = re.compile(r"/heal" + r"thz\b")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NON_RELATIVE_PREFIXES = ("#", "http://", "https://", "mailto:", "data:", "javascript:", "file://")
_REQUIRED_DEMOS = (
    "demos/adk-model-routing",
    "demos/adk-context-caching",
    "demos/adk-langchain-a2a",
    "demos/adk-subagent-permissions",
    "demos/adk-tools-showcase",
    "demos/vertex-consumption-options",
)
_TEN_CANONICAL_KINDS: tuple[str, ...] = (
    "agent_runtime_engine",
    "cloud_run_service",
    "pubsub_subscription",
    "eventarc_trigger",
    "model_armor_template",
    "agent_registry_entry",
    "vertex_context_cache",
    "gcs_prefix",
    "bq_table",
    "firestore_session_doc",
)


def _abs_path(path: Path) -> Path:
    return path if path.is_absolute() else (helpers.REPO_ROOT / path)


def _rel_posix(path: Path) -> str:
    abs_p = _abs_path(path)
    try:
        return abs_p.relative_to(helpers.REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _snapshot_tree(root: Path) -> dict[str, str]:
    snap: dict[str, str] = {}
    for p in helpers.find_non_venv_files(root, "*"):
        snap[p.relative_to(root).as_posix()] = _sha256_file(p)
    return snap


def _resolve_relative_link(md_path: Path, raw_link: str) -> Path | None:
    cleaned = raw_link.strip().strip("<>")
    if not cleaned or cleaned.startswith(_NON_RELATIVE_PREFIXES):
        return None
    target = cleaned.split("#", 1)[0].split("?", 1)[0]
    if not target:
        return None
    return (md_path.resolve().parent / target).resolve()


def _scan_web_app_safety(app_dir: Path, expected_port: int) -> tuple[list[str], list[str], bool]:
    """Audit a FastAPI web app directory for native dialogs, 0.0.0.0 binds, and runtime loopback port."""
    dialog_hits: list[str] = []
    wildcard_hits: list[str] = []
    runtime_code_chunks: list[str] = []
    port_str = str(expected_port)

    for p in helpers.find_non_venv_files(app_dir, "*"):
        if p.suffix not in {".py", ".html", ".js", ".ts", ".css", ".md", ".sh"}:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if p.suffix in {".html", ".js", ".ts"} and _NATIVE_DIALOG_HTML_JS_RE.search(text):
            dialog_hits.append(str(p))
        elif p.suffix == ".py" and _NATIVE_DIALOG_PY_RE.search(text):
            dialog_hits.append(str(p))
        if _HOST_WILDCARD_RE.search(text):
            wildcard_hits.append(str(p))
        if p.suffix in {".py", ".sh"}:
            runtime_code_chunks.append(text)

    runtime_code = "\n".join(runtime_code_chunks)
    has_loopback_port = (
        "127.0.0.1" in runtime_code or "localhost" in runtime_code
    ) and port_str in runtime_code
    return dialog_hits, wildcard_hits, has_loopback_port


def _parse_teardown_json(stdout: str) -> dict[str, Any]:
    """Delegate teardown --dry-run JSON extraction and schema validation to helpers."""
    return helpers.parse_teardown_dry_run_json(stdout)


_inspect_ci_adk_runs = helpers.inspect_ci_adk_runs


def _probe_app_views_and_404(
    slug: str,
    app_dir_rel: str,
    expected_view_keywords: dict[str, tuple[str, ...]],
    not_found_path: str,
) -> dict[str, dict[str, Any]]:
    """Delegate custom FastAPI view probing and 404 hygiene check to helpers."""
    return helpers.probe_fastapi_custom_views(
        slug,
        app_dir_rel,
        expected_view_keywords,
        not_found_path=not_found_path,
        require_distinct_routes=True,
    )


def _assert_no_simulated_fallbacks_in_py(py_path: Path) -> None:
    """AST check confirming no has_api_key=True or simulated prints inside except handlers."""
    source = py_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(py_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if (
                    isinstance(tgt, ast.Name)
                    and tgt.id == "has_api_key"
                    and isinstance(node.value, ast.Constant)
                    and node.value.value is True
                ):
                    raise AssertionError(f"Prohibited fake assignment has_api_key=True in {py_path}")
        if isinstance(node, ast.ExceptHandler):
            seg = ast.get_source_segment(source, node) or ""
            if "simulated" in seg.lower():
                raise AssertionError(f"Prohibited simulated fallback inside except block in {py_path}")


def _extract_hcl_resource_blocks(tf_text: str, resource_type: str) -> list[str]:
    """Extract full balanced-brace HCL blocks for a given Terraform resource type."""
    pattern = re.compile(rf'resource\s+"{re.escape(resource_type)}"\s+"[^"]+"\s*\{{')
    blocks: list[str] = []
    for match in pattern.finditer(tf_text):
        start = match.start()
        brace_pos = tf_text.find("{", match.start())
        depth = 0
        end = brace_pos
        for idx in range(brace_pos, len(tf_text)):
            ch = tf_text[idx]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = idx + 1
                    break
        blocks.append(tf_text[start:end])
    return blocks


def _count_marp_slides(md_text: str) -> tuple[bool, int]:
    """Return (has_valid_marp_frontmatter, slide_count) for a Marp deck."""
    lines = md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False, 0
    fm_end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            fm_end = idx
            break
    if fm_end is None:
        return False, 0
    frontmatter = "\n".join(lines[1:fm_end]).lower()
    has_marp = "marp: true" in frontmatter and "paginate: true" in frontmatter
    body_lines = lines[fm_end + 1 :]
    in_fence = False
    separators = 0
    for line in body_lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and stripped == "---":
            separators += 1
    return has_marp, 1 + separators


def _extract_uv_exclude_newer(ci_yaml: dict[str, Any]) -> str | None:
    top_env = ci_yaml.get("env")
    if isinstance(top_env, dict) and "UV_EXCLUDE_NEWER" in top_env:
        return str(top_env["UV_EXCLUDE_NEWER"])
    jobs = ci_yaml.get("jobs")
    if isinstance(jobs, dict):
        for job in jobs.values():
            if isinstance(job, dict):
                jenv = job.get("env")
                if isinstance(jenv, dict) and "UV_EXCLUDE_NEWER" in jenv:
                    return str(jenv["UV_EXCLUDE_NEWER"])
    return None


def _parse_iso_utc(raw: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def _run_capstone_grade_checks(slug: str) -> None:
    """Assert capstone grade.py passes on default/solution and fails on unimplemented exercise.py."""
    cap_dir = helpers.workshop_dir(slug) / helpers.CAPSTONE_LESSONS[slug]
    grade_py = cap_dir / "grade.py"
    exercise_py = cap_dir / "exercise.py"
    assert grade_py.is_file(), f"Missing capstone grade.py: {grade_py}"
    assert exercise_py.is_file(), f"Missing capstone exercise.py: {exercise_py}"

    pass_res = helpers.run_in_workshop_venv(
        slug, [str(grade_py), "--offline"], cwd=cap_dir, strip_gcp_creds=True
    )
    assert pass_res.returncode == 0, (
        f"{slug} capstone grade.py --offline failed:\n{pass_res.combined_output}"
    )

    fail_res = helpers.run_in_workshop_venv(
        slug,
        [str(grade_py), "--offline", "--target", str(exercise_py)],
        cwd=cap_dir,
        strip_gcp_creds=True,
    )
    assert fail_res.returncode != 0, (
        f"{slug} capstone grade.py unexpectedly passed on unimplemented exercise.py:\n"
        f"{fail_res.combined_output}"
    )
    assert "usage:" not in fail_res.stderr.lower(), (
        f"{slug} capstone grade.py rejected --target with argparse usage error:\n{fail_res.combined_output}"
    )
    assert "Traceback (most recent call last)" not in fail_res.combined_output, (
        f"{slug} capstone grade.py crashed with unhandled traceback on exercise.py:\n{fail_res.combined_output}"
    )


def _ledger_manage_snippet(action: str, ledger_path: Path, owner_tag: str, entries: list[tuple[str, str]]) -> str:
    """Opaque-box snippet for seeding, listing, or owner-purging adk_lab.ledger entries."""
    payload = json.dumps(entries)
    return textwrap.dedent(
        f"""
        import inspect, json, os
        from pathlib import Path
        import adk_lab.ledger as ledger_mod

        action = {action!r}
        ledger_path = Path({str(ledger_path)!r})
        owner_tag = {owner_tag!r}
        entries = json.loads({payload!r})
        os.environ["ADK_LAB_LEDGER_PATH"] = str(ledger_path)

        def _call_with_kwargs(fn, mapping):
            sig = inspect.signature(fn)
            kwargs = {{}}
            for pname in sig.parameters:
                for aliases, val in mapping:
                    if pname in aliases:
                        kwargs[pname] = val
                        break
            return fn(**kwargs)

        def _get_ledger_instance():
            for cls_name in ("ResourceLedger", "Ledger"):
                cls = getattr(ledger_mod, cls_name, None)
                if cls is not None:
                    return cls(ledger_path)
            return None

        def _record(kind, res_id):
            mapping = [
                (("kind", "category", "resource_type"), kind),
                (("resource_id", "resource_name", "name", "id"), res_id),
                (("owner_tag", "owner"), owner_tag),
                (("ledger_path", "path"), ledger_path),
                (("metadata",), {{"scenario": "tier4"}}),
            ]
            for fn_name in ("record_resource", "add_resource", "register_resource", "record"):
                fn = getattr(ledger_mod, fn_name, None)
                if callable(fn):
                    _call_with_kwargs(fn, mapping)
                    return
            inst = _get_ledger_instance()
            if inst is not None:
                for m_name in ("record_resource", "record", "add", "register"):
                    m = getattr(inst, m_name, None)
                    if callable(m):
                        _call_with_kwargs(m, mapping)
                        return
            raise AssertionError("No public record API found on adk_lab.ledger")

        def _list(filter_owner):
            mapping = [
                (("owner_tag", "owner"), filter_owner),
                (("active_only",), True),
                (("ledger_path", "path"), ledger_path),
            ]
            for fn_name in ("list_resources", "load_entries", "entries_for_owner", "list_entries"):
                fn = getattr(ledger_mod, fn_name, None)
                if callable(fn):
                    return list(_call_with_kwargs(fn, mapping) or [])
            inst = _get_ledger_instance()
            if inst is not None:
                for m_name in ("list_resources", "list", "list_entries", "entries"):
                    m = getattr(inst, m_name, None)
                    if callable(m):
                        return list(_call_with_kwargs(m, mapping) or [])
            raise AssertionError("No public list API found on adk_lab.ledger")

        def _purge_owner(target_owner):
            # Prefer dedicated owner-clearing function if exposed; otherwise remove/mark each entry.
            for fn_name in ("clear_owner", "remove_owner", "purge_owner", "delete_owner"):
                fn = getattr(ledger_mod, fn_name, None)
                if callable(fn):
                    _call_with_kwargs(fn, [(("owner_tag", "owner"), target_owner), (("ledger_path", "path"), ledger_path)])
                    return
            inst = _get_ledger_instance()
            if inst is not None:
                for m_name in ("clear_owner", "remove_owner", "purge_owner"):
                    m = getattr(inst, m_name, None)
                    if callable(m):
                        _call_with_kwargs(m, [(("owner_tag", "owner"), target_owner)])
                        return
            items = _list(target_owner)
            for item in items:
                kind = item.get("kind") or item.get("category") or item.get("resource_type")
                res_id = item.get("resource_id") or item.get("resource_name") or item.get("id")
                removed = False
                for fn_name in ("remove_resource", "delete_resource", "mark_resource_status"):
                    fn = getattr(ledger_mod, fn_name, None)
                    if callable(fn):
                        _call_with_kwargs(
                            fn,
                            [
                                (("kind", "category", "resource_type"), kind),
                                (("resource_id", "resource_name", "name", "id"), res_id),
                                (("status",), "DELETED"),
                                (("expected_owner_tag", "owner_tag", "owner"), target_owner),
                                (("ledger_path", "path"), ledger_path),
                            ],
                        )
                        removed = True
                        break
                if not removed and inst is not None:
                    for m_name in ("remove_resource", "remove", "delete", "mark_status"):
                        m = getattr(inst, m_name, None)
                        if callable(m):
                            _call_with_kwargs(
                                m,
                                [
                                    (("kind", "category", "resource_type"), kind),
                                    (("resource_id", "resource_name", "name", "id"), res_id),
                                    (("status",), "DELETED"),
                                    (("owner_tag", "owner"), target_owner),
                                ],
                            )
                            removed = True
                            break
                assert removed, f"Unable to remove/purge ledger entry {{item!r}}"

        if action == "seed":
            for kind, res_id in entries:
                _record(kind, res_id)
            own = _list(owner_tag)
            assert len(own) >= len(entries), f"Expected >= {{len(entries)}} entries for {{owner_tag}}, got {{len(own)}}"
            print(json.dumps({{"owner": owner_tag, "count": len(own)}}))
        elif action == "purge":
            _purge_owner(owner_tag)
            remaining = _list(owner_tag)
            print(json.dumps({{"owner": owner_tag, "remaining": len(remaining)}}))
        elif action == "list":
            items = _list(owner_tag if owner_tag != "*" else None)
            print(json.dumps({{"owner": owner_tag, "count": len(items), "items": items}}))
        else:
            raise ValueError(f"Unknown action: {{action}}")
        """
    )


# ---------------------------------------------------------------------------
# Tier 4 Real-World Application Scenarios (T4_01 - T4_12)
# ---------------------------------------------------------------------------


@pytest.mark.tier4
@pytest.mark.phase1
@pytest.mark.feature("F02")
@pytest.mark.feature("F03")
@pytest.mark.feature("F07")
@pytest.mark.feature("F08")
def test_t4_01_beginner_learner_zero_to_stage1_capstone() -> None:
    """T4_01: Beginner learner runs setup check, 7 core basics lessons, Stage 1 capstone grader, and 23/23 AgentLoader."""
    basics_dir = helpers.workshop_dir("google-adk-basics")

    # 1. Environment verification offline
    verify_env = basics_dir / "m00_setup" / "verify_environment.py"
    assert verify_env.is_file(), f"Missing basics setup script: {verify_env}"
    env_res = helpers.run_in_workshop_venv(
        "google-adk-basics",
        [str(verify_env), "--offline"],
        cwd=verify_env.parent,
        strip_gcp_creds=True,
    )
    assert env_res.returncode == 0, f"m00_setup/verify_environment.py --offline failed:\n{env_res.combined_output}"

    # 2. Progress through 7 milestone basics lessons (demo.py & solution.py offline)
    milestone_lessons = (
        "m01_agent_foundations/l01_1_hello_agent_on_vertex_ai",
        "m02_structured_contracts/l02_1_output_schema_and_output_key",
        "m02_structured_contracts/l02_2_input_schema_validation",
        "m03_tools_on_google_cloud/l03_2_bigquery_toolset",
        "m04_state_sessions_artifacts/l04_3_persistent_sessions",
        "m05_model_context_protocol/l05_1_local_mcp_stdio",
        "m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents",
    )
    for rel in milestone_lessons:
        ldir = basics_dir / rel
        for script_name in ("demo.py", "solution.py"):
            res = helpers.run_in_workshop_venv(
                "google-adk-basics",
                [str(ldir / script_name), "--offline"],
                cwd=ldir,
                strip_gcp_creds=True,
            )
            assert res.returncode == 0, f"basics/{rel}/{script_name} --offline failed:\n{res.combined_output}"

    # 3. Stage 1 capstone demo, solution, positive grader, negative exercise grader
    cap_dir = basics_dir / helpers.CAPSTONE_LESSONS["google-adk-basics"]
    for script_name in ("demo.py", "solution.py"):
        cap_res = helpers.run_in_workshop_venv(
            "google-adk-basics",
            [str(cap_dir / script_name), "--offline"],
            cwd=cap_dir,
            strip_gcp_creds=True,
        )
        assert cap_res.returncode == 0, f"basics capstone {script_name} failed:\n{cap_res.combined_output}"
    _run_capstone_grade_checks("google-adk-basics")

    # 4. All 23 lessons load cleanly via NestedAgentLoader
    lessons = helpers.TARGET_LESSONS["google-adk-basics"]
    assert len(lessons) == 23
    loaded = helpers.probe_agent_loader("google-adk-basics", lessons, mode="nested")
    for rel in lessons:
        assert loaded.get(rel, {}).get("ok") is True, f"NestedAgentLoader failed for basics/{rel}: {loaded.get(rel)}"


@pytest.mark.tier4
@pytest.mark.phase2
@pytest.mark.feature("F02")
@pytest.mark.feature("F03")
@pytest.mark.feature("F09")
@pytest.mark.feature("F10")
def test_t4_02_intermediate_learner_guarded_kpi_workflow_and_legacy_migration() -> None:
    """T4_02: Intermediate learner completes workflows, guardrails/HITL, Stage 2 capstone, and m90_* deprecation check."""
    inter_dir = helpers.workshop_dir("google-adk-intermediate")

    # 1. Core workflow & delegation progression
    workflow_lessons = (
        "m01_workflow_graphs/l01_1_sequential_workflow",
        "m01_workflow_graphs/l01_3_parallel_fan_out_and_join",
        "m01_workflow_graphs/l01_5_loops_and_self_correction",
        "m02_dynamic_and_resilient_graphs/l02_1_dynamic_nodes_and_parallel_workers",
        "m03_multi_agent_delegation/l03_1_llm_routing_with_transfer",
        "m03_multi_agent_delegation/l03_2_task_mode_delegation",
    )
    for rel in workflow_lessons:
        ldir = inter_dir / rel
        res = helpers.run_in_workshop_venv(
            "google-adk-intermediate",
            [str(ldir / "demo.py"), "--offline"],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert res.returncode == 0, f"intermediate/{rel}/demo.py --offline failed:\n{res.combined_output}"

    # 2. Guardrails & async HITL lessons (GCP-backed lessons must emit [offline] fake outputs)
    guardrail_and_hitl = (
        ("m04_callbacks_and_guardrails/l04_2_tool_guardrails", True),
        ("m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog", True),
        ("m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume", False),
        ("m05_hitl_and_async_tools/l05_2_long_running_bigquery_jobs", False),
        ("m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc", True),
    )
    for rel, requires_fake_tag in guardrail_and_hitl:
        ldir = inter_dir / rel
        res = helpers.run_in_workshop_venv(
            "google-adk-intermediate",
            [str(ldir / "demo.py"), "--offline"],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert res.returncode == 0, f"intermediate/{rel}/demo.py --offline failed:\n{res.combined_output}"
        if requires_fake_tag:
            assert "[offline]" in res.combined_output.lower(), (
                f"Expected [offline] fake marker from intermediate/{rel}:\n{res.combined_output}"
            )

    # 3. Grade Stage 2 capstone (solution PASS, exercise FAIL)
    cap_dir = inter_dir / helpers.CAPSTONE_LESSONS["google-adk-intermediate"]
    cap_demo = helpers.run_in_workshop_venv(
        "google-adk-intermediate",
        [str(cap_dir / "demo.py"), "--offline"],
        cwd=cap_dir,
        strip_gcp_creds=True,
    )
    assert cap_demo.returncode == 0, f"intermediate capstone demo failed:\n{cap_demo.combined_output}"
    _run_capstone_grade_checks("google-adk-intermediate")

    # 4. Deprecation exclusivity strictly from l90_1, l90_2, l90_3
    report = helpers.cached_workshop_script_report("google-adk-intermediate")
    assert report["counts"].get("FAIL", 0) == 0
    assert report["counts"].get("TIMEOUT", 0) == 0
    emitting = {
        Path(item["script"]).parent.name
        for item in report["results"]
        if item.get("deprecation_warnings")
    }
    assert emitting == set(helpers.DEPR_APPENDIX_LESSONS), (
        f"Expected deprecations strictly from {sorted(helpers.DEPR_APPENDIX_LESSONS)}, got {sorted(emitting)}"
    )


@pytest.mark.tier4
@pytest.mark.phase3
@pytest.mark.feature("F02")
@pytest.mark.feature("F11")
@pytest.mark.feature("F12")
@pytest.mark.feature("F13")
def test_t4_03_advanced_learner_governed_agent_and_governance_studio() -> None:
    """T4_03: Advanced learner exercises production pillars, Preview dry-runs, Stage 3 capstone, and Governance Studio."""
    adv_dir = helpers.workshop_dir("google-adk-advanced")

    # 1. Core advanced production pillars
    core_pillars = (
        "m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade",
        "m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server",
        "m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run",
        "m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction",
        "m03_context_engineering_and_extensibility/l03_2_plugins_and_bigquery_agent_analytics",
        "m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing",
        "m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions",
        "m04_state_memory_and_knowledge/l04_2_memory_bank",
        "m05_governance_and_security/l05_4_model_armor_defense_in_depth",
    )
    for rel in core_pillars:
        ldir = adv_dir / rel
        res = helpers.run_in_workshop_venv(
            "google-adk-advanced",
            [str(ldir / "demo.py"), "--offline"],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert res.returncode == 0, f"advanced/{rel}/demo.py --offline failed:\n{res.combined_output}"

    # 2. Preview dry-run lessons execute cleanly with zero fabricated live fallbacks
    preview_lessons = helpers.PREVIEW_LESSONS["google-adk-advanced"]
    assert len(preview_lessons) >= 3
    for rel in preview_lessons:
        ldir = adv_dir / rel
        demo_py = ldir / "demo.py"
        _assert_no_simulated_fallbacks_in_py(demo_py)
        res = helpers.run_in_workshop_venv(
            "google-adk-advanced",
            [str(demo_py), "--offline"],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert res.returncode == 0, f"Preview lesson advanced/{rel} offline dry-run failed:\n{res.combined_output}"

    # 3. Grade Stage 3 capstone
    cap_dir = adv_dir / helpers.CAPSTONE_LESSONS["google-adk-advanced"]
    cap_demo = helpers.run_in_workshop_venv(
        "google-adk-advanced",
        [str(cap_dir / "demo.py"), "--offline"],
        cwd=cap_dir,
        strip_gcp_creds=True,
    )
    assert cap_demo.returncode == 0, f"advanced capstone demo failed:\n{cap_demo.combined_output}"
    _run_capstone_grade_checks("google-adk-advanced")

    # 4. Governance Studio views, 404 hygiene, loopback :8086, and 0 native browser dialogs
    studio_dir = adv_dir / "studio"
    dialog_hits, wildcard_hits, has_loopback = _scan_web_app_safety(studio_dir, expected_port=8086)
    assert not dialog_hits, f"Native dialogs found in studio/: {dialog_hits}"
    assert not wildcard_hits, f"0.0.0.0 bind found in studio/: {wildcard_hits}"
    assert has_loopback, "studio/ must bind to 127.0.0.1/localhost on port 8086"

    views = _probe_app_views_and_404(
        "google-adk-advanced",
        "studio",
        {
            "policy_decisions": ("policy", "policies", "armor", "dlp", "decision"),
            "identity_registry_bindings": ("identity", "identities", "registry", "binding"),
            "agent_events_timeline": ("event", "timeline", "agent_events"),
        },
        not_found_path="/nonexistent-t4-03-probe",
    )
    assert len(views) == 3


@pytest.mark.tier4
@pytest.mark.phase4
@pytest.mark.feature("F14")
@pytest.mark.feature("F15")
@pytest.mark.feature("F16")
def test_t4_04_platform_engineer_agentcli_lifecycle_and_ops_console() -> None:
    """T4_04: Platform engineer validates reference_app/, runs m01-m05 lifecycle, grades capstone, probes Ops Console."""
    cli_dir = helpers.workshop_dir("google-adk-agentcli")

    # 1. Single committed reference_app/, clean Dockerfile, 0 per-lesson agent.py
    ref_app = cli_dir / "reference_app"
    assert ref_app.is_dir(), f"Missing reference_app/: {ref_app}"
    ref_probe = helpers.probe_agent_loader("google-adk-agentcli", ["reference_app"], mode="flat")
    if not ref_probe.get("reference_app", {}).get("ok"):
        ref_nested = helpers.probe_agent_loader("google-adk-agentcli", ["reference_app"], mode="nested")
        assert ref_nested.get("reference_app", {}).get("ok") is True, (
            f"reference_app failed AgentLoader: flat={ref_probe}, nested={ref_nested}"
        )

    dockerfiles = helpers.find_non_venv_files(ref_app, "Dockerfile*")
    assert dockerfiles, f"Expected Dockerfile inside {ref_app}"
    for df in dockerfiles:
        df_text = df.read_text(encoding="utf-8")
        assert not _COPY_ENV_RE.search(df_text), f"Forbidden COPY .env in {df}"
        assert not _HEALTHZ_RE.search(df_text), f"Reserved /healthz found in {df}"
        assert "uvicorn agent:root_agent" not in df_text, f"Invalid ASGI entrypoint in {df}"

    per_lesson_agents = [
        p
        for mdir in sorted(cli_dir.glob("m[0-9][0-9]_*"))
        if mdir.is_dir()
        for p in helpers.find_non_venv_files(mdir, "agent.py")
    ]
    assert per_lesson_agents == [], f"Unexpected per-lesson agent.py files: {per_lesson_agents}"

    # 2. Execute m01-m05 workflow and confirm l01_2 leaves reference_app/ untouched on disk
    before_ref_snap = _snapshot_tree(ref_app)
    l01_2 = cli_dir / "m01_spec_driven_scaffolding" / "l01_2_spec_and_scaffold_prototype"
    l01_2_res = helpers.run_in_workshop_venv(
        "google-adk-agentcli",
        [str(l01_2 / "demo.py"), "--offline"],
        cwd=l01_2,
        strip_gcp_creds=True,
    )
    assert l01_2_res.returncode == 0, f"agentcli l01_2 demo failed:\n{l01_2_res.combined_output}"
    assert _snapshot_tree(ref_app) == before_ref_snap, "l01_2 mutated committed reference_app/ instead of temp dir"

    lifecycle_lessons = (
        "m02_quality_flywheel/l02_1_eval_datasets_and_metrics",
        "m02_quality_flywheel/l02_3_optimize_with_gepa",
        "m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform",
        "m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation",
        "m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers",
        "m04_deployment_targets/l04_3_deploy_to_gke",
        "m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry",
        "m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics",
        "m05_publish_observe_operate/l05_4_finops_and_teardown",
    )
    for rel in lifecycle_lessons:
        ldir = cli_dir / rel
        res = helpers.run_in_workshop_venv(
            "google-adk-agentcli",
            [str(ldir / "demo.py"), "--offline"],
            cwd=ldir,
            strip_gcp_creds=True,
        )
        assert res.returncode == 0, f"agentcli/{rel}/demo.py --offline failed:\n{res.combined_output}"

    l05_2_sql = "\n".join(
        p.read_text(encoding="utf-8")
        for p in helpers.find_non_venv_files(
            cli_dir / "m05_publish_observe_operate" / "l05_2_observability_trace_and_bigquery_analytics",
            "*.sql",
        )
    )
    assert "agent_events" in l05_2_sql and "APPROX_QUANTILES" in l05_2_sql.upper()

    # 3. Grade Stage 4 capstone
    _run_capstone_grade_checks("google-adk-agentcli")

    # 4. Ops Console views, 404 hygiene, loopback :8087, and 0 native browser dialogs
    console_dir = cli_dir / "console"
    dialog_hits, wildcard_hits, has_loopback = _scan_web_app_safety(console_dir, expected_port=8087)
    assert not dialog_hits, f"Native dialogs found in console/: {dialog_hits}"
    assert not wildcard_hits, f"0.0.0.0 bind found in console/: {wildcard_hits}"
    assert has_loopback, "console/ must bind to 127.0.0.1/localhost on port 8087"

    views = _probe_app_views_and_404(
        "google-adk-agentcli",
        "console",
        {
            "deployment_status": ("deploy", "deployment", "runtime", "cloud_run", "gke"),
            "eval_scores": ("eval", "score", "metric"),
            "trace_links": ("trace", "otel", "span"),
            "cost_per_agent": ("cost", "billing", "usd", "finops"),
        },
        not_found_path="/nonexistent-t4-04-probe",
    )
    assert len(views) == 4


@pytest.mark.tier4
@pytest.mark.phase4
@pytest.mark.feature("F03")
@pytest.mark.feature("F04")
@pytest.mark.feature("F08")
@pytest.mark.feature("F10")
@pytest.mark.feature("F13")
@pytest.mark.feature("F16")
def test_t4_05_workshop_instructor_preclass_readiness_and_zero_orphan_teardown(
    tmp_path: Path,
) -> None:
    """T4_05: Instructor verifies all 4 Reference Hubs, Terraform/bootstrap dry-runs, and zero-orphan teardown cycle."""
    total_lectures = 0
    total_architectures = 0
    total_cheatsheets = 0
    total_slides = 0

    for slug in helpers.ADK_WORKSHOPS:
        wdir = helpers.workshop_dir(slug)
        expected = helpers.EXPECTED_HUB_COUNTS[slug]

        guide = wdir / "INSTRUCTOR_GUIDE.md"
        assert guide.is_file(), f"Missing {guide}"
        assert len(guide.read_text(encoding="utf-8").splitlines()) >= 220, f"{guide} under 220 lines"

        lectures = sorted(p for p in (wdir / "lectures").glob("*.md") if p.name != "README.md")
        assert len(lectures) == expected["lectures"], f"{slug} lectures count mismatch: {len(lectures)}"
        for lec in lectures:
            assert len(lec.read_text(encoding="utf-8").splitlines()) >= 450, f"{lec} under 450 lines"
        total_lectures += len(lectures)

        archs = sorted(p for p in (wdir / "architectures").glob("*.md") if p.name != "README.md")
        assert len(archs) == expected["architectures"], f"{slug} architectures count mismatch: {len(archs)}"
        for arch in archs:
            min_lines = 150 if arch.name.startswith("00_") else 140
            assert len(arch.read_text(encoding="utf-8").splitlines()) >= min_lines, (
                f"{arch} under {min_lines} lines"
            )
        total_architectures += len(archs)

        cheats = sorted(p for p in (wdir / "cheatsheets").glob("*.md") if p.name != "README.md")
        assert len(cheats) == expected["cheatsheets"], f"{slug} cheatsheets count mismatch: {len(cheats)}"
        for ch in cheats:
            assert len(ch.read_text(encoding="utf-8").splitlines()) >= 120, f"{ch} under 120 lines"
        total_cheatsheets += len(cheats)

        slides = sorted(p for p in (wdir / "slides").glob("*.md") if p.name != "README.md")
        assert len(slides) == expected["slides"], f"{slug} slides count mismatch: {len(slides)}"
        for deck in slides:
            deck_text = deck.read_text(encoding="utf-8")
            assert len(deck_text.splitlines()) >= 140, f"{deck} under 140 lines"
            has_marp, slide_count = _count_marp_slides(deck_text)
            assert has_marp, f"{deck} missing Marp frontmatter (marp: true, paginate: true)"
            assert slide_count >= 10, f"{deck} has only {slide_count} slides (expected >= 10)"
        total_slides += len(slides)

        # 2. Terraform validate & bootstrap dry-run
        infra_dir = wdir / "infra"
        tf_res = helpers.terraform_validate(infra_dir)
        assert tf_res.returncode == 0, f"{slug} terraform validate failed:\n{tf_res.combined_output}"
        boot_res = helpers.run_in_workshop_venv(
            slug, [str(infra_dir / "bootstrap.py"), "--dry-run"], strip_gcp_creds=True
        )
        assert boot_res.returncode == 0, f"{slug} bootstrap --dry-run failed:\n{boot_res.combined_output}"

    assert total_lectures == 24, f"Expected 24 total lectures, got {total_lectures}"
    assert total_architectures == 28, f"Expected 28 total architectures, got {total_architectures}"
    assert total_cheatsheets == 24, f"Expected 24 total cheatsheets, got {total_cheatsheets}"
    assert total_slides == 12, f"Expected 12 total slide decks, got {total_slides}"

    # 3. Seed 10-category temp ledger, run teardown --dry-run (non-mutating), purge owner, confirm 0 active entries
    ledger_path = tmp_path / "instructor_ledger.json"
    owner = "google-adk-basics"
    seeded_entries = [
        (
            kind,
            f"gs://demo-bucket/instructor-prefix-{idx}/"
            if kind == "gcs_prefix"
            else f"instructor-{kind}-{idx}",
        )
        for idx, kind in enumerate(_TEN_CANONICAL_KINDS)
    ]
    expected_ids = {rid for _, rid in seeded_entries}
    seed_res = helpers.run_python_snippet(
        "google-adk-shared",
        _ledger_manage_snippet("seed", ledger_path, owner, seeded_entries),
        env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
        strip_gcp_creds=True,
    )
    assert seed_res.returncode == 0, f"Failed to seed instructor ledger:\n{seed_res.combined_output}"
    sha_before = _sha256_file(ledger_path)

    teardown_py = helpers.workshop_dir(owner) / "infra" / "teardown.py"
    dry_res = helpers.run_in_workshop_venv(
        owner,
        [str(teardown_py), "--dry-run", "--owner", owner],
        env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
        strip_gcp_creds=True,
    )
    assert dry_res.returncode == 0, f"teardown --dry-run failed:\n{dry_res.combined_output}"
    pre_summary = _parse_teardown_json(dry_res.stdout)
    assert pre_summary.get("dry_run") is True, f"Expected dry_run=True: {pre_summary}"
    assert pre_summary.get("skipped", []) == [], f"Canonical kinds were skipped: {pre_summary}"
    assert pre_summary.get("errors", []) == [], f"Teardown preview had errors: {pre_summary}"
    planned_ids = {
        item.get("resource_id")
        for item in pre_summary.get("deleted", [])
        if isinstance(item, dict)
    }
    assert planned_ids == expected_ids, (
        f"Expected all 10 seeded resource IDs in summary['deleted']; "
        f"missing={sorted(expected_ids - planned_ids)}, extra={sorted(planned_ids - expected_ids)}"
    )
    assert pre_summary.get("remaining_active") == len(seeded_entries), (
        f"Dry-run should report {len(seeded_entries)} remaining_active entries: {pre_summary}"
    )
    assert _sha256_file(ledger_path) == sha_before, "teardown --dry-run modified the ledger file"

    purge_res = helpers.run_python_snippet(
        "google-adk-shared",
        _ledger_manage_snippet("purge", ledger_path, owner, []),
        env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
        strip_gcp_creds=True,
    )
    assert purge_res.returncode == 0, f"Ledger purge failed:\n{purge_res.combined_output}"
    purge_out = json.loads(purge_res.stdout.strip().splitlines()[-1])
    assert purge_out["remaining"] == 0

    post_dry = helpers.run_in_workshop_venv(
        owner,
        [str(teardown_py), "--dry-run", "--owner", owner],
        env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
        strip_gcp_creds=True,
    )
    assert post_dry.returncode == 0, f"Post-purge teardown --dry-run failed:\n{post_dry.combined_output}"
    post_summary = _parse_teardown_json(post_dry.stdout)
    assert post_summary.get("dry_run") is True, f"Expected dry_run=True post-purge: {post_summary}"
    assert post_summary.get("deleted", []) == [], f"Expected empty deleted list post-purge: {post_summary}"
    assert post_summary.get("skipped", []) == [], f"Expected empty skipped list post-purge: {post_summary}"
    assert post_summary.get("errors", []) == [], f"Expected empty errors list post-purge: {post_summary}"
    assert post_summary.get("remaining_active") == 0, (
        f"Expected remaining_active == 0 post-purge: {post_summary}"
    )


@pytest.mark.tier4
@pytest.mark.phase5
@pytest.mark.feature("F01")
@pytest.mark.feature("F05")
@pytest.mark.feature("F08")
@pytest.mark.feature("F10")
@pytest.mark.feature("F13")
@pytest.mark.feature("F16")
@pytest.mark.feature("F17")
@pytest.mark.feature("F18")
@pytest.mark.feature("F19")
def test_t4_06_ci_gatekeeper_full_pr_offline_verification_pipeline() -> None:
    """T4_06: CI gatekeeper validates ci.yml, 11-workshop verify_workshop, shared & workshop pytest suites, and index."""
    # 1. ci.yml YAML, UV_EXCLUDE_NEWER > 2026-11-20, no --live-gcp on PR triggers
    ci_path = helpers.REPO_ROOT / ".github" / "workflows" / "ci.yml"
    ci_yaml = helpers.parse_yaml_via_venv(ci_path)
    assert isinstance(ci_yaml, dict)
    raw_cutoff = _extract_uv_exclude_newer(ci_yaml)
    assert raw_cutoff is not None
    assert _parse_iso_utc(raw_cutoff) > dt.datetime(2026, 11, 20, 0, 0, 0, tzinfo=dt.timezone.utc)
    missing_strict_slugs, live_violations = _inspect_ci_adk_runs(ci_yaml)
    assert not missing_strict_slugs, (
        f"ci.yml missing offline --strict-docs verification for ADK slugs: {missing_strict_slugs}"
    )
    assert not live_violations, f"ci.yml must not run --live-gcp in PR CI steps: {live_violations}"

    # 2. All 11 workshops pass --skip-scripts --strict-docs
    all_res = helpers.run_verify_workshop("all", "--skip-scripts", "--strict-docs")
    assert all_res.returncode == 0, f"verify_workshop all failed:\n{all_res.combined_output}"

    # 3. All 4 ADK workshops pass full 6-gate --strict-docs (with scripts)
    for slug in helpers.ADK_WORKSHOPS:
        ws_res = helpers.run_verify_workshop(slug, "--strict-docs")
        assert ws_res.returncode == 0, f"verify_workshop {slug} --strict-docs failed:\n{ws_res.combined_output}"

    # 4. Default pytest tests isolation + pass, shared pytest < 5s, and all 4 ADK workshop pytest suites
    collect_res = helpers.run_cmd(
        [str(helpers.TOOLS_PYTHON), "-m", "pytest", "tests", "-q", "--collect-only", "-p", "no:cacheprovider"],
        cwd=helpers.REPO_ROOT,
    )
    assert collect_res.returncode == 0
    assert "adk_e2e" not in collect_res.stdout, (
        f"Default pytest tests collected adk_e2e files:\n{collect_res.stdout}"
    )

    repo_tests = helpers.run_cmd(
        [str(helpers.TOOLS_PYTHON), "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
        cwd=helpers.REPO_ROOT,
    )
    assert repo_tests.returncode == 0, f"Default pytest tests failed:\n{repo_tests.combined_output}"

    shared_pytest = helpers.run_in_workshop_venv(
        "google-adk-shared",
        ["-m", "pytest", str(helpers.SHARED_WORKSHOP_DIR / "tests"), "-q", "-p", "no:cacheprovider"],
        strip_gcp_creds=True,
    )
    assert shared_pytest.returncode == 0, f"google-adk-shared pytest failed:\n{shared_pytest.combined_output}"
    assert shared_pytest.elapsed_sec < 5.0, (
        f"google-adk-shared pytest exceeded 5.0s SLA: {shared_pytest.elapsed_sec:.2f}s"
    )

    for slug in helpers.ADK_WORKSHOPS:
        wtests = helpers.workshop_dir(slug) / "tests"
        ws_pytest = helpers.run_in_workshop_venv(
            slug,
            ["-m", "pytest", str(wtests), "-q", "-p", "no:cacheprovider"],
            strip_gcp_creds=True,
            timeout=180,
        )
        assert ws_pytest.returncode == 0, f"{slug} pytest suite failed:\n{ws_pytest.combined_output}"

    # 5. Tracked index contains zero secrets, locks, SQLite DBs, or state ledgers
    tracked = [_rel_posix(p) for p in helpers.git_ls_files()]
    forbidden_tracked = [
        rel
        for rel in tracked
        if (
            rel == ".env"
            or rel.endswith("/.env")
            or rel == "uv.lock"
            or rel.endswith("/uv.lock")
            or "/.adk/" in f"/{rel}"
            or rel.endswith((".db", ".sqlite3"))
            or ".adk_lab_state.json" in rel
        )
    ]
    assert not forbidden_tracked, f"Forbidden tracked runtime/secret files in git index: {forbidden_tracked}"

    # 6. Direct disk scan proving zero gitignored .adk_lab_state.json* ledgers remain in ADK workshops
    disk_ledger_leaks: list[str] = []
    for slug in (*helpers.ADK_WORKSHOPS, "google-adk-shared"):
        wdir = helpers.workshop_dir(slug)
        for p in helpers.find_non_venv_files(wdir, ".adk_lab_state.json*"):
            disk_ledger_leaks.append(_rel_posix(p))
    assert not disk_ledger_leaks, (
        f"Leftover gitignored runtime ledger files found on disk: {disk_ledger_leaks}"
    )


@pytest.mark.tier4
@pytest.mark.phase5
@pytest.mark.feature("F01")
@pytest.mark.feature("F03")
@pytest.mark.feature("F04")
@pytest.mark.feature("F12")
@pytest.mark.feature("F15")
@pytest.mark.feature("F18")
@pytest.mark.feature("F20")
def test_t4_07_security_and_privacy_auditor_defense_in_depth() -> None:
    """T4_07: Security auditor verifies zero leaks, keyless TF/UBLA/PAP, DLP-first rule, fail-closed fakes, and UI safety."""
    # 1. Tracked leak scan across ADK workshops, tools/, READMEs, and tests/adk_e2e/
    banned_vals = (
        helpers.BANNED_NEEDLES["personal_prj"],
        helpers.BANNED_NEEDLES["prj_dev"],
        helpers.BANNED_NEEDLES["argolis_prj"],
        helpers.BANNED_NEEDLES["proj_num"],
        helpers.BANNED_NEEDLES["corp_host"],
        helpers.BANNED_NEEDLES["corp_email"],
    )
    adk_scopes = (
        "workshops/google-adk-basics",
        "workshops/google-adk-intermediate",
        "workshops/google-adk-advanced",
        "workshops/google-adk-agentcli",
        "workshops/google-adk-shared",
    )
    for scope in (*adk_scopes, "tools", "tests/adk_e2e", "README.md", "workshops/README.md"):
        for rel_p in helpers.git_ls_files(scope):
            abs_p = _abs_path(rel_p)
            if not abs_p.is_file():
                continue
            try:
                content = abs_p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            rel_str = _rel_posix(abs_p)
            for needle in banned_vals:
                assert needle not in content, f"Banned needle leaked in {rel_str}"
            if scope.startswith("workshops/google-adk-"):
                assert not _CORP_DOMAIN_RE.search(content), f"Corp domain leaked in {rel_str}"
                if not rel_str.startswith("workshops/google-adk-shared/tests/"):
                    assert not _PROJECT_NUM_PATH_RE.search(content), f"12-digit project path in {rel_str}"
                if abs_p.name.startswith("Dockerfile"):
                    assert not _COPY_ENV_RE.search(content), f"COPY .env found in {rel_str}"
                    assert not _HEALTHZ_RE.search(content), f"Reserved /healthz found in {rel_str}"
                if abs_p.suffix == ".md":
                    assert "--host 0.0.0.0" not in content, f"--host 0.0.0.0 local command in {rel_str}"

    # Also confirm zero Argolis project leaks anywhere under tests/ (respecting intentional gate negative fixtures).
    argolis_needle = helpers.BANNED_NEEDLES["argolis_prj"]
    for rel_p in helpers.git_ls_files("tests"):
        abs_p = _abs_path(rel_p)
        if not abs_p.is_file():
            continue
        try:
            content = abs_p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        assert argolis_needle not in content, f"Argolis project identifier leaked in {_rel_posix(abs_p)}"

    # 2. Terraform keyless SA and 100% UBLA + PAP + lifecycle buckets
    tf_roots = [helpers.SHARED_WORKSHOP_DIR / "infra", *(helpers.workshop_dir(s) / "infra" for s in helpers.ADK_WORKSHOPS)]
    bucket_count = 0
    for tf_root in tf_roots:
        for tf_file in helpers.find_non_venv_files(tf_root, "*.tf"):
            tf_text = tf_file.read_text(encoding="utf-8")
            assert 'resource "google_service_account_key"' not in tf_text, (
                f"Prohibited service account key resource in {tf_file}"
            )
            for block in _extract_hcl_resource_blocks(tf_text, "google_storage_bucket"):
                bucket_count += 1
                assert re.search(r"uniform_bucket_level_access\s*=\s*true", block), (
                    f"GCS bucket missing uniform_bucket_level_access = true in {tf_file}"
                )
                assert re.search(r'public_access_prevention\s*=\s*"enforced"', block), (
                    f'GCS bucket missing public_access_prevention = "enforced" in {tf_file}'
                )
                assert "lifecycle_rule" in block, f"GCS bucket missing lifecycle_rule in {tf_file}"
    assert bucket_count >= 1, "Expected at least one google_storage_bucket across ADK Terraform roots"

    # 3. Trace capture disabled & DLP-before-Model-Armor repo-rule attribution
    for slug in helpers.ADK_WORKSHOPS:
        env_map = helpers.parse_env_example(helpers.workshop_dir(slug) / ".env.example")
        assert env_map.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "").strip().lower() == "false"

    dlp_rule_docs = (
        helpers.workshop_dir("google-adk-intermediate")
        / "m04_callbacks_and_guardrails"
        / "l04_2_tool_guardrails"
        / "README.md",
        helpers.workshop_dir("google-adk-advanced")
        / "m05_governance_and_security"
        / "l05_4_model_armor_defense_in_depth"
        / "README.md",
    )
    for doc in dlp_rule_docs:
        txt = doc.read_text(encoding="utf-8").lower()
        assert "dlp" in txt and "model armor" in txt, f"Missing DLP/Model Armor discussion in {doc}"
        assert any(
            phrase in txt for phrase in ("repo rule", "repository rule", "workshop rule", "blueprint rule")
        ), f"DLP-before-Model-Armor must be explicitly labeled as a repo/workshop rule in {doc}"

    # 4. Fail-closed fakes (all 9), preflight exit 2, sample live demo exit 2, sanitizer masking
    fakes_probe = textwrap.dedent(
        """
        import inspect, json, os
        import adk_lab.fakes as fakes_mod
        import adk_lab.offline as offline_mod
        import adk_lab.sanitizer as san_mod

        assert not os.environ.get("ADK_OFFLINE"), "ADK_OFFLINE must be unset for fail-closed probe"
        offline_err_cls = getattr(offline_mod, "OfflineModeRequiredError", RuntimeError)
        service_tokens = {
            "bigquery": ("bigquery", "bq"),
            "gcs": ("gcs", "storage"),
            "firestore": ("firestore",),
            "dlp": ("dlp",),
            "knowledge_catalog": ("knowledge_catalog", "knowledgecatalog", "catalog", "dataplex"),
            "model_armor": ("model_armor", "modelarmor", "armor"),
            "spanner": ("spanner",),
            "pubsub": ("pubsub",),
            "eventarc": ("eventarc",),
        }

        public_callables = []
        for name in dir(fakes_mod):
            if name.startswith("_"):
                continue
            obj = getattr(fakes_mod, name)
            if isinstance(obj, type) and issubclass(obj, BaseException):
                continue
            if callable(obj) and (
                "fake" in name.lower() or "client" in name.lower() or "service" in name.lower()
            ):
                public_callables.append((name, obj))

        matched = {}
        for svc, toks in service_tokens.items():
            for name, obj in public_callables:
                low = name.lower()
                if any(t in low for t in toks):
                    matched[svc] = (name, obj)
                    break

        assert len(matched) == 9, (
            f"Expected all 9 GCP service fakes in adk_lab.fakes, matched {sorted(matched)} "
            f"from {[n for n, _ in public_callables]}"
        )

        for svc, (name, obj) in sorted(matched.items()):
            raised = False
            try:
                sig = inspect.signature(obj)
                req = [
                    p
                    for p in sig.parameters.values()
                    if p.default is inspect.Parameter.empty
                    and p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
                ]
                if not req:
                    obj()
                else:
                    obj(*["probe" for _ in req])
            except offline_err_cls as exc:
                assert "offline" in str(exc).lower(), (
                    f"Fake {name} ({svc}) raised {type(exc).__name__} without offline guidance: {exc}"
                )
                raised = True
            except RuntimeError as exc:
                assert "offline" in str(exc).lower(), (
                    f"Fake {name} ({svc}) raised non-offline RuntimeError: {exc}"
                )
                raised = True
            assert raised, f"Fake {name} ({svc}) failed to refuse instantiation when ADK_OFFLINE is unset!"

        san_fn = next(
            (getattr(san_mod, n) for n in ("sanitize_text", "sanitize", "mask_text", "redact") if callable(getattr(san_mod, n, None))),
            None,
        )
        assert san_fn is not None
        raw = (
            "proj-secret-42 projects/123456789012/locations/us-central1 "
            "sa@proj-secret-42.iam.gserviceaccount.com "
            + "ya29"
            + ".secret_tok_999"
        )
        sig = inspect.signature(san_fn)
        masked = san_fn(raw, project_id="proj-secret-42") if "project_id" in sig.parameters else san_fn(raw)
        for tok in (
            "proj-secret-42",
            "123456789012",
            "sa@proj-secret-42.iam.gserviceaccount.com",
            "ya29" + ".secret_tok_999",
        ):
            assert tok not in masked, f"Sanitizer failed to mask {tok!r}: {masked!r}"
        print(json.dumps({"refused_fakes": sorted(matched)}))
        """
    )
    fakes_res = helpers.run_python_snippet("google-adk-shared", fakes_probe, strip_gcp_creds=True)
    assert fakes_res.returncode == 0, f"Fail-closed fakes/sanitizer probe failed:\n{fakes_res.combined_output}"

    preflight_res = helpers.run_in_workshop_venv(
        "google-adk-shared", ["-m", "adk_lab.preflight"], strip_gcp_creds=True
    )
    assert preflight_res.returncode == 2

    sample_demo = (
        helpers.workshop_dir("google-adk-basics")
        / "m01_agent_foundations"
        / "l01_1_hello_agent_on_vertex_ai"
        / "demo.py"
    )
    live_demo_res = helpers.run_in_workshop_venv(
        "google-adk-basics", [str(sample_demo)], cwd=sample_demo.parent, strip_gcp_creds=True
    )
    assert live_demo_res.returncode == 2

    # 5. Zero native browser dialogs / 0.0.0.0 in studio/ & console/, plus repo boundary 4/4
    for slug, app_rel, port in (
        ("google-adk-advanced", "studio", 8086),
        ("google-adk-agentcli", "console", 8087),
    ):
        d_hits, w_hits, has_lb = _scan_web_app_safety(helpers.workshop_dir(slug) / app_rel, port)
        assert not d_hits, f"Native dialogs in {slug}/{app_rel}: {d_hits}"
        assert not w_hits, f"0.0.0.0 bind in {slug}/{app_rel}: {w_hits}"
        assert has_lb

    boundary_res = helpers.run_cmd(
        [str(helpers.TOOLS_PYTHON), "-m", "pytest", "tests/test_repo_boundary.py", "-q", "-p", "no:cacheprovider"],
        cwd=helpers.REPO_ROOT,
    )
    assert boundary_res.returncode == 0 and "4 passed" in boundary_res.stdout


@pytest.mark.tier4
@pytest.mark.phase4
@pytest.mark.feature("F07")
@pytest.mark.feature("F09")
@pytest.mark.feature("F11")
@pytest.mark.feature("F14")
@pytest.mark.feature("F16")
def test_t4_08_returning_learner_65_stub_bookmark_migration_and_shim_retirement() -> None:
    """T4_08: All 65 legacy folders contain only README.md with resolving links; retired files/shims are deleted."""
    total_stubs = 0
    for slug in helpers.ADK_WORKSHOPS:
        wdir = helpers.workshop_dir(slug)
        stubs = helpers.LEGACY_STUB_FOLDERS[slug]
        assert len(stubs) == helpers.EXPECTED_STUB_COUNTS[slug]
        total_stubs += len(stubs)

        for stub_rel in stubs:
            stub_dir = wdir / stub_rel
            assert stub_dir.is_dir(), f"Missing legacy moved-to stub folder: {stub_dir}"
            files = helpers.find_non_venv_files(stub_dir, "*")
            assert [p.relative_to(stub_dir).as_posix() for p in files] == ["README.md"], (
                f"Legacy stub {stub_dir} must contain ONLY README.md, found: {files}"
            )
            stub_md = stub_dir / "README.md"
            links = helpers.extract_markdown_links(stub_md)
            rel_targets = [
                dest
                for link in links
                if (dest := _resolve_relative_link(stub_md, link)) is not None
            ]
            assert rel_targets, f"Legacy stub {stub_md} has no relative target link"
            for dest in rel_targets:
                assert dest.exists(), f"Broken link in legacy stub {stub_md} -> {dest}"

    assert total_stubs == 65, f"Expected exactly 65 legacy stubs across 4 workshops, counted {total_stubs}"

    deleted_paths = (
        helpers.workshop_dir("google-adk-basics") / "start-here-scaffolding-agents.md",
        helpers.workshop_dir("google-adk-advanced") / "agent_platform_00_gemini_enterprise" / "deployment.yaml",
        helpers.workshop_dir("google-adk-advanced") / "agent_platform_00_gemini_enterprise" / "app.py",
        helpers.SHARED_WORKSHOP_DIR / "offline_llm.py",
        helpers.SHARED_WORKSHOP_DIR / "__init__.py",
        Path("/tmp/adk215_diag"),
    )
    for dead in deleted_paths:
        assert not dead.exists(), f"Retired artifact must be deleted: {dead}"

    for slug in (*helpers.ADK_WORKSHOPS, "google-adk-shared"):
        for pyf in helpers.iter_adk_py_files(slug):
            txt = pyf.read_text(encoding="utf-8", errors="ignore")
            assert not re.search(r"^\s*(?:from|import)\s+offline_llm\b", txt, re.MULTILINE), (
                f"Remaining offline_llm import in {pyf}"
            )


@pytest.mark.tier4
@pytest.mark.phase5
@pytest.mark.feature("F03")
@pytest.mark.feature("F11")
@pytest.mark.feature("F13")
@pytest.mark.feature("F14")
@pytest.mark.feature("F15")
@pytest.mark.feature("F19")
def test_t4_09_finops_and_cost_guardrails_operator_audit(tmp_path: Path) -> None:
    """T4_09: FinOps operator validates pricing.json, 90-day staleness BVA, RunConfig/BQ caps, smoke defaults, and Console."""
    # 1. Validate adk_lab/pricing.json source URLs, dates, runtime rates, and PT burndown ratios
    pricing_path = helpers.SHARED_WORKSHOP_DIR / "adk_lab" / "pricing.json"
    assert pricing_path.is_file(), f"Missing pricing registry: {pricing_path}"
    pricing_data = json.loads(pricing_path.read_text(encoding="utf-8"))
    assert isinstance(pricing_data, dict) and pricing_data

    urls: list[str] = []
    dates: list[str] = []
    numbers: list[float] = []

    def _walk_pricing(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if isinstance(v, str):
                    if "url" in k.lower() or "source" in k.lower():
                        if v.startswith("https://"):
                            urls.append(v)
                    if "date" in k.lower() and _ISO_DATE_RE.match(v.strip()):
                        dates.append(v.strip())
                else:
                    _walk_pricing(v)
        elif isinstance(node, list):
            for item in node:
                _walk_pricing(item)
        elif isinstance(node, (int, float)) and not isinstance(node, bool):
            numbers.append(float(node))

    _walk_pricing(pricing_data)
    assert urls, "pricing.json must cite https:// source URLs"
    assert dates, "pricing.json must record YYYY-MM-DD retrieval dates"
    for expected_rate in (0.085, 0.009, 0.30, 0.1, 0.05):
        assert any(abs(num - expected_rate) < 1e-6 for num in numbers), (
            f"pricing.json missing required FinOps rate/ratio {expected_rate}"
        )

    # 2. Trigger adk_lab.usage 90-day staleness boundary (89d clean vs 91d warning)
    today = dt.date.today()
    fresh_date = (today - dt.timedelta(days=89)).isoformat()
    stale_date = (today - dt.timedelta(days=91)).isoformat()
    raw_pricing_text = pricing_path.read_text(encoding="utf-8")
    fresh_file = tmp_path / "pricing_89d.json"
    stale_file = tmp_path / "pricing_91d.json"
    fresh_file.write_text(re.sub(r"\d{4}-\d{2}-\d{2}", fresh_date, raw_pricing_text), encoding="utf-8")
    stale_file.write_text(re.sub(r"\d{4}-\d{2}-\d{2}", stale_date, raw_pricing_text), encoding="utf-8")

    staleness_probe = textwrap.dedent(
        f"""
        import json, warnings
        from pathlib import Path
        import adk_lab.usage as usage_mod

        def _probe_file(p):
            pricing = usage_mod.load_pricing(p)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                report = usage_mod.estimate_usage_cost(
                    "gemini-3.8-flash",
                    prompt_tokens=1000,
                    candidate_tokens=200,
                    pricing_data=pricing,
                )
            caught_msgs = [str(w.message) for w in caught if str(w.message).strip()]
            report_msgs = [str(m) for m in (getattr(report, "stale_warnings", ()) or ()) if str(m).strip()]
            return {{
                "caught": caught_msgs,
                "report_warnings": report_msgs,
                "estimated_usd": float(getattr(report, "estimated_usd", 0.0)),
            }}

        fresh_res = _probe_file(Path({str(fresh_file)!r}))
        stale_res = _probe_file(Path({str(stale_file)!r}))
        print(json.dumps({{"fresh": fresh_res, "stale": stale_res}}))
        """
    )
    stale_res = helpers.run_python_snippet("google-adk-shared", staleness_probe, strip_gcp_creds=True)
    assert stale_res.returncode == 0, f"adk_lab.usage staleness probe failed:\n{stale_res.combined_output}"
    stale_payload = json.loads(stale_res.stdout.strip().splitlines()[-1])

    fresh_info = stale_payload["fresh"]
    stale_info = stale_payload["stale"]
    assert fresh_info["estimated_usd"] > 0.0, f"Unexpected 89d cost estimate: {fresh_info}"
    assert not fresh_info["caught"] and not fresh_info["report_warnings"], (
        f"89-day pricing falsely triggered staleness warning: {fresh_info}"
    )
    assert len(stale_info["caught"]) >= 1 and len(stale_info["report_warnings"]) >= 1, (
        f"91-day pricing failed to emit both UserWarning and UsageReport.stale_warnings: {stale_info}"
    )
    stale_joined = "\n".join(stale_info["caught"] + stale_info["report_warnings"])
    assert stale_date in stale_joined and "https://" in stale_joined, (
        f"Staleness warning must cite retrieved date ({stale_date}) and source URL; got: {stale_joined!r}"
    )

    # 3. Verify RunConfig(max_llm_calls=...) cap and BigQuery maximum_bytes_billed >= 10 MB
    demo_mod_src = (helpers.SHARED_WORKSHOP_DIR / "adk_lab" / "demo.py").read_text(encoding="utf-8")
    assert "max_llm_calls" in demo_mod_src, "adk_lab/demo.py must enforce RunConfig(max_llm_calls=...)"

    bq_lesson = helpers.workshop_dir("google-adk-basics") / "m03_tools_on_google_cloud" / "l03_2_bigquery_toolset"
    bq_src = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(bq_lesson.glob("*.py")) if p.is_file()
    )
    assert "maximum_bytes_billed" in bq_src
    byte_caps = [
        int(m.group(1).replace("_", ""))
        for m in re.finditer(r"maximum_bytes_billed\s*=\s*([0-9_]+)", bq_src)
    ]
    assert byte_caps and all(cap >= 10_485_760 for cap in byte_caps), (
        f"BigQuery maximum_bytes_billed must be >= 10_485_760 (10 MB), got {byte_caps}"
    )

    # 4. Audit all 4 tests/live_smoke.txt for R5 safe defaults
    for slug in helpers.ADK_WORKSHOPS:
        wdir = helpers.workshop_dir(slug)
        smoke = wdir / "tests" / "live_smoke.txt"
        assert smoke.is_file(), f"Missing {smoke}"
        entries = [
            line.strip()
            for line in smoke.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        assert entries, f"{smoke} must be non-empty"
        joined = "\n".join(entries)
        for forbidden in helpers.LIVE_SMOKE_FORBIDDEN_LESSONS.get(slug, ()):
            assert Path(forbidden).name not in joined, f"Forbidden lesson {forbidden} listed in {smoke}"
        assert "floor_setting" not in joined.lower()
        for entry in entries:
            target = wdir / entry
            assert target.exists(), f"Non-existent path {entry!r} in {smoke}"

    # 5. Synthetic billing export drives Ops Console cost view
    cli_dir = helpers.workshop_dir("google-adk-agentcli")
    billing_files = [
        p
        for p in helpers.find_non_venv_files(cli_dir / "data", "*")
        if p.name != "adk_docs_urls.json"
    ]
    assert billing_files, "agentcli/data/ missing synthetic billing export"
    views = _probe_app_views_and_404(
        "google-adk-agentcli",
        "console",
        {"cost_per_agent": ("cost", "billing", "usd", "finops")},
        not_found_path="/nonexistent-t4-09-finops-probe",
    )
    assert views["cost_per_agent"]["status"] == 200


@pytest.mark.tier4
@pytest.mark.phase0
@pytest.mark.feature("F03")
def test_t4_10_concurrent_multi_worker_ledger_locking_and_scoped_teardown(
    tmp_path: Path,
) -> None:
    """T4_10: 4 parallel subprocesses write 20 locked entries to shared ledger; scoped teardown removes only worker_0."""
    ledger_path = tmp_path / "concurrent_shared_ledger.json"
    py_bin = str(helpers.workshop_python("google-adk-shared"))
    base_env = helpers.clean_env(extra={"ADK_LAB_LEDGER_PATH": str(ledger_path)}, strip_gcp_creds=True)

    procs: list[tuple[int, subprocess.Popen[str]]] = []
    for worker_idx in range(4):
        owner = f"worker_{worker_idx}"
        worker_entries = [(f"bq_table", f"w{worker_idx}_table_{j}") for j in range(5)]
        code = _ledger_manage_snippet("seed", ledger_path, owner, worker_entries)
        proc = subprocess.Popen(
            [py_bin, "-c", code],
            cwd=str(helpers.SHARED_WORKSHOP_DIR),
            env=base_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        procs.append((worker_idx, proc))

    for worker_idx, proc in procs:
        stdout, stderr = proc.communicate(timeout=60)
        assert proc.returncode == 0, (
            f"Concurrent ledger worker_{worker_idx} failed (rc={proc.returncode}):\n{stdout}\n{stderr}"
        )

    assert ledger_path.is_file(), "Shared ledger JSON file was not created"
    # Verify valid JSON integrity on disk
    raw_disk = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert raw_disk, "Shared ledger JSON is empty"

    all_res = helpers.run_python_snippet(
        "google-adk-shared",
        _ledger_manage_snippet("list", ledger_path, "*", []),
        env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
        strip_gcp_creds=True,
    )
    assert all_res.returncode == 0, f"Failed to list concurrent ledger entries:\n{all_res.combined_output}"
    all_payload = json.loads(all_res.stdout.strip().splitlines()[-1])
    assert all_payload["count"] == 20, (
        f"Expected exactly 20 active entries across 4 workers (0 lost writes), got {all_payload['count']}"
    )

    for worker_idx in range(4):
        w_res = helpers.run_python_snippet(
            "google-adk-shared",
            _ledger_manage_snippet("list", ledger_path, f"worker_{worker_idx}", []),
            env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
            strip_gcp_creds=True,
        )
        assert w_res.returncode == 0
        assert json.loads(w_res.stdout.strip().splitlines()[-1])["count"] == 5

    # Scoped teardown for worker_0 only -> worker_1..3 retain all 15 entries intact
    purge_res = helpers.run_python_snippet(
        "google-adk-shared",
        _ledger_manage_snippet("purge", ledger_path, "worker_0", []),
        env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
        strip_gcp_creds=True,
    )
    assert purge_res.returncode == 0, f"Scoped purge for worker_0 failed:\n{purge_res.combined_output}"
    assert json.loads(purge_res.stdout.strip().splitlines()[-1])["remaining"] == 0

    for survivor in ("worker_1", "worker_2", "worker_3"):
        s_res = helpers.run_python_snippet(
            "google-adk-shared",
            _ledger_manage_snippet("list", ledger_path, survivor, []),
            env={"ADK_LAB_LEDGER_PATH": str(ledger_path)},
            strip_gcp_creds=True,
        )
        assert s_res.returncode == 0
        count = json.loads(s_res.stdout.strip().splitlines()[-1])["count"]
        assert count == 5, f"Scoped teardown damaged {survivor} entries: expected 5, got {count}"


@pytest.mark.tier4
@pytest.mark.phase0
@pytest.mark.feature("F05")
@pytest.mark.feature("F06")
@pytest.mark.feature("F20")
def test_t4_11_workshop_author_scaffolding_drift_and_negative_gates(tmp_path: Path) -> None:
    """T4_11: Author scaffolds --profile adk, checks clean vs drifted lesson diff/snippets, and verifies negative gates."""
    # 1. Local authoring scaffolder (gracefully skip only step 1 in external clones without local skill)
    scaffolder = resolve_harness_path(
        "skills", "repo-workshop-creator", "scripts", "scaffold_workshop.py", skip_if_missing=False
    )
    if scaffolder.is_file():
        scaffold_root = tmp_path / "scaffold_out"
        scaffold_root.mkdir(parents=True, exist_ok=True)
        sc_res = helpers.run_cmd(
            [
                str(helpers.TOOLS_PYTHON),
                str(scaffolder),
                "--profile",
                "adk",
                "--slug",
                "google-adk-author-e2e",
                "--title",
                "Author E2E Probe",
                "--lessons-per-module",
                "1",
                "--output-root",
                str(scaffold_root),
            ],
            cwd=helpers.REPO_ROOT,
        )
        assert sc_res.returncode == 0, f"scaffold_workshop.py --profile adk failed:\n{sc_res.combined_output}"
        out_ws = scaffold_root / "google-adk-author-e2e"
        assert helpers.iter_workshop_notebooks(out_ws) == []
        for pyf in helpers.find_non_venv_files(out_ws, "*.py"):
            assert helpers.ERI_COPYRIGHT_SUBSTRING in pyf.read_text(encoding="utf-8")[:500]
        for mdir in [d for d in out_ws.iterdir() if d.is_dir() and d.name.startswith("m")]:
            assert helpers.MODULE_DIR_RE.match(mdir.name)
            for ldir in [d for d in mdir.iterdir() if d.is_dir() and d.name.startswith("l")]:
                assert helpers.LESSON_DIR_RE.match(ldir.name)

    # 2. Clean vs intentionally drifted temp lesson pair for adk_lesson_diff.py & check_adk_snippets.py
    diff_tool = helpers.REPO_ROOT / "tools" / "adk_lesson_diff.py"
    snip_tool = helpers.REPO_ROOT / "tools" / "check_adk_snippets.py"
    assert diff_tool.is_file(), f"Missing {diff_tool}"
    assert snip_tool.is_file(), f"Missing {snip_tool}"

    diff_help = helpers.run_cmd([str(helpers.TOOLS_PYTHON), str(diff_tool), "--help"], cwd=helpers.REPO_ROOT)
    snip_help = helpers.run_cmd([str(helpers.TOOLS_PYTHON), str(snip_tool), "--help"], cwd=helpers.REPO_ROOT)
    assert diff_help.returncode == 0 and snip_help.returncode == 0

    ws_tmp = tmp_path / "google-adk-drift-e2e"
    l1_dir = ws_tmp / "m01_foundations" / "l01_1_first"
    l2_dir = ws_tmp / "m01_foundations" / "l01_2_second"
    l1_dir.mkdir(parents=True, exist_ok=True)
    l2_dir.mkdir(parents=True, exist_ok=True)

    header = f"# {helpers.ERI_COPYRIGHT_SUBSTRING}\n# SPDX-License-Identifier: Apache-2.0\n"
    a1_src = header + "def build_first_agent():\n    return 'v1'\n"
    a2_src = header + "def build_first_agent():\n    return 'v1'\n\ndef lookup_order(order_id: str) -> str:\n    return order_id\n"
    (l1_dir / "__init__.py").write_text(header + "from . import agent\n", encoding="utf-8")
    (l2_dir / "__init__.py").write_text(header + "from . import agent\n", encoding="utf-8")
    (l1_dir / "agent.py").write_text(a1_src, encoding="utf-8")
    (l2_dir / "agent.py").write_text(a2_src, encoding="utf-8")

    unified_diff = "".join(
        difflib.unified_diff(
            a1_src.splitlines(keepends=True),
            a2_src.splitlines(keepends=True),
            fromfile="l01_1_first/agent.py",
            tofile="l01_2_second/agent.py",
        )
    )
    (l1_dir / "README.md").write_text(
        "# Lesson 01.1\n\n"
        "## What Changed\n\n"
        "```diff\n```\n\n"
        "## Code Walkthrough\n\n"
        "```python\ndef build_first_agent():\n    return 'v1'\n```\n",
        encoding="utf-8",
    )
    clean_l2_readme = (
        "# Lesson 01.2\n\n"
        "## What Changed\n\n"
        f"```diff\n{unified_diff}```\n\n"
        "## Code Walkthrough\n\n"
        "```python\ndef lookup_order(order_id: str) -> str:\n    return order_id\n```\n"
    )
    (l2_dir / "README.md").write_text(clean_l2_readme, encoding="utf-8")

    def _run_tool(tool: Path, help_txt: str, target_ws: Path, target_lesson: Path) -> helpers.CommandResult:
        cmd = [str(helpers.TOOLS_PYTHON), str(tool)]
        if "--check" in help_txt:
            cmd.append("--check")
        if "--workshop" in help_txt:
            cmd.extend(["--workshop", str(target_ws)])
        else:
            cmd.append(str(target_ws))
        res = helpers.run_cmd(cmd, cwd=helpers.REPO_ROOT)
        if res.returncode == 2 and "unrecognized" in res.combined_output.lower():
            cmd = [str(helpers.TOOLS_PYTHON), str(tool), str(target_lesson)]
            res = helpers.run_cmd(cmd, cwd=helpers.REPO_ROOT)
        return res

    # If adk_lesson_diff supports generating canonical diff section, sync clean baseline first then check drift.
    if "--write" in diff_help.combined_output or "--update" in diff_help.combined_output:
        upd_flag = "--write" if "--write" in diff_help.combined_output else "--update"
        upd_cmd = [str(helpers.TOOLS_PYTHON), str(diff_tool), upd_flag]
        if "--workshop" in diff_help.combined_output:
            upd_cmd.extend(["--workshop", str(ws_tmp)])
        else:
            upd_cmd.append(str(ws_tmp))
        upd_res = helpers.run_cmd(upd_cmd, cwd=helpers.REPO_ROOT)
        assert upd_res.returncode == 0, f"adk_lesson_diff {upd_flag} failed:\n{upd_res.combined_output}"

    clean_snip = _run_tool(snip_tool, snip_help.combined_output, ws_tmp, l2_dir)
    assert clean_snip.returncode == 0, f"check_adk_snippets failed on clean lesson:\n{clean_snip.combined_output}"
    clean_diff = _run_tool(diff_tool, diff_help.combined_output, ws_tmp, l2_dir)
    assert clean_diff.returncode == 0, f"adk_lesson_diff failed on clean lesson:\n{clean_diff.combined_output}"

    # Inject intentional drift into l01_2_second/README.md
    drifted_l2_readme = (
        "# Lesson 01.2\n\n"
        "## What Changed\n\n"
        "```diff\n--- a/agent.py\n+++ b/agent.py\n@@ -1 +1 @@\n-old_nonexistent_line()\n+completely_wrong_diff_line()\n```\n\n"
        "## Code Walkthrough\n\n"
        "```python\ndef deleted_ghost_fn_e2e(missing_arg: int) -> None:\n    return completely_absent_symbol(missing_arg)\n```\n"
    )
    (l2_dir / "README.md").write_text(drifted_l2_readme, encoding="utf-8")

    drift_snip = _run_tool(snip_tool, snip_help.combined_output, ws_tmp, l2_dir)
    assert drift_snip.returncode == 1, (
        f"check_adk_snippets expected rc=1 on drifted README snippet:\n{drift_snip.combined_output}"
    )
    assert "deleted_ghost_fn_e2e" in drift_snip.combined_output, (
        f"check_adk_snippets output missing drifted symbol diagnostic:\n{drift_snip.combined_output}"
    )

    drift_diff = _run_tool(diff_tool, diff_help.combined_output, ws_tmp, l2_dir)
    assert drift_diff.returncode == 1, (
        f"adk_lesson_diff expected rc=1 on drifted ## What Changed diff:\n{drift_diff.combined_output}"
    )
    assert "out of sync" in drift_diff.combined_output.lower(), (
        f"adk_lesson_diff output missing 'out of sync' diagnostic:\n{drift_diff.combined_output}"
    )

    # 3. Retired model display name detection & test_adk_gates.py negative defect enforcement
    bad_model_md = tmp_path / "retired_prose.md"
    bad_model_md.write_text(
        f"Legacy note mentioning {helpers.BANNED_NEEDLES['retired_display_25']}.\n",
        encoding="utf-8",
    )
    retired_res = helpers.run_cmd(
        [
            str(helpers.TOOLS_PYTHON),
            str(helpers.REPO_ROOT / "tools" / "check_retired_models.py"),
            "--include-display-names",
            str(bad_model_md),
        ],
        cwd=helpers.REPO_ROOT,
    )
    assert retired_res.returncode == 1, (
        f"check_retired_models.py --include-display-names failed to catch retired display name:\n"
        f"{retired_res.combined_output}"
    )
    assert "FAIL:" in retired_res.combined_output and (
        helpers.BANNED_NEEDLES["retired_display_25"].lower() in retired_res.combined_output.lower()
    ), f"Unexpected check_retired_models.py output:\n{retired_res.combined_output}"

    gates_res = helpers.run_cmd(
        [str(helpers.TOOLS_PYTHON), "-m", "pytest", "tests/test_adk_gates.py", "-q", "-p", "no:cacheprovider"],
        cwd=helpers.REPO_ROOT,
    )
    assert gates_res.returncode == 0, f"tests/test_adk_gates.py failed:\n{gates_res.combined_output}"


@pytest.mark.tier4
@pytest.mark.phase5
@pytest.mark.feature("F06")
@pytest.mark.feature("F07")
@pytest.mark.feature("F09")
@pytest.mark.feature("F11")
@pytest.mark.feature("F12")
@pytest.mark.feature("F14")
@pytest.mark.feature("F15")
@pytest.mark.feature("F17")
@pytest.mark.feature("F20")
def test_t4_12_end_to_end_track_navigator_thelook_and_cross_repo_graph() -> None:
    """T4_12: Traverse root README -> workshops/README -> 4 ADK stages (90 lessons), TheLook, demos/, learning/, links."""
    # 1. Root README.md -> workshops/README.md -> all 4 ADK workshops (23 + 25 + 26 + 16 = 90 lessons)
    root_readme = helpers.REPO_ROOT / "README.md"
    ws_readme = helpers.REPO_ROOT / "workshops" / "README.md"
    root_targets = {
        dest
        for link in helpers.extract_markdown_links(root_readme)
        if (dest := _resolve_relative_link(root_readme, link)) is not None and dest.exists()
    }
    assert ws_readme.resolve() in root_targets or (helpers.REPO_ROOT / "workshops").resolve() in root_targets, (
        "Root README.md must link to workshops/README.md"
    )

    ws_targets = {
        dest
        for link in helpers.extract_markdown_links(ws_readme)
        if (dest := _resolve_relative_link(ws_readme, link)) is not None and dest.exists()
    }
    total_lessons = 0
    for slug in helpers.ADK_WORKSHOPS:
        wdir = helpers.workshop_dir(slug).resolve()
        assert any(p == wdir or wdir in p.parents for p in ws_targets), (
            f"workshops/README.md missing resolving link to {slug}"
        )
        lessons = helpers.TARGET_LESSONS[slug]
        assert len(lessons) == helpers.EXPECTED_LESSON_COUNTS[slug]
        for rel in lessons:
            assert (wdir / rel).is_dir(), f"Missing target lesson directory: {wdir / rel}"
        total_lessons += len(lessons)
    assert total_lessons == 90, f"Expected exactly 90 lessons across 4 ADK workshops, found {total_lessons}"

    # 2. TheLook continuity across all 4 capstones + reference_app/, plus studio/ & console/
    for slug in helpers.ADK_WORKSHOPS:
        cap_dir = helpers.workshop_dir(slug) / helpers.CAPSTONE_LESSONS[slug]
        corpus = "\n".join(
            p.read_text(encoding="utf-8", errors="ignore")
            for p in helpers.find_non_venv_files(cap_dir, "*")
            if p.suffix in {".py", ".md", ".json", ".sql", ".yaml"}
        )
        assert "thelook_ecommerce" in corpus, f"{slug} capstone missing thelook_ecommerce scenario continuity"

    ref_corpus = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in helpers.find_non_venv_files(
            helpers.workshop_dir("google-adk-agentcli") / "reference_app", "*"
        )
        if p.suffix in {".py", ".md", ".json", ".yaml", ".toml"}
    )
    assert "thelook_ecommerce" in ref_corpus, "agentcli/reference_app/ missing thelook_ecommerce continuity"
    assert (helpers.workshop_dir("google-adk-advanced") / "studio").is_dir()
    assert (helpers.workshop_dir("google-adk-agentcli") / "console").is_dir()

    # 3. Verify all 6 demos/ See Also links and learning/16-agents-and-tool-use/ Go Deeper links
    all_adk_resolved: set[Path] = set()
    for slug in helpers.ADK_WORKSHOPS:
        for md in helpers.iter_adk_md_files(slug):
            for link in helpers.extract_markdown_links(md):
                dest = _resolve_relative_link(md, link)
                if dest is not None and dest.exists():
                    all_adk_resolved.add(dest)

    for demo_rel in _REQUIRED_DEMOS:
        demo_dir = (helpers.REPO_ROOT / demo_rel).resolve()
        assert demo_dir.is_dir() and (demo_dir / "README.md").is_file(), f"Missing demo README: {demo_dir}"
        assert any(p == demo_dir or demo_dir in p.parents for p in all_adk_resolved), (
            f"ADK track missing See Also link to {demo_rel}"
        )

    learning_dir = (helpers.REPO_ROOT / "learning" / "16-agents-and-tool-use").resolve()
    assert learning_dir.is_dir() and (learning_dir / "README.md").is_file()
    assert any(p == learning_dir or learning_dir in p.parents for p in all_adk_resolved), (
        "ADK track missing Go Deeper relative link into learning/16-agents-and-tool-use/"
    )

    # 4. 100% manifest URL coverage in references/README.md + workshop docs & 0 broken links via check_links.py
    for slug in helpers.ADK_WORKSHOPS:
        wdir = helpers.workshop_dir(slug)
        manifest_urls = helpers.load_adk_manifest_urls(wdir / "data" / "adk_docs_urls.json")
        assert manifest_urls and all(u.startswith("https://") for u in manifest_urls), (
            f"Invalid manifest URLs in {wdir / 'data' / 'adk_docs_urls.json'}"
        )
        refs_md = wdir / "references" / "README.md"
        assert refs_md.is_file(), f"Missing {refs_md}"
        missing_in_refs = helpers.find_missing_manifest_urls(manifest_urls, [refs_md])
        assert not missing_in_refs, (
            f"{slug}/references/README.md missing {len(missing_in_refs)} manifest URL(s), e.g. {missing_in_refs[:5]}"
        )

    link_res = helpers.run_cmd(
        [
            str(helpers.TOOLS_PYTHON),
            str(helpers.REPO_ROOT / "tools" / "check_links.py"),
            "README.md",
            "workshops/README.md",
            "workshops/google-adk-basics",
            "workshops/google-adk-intermediate",
            "workshops/google-adk-advanced",
            "workshops/google-adk-agentcli",
        ],
        cwd=helpers.REPO_ROOT,
    )
    assert link_res.returncode == 0, f"tools/check_links.py reported broken links:\n{link_res.combined_output}"
