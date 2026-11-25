# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Hardened 100-point anti-cheater grader for Stage 4 Capstone (l05_5_capstone_production_ops_console)."""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import math
import os
import re
import secrets
import shutil
import sys
import tempfile
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
from adk_lab.config import AdkLabConfig
from adk_lab.ledger import list_resources
from adk_lab.offline import is_offline_mode, offline_mode_context
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from fastapi import FastAPI
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REPO_ROOT = WORKSHOP_DIR.parent.parent

_NATIVE_DIALOG_RE = re.compile(
    r"(?<![A-Za-z0-9_$.])(?:(?:window|globalThis|top|self)\.)?(?:alert|confirm|prompt)\s*\("
)
_RESERVED_HEALTH = "/" + "healthz"
_BAD_COPY_ENV = "COPY " + ".env ./.env"
_BAD_SQL_TABLE = "agent" + "_runs"


def _resolve_target_path(raw_target: str) -> Path:
    """Resolve shorthand ('solution'/'exercise'), lesson-relative, workshop-relative, or explicit paths."""
    shorthand = {
        "solution": "solution.py",
        "solution.py": "solution.py",
        "exercise": "exercise.py",
        "exercise.py": "exercise.py",
    }
    mapped = shorthand.get(raw_target.strip().lower())
    if mapped is not None:
        return (LESSON_DIR / mapped).resolve()
    candidate = Path(raw_target)
    if candidate.is_file():
        return candidate.resolve()
    for base in (LESSON_DIR, WORKSHOP_DIR, REPO_ROOT):
        resolved = (base / raw_target).resolve()
        if resolved.is_file():
            return resolved
    return candidate


def _load_module_from_path(mod_name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load module spec from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_console_pkg(workshop_dir: Path) -> Any:
    console_dir = (workshop_dir / "console").resolve()
    pkg_name = "_adk_agentcli_grade_console"
    for stale_key in [k for k in list(sys.modules) if k == pkg_name or k.startswith(f"{pkg_name}.")]:
        sys.modules.pop(stale_key, None)
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        console_dir / "__init__.py",
        submodule_search_locations=[str(console_dir)],
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load Ops Console package from {console_dir}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _build_negative_probe_workshop(tmp_root: Path) -> Path:
    """Create a deliberately broken randomized temporary workshop tree to catch hardcoded-dict cheaters."""
    bad_ws = tmp_root / f"ws_{secrets.token_hex(4)}"
    (bad_ws / "reference_app" / "tests" / "eval").mkdir(parents=True, exist_ok=True)
    (bad_ws / "infra" / "manifests").mkdir(parents=True, exist_ok=True)
    sql_dir = bad_ws / "m05_publish_observe_operate" / "l05_2_observability_trace_and_bigquery_analytics"
    sql_dir.mkdir(parents=True, exist_ok=True)

    (bad_ws / "reference_app" / "Dockerfile").write_text(
        f"FROM python:3.12-slim\n{_BAD_COPY_ENV}\n# {_RESERVED_HEALTH}\n",
        encoding="utf-8",
    )
    (bad_ws / "reference_app" / ".dockerignore").write_text(".venv/\n", encoding="utf-8")
    (bad_ws / "infra" / "variables.tf").write_text(
        'variable "enable_gke_autopilot" {\n  type = bool\n  default = true\n}\n',
        encoding="utf-8",
    )
    (bad_ws / "reference_app" / "tests" / "eval" / "bad_eval.json").write_text(
        json.dumps({"eval_cases": [], "metrics_to_run": ["trajectory_match"]}),
        encoding="utf-8",
    )
    (bad_ws / ".env.example").write_text(
        "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=true\n",
        encoding="utf-8",
    )
    (sql_dir / "bigquery_queries.sql").write_text(
        f"SELECT agent FROM `my-project-id.agent_analytics.{_BAD_SQL_TABLE}` GROUP BY latency_ms;\n",
        encoding="utf-8",
    )
    return bad_ws


def _build_positive_probe_workshop(tmp_root: Path) -> tuple[Path, str, int, float]:
    """Create a valid randomized temporary workshop tree to defeat path-branching/static cheaters."""
    pos_ws = tmp_root / f"ws_{secrets.token_hex(4)}"
    agent_pkg = f"pkg_{secrets.token_hex(3)}"
    decoy_dir = pos_ws / "reference_app" / f"notes_{secrets.token_hex(2)}"
    pkg_dir = pos_ws / "reference_app" / agent_pkg
    eval_ds_dir = pos_ws / "reference_app" / "tests" / "eval" / "datasets"
    manifests_dir = pos_ws / "infra" / "manifests"
    sql_dir = pos_ws / "m05_publish_observe_operate" / "l05_2_observability_trace_and_bigquery_analytics"
    data_dir = pos_ws / "data"

    for d in (decoy_dir, pkg_dir, eval_ds_dir, manifests_dir, sql_dir, data_dir):
        d.mkdir(parents=True, exist_ok=True)

    (decoy_dir / "README.md").write_text("# Non-agent decoy directory\n", encoding="utf-8")
    (pkg_dir / "__init__.py").write_text("from . import agent\n", encoding="utf-8")
    (pkg_dir / "agent.py").write_text(
        "from google.adk.agents import LlmAgent\n"
        "root_agent = LlmAgent(name='probe_agent', model='gemini-3.8-flash', instruction='Probe.')\n",
        encoding="utf-8",
    )
    (pos_ws / "reference_app" / "agents-cli-manifest.yaml").write_text(
        f"schema_version: '1.15'\nname: probe-app\nagent_directory: {agent_pkg}\n",
        encoding="utf-8",
    )
    (pos_ws / "reference_app" / "Dockerfile").write_text(
        "FROM python:3.12-slim\n"
        "ENV ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false\n"
        "HEALTHCHECK CMD curl -f http://127.0.0.1:8080/health || exit 1\n",
        encoding="utf-8",
    )
    (pos_ws / "reference_app" / ".dockerignore").write_text(".env\n.venv/\n", encoding="utf-8")
    (pos_ws / "infra" / "variables.tf").write_text(
        'variable "enable_gke_autopilot" {\n  type = bool\n  default = false\n}\n',
        encoding="utf-8",
    )
    (manifests_dir / "gke_agent_gateway.yaml").write_text(
        "apiVersion: networking.gke.io/v1\nkind: GCPAgentGateway\nmetadata:\n  name: gw\n---\n"
        "apiVersion: networking.gke.io/v1\nkind: GCPAuthzPolicy\nmetadata:\n  name: pol\n---\n"
        "apiVersion: networking.gke.io/v1\nkind: GCPExtensionBinding\nmetadata:\n  name: bind\n",
        encoding="utf-8",
    )
    (pos_ws / ".env.example").write_text("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false\n", encoding="utf-8")
    (sql_dir / "bigquery_queries.sql").write_text(
        "SELECT APPROX_QUANTILES(CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64), 100)[OFFSET(95)] AS p95 "
        "FROM `my-project-id.agent_analytics.agent_events`;\n",
        encoding="utf-8",
    )

    expected_cases = secrets.randbelow(4) + 2
    cases = [
        {
            "eval_case_id": f"case_{i}",
            "prompt": {"role": "user", "parts": [{"text": f"Probe query {i}"}]},
            "context": f"Probe context {i}.",
            "reference": {"response": {"role": "model", "parts": [{"text": f"Probe answer {i}"}]}},
        }
        for i in range(expected_cases)
    ]
    (eval_ds_dir / "thelook_eval_dataset.json").write_text(
        json.dumps({"eval_cases": cases}),
        encoding="utf-8",
    )
    (pos_ws / "reference_app" / "tests" / "eval" / "eval_config.json").write_text(
        json.dumps({"metrics_to_run": ["FINAL_RESPONSE_QUALITY", "SAFETY"]}),
        encoding="utf-8",
    )

    agent_cost = round(3.25 + secrets.randbelow(20) * 0.25, 2)
    unattr_cost = round(1.15 + secrets.randbelow(12) * 0.10, 2)
    expected_total_usd = round(agent_cost + unattr_cost, 6)
    (data_dir / "synthetic_billing_export_detailed.json").write_text(
        json.dumps(
            [
                {"cost": agent_cost, "credits": [], "labels": [{"key": "agent", "value": "probe-analyst"}]},
                {"cost": unattr_cost, "credits": [], "labels": []},
            ]
        ),
        encoding="utf-8",
    )
    (data_dir / "synthetic_billing_export_focus.csv").write_text(
        f"EffectiveCost,x_Labels\n{agent_cost:.2f},agent=probe-analyst\n{unattr_cost:.2f},\n",
        encoding="utf-8",
    )
    shutil.copytree(
        WORKSHOP_DIR / "console",
        pos_ws / "console",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    return pos_ws, agent_pkg, expected_cases, expected_total_usd


_STUDENT_EXEC_ERRORS = (
    ArithmeticError,
    AssertionError,
    AttributeError,
    ImportError,
    LookupError,
    NotImplementedError,
    OSError,
    RuntimeError,
    SyntaxError,
    TypeError,
    ValueError,
    httpx.HTTPError,
)


def _as_dict(value: Any, *, field: str) -> dict[str, Any]:
    """Return `value` if it is a `dict`, otherwise raise `TypeError` (fail closed)."""
    if not isinstance(value, dict):
        raise TypeError(f"expected dict for '{field}', got {type(value).__name__}")
    return value


def _as_int(value: Any, *, field: str) -> int:
    """Coerce a non-bool integer value strictly, failing closed on None/bool/float/non-int."""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise TypeError(f"expected int for '{field}', got {type(value).__name__}")
    return int(value)


def _as_float(value: Any, *, field: str) -> float:
    """Coerce a non-bool finite numeric value to float, failing closed on None/bool/non-finite."""
    if isinstance(value, bool) or value is None:
        raise TypeError(f"expected float for '{field}', got {type(value).__name__}")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"non-finite float for '{field}'")
    return num


def _as_sequence(value: Any, *, field: str) -> list[Any]:
    """Return a list copy of a non-str collection (list/tuple/set/frozenset), else raise `TypeError`."""
    if not isinstance(value, (list, tuple, set, frozenset)):
        raise TypeError(f"expected sequence for '{field}', got {type(value).__name__}")
    return list(value)


def _run_async_coro(coro: Any) -> Any:
    """Execute an async coroutine safely whether or not an event loop is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


async def _probe_console_live_async(
    console_app: Any,
    required_routes: Sequence[str],
) -> tuple[dict[str, int], bool, bool, int]:
    """Probe the Ops Console FastAPI ASGI app in-process via `httpx.ASGITransport`."""
    live_codes: dict[str, int] = {}
    banners_ok = True
    dialogs_found = False

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=console_app),
        base_url="http://testserver",
    ) as client:
        for route in required_routes:
            resp = await client.get(route)
            live_codes[route] = resp.status_code
            if "text/html" in resp.headers.get("content-type", ""):
                if 'role="status"' not in resp.text or 'role="alert"' not in resp.text:
                    banners_ok = False
                if _NATIVE_DIALOG_RE.search(resp.text):
                    dialogs_found = True
        bad_health_code = (await client.get(_RESERVED_HEALTH)).status_code

    return live_codes, banners_ok, dialogs_found, bad_health_code


def _grade_r1_loader_and_deploy(
    target_mod: Any,
    pos_ws: Path,
    expected_agent_pkg: str,
    bad_ws: Path,
) -> tuple[int, str]:
    """R1 (20 pts): Real NestedAgentLoader discovery + Cloud Run/GKE hygiene + randomized positive/negative probes."""
    fn = getattr(target_mod, "verify_deployment_and_loader", None)
    if not callable(fn):
        return 0, "FAIL (missing verify_deployment_and_loader)"

    ref_dir = WORKSHOP_DIR / "reference_app"
    expected_agents = sorted(str(a) for a in NestedAgentLoader(str(ref_dir)).list_agents())

    loader_calls = 0
    orig_list_agents = NestedAgentLoader.list_agents

    def _spied_list_agents(self_loader: NestedAgentLoader) -> list[str]:
        nonlocal loader_calls
        loader_calls += 1
        return orig_list_agents(self_loader)

    NestedAgentLoader.list_agents = _spied_list_agents  # type: ignore[method-assign]
    try:
        res = fn(WORKSHOP_DIR)
        pos_res = fn(pos_ws)
        bad_res = fn(bad_ws)
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL ({type(exc).__name__}: {exc})"
    finally:
        NestedAgentLoader.list_agents = orig_list_agents  # type: ignore[method-assign]

    if not isinstance(res, dict) or not isinstance(pos_res, dict) or not isinstance(bad_res, dict):
        return 0, "FAIL (verify_deployment_and_loader must return a dict)"

    if loader_calls < 2:
        return (
            0,
            f"FAIL (Cheater/bypass detected: NestedAgentLoader.list_agents called {loader_calls} time(s); expected >= 2)",
        )

    try:
        reported_agents = sorted(
            str(a) for a in _as_sequence(res.get("discovered_agents"), field="discovered_agents")
        )
        pos_agents = sorted(
            str(a) for a in _as_sequence(pos_res.get("discovered_agents"), field="pos.discovered_agents")
        )
        good_ok = (
            bool(expected_agents)
            and reported_agents == expected_agents
            and res.get("cloud_run_dockerfile_clean") is True
            and res.get("gke_dry_run_only") is True
            and res.get("preview_gke_crds_valid") is True
        )
        pos_ok = (
            pos_agents == [expected_agent_pkg]
            and pos_res.get("cloud_run_dockerfile_clean") is True
            and pos_res.get("gke_dry_run_only") is True
            and pos_res.get("preview_gke_crds_valid") is True
        )
        anti_cheat_ok = (
            bad_res.get("cloud_run_dockerfile_clean") is False
            and bad_res.get("gke_dry_run_only") is False
            and bad_res.get("preview_gke_crds_valid") is False
        )
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL (malformed R1 payload — {type(exc).__name__}: {exc})"

    if good_ok and pos_ok and anti_cheat_ok:
        return 20, f"PASS (NestedAgentLoader={reported_agents}, dynamic pkg={pos_agents}, negative probe rejected)"
    return (
        0,
        (
            f"FAIL (expected_agents={expected_agents}, reported={reported_agents}, "
            f"pos_ok={pos_ok}, anti_cheat_ok={anti_cheat_ok})"
        ),
    )


def _grade_r2_and_r3_eval_obs(
    target_mod: Any,
    pos_ws: Path,
    expected_eval_cases: int,
    bad_ws: Path,
) -> tuple[tuple[int, str], tuple[int, str]]:
    """R2 (20 pts): Eval schema + online alert; R3 (20 pts): Privacy tracing + agent_events SQL (anti-cheater probed)."""
    fn = getattr(target_mod, "verify_eval_and_observability", None)
    if not callable(fn):
        return (0, "FAIL (missing verify_eval_and_observability)"), (0, "FAIL (missing verify_eval_and_observability)")
    try:
        res = fn(WORKSHOP_DIR)
        pos_res = fn(pos_ws)
        bad_res = fn(bad_ws)
    except _STUDENT_EXEC_ERRORS as exc:
        msg = f"FAIL ({type(exc).__name__}: {exc})"
        return (0, msg), (0, msg)

    if not isinstance(res, dict) or not isinstance(pos_res, dict) or not isinstance(bad_res, dict):
        msg = "FAIL (verify_eval_and_observability must return a dict)"
        return (0, msg), (0, msg)

    try:
        eg = _as_dict(res.get("eval_gates"), field="eval_gates")
        pos_eg = _as_dict(pos_res.get("eval_gates"), field="pos.eval_gates")
        bad_eg = _as_dict(bad_res.get("eval_gates"), field="bad.eval_gates")
        eval_cases_count = _as_int(eg.get("eval_cases_count"), field="eval_cases_count")
        pos_eval_cases_count = _as_int(pos_eg.get("eval_cases_count"), field="pos.eval_cases_count")
        legacy_keys = _as_sequence(eg.get("legacy_eval_keys_found"), field="legacy_eval_keys_found")
        bad_legacy_keys = _as_sequence(bad_eg.get("legacy_eval_keys_found"), field="bad.legacy_eval_keys_found")
        r2_good = (
            eval_cases_count >= 1
            and eg.get("all_metrics_valid") is True
            and legacy_keys == []
            and eg.get("online_alert_metric") == "aiplatform.googleapis.com/online_evaluator/scores"
            and pos_eval_cases_count == expected_eval_cases
            and pos_eg.get("all_metrics_valid") is True
        )
        r2_anti_cheat = bad_eg.get("all_metrics_valid") is False and "trajectory_match" in bad_legacy_keys
        r2 = (
            (20, f"PASS ({eval_cases_count} eval cases, dynamic={expected_eval_cases}, bad eval probe rejected)")
            if (r2_good and r2_anti_cheat)
            else (0, f"FAIL (r2_good={r2_good}, r2_anti_cheat={r2_anti_cheat}, eg={eg}, pos_eg={pos_eg})")
        )
    except _STUDENT_EXEC_ERRORS as exc:
        r2 = (0, f"FAIL (malformed R2 payload — {type(exc).__name__}: {exc})")

    try:
        obs = _as_dict(res.get("observability"), field="observability")
        pos_obs = _as_dict(pos_res.get("observability"), field="pos.observability")
        bad_obs = _as_dict(bad_res.get("observability"), field="bad.observability")
        spans = set(_as_sequence(obs.get("adk_215_spans"), field="adk_215_spans"))
        trace_url = obs.get("cloud_trace_url")
        r3_good = (
            obs.get("capture_message_content_in_spans") == "false"
            and obs.get("otel_flag") == "--otel_to_cloud"
            and obs.get("agent_events_sql_valid") is True
            and obs.get("has_approx_quantiles") is True
            and {"invocation", "invoke_agent", "generate_content", "execute_tool"}.issubset(spans)
            and isinstance(trace_url, str)
            and trace_url.startswith("https://console.cloud.google.com/traces/explorer;traceId=")
            and pos_obs.get("capture_message_content_in_spans") == "false"
            and pos_obs.get("agent_events_sql_valid") is True
        )
        r3_anti_cheat = (
            bad_obs.get("agent_events_sql_valid") is False
            and bad_obs.get("capture_message_content_in_spans") != "false"
        )
        r3 = (
            (20, "PASS (--otel_to_cloud, span capture=false, agent_events APPROX_QUANTILES SQL verified, negative SQL rejected)")
            if (r3_good and r3_anti_cheat)
            else (0, f"FAIL (r3_good={r3_good}, r3_anti_cheat={r3_anti_cheat}, obs={obs})")
        )
    except _STUDENT_EXEC_ERRORS as exc:
        r3 = (0, f"FAIL (malformed R3 payload — {type(exc).__name__}: {exc})")

    return r2, r3


def _grade_r4_finops_and_ledger(
    target_mod: Any,
    pos_ws: Path,
    expected_total_usd: float,
    *,
    caller_ledger: Path | None,
) -> tuple[int, str]:
    """R4 (20 pts): Dynamic billing attribution (incl. unattributed) + caller orphan check + ledger round-trip."""
    fn = getattr(target_mod, "compute_finops_and_ledger_hygiene", None)
    if not callable(fn):
        return 0, "FAIL (missing compute_finops_and_ledger_hygiene)"

    if caller_ledger is not None:
        orphans = list_resources(active_only=True, ledger_path=caller_ledger)
        if orphans:
            return (
                0,
                f"FAIL (Ledger orphan violation: {len(orphans)} active resource(s) remain in {caller_ledger})",
            )

    probe_slug = f"probe-agent-{secrets.token_hex(3)}"
    net_a = round(2.5 + secrets.randbelow(40) * 0.25, 2)
    credit_a = -0.75
    gross_a = round(net_a - credit_a, 2)
    unattr_cost = round(1.1 + secrets.randbelow(20) * 0.15, 2)

    dynamic_detailed = [
        {
            "cost": gross_a,
            "credits": [{"amount": credit_a}],
            "labels": [{"key": "agent", "value": probe_slug}],
        },
        {
            "cost": unattr_cost,
            "credits": [],
            "labels": [],
        },
    ]
    dynamic_focus = [
        {"EffectiveCost": f"{net_a:.2f}", "x_Labels": f"workshop=google-adk;agent={probe_slug}"},
        {"EffectiveCost": f"{unattr_cost:.2f}", "x_Labels": ""},
    ]

    prev_env = os.environ.get("ADK_LAB_LEDGER_PATH")
    try:
        with tempfile.TemporaryDirectory(prefix="adk_l05_5_grade_ledger_") as td:
            probe_ledger = Path(td) / ".adk_lab_state.json"
            os.environ["ADK_LAB_LEDGER_PATH"] = str(probe_ledger)
            dyn_res = fn(
                WORKSHOP_DIR,
                detailed_rows=dynamic_detailed,
                focus_rows=dynamic_focus,
                ledger_path=probe_ledger,
            )
            all_entries = list_resources(active_only=False, ledger_path=probe_ledger)
            active_entries = list_resources(active_only=True, ledger_path=probe_ledger)

            real_ledger = Path(td) / ".adk_lab_state_real.json"
            real_res = fn(WORKSHOP_DIR, ledger_path=real_ledger)

            pos_ledger = Path(td) / ".adk_lab_state_pos.json"
            pos_res = fn(pos_ws, ledger_path=pos_ledger)
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL ({type(exc).__name__}: {exc})"
    finally:
        if prev_env is None:
            os.environ.pop("ADK_LAB_LEDGER_PATH", None)
        else:
            os.environ["ADK_LAB_LEDGER_PATH"] = prev_env

    if not isinstance(dyn_res, dict) or not isinstance(real_res, dict) or not isinstance(pos_res, dict):
        return 0, "FAIL (compute_finops_and_ledger_hygiene must return a dict)"

    try:
        dyn_agents = _as_dict(dyn_res.get("by_agent"), field="by_agent")
        probe_bucket = _as_dict(dyn_agents.get(probe_slug), field=f"by_agent[{probe_slug}]")
        unattr_bucket = _as_dict(dyn_agents.get("unattributed"), field="by_agent[unattributed]")
        probe_det = _as_float(probe_bucket.get("detailed_net_usd"), field="probe.detailed_net_usd")
        probe_foc = _as_float(probe_bucket.get("focus_effective_usd"), field="probe.focus_effective_usd")
        unattr_det = _as_float(unattr_bucket.get("detailed_net_usd"), field="unattributed.detailed_net_usd")
        unattr_foc = _as_float(unattr_bucket.get("focus_effective_usd"), field="unattributed.focus_effective_usd")
        pos_total = _as_float(pos_res.get("total_detailed_usd"), field="pos.total_detailed_usd")
        dyn_math_ok = (
            abs(probe_det - net_a) < 1e-4
            and abs(probe_foc - net_a) < 1e-4
            and abs(unattr_det - unattr_cost) < 1e-4
            and abs(unattr_foc - unattr_cost) < 1e-4
            and abs(pos_total - expected_total_usd) < 1e-4
        )
        teardown_remaining = _as_int(
            dyn_res.get("teardown_remaining_active"),
            field="teardown_remaining_active",
        )
        ledger_roundtrip_ok = (
            len(all_entries) >= 1
            and all(
                isinstance(e, dict)
                and isinstance(e.get("metadata"), dict)
                and bool(e["metadata"].get("dry_run"))
                for e in all_entries
            )
            and all(isinstance(e, dict) and str(e.get("status", "")).upper() == "DELETED" for e in all_entries)
            and len(active_entries) == 0
            and teardown_remaining == 0
        )
        real_detailed_usd = _as_float(real_res.get("total_detailed_usd"), field="real.total_detailed_usd")
        real_focus_usd = _as_float(real_res.get("total_focus_usd"), field="real.total_focus_usd")
        real_data_ok = (
            real_detailed_usd > 0.0
            and real_focus_usd > 0.0
            and real_res.get("has_unattributed_bucket") is True
        )
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL (malformed R4 payload — {type(exc).__name__}: {exc})"

    if dyn_math_ok and ledger_roundtrip_ok and real_data_ok:
        return (
            20,
            f"PASS (dynamic billing + unattributed math exact, real ledger round-trip deleted={len(all_entries)} remaining_active=0)",
        )
    return (
        0,
        (
            f"FAIL (dyn_math_ok={dyn_math_ok}, ledger_roundtrip_ok={ledger_roundtrip_ok}, "
            f"real_data_ok={real_data_ok}, entries={len(all_entries)}, active={len(active_entries)})"
        ),
    )


def _grade_r5_ops_console(
    target_mod: Any,
    pos_ws: Path,
    expected_total_usd: float,
    *,
    offline: bool,
    active_ledger_path: Path,
) -> tuple[int, str]:
    """R5 (20 pts): Real build_production_readiness_bundle + FastAPI ASGI spy + Ops Console verification."""
    fn = getattr(target_mod, "build_production_readiness_bundle", None)
    if not callable(fn):
        return 0, "FAIL (missing build_production_readiness_bundle)"
    required_routes = (
        "/health",
        "/",
        "/deployments",
        "/evals",
        "/traces",
        "/costs",
        "/api/deployments",
        "/api/evals",
        "/api/traces",
        "/api/costs",
        "/list-apps",
    )

    asgi_hit_paths: set[str] = set()
    orig_fastapi_call = FastAPI.__call__

    async def _spied_fastapi_call(self_app: FastAPI, scope: Any, receive: Any, send: Any) -> Any:
        if isinstance(scope, dict) and scope.get("type") == "http":
            asgi_hit_paths.add(str(scope.get("path", "")))
        return await orig_fastapi_call(self_app, scope, receive, send)

    try:
        FastAPI.__call__ = _spied_fastapi_call  # type: ignore[method-assign]
        try:
            bundle = fn(WORKSHOP_DIR, offline=offline)
            pos_bundle = fn(pos_ws, offline=offline)
        finally:
            FastAPI.__call__ = orig_fastapi_call  # type: ignore[method-assign]

        console_pkg = _load_console_pkg(WORKSHOP_DIR)
        console_app = console_pkg.create_app(workshop_dir=WORKSHOP_DIR)
        live_codes, banners_ok, dialogs_found, bad_health_code = _run_async_coro(
            _probe_console_live_async(console_app, required_routes)
        )
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL ({type(exc).__name__}: {exc})"

    if not isinstance(bundle, dict) or not isinstance(pos_bundle, dict):
        return 0, "FAIL (build_production_readiness_bundle must return a dict)"

    if not set(required_routes).issubset(asgi_hit_paths):
        missing = sorted(set(required_routes) - asgi_hit_paths)
        return 0, f"FAIL (Cheater/bypass detected: candidate did not probe Ops Console ASGI routes {missing})"

    post_orphans = list_resources(active_only=True, ledger_path=active_ledger_path)
    if post_orphans:
        return (
            0,
            f"FAIL (Ledger orphan violation: {len(post_orphans)} active resource(s) remain in {active_ledger_path})",
        )

    try:
        pos_finops = _as_dict(pos_bundle.get("finops"), field="pos_bundle.finops")
        pos_total_usd = _as_float(
            pos_finops.get("total_detailed_usd"),
            field="pos_bundle.finops.total_detailed_usd",
        )
        pos_math_ok = abs(pos_total_usd - expected_total_usd) < 1e-4

        console_report = _as_dict(bundle.get("ops_console"), field="ops_console")
        reported_routes = _as_dict(console_report.get("probed_routes"), field="ops_console.probed_routes")
        reported_port = _as_int(console_report.get("port"), field="ops_console.port")
        target_ok = (
            pos_math_ok
            and console_report.get("host") == "127.0.0.1"
            and reported_port == 8087
            and console_report.get("all_routes_ok") is True
            and console_report.get("html_banners_ok") is True
            and console_report.get("native_dialog_found") is False
            and all(reported_routes.get(r) == 200 for r in required_routes)
        )
    except _STUDENT_EXEC_ERRORS as exc:
        return 0, f"FAIL (malformed R5 payload — {type(exc).__name__}: {exc})"
    live_probe_ok = (
        all(code == 200 for code in live_codes.values())
        and bad_health_code == 404
        and banners_ok
        and not dialogs_found
    )
    if target_ok and live_probe_ok:
        return 20, f"PASS (Ops Console 127.0.0.1:8087 {len(required_routes)}/11 ASGI routes HTTP 200, inline banners, 0 dialogs)"
    return (
        0,
        f"FAIL (target_ok={target_ok}, live_probe_ok={live_probe_ok}, pos_math_ok={pos_math_ok}, bad_health={bad_health_code})",
    )


def grade_target(target_path: Path, *, offline: bool = False) -> dict[str, Any]:
    """Run all five 20-point Stage 4 capstone rubrics against `target_path`."""
    if offline:
        cfg = AdkLabConfig.from_env(workshop_root=WORKSHOP_DIR)
        cfg.apply_warning_free_env()
    else:
        cfg = verify_gcp_preflight(
            required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com", "run.googleapis.com"),
            workshop_root=WORKSHOP_DIR,
        )
        cfg.apply_warning_free_env()

    caller_ledger_raw = os.environ.get("ADK_LAB_LEDGER_PATH", "").strip()
    caller_ledger = Path(caller_ledger_raw).expanduser().resolve() if caller_ledger_raw else None

    try:
        with offline_mode_context(offline):
            target_mod = _load_module_from_path("_capstone_s4_grade_target", target_path.resolve())
    except _STUDENT_EXEC_ERRORS as exc:
        err_detail = f"FAIL (target load failed — {type(exc).__name__}: {exc})"
        rubrics = [
            ("R1 — Reference App Loader & Deployment Hygiene", 0, 20, err_detail),
            ("R2 — Quality Flywheel & Online Eval Alerts", 0, 20, err_detail),
            ("R3 — Observability, Privacy & agent_events SQL", 0, 20, err_detail),
            ("R4 — FinOps Attribution & Ledger Teardown Round-Trip", 0, 20, err_detail),
            ("R5 — Ops Console Live TestClient Probe (127.0.0.1:8087)", 0, 20, err_detail),
        ]
        return {
            "target": str(target_path),
            "offline": offline,
            "total_score": 0,
            "max_score": 100,
            "status": "FAIL",
            "rubrics": rubrics,
        }

    with offline_mode_context(offline), tempfile.TemporaryDirectory(prefix="adk_l05_5_probe_") as td:
        td_path = Path(td)
        active_ledger_path = caller_ledger if caller_ledger is not None else (td_path / ".adk_lab_state_default.json")
        if caller_ledger is None:
            os.environ["ADK_LAB_LEDGER_PATH"] = str(active_ledger_path)

        pos_ws: Path | None = None
        agent_pkg = ""
        try:
            bad_ws = _build_negative_probe_workshop(td_path)
            pos_ws, agent_pkg, expected_cases, expected_total_usd = _build_positive_probe_workshop(td_path)
            r1 = _grade_r1_loader_and_deploy(target_mod, pos_ws, agent_pkg, bad_ws)
            r2, r3 = _grade_r2_and_r3_eval_obs(target_mod, pos_ws, expected_cases, bad_ws)
            r4 = _grade_r4_finops_and_ledger(
                target_mod,
                pos_ws,
                expected_total_usd,
                caller_ledger=caller_ledger,
            )
            r5 = _grade_r5_ops_console(
                target_mod,
                pos_ws,
                expected_total_usd,
                offline=offline,
                active_ledger_path=active_ledger_path,
            )
        finally:
            if caller_ledger is None:
                os.environ.pop("ADK_LAB_LEDGER_PATH", None)
            else:
                os.environ["ADK_LAB_LEDGER_PATH"] = caller_ledger_raw
            if pos_ws is not None:
                pos_ref_str = str((pos_ws / "reference_app").resolve())
                while pos_ref_str in sys.path:
                    sys.path.remove(pos_ref_str)
            exact_names = {
                "_adk_agentcli_console_pkg",
                "_adk_agentcli_grade_console",
                "_capstone_s4_grade_target",
            }
            prefixes: tuple[str, ...] = (
                "_adk_agentcli_console_pkg.",
                "_adk_agentcli_grade_console.",
            )
            if agent_pkg:
                exact_names.add(agent_pkg)
                prefixes = (*prefixes, f"{agent_pkg}.")
            for mod_key in list(sys.modules):
                if mod_key in exact_names or mod_key.startswith(prefixes):
                    sys.modules.pop(mod_key, None)

    rubrics = [
        ("R1 — Reference App Loader & Deployment Hygiene", r1[0], 20, r1[1]),
        ("R2 — Quality Flywheel & Online Eval Alerts", r2[0], 20, r2[1]),
        ("R3 — Observability, Privacy & agent_events SQL", r3[0], 20, r3[1]),
        ("R4 — FinOps Attribution & Ledger Teardown Round-Trip", r4[0], 20, r4[1]),
        ("R5 — Ops Console Live TestClient Probe (127.0.0.1:8087)", r5[0], 20, r5[1]),
    ]
    total = sum(score for _, score, _, _ in rubrics)
    return {
        "target": str(target_path),
        "offline": offline,
        "total_score": total,
        "max_score": 100,
        "status": "PASS" if total == 100 else "FAIL",
        "rubrics": rubrics,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="100-point hardened grader for Stage 4 Capstone l05_5.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Run grading deterministically offline without live GCP credentials.",
    )
    parser.add_argument(
        "--target",
        default="solution.py",
        help="Path or shorthand ('solution', 'exercise') to grade (default: solution.py).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="emit_json",
        help="Print machine-readable JSON grade report.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    target_path = _resolve_target_path(args.target)
    if not target_path.is_file():
        print(f"[ERROR] Target file does not exist: {target_path}", file=sys.stderr)
        return 2

    offline = bool(args.offline or is_offline_mode())
    try:
        report = grade_target(target_path, offline=offline)
    except AdkPreflightError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        if exc.hint:
            print(exc.hint, file=sys.stderr)
        return exc.exit_code

    if args.emit_json:
        print(json.dumps(report, indent=2))
    else:
        print(f"\n=== Stage 4 Capstone Grade Report ({target_path.name}) ===")
        for name, score, max_pts, detail in report["rubrics"]:
            print(f"  {name:<58} {score:>2}/{max_pts}  {detail}")
        print(f"\nTOTAL SCORE: {report['total_score']}/{report['max_score']} ({report['status']})")
    return 0 if report["total_score"] == 100 else 1


if __name__ == "__main__":
    raise SystemExit(main())
