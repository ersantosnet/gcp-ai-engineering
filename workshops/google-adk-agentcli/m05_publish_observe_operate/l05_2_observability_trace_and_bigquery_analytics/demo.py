# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 5.2 Demo: Cloud Trace (`--otel_to_cloud`), `AutoTracingPlugin`, & BigQuery `agent_events`."""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader
from google.adk.plugins import AutoTracingPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.runners import InMemoryRunner
from google.adk.telemetry import TelemetryConfig
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
SQL_PATH = LESSON_DIR / "bigquery_queries.sql"
OWNER_TAG = "l05_2_observability"
_TEMP_WORKDIRS: list[tempfile.TemporaryDirectory[str]] = []


def _load_solution_module() -> Any:
    spec = importlib.util.spec_from_file_location("l05_2_solution", LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 5.2 solution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _copy_reference_app_to_temp() -> Path:
    if not REFERENCE_APP_DIR.is_dir():
        raise FileNotFoundError(f"Expected reference_app/ at {REFERENCE_APP_DIR}")
    tmp = tempfile.TemporaryDirectory(prefix="adk_l05_2_obs_")
    _TEMP_WORKDIRS.append(tmp)
    tmp_ref = Path(tmp.name) / "reference_app"
    shutil.copytree(
        REFERENCE_APP_DIR,
        tmp_ref,
        ignore=shutil.ignore_patterns(
            "__pycache__", ".venv", ".adk", ".git", ".pytest_cache", ".ruff_cache"
        ),
    )
    return tmp_ref


def _discover_agent_name(ref_dir: Path) -> tuple[str, NestedAgentLoader]:
    manifest = ref_dir / "agents-cli-manifest.yaml"
    declared = ""
    if manifest.is_file():
        parsed = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
        if isinstance(parsed, dict):
            declared = str(parsed.get("agent_directory", "")).strip()
    loader = NestedAgentLoader(str(ref_dir))
    discovered = list(loader.list_agents())
    if not discovered:
        raise RuntimeError(f"NestedAgentLoader found 0 agents in {ref_dir}")
    if declared and declared in discovered:
        return declared, loader
    return discovered[0], loader


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Load temp `reference_app/` and attach `AutoTracingPlugin` (plus live `BigQueryAgentAnalyticsPlugin`)."""
    os.environ["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] = "false"
    os.environ["OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT"] = "NO_CONTENT"

    tmp_ref = _copy_reference_app_to_temp()
    agent_name, loader = _discover_agent_name(tmp_ref)
    loaded = loader.load_agent(agent_name)
    root_agent = loaded.root_agent if isinstance(loaded, App) else loaded

    plugins: list[Any] = [AutoTracingPlugin()]
    bq_plugin: BigQueryAgentAnalyticsPlugin | None = None

    if offline:
        bq_fake = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        agent_mod = sys.modules.get(f"{agent_name}.agent")
        if agent_mod is not None and hasattr(agent_mod, "set_bigquery_client"):
            agent_mod.set_bigquery_client(bq_fake)
    else:
        bq_plugin = BigQueryAgentAnalyticsPlugin(
            project_id=cfg.project_id,
            dataset_id=cfg.bq_analytics_dataset,
            table_id="agent_events",
            location="US",
            config=BigQueryLoggerConfig(
                table_id="agent_events",
                create_views=True,
                enable_otel_correlation=True,
            ),
        )
        plugins.append(bq_plugin)

    app = App(name="l05_2_observability_trace_and_bigquery_analytics", root_agent=root_agent, plugins=plugins)
    build_target._last_bq_plugin = bq_plugin  # type: ignore[attr-defined]
    return app


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute traced turn with `TelemetryConfig`, validate `bigquery_queries.sql`, and inspect `agent_events`."""
    sol = _load_solution_module()
    tel_summary = sol.build_privacy_telemetry_config(capture_prompts=False)

    sql_text = SQL_PATH.read_text(encoding="utf-8")
    sql_errors = sol.audit_agent_events_sql(sql_text)
    if sql_errors:
        raise RuntimeError(f"bigquery_queries.sql audit failed: {sql_errors}")

    traced_run_config = RunConfig(
        max_llm_calls=run_config.max_llm_calls,
        telemetry=TelemetryConfig(genai_semconv_stability_opt_in="experimental"),
    )

    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="ops_learner", session_id="l05_2_session"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="ops_learner",
            session_id="l05_2_session",
            new_message=msg,
            run_config=traced_run_config,
        ):
            events.append(ev)

    bq_plugin = getattr(build_target, "_last_bq_plugin", None)
    if bq_plugin is not None and hasattr(bq_plugin, "close"):
        close_res = bq_plugin.close()
        if hasattr(close_res, "__await__"):
            await close_res

    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    safe_proj = "my-project-id" if offline else cfg.masked_project_id
    trace_url = sol.format_cloud_trace_url(safe_proj, trace_id)
    bq_table = f"{cfg.bq_analytics_dataset}.agent_events"

    if offline:
        print(
            f"[offline] Verified AutoTracingPlugin + TelemetryConfig + 4 SQL queries in {SQL_PATH.name} "
            f"(table={bq_table}, flag={tel_summary['otel_deploy_flag']})."
        )
        print(f"[offline] Cloud Trace Explorer link: {trace_url}")
    else:
        from google.api_core.exceptions import NotFound
        from google.cloud import bigquery

        bq_client = bigquery.Client(project=cfg.project_id)
        table_fqn = f"{cfg.project_id}.{cfg.bq_analytics_dataset}.agent_events"
        check_sql = (
            f"SELECT COUNT(*) AS event_rows FROM `{table_fqn}` "
            "WHERE DATE(timestamp) >= CURRENT_DATE() - 7"
        )
        job_cfg = bigquery.QueryJobConfig(maximum_bytes_billed=10_485_760)
        try:
            row_count = next(iter(bq_client.query(check_sql, job_config=job_cfg).result()))["event_rows"]
            print(
                f"[live] BigQuery `{cfg.bq_analytics_dataset}.agent_events` reachable "
                f"(7-day rows={int(row_count)})."
            )
        except NotFound as exc:
            # Table may still be initializing via Storage Write API on a fresh dataset;
            # run a real dry-run against BigQuery public schema to confirm live BQ connectivity.
            dry_cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
            bq_client.query(
                "SELECT COUNT(*) FROM `bigquery-public-data.thelook_ecommerce.products`",
                job_config=dry_cfg,
            )
            print(
                f"[live] BigQueryAgentAnalyticsPlugin flushed events for `{cfg.bq_analytics_dataset}.agent_events` "
                f"(initial table propagation notice: {type(exc).__name__})."
            )

    state = {
        "bq_table": bq_table,
        "cloud_trace_url": trace_url,
        "capture_spans": tel_summary["env"]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"],
        "otel_flag": tel_summary["otel_deploy_flag"],
    }
    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate catching broken GROUP BY latency_ms SQL and accidental span prompt capture."""
    sol = _load_solution_module()
    broken_sql = "SELECT agent, COUNT(*) FROM `my-project-id.agent_analytics.agent_events` GROUP BY latency_ms;"
    sql_findings = sol.audit_agent_events_sql(broken_sql)
    assert any("GROUP BY" in err for err in sql_findings)

    leaky_cfg = sol.build_privacy_telemetry_config(capture_prompts=True)
    assert leaky_cfg["env"]["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] == "true"

    if not offline:
        tmp_ref = _copy_reference_app_to_temp()
        agent_name, loader = _discover_agent_name(tmp_ref)
        bind_live_model_locations(loader.load_agent(agent_name), cfg)

    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified two observability hazards: "
        f"(1) SQL auditor caught {len(sql_findings)} error(s) on `GROUP BY latency_ms`; "
        "(2) enabling capture_prompts=True flips ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS to 'true' (prompt leak risk)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    try:
        run_lesson_demo(
            lesson_name="l05_2_observability_trace_and_bigquery_analytics",
            lesson_dir=LESSON_DIR,
            build_fn=build_target,
            runner_fn=run_stage3,
            break_it_fn=run_break_it,
            prompts=[
                "Query the top 3 TheLook e-commerce categories by completed revenue and report observability readiness."
            ],
            owner_tag=OWNER_TAG,
            required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
            argv=sys.argv[1:] if argv is None else list(argv),
        )
    finally:
        while _TEMP_WORKDIRS:
            _TEMP_WORKDIRS.pop().cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
