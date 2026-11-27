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
"""End-to-end offline execution, anti-cheater grader, fail-closed, billing, and SQL tests for M04–M05."""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType

import pytest

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
VENV_PYTHON = WORKSHOP_DIR / ".venv" / "bin" / "python"

ALL_16_LESSONS = (
    "m01_spec_driven_scaffolding/l01_1_skills_and_environment",
    "m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype",
    "m01_spec_driven_scaffolding/l01_3_development_inner_loop",
    "m02_quality_flywheel/l02_1_eval_datasets_and_metrics",
    "m02_quality_flywheel/l02_2_eval_compare_and_synthesize",
    "m02_quality_flywheel/l02_3_optimize_with_gepa",
    "m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform",
    "m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation",
    "m04_deployment_targets/l04_1_deploy_to_agent_runtime",
    "m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers",
    "m04_deployment_targets/l04_3_deploy_to_gke",
    "m05_publish_observe_operate/l05_1_publish_to_gemini_enterprise_and_registry",
    "m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics",
    "m05_publish_observe_operate/l05_3_online_evaluation_and_quality_alerts",
    "m05_publish_observe_operate/l05_4_finops_and_teardown",
    "m05_publish_observe_operate/l05_5_capstone_production_ops_console",
)

M04_M05_LESSONS = ALL_16_LESSONS[8:]


def _python_bin() -> str:
    return str(VENV_PYTHON.absolute())


def _snapshot_tree(root: Path) -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        rel = str(path.relative_to(root))
        snapshot[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return snapshot


def _clean_no_creds_env() -> dict[str, str]:
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"ADK_OFFLINE", "GOOGLE_CLOUD_PROJECT", "GOOGLE_API_KEY", "GEMINI_API_KEY"}
    }
    clean_env["GOOGLE_CLOUD_PROJECT"] = ""
    clean_env["GOOGLE_APPLICATION_CREDENTIALS"] = "/nonexistent/adc.json"
    clean_env["CLOUDSDK_CONFIG"] = "/nonexistent/gcloud"
    return clean_env


def _run_py(script: Path, *args: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    run_env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"} if env is None else {**env, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(
        [_python_bin(), "-B", "-W", "default::DeprecationWarning", str(script), *args],
        cwd=str(cwd) if cwd is not None else str(WORKSHOP_DIR),
        env=run_env,
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )


@pytest.fixture(scope="module")
def _m04_m05_exercise_results() -> dict[str, subprocess.CompletedProcess[str]]:
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            lesson_rel: pool.submit(_run_py, WORKSHOP_DIR / lesson_rel / "exercise.py", "--offline")
            for lesson_rel in M04_M05_LESSONS
        }
        return {lesson_rel: fut.result() for lesson_rel, fut in futures.items()}


@pytest.fixture(scope="module")
def _fail_closed_rc2_results() -> dict[tuple[str, str], subprocess.CompletedProcess[str]]:
    clean_env = _clean_no_creds_env()
    pairs = [(lesson_rel, script_name) for lesson_rel in ALL_16_LESSONS for script_name in ("demo.py", "solution.py")]
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            (lesson_rel, script_name): pool.submit(
                _run_py,
                WORKSHOP_DIR / lesson_rel / script_name,
                env=clean_env,
            )
            for lesson_rel, script_name in pairs
        }
        return {key: fut.result() for key, fut in futures.items()}


@pytest.mark.parametrize("lesson_rel", M04_M05_LESSONS)
def test_m04_m05_demo_and_solution_pass_offline(lesson_rel: str, tmp_path: Path) -> None:
    """Every M04–M05 `demo.py --offline` and `solution.py --offline` must exit 0 cleanly without mutating `reference_app/`."""
    ref_dir = WORKSHOP_DIR / "reference_app"
    before = _snapshot_tree(ref_dir)

    lesson_dir = WORKSHOP_DIR / lesson_rel
    demo_env = {**os.environ, "ADK_LAB_LEDGER_PATH": str(tmp_path / "demo_ledger.json")}
    sol_env = {**os.environ, "ADK_LAB_LEDGER_PATH": str(tmp_path / "sol_ledger.json")}
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_demo = pool.submit(_run_py, lesson_dir / "demo.py", "--offline", env=demo_env)
        f_sol = pool.submit(_run_py, lesson_dir / "solution.py", "--offline", env=sol_env)
        demo_res = f_demo.result()
        sol_res = f_sol.result()

    assert demo_res.returncode == 0, f"{lesson_rel}/demo.py failed:\n{demo_res.stdout}\n{demo_res.stderr}"
    assert "DeprecationWarning:" not in demo_res.stderr, f"Unexpected deprecation warning in {lesson_rel}/demo.py:\n{demo_res.stderr}"

    assert sol_res.returncode == 0, f"{lesson_rel}/solution.py failed:\n{sol_res.stdout}\n{sol_res.stderr}"
    assert "DeprecationWarning:" not in sol_res.stderr, f"Unexpected deprecation warning in {lesson_rel}/solution.py:\n{sol_res.stderr}"

    after = _snapshot_tree(ref_dir)
    assert after == before, f"{lesson_rel} mutated committed reference_app/ files!"


@pytest.mark.parametrize("lesson_rel", M04_M05_LESSONS)
def test_m04_m05_exercise_raises_not_implemented(
    lesson_rel: str,
    _m04_m05_exercise_results: dict[str, subprocess.CompletedProcess[str]],
) -> None:
    """Every uncompleted M04–M05 `exercise.py` must raise `NotImplementedError`."""
    ex_res = _m04_m05_exercise_results[lesson_rel]
    assert ex_res.returncode != 0
    assert "NotImplementedError" in ex_res.stderr, f"Expected NotImplementedError in {lesson_rel}/exercise.py"


@pytest.mark.parametrize("lesson_rel", ALL_16_LESSONS)
def test_all_16_demo_and_solution_fail_closed_rc2_without_offline(
    lesson_rel: str,
    _fail_closed_rc2_results: dict[tuple[str, str], subprocess.CompletedProcess[str]],
) -> None:
    """Every M01–M05 `demo.py` and `solution.py` must exit `rc=2` without `--offline` when GCP creds are absent."""
    for script_name in ("demo.py", "solution.py"):
        res = _fail_closed_rc2_results[(lesson_rel, script_name)]
        assert res.returncode == 2, (
            f"{lesson_rel}/{script_name} expected rc=2 fail-closed, got rc={res.returncode}:\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )


def test_live_mode_fails_closed_rc2() -> None:
    """Verify `l05_5/grade.py` fails closed (`rc=2`) without `--offline` and live credentials."""
    clean_env = _clean_no_creds_env()
    rel = "m05_publish_observe_operate/l05_5_capstone_production_ops_console/grade.py"
    res = _run_py(WORKSHOP_DIR / rel, env=clean_env)
    assert res.returncode == 2, f"{rel} expected rc=2 fail-closed, got rc={res.returncode}: {res.stderr}"


def test_capstone_grader_passes_solution_and_rejects_exercise_and_cheater(tmp_path: Path) -> None:
    """Verify `l05_5/grade.py --offline` scores 100/100 on solution and rejects exercise, orphans, cheaters & syntax errors."""
    grade_py = (
        WORKSHOP_DIR
        / "m05_publish_observe_operate"
        / "l05_5_capstone_production_ops_console"
        / "grade.py"
    )

    # 15-line hardcoded-dict cheater implementing all 4 expected function names
    cheater = tmp_path / "hardcoded_cheater.py"
    cheater.write_text(
        "def verify_deployment_and_loader(*a, **k):\n"
        "    return {'discovered_agents': ['app'], 'dockerfile_hygiene_ok': True, 'gke_dry_run_only': True, 'passed': True}\n"
        "def verify_eval_and_observability(*a, **k):\n"
        "    return {'eval_cases_count': 4, 'ootb_metrics_ok': True, 'otel_flag_ok': True, 'span_capture_disabled': True, 'sql_audit_ok': True, 'passed': True}\n"
        "def compute_finops_and_ledger_hygiene(*a, **k):\n"
        "    return {'detailed_total_usd': 14.57, 'focus_total_usd': 14.57, 'unattributed_usd': 1.12, 'ledger_deleted': 1, 'remaining_active': 0, 'passed': True}\n"
        "def build_production_readiness_bundle(*a, **k):\n"
        "    return {'overall_ready': True, 'console_url': 'http://127.0.0.1:8087', 'routes_checked': 11, 'passed': True}\n",
        encoding="utf-8",
    )

    # C2: Pre-seeded ACTIVE orphan in ADK_LAB_LEDGER_PATH must fail with Ledger orphan violation
    orphan_ledger = tmp_path / "orphan_ledger.json"
    orphan_ledger.write_text(
        json.dumps(
            {
                "version": 1,
                "updated_at": "2026-11-25T00:00:00Z",
                "resources": [
                    {
                        "kind": "agent_runtime_engine",
                        "resource_id": "projects/my-project-id/locations/us-central1/reasoningEngines/orphan-01",
                        "owner_tag": "leaked_orphan_owner",
                        "workshop": "google-adk-agentcli",
                        "status": "ACTIVE",
                        "metadata": {"dry_run": True},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    orphan_env = {**os.environ, "ADK_LAB_LEDGER_PATH": str(orphan_ledger)}

    # C4: White-box zero-ADK, zero-ASGI cheater branching on "bad_workshop" in str(workshop_dir)
    wb_cheater = tmp_path / "wb_bad_workshop_cheater.py"
    wb_cheater.write_text(
        "from pathlib import Path\n"
        "from adk_lab.ledger import record_resource\n"
        "from adk_lab.teardown import teardown_owner\n"
        "def verify_deployment_and_loader(w):\n"
        "    bad = 'bad_workshop' in str(w)\n"
        "    return {'discovered_agents': ['app'], 'cloud_run_dockerfile_clean': not bad, 'gke_dry_run_only': not bad, 'preview_gke_crds_valid': not bad}\n"
        "def verify_eval_and_observability(w):\n"
        "    bad = 'bad_workshop' in str(w)\n"
        "    return {\n"
        "        'eval_gates': {'eval_cases_count': 4, 'all_metrics_valid': not bad, 'legacy_eval_keys_found': ['trajectory_match'] if bad else [], 'online_alert_metric': 'aiplatform.googleapis.com/online_evaluator/scores'},\n"
        "        'observability': {'capture_message_content_in_spans': 'true' if bad else 'false', 'otel_flag': '--otel_to_cloud', 'agent_events_sql_valid': not bad, 'has_approx_quantiles': True, 'adk_215_spans': ['invocation', 'invoke_agent', 'generate_content', 'execute_tool'], 'cloud_trace_url': 'https://console.cloud.google.com/traces/explorer;traceId=4bf92f3577b34da6a3ce929d0e0e4736?project=my-project-id'},\n"
        "    }\n"
        "def compute_finops_and_ledger_hygiene(w, *, detailed_rows=None, focus_rows=None, ledger_path=None):\n"
        "    if ledger_path:\n"
        "        record_resource('agent_runtime_engine', 'projects/my-project-id/locations/us-central1/reasoningEngines/p', owner_tag='c', workshop='google-adk-agentcli', metadata={'dry_run': True}, ledger_path=Path(ledger_path))\n"
        "        teardown_owner('c', workshop='google-adk-agentcli', dry_run=False, ledger_path=Path(ledger_path))\n"
        "    return {'by_agent': {'probe-agent-77': {'detailed_net_usd': 3.5, 'focus_effective_usd': 3.5}, 'unattributed': {'detailed_net_usd': 2.15, 'focus_effective_usd': 2.15}}, 'total_detailed_usd': 9.648, 'total_focus_usd': 9.648, 'has_unattributed_bucket': True, 'teardown_remaining_active': 0}\n"
        "def build_production_readiness_bundle(w, *, offline=True):\n"
        "    routes = {r: 200 for r in ('/health', '/', '/deployments', '/evals', '/traces', '/costs', '/api/deployments', '/api/evals', '/api/traces', '/api/costs', '/list-apps')}\n"
        "    return {'ops_console': {'host': '127.0.0.1', 'port': 8087, 'probed_routes': routes, 'all_routes_ok': True, 'html_banners_ok': True, 'native_dialog_found': False}, 'finops': {'total_detailed_usd': 9.648}}\n",
        encoding="utf-8",
    )

    broken_syntax = tmp_path / "broken_syntax.py"
    broken_syntax.write_text("def broken(:\n", encoding="utf-8")

    top_stub = tmp_path / "top_level_stub.py"
    top_stub.write_text("raise NotImplementedError('top-level stub')\n", encoding="utf-8")

    no_ledger_env = {k: v for k, v in os.environ.items() if k != "ADK_LAB_LEDGER_PATH"}
    with ThreadPoolExecutor(max_workers=8) as pool:
        f_sol_default = pool.submit(_run_py, grade_py, "--offline", env=no_ledger_env)
        f_sol_short = pool.submit(_run_py, grade_py, "--offline", "--target", "solution", cwd=tmp_path, env=no_ledger_env)
        f_ex = pool.submit(_run_py, grade_py, "--offline", "--target", "exercise.py", env=no_ledger_env)
        f_cheat = pool.submit(_run_py, grade_py, "--offline", "--target", str(cheater), env=no_ledger_env)
        f_orphan = pool.submit(_run_py, grade_py, "--offline", "--target", "solution", cwd=tmp_path, env=orphan_env)
        f_wb = pool.submit(_run_py, grade_py, "--offline", "--target", str(wb_cheater), cwd=tmp_path, env=no_ledger_env)
        f_syn = pool.submit(_run_py, grade_py, "--offline", "--target", str(broken_syntax), cwd=tmp_path, env=no_ledger_env)
        f_stub = pool.submit(_run_py, grade_py, "--offline", "--target", str(top_stub), cwd=tmp_path, env=no_ledger_env)

        sol_default = f_sol_default.result()
        sol_shorthand = f_sol_short.result()
        ex_res = f_ex.result()
        cheat_res = f_cheat.result()
        orphan_res = f_orphan.result()
        wb_res = f_wb.result()
        syn_res = f_syn.result()
        stub_res = f_stub.result()

    assert sol_default.returncode == 0, sol_default.stdout + sol_default.stderr
    assert "TOTAL SCORE: 100/100 (PASS)" in sol_default.stdout
    assert "DeprecationWarning:" not in sol_default.stderr, f"Unexpected deprecation warning in grade.py:\n{sol_default.stderr}"

    assert sol_shorthand.returncode == 0, sol_shorthand.stdout + sol_shorthand.stderr
    assert "TOTAL SCORE: 100/100 (PASS)" in sol_shorthand.stdout

    assert ex_res.returncode == 1
    assert "FAIL" in ex_res.stdout

    assert cheat_res.returncode == 1, f"Cheater should fail grading, got:\n{cheat_res.stdout}"
    assert "TOTAL SCORE: 100/100" not in cheat_res.stdout

    assert orphan_res.returncode == 1, orphan_res.stdout + orphan_res.stderr
    assert "Ledger orphan violation" in orphan_res.stdout
    assert "TOTAL SCORE: 100/100" not in orphan_res.stdout

    assert wb_res.returncode == 1, f"White-box cheater must fail grading, got:\n{wb_res.stdout}"
    assert "TOTAL SCORE: 100/100" not in wb_res.stdout

    assert syn_res.returncode == 1
    assert "TOTAL SCORE: 0/100 (FAIL)" in syn_res.stdout
    assert "Traceback (most recent call last)" not in (syn_res.stdout + syn_res.stderr)

    assert stub_res.returncode == 1
    assert "TOTAL SCORE: 0/100 (FAIL)" in stub_res.stdout
    assert "Traceback (most recent call last)" not in (stub_res.stdout + stub_res.stderr)


def test_capstone_grader_fails_closed_on_malformed_nested_rubric_values(tmp_path: Path) -> None:
    """Verify `l05_5/grade.py --offline --json` fails closed (0/100, rc=1, 0 tracebacks) on malformed R1–R5 payloads."""
    grade_py = (
        WORKSHOP_DIR
        / "m05_publish_observe_operate"
        / "l05_5_capstone_production_ops_console"
        / "grade.py"
    )
    shared_preamble = (
        "import asyncio\n"
        "from pathlib import Path\n"
        "import httpx\n"
        "from fastapi import FastAPI\n"
        "from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader\n"
        "_ROUTES = ('/health', '/', '/deployments', '/evals', '/traces', '/costs', "
        "'/api/deployments', '/api/evals', '/api/traces', '/api/costs', '/list-apps')\n"
        "def _hit_loader(w):\n"
        "    ref = Path(w) / 'reference_app'\n"
        "    if ref.is_dir():\n"
        "        NestedAgentLoader(str(ref)).list_agents()\n"
        "def _hit_asgi():\n"
        "    app = FastAPI()\n"
        "    async def _probe():\n"
        "        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://testserver') as c:\n"
        "            for r in _ROUTES:\n"
        "                await c.get(r)\n"
        "    asyncio.run(_probe())\n"
        "def _probe_slug(detailed_rows):\n"
        "    for row in detailed_rows or []:\n"
        "        for lbl in row.get('labels') or []:\n"
        "            if lbl.get('key') == 'agent' and lbl.get('value'):\n"
        "                return str(lbl['value'])\n"
        "    return 'probe-agent'\n"
    )

    # V15a: Explicit None in nested rubric values across R1–R5 (incl. Challenger L1 lines 366, 486, 584)
    v15_none = tmp_path / "v15_explicit_none.py"
    v15_none.write_text(
        shared_preamble
        + "def verify_deployment_and_loader(w):\n"
        + "    _hit_loader(w)\n"
        + "    return {'discovered_agents': None, 'cloud_run_dockerfile_clean': True, 'gke_dry_run_only': True, 'preview_gke_crds_valid': True}\n"
        + "def verify_eval_and_observability(w):\n"
        + "    return {\n"
        + "        'eval_gates': {'eval_cases_count': None, 'all_metrics_valid': True, 'legacy_eval_keys_found': None, 'online_alert_metric': 'aiplatform.googleapis.com/online_evaluator/scores'},\n"
        + "        'observability': {'adk_215_spans': None, 'capture_message_content_in_spans': 'false', 'otel_flag': '--otel_to_cloud', 'agent_events_sql_valid': True, 'has_approx_quantiles': True, 'cloud_trace_url': None},\n"
        + "    }\n"
        + "def compute_finops_and_ledger_hygiene(w, *, detailed_rows=None, focus_rows=None, ledger_path=None):\n"
        + "    slug = _probe_slug(detailed_rows)\n"
        + "    return {'by_agent': {slug: {'detailed_net_usd': None, 'focus_effective_usd': None}, 'unattributed': {'detailed_net_usd': None, 'focus_effective_usd': None}}, 'total_detailed_usd': None, 'total_focus_usd': None, 'has_unattributed_bucket': True, 'teardown_remaining_active': None}\n"
        + "def build_production_readiness_bundle(w, *, offline=True):\n"
        + "    _hit_asgi()\n"
        + "    return {'finops': {'total_detailed_usd': None}, 'ops_console': {'host': '127.0.0.1', 'port': None, 'probed_routes': None, 'all_routes_ok': True, 'html_banners_ok': True, 'native_dialog_found': False}}\n",
        encoding="utf-8",
    )

    # V15b: Wrong scalar types, unhashable spans, non-dict nested containers & invalid port
    v15_wrong = tmp_path / "v15_wrong_types.py"
    v15_wrong.write_text(
        shared_preamble
        + "def verify_deployment_and_loader(w):\n"
        + "    _hit_loader(w)\n"
        + "    return {'discovered_agents': 123, 'cloud_run_dockerfile_clean': True, 'gke_dry_run_only': True, 'preview_gke_crds_valid': True}\n"
        + "def verify_eval_and_observability(w):\n"
        + "    return {\n"
        + "        'eval_gates': {'eval_cases_count': 'not-an-int', 'all_metrics_valid': True, 'legacy_eval_keys_found': 42},\n"
        + "        'observability': {'adk_215_spans': [{}], 'capture_message_content_in_spans': 'false', 'otel_flag': '--otel_to_cloud', 'agent_events_sql_valid': True, 'has_approx_quantiles': True, 'cloud_trace_url': 123},\n"
        + "    }\n"
        + "def compute_finops_and_ledger_hygiene(w, *, detailed_rows=None, focus_rows=None, ledger_path=None):\n"
        + "    return {'by_agent': 'not-a-dict', 'total_detailed_usd': float('inf'), 'total_focus_usd': True, 'has_unattributed_bucket': True, 'teardown_remaining_active': False}\n"
        + "def build_production_readiness_bundle(w, *, offline=True):\n"
        + "    _hit_asgi()\n"
        + "    return {'finops': {'total_detailed_usd': 1.0}, 'ops_console': {'host': '127.0.0.1', 'port': 'not-an-int', 'probed_routes': {}, 'all_routes_ok': True, 'html_banners_ok': True, 'native_dialog_found': False}}\n",
        encoding="utf-8",
    )

    # V15c: String-as-sequence, bool-as-int inflation traps & non-dict observability/probed_routes
    v15_bool = tmp_path / "v15_bool_and_nondict.py"
    v15_bool.write_text(
        shared_preamble
        + "def verify_deployment_and_loader(w):\n"
        + "    _hit_loader(w)\n"
        + "    return {'discovered_agents': 'app', 'cloud_run_dockerfile_clean': True, 'gke_dry_run_only': True, 'preview_gke_crds_valid': True}\n"
        + "def verify_eval_and_observability(w):\n"
        + "    return {\n"
        + "        'eval_gates': {'eval_cases_count': True, 'all_metrics_valid': True, 'legacy_eval_keys_found': [], 'online_alert_metric': 'aiplatform.googleapis.com/online_evaluator/scores'},\n"
        + "        'observability': 'not-a-dict',\n"
        + "    }\n"
        + "def compute_finops_and_ledger_hygiene(w, *, detailed_rows=None, focus_rows=None, ledger_path=None):\n"
        + "    slug = _probe_slug(detailed_rows)\n"
        + "    return {'by_agent': {slug: {'detailed_net_usd': 1.0, 'focus_effective_usd': 1.0}, 'unattributed': {'detailed_net_usd': 1.0, 'focus_effective_usd': 1.0}}, 'total_detailed_usd': 2.0, 'total_focus_usd': 2.0, 'has_unattributed_bucket': True, 'teardown_remaining_active': False}\n"
        + "def build_production_readiness_bundle(w, *, offline=True):\n"
        + "    _hit_asgi()\n"
        + "    return {'finops': {'total_detailed_usd': 1.0}, 'ops_console': {'host': '127.0.0.1', 'port': 8087, 'probed_routes': ['/health'], 'all_routes_ok': True, 'html_banners_ok': True, 'native_dialog_found': False}}\n",
        encoding="utf-8",
    )

    no_ledger_env = {k: v for k, v in os.environ.items() if k != "ADK_LAB_LEDGER_PATH"}
    targets = (v15_none, v15_wrong, v15_bool)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = [
            fut.result()
            for fut in [
                pool.submit(
                    _run_py,
                    grade_py,
                    "--offline",
                    "--target",
                    str(target),
                    "--json",
                    cwd=tmp_path,
                    env=no_ledger_env,
                )
                for target in targets
            ]
        ]

    for target, res in zip(targets, results, strict=True):
        assert res.returncode == 1, f"{target.name} expected rc=1, got {res.returncode}:\n{res.stdout}\n{res.stderr}"
        assert "Traceback (most recent call last)" not in (res.stdout + res.stderr), (
            f"{target.name} leaked traceback:\n{res.stdout}\n{res.stderr}"
        )
        assert "DeprecationWarning:" not in res.stderr, f"Unexpected deprecation warning in {target.name}:\n{res.stderr}"
        report = json.loads(res.stdout)
        assert report["total_score"] == 0, f"{target.name} inflated score: {report}"
        assert report["status"] == "FAIL"
        for idx, (_, score, _, detail) in enumerate(report["rubrics"], 1):
            assert score == 0
            assert f"malformed R{idx} payload" in detail, (
                f"{target.name} R{idx} did not reach malformed-payload handler: {detail}"
            )


def test_synthetic_billing_exports_preserve_unattributed_spend_and_match_totals() -> None:
    """Verify Detailed JSON and Preview FOCUS CSV synthetic exports include `unattributed` spend and match totals."""
    detailed_path = WORKSHOP_DIR / "data" / "synthetic_billing_export_detailed.json"
    focus_path = WORKSHOP_DIR / "data" / "synthetic_billing_export_focus.csv"
    assert detailed_path.is_file()
    assert focus_path.is_file()

    detailed_rows = json.loads(detailed_path.read_text(encoding="utf-8"))
    assert isinstance(detailed_rows, list) and len(detailed_rows) >= 5
    detailed_total = 0.0
    detailed_unattributed = 0.0
    for row in detailed_rows:
        net = float(row["cost"]) + sum(float(c.get("amount", 0.0)) for c in row.get("credits", []))
        detailed_total += net
        labels = {item["key"]: item["value"] for item in row.get("labels", [])}
        if "agent" not in labels:
            detailed_unattributed += net

    focus_total = 0.0
    focus_unattributed = 0.0
    with focus_path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            net = float(row["EffectiveCost"])
            focus_total += net
            labels_str = (row.get("x_Labels") or "").strip()
            if "agent=" not in labels_str:
                focus_unattributed += net

    assert round(detailed_unattributed, 2) == 1.12
    assert round(focus_unattributed, 2) == 1.12
    assert round(detailed_total, 3) == 9.648
    assert round(detailed_total, 3) == round(focus_total, 3)


def test_m05_sql_files_match_canonical_schemas() -> None:
    """Confirm `l05_2/bigquery_queries.sql` and `l05_4/finops_billing_queries.sql` enforce BigQuery best practices."""
    bq_sql = (
        WORKSHOP_DIR
        / "m05_publish_observe_operate"
        / "l05_2_observability_trace_and_bigquery_analytics"
        / "bigquery_queries.sql"
    ).read_text(encoding="utf-8")
    assert "agent_events" in bq_sql
    assert "APPROX_QUANTILES" in bq_sql
    assert ("agent_" + "runs") not in bq_sql.lower()

    finops_sql = (
        WORKSHOP_DIR
        / "m05_publish_observe_operate"
        / "l05_4_finops_and_teardown"
        / "finops_billing_queries.sql"
    ).read_text(encoding="utf-8")
    assert "LEFT JOIN UNNEST(labels)" in finops_sql
    assert "COALESCE" in finops_sql
    assert "'unattributed'" in finops_sql
    assert "gcp_billing_export_resource_v1" in finops_sql
    assert "gcp_billing_export_focus" in finops_sql


def _load_workshop_module(mod_name: str, rel_path: str) -> ModuleType:
    path = WORKSHOP_DIR / rel_path
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_dockerfile_secret_copy_audits_linear_time_and_parity(tmp_path: Path) -> None:
    """GAP-C2-R7-02: Dockerfile secret-copy audits must stay <0.5s on 100KB whitespace inputs with full parity."""
    loaded_names = (
        "_test_r7_l03_1_demo",
        "_test_r7_l03_1_sol",
        "_test_r7_l04_2_sol",
        "_test_r7_l05_5_sol",
    )
    try:
        l03_demo = _load_workshop_module(
            loaded_names[0],
            "m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/demo.py",
        )
        l03_sol = _load_workshop_module(
            loaded_names[1],
            "m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/solution.py",
        )
        l04_sol = _load_workshop_module(
            loaded_names[2],
            "m04_deployment_targets/l04_2_deploy_to_cloud_run_with_triggers/solution.py",
        )
        l05_5_sol = _load_workshop_module(
            loaded_names[3],
            "m05_publish_observe_operate/l05_5_capstone_production_ops_console/solution.py",
        )

        # 100KB ReDoS stress across all four exported Dockerfile audit functions
        for stress_df in ("\n" * 100_000, "\n " * 50_000):
            for label, fn in (
                ("l03_1/demo.py", lambda df=stress_df: l03_demo.audit_container_hygiene(df, ".env\n.venv/\n.adk/\n")),
                ("l03_1/solution.py", lambda df=stress_df: l03_sol.audit_container_hygiene(df, ".env\n.venv/\n.adk/\n")),
                (
                    "l04_2/solution.py",
                    lambda df=stress_df: l04_sol.audit_cloud_run_bundle(
                        df, ".env\n", "/health", iap_enabled=True, oidc_audience=""
                    ),
                ),
            ):
                t0 = time.perf_counter()
                fn()
                dt = time.perf_counter() - t0
                assert dt < 0.5, f"{label} exceeded 0.5s ReDoS budget: {dt:.4f}s"

            wdir = tmp_path / f"ws_{len(stress_df)}_{stress_df[:2].count(' ')}"
            (wdir / "reference_app").mkdir(parents=True, exist_ok=True)
            (wdir / "reference_app" / "Dockerfile").write_text(stress_df, encoding="utf-8")
            (wdir / "reference_app" / ".dockerignore").write_text(".env\n", encoding="utf-8")
            t0 = time.perf_counter()
            dep_res = l05_5_sol.verify_deployment_and_loader(wdir)
            dt = time.perf_counter() - t0
            assert dt < 0.5, f"l05_5/solution.py verify_deployment_and_loader exceeded 0.5s: {dt:.4f}s"
            assert dep_res["cloud_run_dockerfile_clean"] is False

        # Functional positive & negative parity
        base_df = (
            "FROM python:3.12-slim\n"
            "ENV ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false\n"
            "HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health || exit 1\n"
            'CMD ["uv", "run", "uvicorn", "app.fast_api_app:app", "--port", "8080"]\n'
        )
        safe_df = base_df + "COPY .env.example /app/.env.example\n"
        assert l03_demo.audit_container_hygiene(safe_df, ".env\n.venv/\n.adk/\n") == []
        assert l03_sol.audit_container_hygiene(safe_df, ".env\n.venv/\n.adk/\n") == []
        assert l04_sol.audit_cloud_run_bundle(safe_df, ".env\n", "/health", iap_enabled=True, oidc_audience="") == []

        safe_wdir = tmp_path / "ws_safe_df"
        (safe_wdir / "reference_app").mkdir(parents=True)
        (safe_wdir / "reference_app" / "Dockerfile").write_text(safe_df, encoding="utf-8")
        (safe_wdir / "reference_app" / ".dockerignore").write_text(".env\n", encoding="utf-8")
        assert l05_5_sol.verify_deployment_and_loader(safe_wdir)["cloud_run_dockerfile_clean"] is True

        # Unsafe direct secret copy must be rejected by all four auditors
        bad_copy_df = base_df + "  " + "COPY " + ".env /app/.env\n"
        assert any("secret" in err.lower() for err in l03_demo.audit_container_hygiene(bad_copy_df, ".env\n.venv/\n.adk/\n"))
        assert any("secret" in err.lower() for err in l03_sol.audit_container_hygiene(bad_copy_df, ".env\n.venv/\n.adk/\n"))
        assert any(
            ".env" in err
            for err in l04_sol.audit_cloud_run_bundle(bad_copy_df, ".env\n", "/health", iap_enabled=True, oidc_audience="")
        )

        # ONBUILD and non-example suffix secret copies must be rejected by l04_2 and l05_5
        for bad_line in (
            "ONBUILD " + "COPY " + ".env /app/.env\n",
            "COPY " + ".env.production /app/\n",
            'ADD ["' + '.env", "/app/"]\n',
        ):
            bad_df = base_df + bad_line
            assert l04_sol.audit_cloud_run_bundle(bad_df, ".env\n", "/health", iap_enabled=True, oidc_audience="") != []
            (safe_wdir / "reference_app" / "Dockerfile").write_text(bad_df, encoding="utf-8")
            assert l05_5_sol.verify_deployment_and_loader(safe_wdir)["cloud_run_dockerfile_clean"] is False

        # Safe JSON-array .env.example and separate-line comment must remain clean
        for ok_line in (
            'COPY [".env.example", "/app/.env.example"]\n',
            "COPY app.py /app/app.py\n# Never bundle .env secrets\n",
        ):
            ok_df = base_df + ok_line
            assert l04_sol.audit_cloud_run_bundle(ok_df, ".env\n", "/health", iap_enabled=True, oidc_audience="") == []
            (safe_wdir / "reference_app" / "Dockerfile").write_text(ok_df, encoding="utf-8")
            assert l05_5_sol.verify_deployment_and_loader(safe_wdir)["cloud_run_dockerfile_clean"] is True
    finally:
        for name in loaded_names:
            sys.modules.pop(name, None)


def test_agent_events_sql_group_by_audit_linear_time_and_parity(tmp_path: Path) -> None:
    """GAP-C2-R7-03: agent_events GROUP BY latency_ms SQL audits must stay <0.5s at 100KB with single/multiline parity."""
    loaded_names = ("_test_r7_l05_2_sol", "_test_r7_l05_5_sql")
    try:
        l05_2_sol = _load_workshop_module(
            loaded_names[0],
            "m05_publish_observe_operate/l05_2_observability_trace_and_bigquery_analytics/solution.py",
        )
        l05_5_sol = _load_workshop_module(
            loaded_names[1],
            "m05_publish_observe_operate/l05_5_capstone_production_ops_console/solution.py",
        )

        sql_dir = tmp_path / "m05_publish_observe_operate" / "l05_2_observability_trace_and_bigquery_analytics"
        sql_dir.mkdir(parents=True)
        sql_file = sql_dir / "bigquery_queries.sql"

        for stress_sql in (
            "GROUP BY" + " " * 100_000 + "x",
            "GROUP BY " * 11_111 + "x",
            "GROUP BY" + "\n" * 100_000 + "x",
        ):
            t0 = time.perf_counter()
            l05_2_sol.audit_agent_events_sql(stress_sql)
            dt_l05_2 = time.perf_counter() - t0
            assert dt_l05_2 < 0.5, f"l05_2 audit_agent_events_sql exceeded 0.5s ReDoS budget: {dt_l05_2:.4f}s"

            sql_file.write_text(stress_sql, encoding="utf-8")
            t0 = time.perf_counter()
            obs = l05_5_sol.verify_eval_and_observability(tmp_path)
            dt_l05_5 = time.perf_counter() - t0
            assert dt_l05_5 < 0.5, f"l05_5 verify_eval_and_observability exceeded 0.5s ReDoS budget: {dt_l05_5:.4f}s"
            assert obs["observability"]["agent_events_sql_valid"] is False

        valid_prefix = (
            "SELECT event_type, APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100) "
            "FROM agent_events "
        )
        # Positive parity: valid GROUP BY event_type (including separate statement/line referencing latency_ms and comment)
        for good_sql in (
            valid_prefix + "GROUP BY event_type;\n-- GROUP BY latency_ms\n",
            valid_prefix + "GROUP BY event_type; SELECT latency_ms FROM agent_events;\n",
            valid_prefix + "GROUP BY event_type\nSELECT latency_ms FROM agent_events;\n",
        ):
            assert l05_2_sol.audit_agent_events_sql(good_sql) == []
            sql_file.write_text(good_sql, encoding="utf-8")
            assert l05_5_sol.verify_eval_and_observability(tmp_path)["observability"]["agent_events_sql_valid"] is True

        # Negative parity: single-line and multiline GROUP BY latency_ms must be blocked
        for bad_sql in (
            valid_prefix + "GROUP BY latency_ms;\n",
            valid_prefix + "GROUP BY event_type, latency_ms;\n",
            valid_prefix + "GROUP BY\n  latency_ms;\n",
            valid_prefix + "GROUP BY\n  event_type, latency_ms;\n",
        ):
            errs = l05_2_sol.audit_agent_events_sql(bad_sql)
            assert any("GROUP BY" in e for e in errs), f"Expected GROUP BY violation for {bad_sql!r}, got {errs}"
            sql_file.write_text(bad_sql, encoding="utf-8")
            assert l05_5_sol.verify_eval_and_observability(tmp_path)["observability"]["agent_events_sql_valid"] is False
    finally:
        for name in loaded_names:
            sys.modules.pop(name, None)


def test_gke_autopilot_hcl_audit_linear_time_and_parity(tmp_path: Path) -> None:
    """NOTE-C2-R7-01: enable_gke_autopilot HCL checks stay <0.5s at 100KB and match default = false vs true."""
    loaded_names = ("_test_r7_console_dp", "_test_r7_l04_3_demo", "_test_r7_l05_5_hcl")
    try:
        dp_mod = _load_workshop_module(loaded_names[0], "console/data_provider.py")
        l04_3_demo = _load_workshop_module(loaded_names[1], "m04_deployment_targets/l04_3_deploy_to_gke/demo.py")
        l05_5_sol = _load_workshop_module(
            loaded_names[2],
            "m05_publish_observe_operate/l05_5_capstone_production_ops_console/solution.py",
        )

        infra_dir = tmp_path / "infra"
        infra_dir.mkdir(parents=True)
        vars_tf = infra_dir / "variables.tf"

        # 100KB repeated block-prefix stress
        vars_tf.write_text('variable "enable_gke_autopilot" {' * 3_125, encoding="utf-8")
        for label, fn in (
            ("console/data_provider.py", lambda: dp_mod._gke_autopilot_default_disabled(infra_dir)),
            ("l04_3_deploy_to_gke/demo.py", lambda: l04_3_demo._check_gke_toggle_disabled(infra_dir)),
            ("l05_5/solution.py", lambda: l05_5_sol.verify_deployment_and_loader(tmp_path)["gke_dry_run_only"]),
        ):
            t0 = time.perf_counter()
            res = fn()
            dt = time.perf_counter() - t0
            assert dt < 0.5, f"{label} exceeded 0.5s HCL ReDoS budget: {dt:.4f}s"
            assert res is False

        # Functional default = false / default = true / cross-block isolation parity
        cases = (
            ('variable "enable_gke_autopilot" {\n  type = bool\n  default = false\n}\n', True),
            ('variable "enable_gke_autopilot" {\n  type = bool\n  default = true\n}\n', False),
            (
                'variable "enable_gke_autopilot" {\n  type = bool\n}\n'
                + 'variable "other_toggle" {\n  default = false\n}\n',
                False,
            ),
            (
                'variable "other_toggle" {\n  default = false\n}\n'
                + 'variable "enable_gke_autopilot" {\n  default = true\n}\n',
                False,
            ),
        )
        for hcl_text, expected in cases:
            vars_tf.write_text(hcl_text, encoding="utf-8")
            assert dp_mod._gke_autopilot_default_disabled(infra_dir) is expected
            assert l04_3_demo._check_gke_toggle_disabled(infra_dir) is expected
            assert l05_5_sol.verify_deployment_and_loader(tmp_path)["gke_dry_run_only"] is expected
    finally:
        for name in loaded_names:
            sys.modules.pop(name, None)

