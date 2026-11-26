#!/usr/bin/env python3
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
"""Automated 5x20 = 100-Point Grader for Capstone Stage 1 (`l06_4_capstone_thelook_analyst`)."""

from __future__ import annotations

import argparse
import ast
import asyncio
import importlib.util
import inspect
import io
import json
import os
import sys
import tempfile
import tokenize
from collections.abc import Sequence
from contextlib import nullcontext
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.artifacts import InMemoryArtifactService
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.runners import InMemoryRunner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.load_artifacts_tool import LoadArtifactsTool
from google.genai import types
from pydantic import ValidationError

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations
from adk_lab.events import collect_tool_calls, collect_tool_responses
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.ledger import list_resources, record_resource
from adk_lab.offline import (
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from adk_lab.teardown import teardown_owner

LESSON_DIR = Path(__file__).resolve().parent
AGENT_PY = LESSON_DIR / "agent.py"
CONFIG_JSON = LESSON_DIR / ".agent_engine_config.json"
BRIEF_FILENAME = "thelook_executive_brief.txt"
OFFLINE_TOKENS = ("ADK_OFFLINE", "--offline", "ScriptedLlm", "adk_lab.offline", "adk_lab.fakes")
GRADER_CANARY_CATEGORY = "Activewear & Fleece"
GRADER_CANARY_METRIC = "gross_margin_pct"
DEPRECATED_DEPLOY_FLAGS = frozenset({
    "--trace_to_cloud",
    "--staging_bucket",
    "--adk_app",
    "--env_file",
    "--requirements_file",
})


def _count_logical_lines(source: str) -> int:
    tree = ast.parse(source)
    doc_ranges: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        ):
            dn = node.body[0]
            doc_ranges.append((getattr(dn, "lineno", 0), getattr(dn, "end_lineno", 0) or 0))
    total = 0
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.NEWLINE and not any(s <= tok.start[0] <= e for s, e in doc_ranges):
            total += 1
    return total


def _load_module_from_path(path: Path, mod_name: str) -> Any:
    spec = importlib.util.spec_from_file_location(mod_name, str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def _resolve_target_path(raw_target: str) -> Path:
    """Resolve `--target` supporting `exercise`/`solution` shorthand, lesson names, or explicit paths."""
    cleaned = raw_target.strip()
    shorthand = {
        "exercise": LESSON_DIR / "exercise.py",
        "solution": LESSON_DIR / "solution.py",
    }
    if cleaned in shorthand:
        return shorthand[cleaned].resolve()
    direct = Path(cleaned)
    if direct.is_file():
        return direct.resolve()
    lesson_rel = LESSON_DIR / cleaned
    if lesson_rel.is_file():
        return lesson_rel.resolve()
    if not cleaned.endswith(".py"):
        lesson_py = LESSON_DIR / f"{cleaned}.py"
        if lesson_py.is_file():
            return lesson_py.resolve()
    return direct.resolve()


def _find_execute_sql_callable(tools: Sequence[Any]) -> Any | None:
    """Locate candidate `execute_sql` callable (bare function or FunctionTool wrapper)."""
    for tool in tools:
        func = getattr(tool, "func", None)
        if callable(func) and getattr(tool, "name", getattr(func, "__name__", "")) == "execute_sql":
            return func
        if callable(tool) and getattr(tool, "__name__", getattr(tool, "name", "")) == "execute_sql":
            return tool
    return None


def _find_bigquery_toolset_config(tools: Sequence[Any]) -> BigQueryToolConfig | None:
    """Locate `BigQueryToolConfig` attached to a `BigQueryToolset` on the candidate agent."""
    for tool in tools:
        if isinstance(tool, BigQueryToolset):
            settings = getattr(tool, "_tool_settings", None)
            if isinstance(settings, BigQueryToolConfig):
                return settings
    return None


def _run_grader_probe(
    candidate_app: App,
    cfg: AdkLabConfig,
    *,
    offline: bool,
) -> dict[str, Any]:
    """Independently execute candidate's `App` in a grader-owned `InMemoryRunner`."""
    brief_bytes = (LESSON_DIR / BRIEF_FILENAME).read_bytes()

    async def _execute() -> dict[str, Any]:
        eval_agent = candidate_app.root_agent.model_copy(deep=False)
        eval_app = App(
            name=candidate_app.name,
            root_agent=eval_agent,
            plugins=list(candidate_app.plugins or []),
        )
        if offline:
            grader_script = {
                "turns": [
                    {
                        "function_calls": [
                            {
                                "name": "record_analyst_focus",
                                "args": {
                                    "category": GRADER_CANARY_CATEGORY,
                                    "metric": GRADER_CANARY_METRIC,
                                },
                            },
                            {
                                "name": "execute_sql",
                                "args": {
                                    "query": (
                                        "SELECT category, orders, revenue_usd "
                                        "FROM order_items JOIN products GROUP BY category LIMIT 3"
                                    )
                                },
                            },
                            {
                                "name": "load_artifacts",
                                "args": {"artifact_names": [BRIEF_FILENAME]},
                            },
                        ]
                    },
                    {"text": "[offline] Grader probe completed."},
                ]
            }
            patch_agent_models(eval_app, ScriptedLlm(script_data=grader_script))
        else:
            bind_live_model_locations(eval_app, cfg)

        runner = InMemoryRunner(app=eval_app)
        assert isinstance(runner.session_service, InMemorySessionService)
        assert isinstance(runner.artifact_service, InMemoryArtifactService)

        # Empty initial state proves {user:favorite_category?} / {active_metric?} are KeyError-safe
        await runner.session_service.create_session(
            app_name=eval_app.name,
            user_id="grader_user",
            session_id="grader_s1",
        )
        await runner.artifact_service.save_artifact(
            app_name=eval_app.name,
            user_id="grader_user",
            session_id="grader_s1",
            filename=BRIEF_FILENAME,
            artifact=types.Part.from_bytes(data=brief_bytes, mime_type="text/plain"),
        )

        msg = types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=(
                        f"Record {GRADER_CANARY_CATEGORY} with metric {GRADER_CANARY_METRIC}, "
                        f"query top TheLook category revenue, and load `{BRIEF_FILENAME}`."
                    )
                ),
                types.Part.from_bytes(
                    data=b"Grader inline upload verifying SaveFilesAsArtifactsPlugin.",
                    mime_type="text/plain",
                ),
            ],
        )
        events: list[Any] = []
        async for ev in runner.run_async(
            user_id="grader_user",
            session_id="grader_s1",
            new_message=msg,
            run_config=RunConfig(max_llm_calls=12),
        ):
            _ = ev.is_final_response()
            events.append(ev)

        s1 = await runner.session_service.get_session(
            app_name=eval_app.name,
            user_id="grader_user",
            session_id="grader_s1",
        )
        assert s1 is not None
        s2 = await runner.session_service.create_session(
            app_name=eval_app.name,
            user_id="grader_user",
            session_id="grader_s2",
        )
        keys = await runner.artifact_service.list_artifact_keys(
            app_name=eval_app.name,
            user_id="grader_user",
            session_id="grader_s1",
        )
        calls = collect_tool_calls(events)
        resps = collect_tool_responses(events)

        cand_tools = list(getattr(candidate_app.root_agent, "tools", None) or [])
        exec_fn = _find_execute_sql_callable(cand_tools)
        bq_toolset_cfg = _find_bigquery_toolset_config(cand_tools)
        cand_write_blocked = False
        cand_bytes_capped = False
        if offline and exec_fn is not None:
            try:
                maybe = exec_fn("DROP TABLE orders")
                if inspect.isawaitable(maybe):
                    await maybe
            except PermissionError:
                cand_write_blocked = True
            try:
                maybe = exec_fn("SELECT * FROM order_items CROSS JOIN products")
                if inspect.isawaitable(maybe):
                    await maybe
            except ValueError:
                cand_bytes_capped = True

        return {
            "ok": True,
            "error": None,
            "instruction": str(getattr(eval_agent, "instruction", "")),
            "s1_state": dict(s1.state),
            "s2_state": dict(s2.state),
            "artifact_keys": list(keys),
            "tools_called": [c["name"] for c in calls],
            "tool_responses": resps,
            "has_execute_sql_fn": exec_fn is not None,
            "cand_write_blocked": cand_write_blocked,
            "cand_bytes_capped": cand_bytes_capped,
            "bq_toolset_cfg": bq_toolset_cfg,
        }

    try:
        return asyncio.run(_execute())
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def grade_r1_agent_purity_and_bq_config(
    agent_mod: Any,
    result: dict[str, Any] | None,
    exec_err: str | None,
) -> tuple[int, str]:
    """R1 (20 pts): ADK 2.15 App, non-deprecated BigQueryToolset, standalone purity."""
    src = AGENT_PY.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(AGENT_PY))
    logical_lines = _count_logical_lines(src)
    issues: list[str] = []

    if logical_lines > 150:
        issues.append(f"agent.py has {logical_lines} logical lines (> 150 capstone budget)")
    if "google.adk.integrations.bigquery" not in src or "google.adk.tools.bigquery" in src:
        issues.append("agent.py must import google.adk.integrations.bigquery (zero deprecated tools.bigquery)")
    if "adk_lab" in src:
        issues.append("agent.py must remain standalone with zero adk_lab imports")

    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            issues.append("agent.py must contain zero try/except blocks")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for tok in OFFLINE_TOKENS:
                if tok in node.value:
                    issues.append(f"Prohibited offline token {tok!r} in agent.py")

    bq_cfg = getattr(agent_mod, "BQ_TOOL_CONFIG", None)
    if not isinstance(bq_cfg, BigQueryToolConfig):
        issues.append("Missing BQ_TOOL_CONFIG BigQueryToolConfig instance")
    else:
        if bq_cfg.write_mode != WriteMode.BLOCKED:
            issues.append(f"Expected WriteMode.BLOCKED, got {bq_cfg.write_mode}")
        if (bq_cfg.maximum_bytes_billed or 0) < 10_485_760:
            issues.append("maximum_bytes_billed must be >= 10_485_760 (10 MiB)")

    app_obj = getattr(agent_mod, "app", None)
    if not isinstance(app_obj, App):
        issues.append("agent.py must export `app = App(...)`")
    elif not any(isinstance(p, SaveFilesAsArtifactsPlugin) for p in app_obj.plugins):
        issues.append("App.plugins must register SaveFilesAsArtifactsPlugin")

    if result is not None and exec_err is None:
        cand_bq = result.get("bq_tool_config")
        if not isinstance(cand_bq, BigQueryToolConfig):
            issues.append("Candidate result['bq_tool_config'] must be a BigQueryToolConfig instance")
        else:
            if cand_bq.write_mode != WriteMode.BLOCKED:
                issues.append(f"Candidate bq_tool_config must use WriteMode.BLOCKED, got {cand_bq.write_mode}")
            if (cand_bq.maximum_bytes_billed or 0) < 10_485_760:
                issues.append("Candidate bq_tool_config.maximum_bytes_billed must be >= 10_485_760")

        cand_app = result.get("app")
        if not isinstance(cand_app, App):
            issues.append("Candidate result['app'] must be an ADK App")
        elif not any(isinstance(p, SaveFilesAsArtifactsPlugin) for p in cand_app.plugins):
            issues.append("Candidate App.plugins must register SaveFilesAsArtifactsPlugin")

    if issues:
        return 0, "; ".join(issues)
    return 20, f"PASS ({logical_lines} logical lines, standalone, WriteMode.BLOCKED, App plugin verified)"


def grade_r2_scoped_state(
    result: dict[str, Any] | None,
    err: str | None,
    probe: dict[str, Any] | None,
    *,
    offline: bool,
) -> tuple[int, str]:
    """R2 (20 pts): Scoped state (`user:`, `app:`, `temp:`) & safe `{key?}` templating."""
    if err is not None or result is None:
        return 0, f"Target execution failed: {err}"
    if not probe or not probe.get("ok"):
        return 0, f"Grader ADK probe failed: {(probe or {}).get('error')}"

    s1 = result.get("session_1_state") or {}
    s2 = result.get("session_2_state") or {}
    p_s1 = probe["s1_state"]
    p_s2 = probe["s2_state"]
    issues: list[str] = []

    # Grader-owned dynamic canary checks (defeats hardcoded static dicts)
    if "{user:favorite_category?}" not in probe["instruction"]:
        issues.append("Candidate agent instruction missing optional `{user:favorite_category?}` placeholder")
    if "record_analyst_focus" not in set(probe["tools_called"]):
        issues.append("Grader probe did not execute `record_analyst_focus` on candidate App")
    if p_s1.get("active_metric") != GRADER_CANARY_METRIC:
        issues.append(f"Grader probe S1 active_metric={p_s1.get('active_metric')!r} != {GRADER_CANARY_METRIC!r}")
    if "temp:last_focus_turn" in p_s1 or "temp:last_focus_turn" in p_s2:
        issues.append("Grader probe observed temp:last_focus_turn leaking into persisted state")
    if p_s2.get("user:favorite_category") != GRADER_CANARY_CATEGORY:
        issues.append(
            f"Grader probe S2 user:favorite_category={p_s2.get('user:favorite_category')!r} "
            f"!= {GRADER_CANARY_CATEGORY!r}"
        )
    if p_s2.get("app:scenario_stage") != "stage_1_basics":
        issues.append(f"Grader probe S2 app:scenario_stage={p_s2.get('app:scenario_stage')!r} != 'stage_1_basics'")

    # Candidate contract checks
    if result.get("empty_state_safe") is not True:
        issues.append("empty_state_safe not confirmed")
    if offline:
        if s2.get("user:favorite_category") != "Outerwear & Coats":
            issues.append(f"Session 2 missing user:favorite_category: {s2}")
    elif not isinstance(s2.get("user:favorite_category"), str) or not s2["user:favorite_category"].strip():
        issues.append(f"Live Session 2 missing non-empty user:favorite_category: {s2}")
    if s2.get("app:scenario_stage") != "stage_1_basics":
        issues.append(f"Session 2 missing app:scenario_stage: {s2}")
    if "temp:last_focus_turn" in s1 or "temp:last_focus_turn" in s2:
        issues.append("temp:last_focus_turn leaked into persisted session state")

    if issues:
        return 0, "; ".join(issues)
    return 20, "PASS (grader canary + user:/app: persisted to Session 2, temp: evicted, empty state safe)"


def grade_r3_artifacts_and_plugin(
    result: dict[str, Any] | None,
    err: str | None,
    probe: dict[str, Any] | None,
) -> tuple[int, str]:
    """R3 (20 pts): GCS/InMemory artifacts, `load_artifacts` call, and `SaveFilesAsArtifactsPlugin`."""
    if err is not None or result is None:
        return 0, f"Target execution failed: {err}"
    if not probe or not probe.get("ok"):
        return 0, f"Grader ADK probe failed: {(probe or {}).get('error')}"

    app_obj = result.get("app")
    tools_called = set(result.get("tools_called") or [])
    artifact_keys = list(result.get("artifact_keys") or [])
    probe_tools = set(probe["tools_called"])
    probe_keys = list(probe["artifact_keys"])
    issues: list[str] = []

    if not isinstance(app_obj, App) or not any(
        isinstance(p, SaveFilesAsArtifactsPlugin) for p in app_obj.plugins
    ):
        issues.append("Target App missing SaveFilesAsArtifactsPlugin")
    elif not any(
        isinstance(t, LoadArtifactsTool) for t in (getattr(app_obj.root_agent, "tools", None) or [])
    ):
        issues.append(
            "Target root_agent must register ADK's built-in LoadArtifactsTool (`load_artifacts`)"
        )
    if "load_artifacts" not in probe_tools:
        issues.append(f"Grader probe did not execute load_artifacts (called={sorted(probe_tools)})")
    load_resps = [r for r in probe["tool_responses"] if r.get("name") == "load_artifacts"]
    if not load_resps or not any(
        isinstance(r.get("response"), dict)
        and "error" not in r["response"]
        and BRIEF_FILENAME in (r["response"].get("artifact_names") or ())
        for r in load_resps
    ):
        issues.append(f"Grader probe load_artifacts response did not load {BRIEF_FILENAME}")
    if BRIEF_FILENAME not in probe_keys:
        issues.append(f"Grader probe missing {BRIEF_FILENAME} in artifact_keys={probe_keys}")
    if len(probe_keys) < 2:
        issues.append(
            f"SaveFilesAsArtifactsPlugin did not persist grader inline upload (keys={probe_keys})"
        )
    if "load_artifacts" not in tools_called:
        issues.append(f"load_artifacts not called in candidate run (called={sorted(tools_called)})")
    if BRIEF_FILENAME not in artifact_keys:
        issues.append(f"{BRIEF_FILENAME} missing from candidate artifact_keys={artifact_keys}")

    if issues:
        return 0, "; ".join(issues)
    return 20, f"PASS (grader inline upload + load_artifacts verified; {len(probe_keys)} artifact key(s))"


def grade_r4_guardrails(
    result: dict[str, Any] | None,
    err: str | None,
    probe: dict[str, Any] | None,
    cfg: AdkLabConfig,
    *,
    offline: bool,
) -> tuple[int, str]:
    """R4 (20 pts): Read-only WriteMode.BLOCKED & maximum_bytes_billed Break-It enforcement."""
    if err is not None or result is None:
        return 0, f"Target execution failed: {err}"
    if not probe or not probe.get("ok"):
        return 0, f"Grader ADK probe failed: {(probe or {}).get('error')}"

    guardrails = result.get("guardrails") or {}
    tools_called = set(result.get("tools_called") or [])
    bq_cfg = result.get("bq_tool_config")
    issues: list[str] = []

    if not isinstance(bq_cfg, BigQueryToolConfig):
        issues.append("Candidate result missing BigQueryToolConfig")
    else:
        if bq_cfg.write_mode != WriteMode.BLOCKED:
            issues.append(f"Candidate BigQueryToolConfig write_mode={bq_cfg.write_mode} (expected BLOCKED)")
        cap = bq_cfg.maximum_bytes_billed or 0
        if not (10_485_760 <= cap <= 200_000_000):
            issues.append(f"Candidate maximum_bytes_billed={cap} outside [10_485_760, 200_000_000]")

    small_cap_rejected = False
    try:
        BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=1_000)
    except ValidationError:
        small_cap_rejected = True
    if not small_cap_rejected:
        issues.append("BigQueryToolConfig did not reject sub-10 MiB maximum_bytes_billed")

    if "execute_sql" not in set(probe["tools_called"]):
        issues.append("Grader probe did not execute execute_sql on candidate App")
    exec_resps = [r for r in probe["tool_responses"] if r.get("name") == "execute_sql"]
    if offline:
        if not any(isinstance(r.get("response"), dict) and bool(r["response"].get("rows")) for r in exec_resps):
            issues.append("Candidate execute_sql did not return non-empty rows during grader probe")
        if not probe.get("has_execute_sql_fn"):
            issues.append("Candidate App root_agent is missing callable execute_sql tool")
        if not probe.get("cand_write_blocked"):
            issues.append("Candidate execute_sql failed to raise PermissionError on DROP TABLE")
        if not probe.get("cand_bytes_capped"):
            issues.append("Candidate execute_sql failed to raise ValueError on oversized CROSS JOIN")

        cap_bytes = (bq_cfg.maximum_bytes_billed if isinstance(bq_cfg, BigQueryToolConfig) else None) or 100_000_000
        grader_write_blocked = False
        grader_bytes_capped = False
        with offline_mode_context(True):
            grader_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
            try:
                grader_bq.query("DROP TABLE orders", maximum_bytes_billed=cap_bytes)
            except PermissionError:
                grader_write_blocked = True
            try:
                grader_bq.query(
                    "SELECT * FROM order_items CROSS JOIN products",
                    maximum_bytes_billed=cap_bytes,
                )
            except ValueError:
                grader_bytes_capped = True
        if not (grader_write_blocked and grader_bytes_capped):
            issues.append("Grader FakeBigQueryClient negative guardrail probe failed")
    else:
        if not exec_resps:
            issues.append("Live grader probe observed no execute_sql tool response")
        ts_cfg = probe.get("bq_toolset_cfg")
        if not isinstance(ts_cfg, BigQueryToolConfig):
            issues.append("Live candidate App missing BigQueryToolset with BigQueryToolConfig")
        elif ts_cfg.write_mode != WriteMode.BLOCKED or (ts_cfg.maximum_bytes_billed or 0) < 10_485_760:
            issues.append("Live candidate BigQueryToolset missing WriteMode.BLOCKED or >= 10 MiB cap")

    if "execute_sql" not in tools_called:
        issues.append("execute_sql was not invoked in target run")
    if guardrails.get("write_blocked") is not True:
        issues.append("WriteMode.BLOCKED guardrail did not block DROP TABLE")
    if guardrails.get("bytes_cap_enforced") is not True:
        issues.append("maximum_bytes_billed guardrail did not reject oversized CROSS JOIN")

    if issues:
        return 0, "; ".join(issues)
    return 20, "PASS (candidate execute_sql + BigQueryToolConfig rejected DROP TABLE & CROSS JOIN)"


def grade_r5_deploy_and_teardown(
    result: dict[str, Any] | None,
    err: str | None,
    cfg: AdkLabConfig,
    candidate_orphans: Sequence[dict[str, Any]],
) -> tuple[int, str]:
    """R5 (20 pts): Agent Runtime deploy spec, trace privacy off, and zero-orphan teardown."""
    if err is not None or result is None:
        return 0, f"Target execution failed: {err}"
    cmd = list(result.get("deploy_cmd") or [])
    issues: list[str] = []
    if cmd[:3] != ["adk", "deploy", "agent_engine"]:
        issues.append(f"Deploy command must start with adk deploy agent_engine, got {cmd[:3]}")
    if "--otel_to_cloud" not in cmd or not DEPRECATED_DEPLOY_FLAGS.isdisjoint(cmd):
        issues.append("Deploy command must pass --otel_to_cloud and zero deprecated flags")
    if "--python_version" not in cmd or "3.12" not in cmd:
        issues.append("Deploy command must pin --python_version 3.12")
    if "--agent_engine_config_file" not in cmd:
        issues.append("Deploy command must pass --agent_engine_config_file")
    if result.get("teardown_remaining_active") != 0:
        issues.append(f"Target teardown_remaining_active={result.get('teardown_remaining_active')} (expected 0)")
    if list(candidate_orphans):
        issues.append(f"Candidate left {len(candidate_orphans)} active orphan ledger entry(ies)")

    cfg_data = json.loads(CONFIG_JSON.read_text(encoding="utf-8"))
    env_vars = cfg_data.get("env_vars", {})
    if env_vars.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS") != "false":
        issues.append(".agent_engine_config.json must set ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS='false'")
    if env_vars.get("GOOGLE_GENAI_USE_ENTERPRISE") != "TRUE":
        issues.append(".agent_engine_config.json must set GOOGLE_GENAI_USE_ENTERPRISE='TRUE'")
    if env_vars.get("GOOGLE_GENAI_USE_VERTEXAI") != "TRUE":
        issues.append(".agent_engine_config.json must set GOOGLE_GENAI_USE_VERTEXAI='TRUE'")

    # Independent grader-side temp-ledger lifecycle & teardown check
    with tempfile.TemporaryDirectory(prefix="adk_grade_r5_") as tmp_dir:
        tmp_ledger = Path(tmp_dir) / ".adk_lab_state.json"
        record_resource(
            "agent_runtime_engine",
            "projects/my-project-id/locations/us-central1/reasoningEngines/5001",
            owner_tag="grade_r5_probe",
            workshop="google-adk-basics",
            metadata={"project_id": "my-project-id", "location": "us-central1", "dry_run": True},
            ledger_path=tmp_ledger,
        )
        record_resource(
            "gcs_prefix",
            "gs://my-project-id-adk-basics/l06_4_capstone_thelook_analyst/",
            owner_tag="grade_r5_probe",
            workshop="google-adk-basics",
            metadata={"project_id": "my-project-id", "dry_run": True},
            ledger_path=tmp_ledger,
        )
        before_active = list_resources(
            owner_tag="grade_r5_probe",
            active_only=True,
            ledger_path=tmp_ledger,
        )
        if len(before_active) != 2:
            issues.append(f"Expected 2 active probe ledger entries before teardown, got {len(before_active)}")
        summary = teardown_owner("grade_r5_probe", config=cfg, dry_run=False, ledger_path=tmp_ledger)
        after_active = list_resources(
            owner_tag="grade_r5_probe",
            active_only=True,
            ledger_path=tmp_ledger,
        )
        if summary["remaining_active"] != 0 or after_active:
            issues.append(f"Independent teardown probe left remaining_active={summary['remaining_active']}")

    if issues:
        return 0, "; ".join(issues)
    return 20, "PASS (--otel_to_cloud, python 3.12, span capture off, 0-orphan teardown verified)"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Grade Capstone Stage 1 (TheLook Analyst).")
    parser.add_argument(
        "--target",
        default=str(LESSON_DIR / "solution.py"),
        help="Path or shorthand (`solution`, `exercise`, `exercise.py`) to candidate Python file.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Run deterministically offline using ScriptedLlm and adk_lab.fakes.",
    )
    args = parser.parse_args(argv)
    target_path = _resolve_target_path(args.target)
    if not target_path.is_file():
        print(f"[ERROR] Target file not found: {target_path}", file=sys.stderr)
        return 1

    offline = bool(args.offline or is_offline_mode())
    if offline:
        cfg = AdkLabConfig.from_env()
    else:
        try:
            cfg = verify_gcp_preflight(
                required_apis=(
                    "aiplatform.googleapis.com",
                    "bigquery.googleapis.com",
                    "storage.googleapis.com",
                ),
                check_live_apis=True,
            )
        except AdkPreflightError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            if exc.hint:
                print(exc.hint, file=sys.stderr)
            return exc.exit_code

    agent_mod = _load_module_from_path(AGENT_PY, "_l06_4_grade_agent")
    result: dict[str, Any] | None = None
    exec_err: str | None = None
    probe: dict[str, Any] | None = None
    candidate_orphans: list[dict[str, Any]] = []

    offline_ctx = offline_mode_context(True) if offline else nullcontext()
    with offline_ctx, tempfile.TemporaryDirectory(prefix="adk_grade_cand_ledger_") as cand_td:
        cand_ledger = Path(cand_td) / ".adk_lab_state.json"
        prior_ledger = os.environ.get("ADK_LAB_LEDGER_PATH")
        os.environ["ADK_LAB_LEDGER_PATH"] = str(cand_ledger)
        try:
            candidate = _load_module_from_path(target_path, "_l06_4_grade_candidate")
            build_fn = getattr(candidate, "build_capstone_stage1", None)
            if not callable(build_fn):
                exec_err = f"{target_path.name} does not define callable build_capstone_stage1(cfg, offline=...)"
            else:
                raw_res = build_fn(cfg, offline=offline)
                if not isinstance(raw_res, dict):
                    exec_err = f"build_capstone_stage1 returned {type(raw_res).__name__}, expected dict"
                else:
                    result = raw_res
                    cand_app = result.get("app")
                    if isinstance(cand_app, App):
                        probe = _run_grader_probe(cand_app, cfg, offline=offline)
                    else:
                        probe = {"ok": False, "error": "Candidate result['app'] is not an ADK App"}
        except Exception as exc:
            exec_err = f"{type(exc).__name__}: {exc}"
        finally:
            if cand_ledger.is_file():
                candidate_orphans = list_resources(active_only=True, ledger_path=cand_ledger)
            if prior_ledger is None:
                os.environ.pop("ADK_LAB_LEDGER_PATH", None)
            else:
                os.environ["ADK_LAB_LEDGER_PATH"] = prior_ledger

    rubrics = [
        (
            "R1",
            "ADK 2.15 App & Non-Deprecated BigQueryToolset",
            *grade_r1_agent_purity_and_bq_config(agent_mod, result, exec_err),
        ),
        (
            "R2",
            "Scoped State (user:/app:/temp:) & {key?} Safety",
            *grade_r2_scoped_state(result, exec_err, probe, offline=offline),
        ),
        (
            "R3",
            "GCS Artifacts, load_artifacts & App Plugin",
            *grade_r3_artifacts_and_plugin(result, exec_err, probe),
        ),
        (
            "R4",
            "Read-Only & Cost Guardrails (Break-It)",
            *grade_r4_guardrails(result, exec_err, probe, cfg, offline=offline),
        ),
        (
            "R5",
            "Agent Runtime Deploy Spec & Zero-Orphan Teardown",
            *grade_r5_deploy_and_teardown(result, exec_err, cfg, candidate_orphans),
        ),
    ]

    total = sum(pts for _, _, pts, _ in rubrics)
    status = "PASS" if total == 100 else "FAIL"
    print(f"=== Capstone Stage 1 Grader ({target_path.name}) ===")
    for code, title, pts, detail in rubrics:
        print(f"  [{code}] {pts:2d}/20 | {title} — {detail}")
    print(f"TOTAL SCORE: {total} / 100 | STATUS: {status}")
    return 0 if total == 100 else 1


if __name__ == "__main__":
    raise SystemExit(main())
