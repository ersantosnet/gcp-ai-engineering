# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for Stage 2 Capstone l06_1_daily_kpi_workflow."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.events import collect_tool_responses
from adk_lab.fakes import (
    FakeBigQueryClient,
    FakeDlpClient,
    FakeKnowledgeCatalogClient,
    format_offline_lines,
)
from adk_lab.sanitizer import sanitize_dict

if __package__:
    from .agent import (
        PUBLISHED_BRIEFS,
        app,
        configure_clients,
        guard_before_tool,
    )
else:
    from agent import (
        PUBLISHED_BRIEFS,
        app,
        configure_clients,
        guard_before_tool,
    )

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l06_1_daily_kpi_workflow"
CAPTURED_LOGS: list[dict[str, Any]] = []


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Wire offline fakes or live Google Cloud clients and return resumable capstone `app`."""
    cfg.apply_warning_free_env()
    CAPTURED_LOGS.clear()
    PUBLISHED_BRIEFS.clear()
    if offline:
        def _offline_sink(payload: dict[str, Any]) -> None:
            safe = sanitize_dict(payload, project_id=cfg.project_id, mode="mask")
            CAPTURED_LOGS.append(safe)
            print(format_offline_lines(f"Capstone Cloud Logging: {json.dumps(safe, sort_keys=True)}"))

        configure_clients(
            bq_client=FakeBigQueryClient(project=cfg.project_id),
            dlp_client=FakeDlpClient(project=cfg.project_id),
            catalog_client=FakeKnowledgeCatalogClient(project=cfg.project_id),
            log_sink=_offline_sink,
        )
    else:
        configure_clients(bq_client=None, dlp_client=None, catalog_client=None, log_sink=None)
    return app


def _find_confirmation(events: Sequence[Any]) -> tuple[str | None, str | None]:
    for ev in events:
        content = getattr(ev, "content", None)
        for part in getattr(content, "parts", None) or ():
            fc = getattr(part, "function_call", None)
            if fc is not None and getattr(fc, "name", "") == "adk_request_confirmation":
                return str(fc.id), str(getattr(ev, "invocation_id", ""))
    return None, None


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute Turn 1 (Catalog block + BQ + DLP + HITL pause) and Turn 2 (approval resume)."""
    runner = InMemoryRunner(app=target)
    await runner.session_service.create_session(
        app_name=target.name, user_id="exec_01", session_id="capstone_01"
    )
    all_events: list[Any] = []
    ev1 = [
        ev
        async for ev in runner.run_async(
            user_id="exec_01",
            session_id="capstone_01",
            new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])]),
            run_config=run_config,
        )
    ]
    all_events.extend(ev1)

    cid, inv = _find_confirmation(ev1)
    resumed_ok = False
    if cid and inv:
        if len(PUBLISHED_BRIEFS) != 0:
            raise AssertionError("publish_daily_kpi_brief executed BEFORE human confirmation!")
        resume_msg = types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=cid,
                        name="adk_request_confirmation",
                        response={"confirmed": True},
                    )
                )
            ],
        )
        ev2 = [
            ev
            async for ev in runner.run_async(
                user_id="exec_01",
                session_id="capstone_01",
                invocation_id=inv,
                new_message=resume_msg,
                run_config=run_config,
            )
        ]
        all_events.extend(ev2)
        resumed_ok = len(PUBLISHED_BRIEFS) > 0

    session = await runner.session_service.get_session(
        app_name=target.name, user_id="exec_01", session_id="capstone_01"
    )
    state = dict(getattr(session, "state", None) or {})
    blocked = sorted(
        {
            str(r["name"])
            for r in collect_tool_responses(all_events)
            if isinstance(r.get("response"), dict) and r["response"].get("blocked")
        }
    )
    return {
        "events": all_events,
        "state": state,
        "extra": {
            "catalog_blocked": bool(state.get("catalog_blocked", False)),
            "dlp_masked": bool(state.get("dlp_masked", False)),
            "confirmation_requested": bool(cid),
            "confirmation_resumed": resumed_ok,
            "tools_blocked": blocked,
        },
    }


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: verify SQL DROP TABLE injection is blocked with 0 BigQuery calls."""
    ctx = SimpleNamespace(state={})
    tool_stub = SimpleNamespace(name="run_governed_kpi_query")
    verdict = guard_before_tool(
        tool_stub,
        {
            "table_fqn": "adk_workshop.thelook_orders_copy",
            "sql": "DROP TABLE adk_workshop.thelook_orders_copy",
        },
        ctx,
    )
    if not (isinstance(verdict, dict) and verdict.get("blocked") is True):
        raise AssertionError(f"Expected DROP TABLE to be blocked, got {verdict!r}")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: capstone guard_before_tool blocked DROP TABLE injection "
        f"(sql_blocked={ctx.state.get('sql_blocked')}) with 0 BigQuery calls."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Check adk_workshop.thelook_users_copy first, then query order counts by status from adk_workshop.thelook_orders_copy and publish today's Daily KPI Brief."
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=(
            "aiplatform.googleapis.com",
            "bigquery.googleapis.com",
            "dataplex.googleapis.com",
            "dlp.googleapis.com",
            "logging.googleapis.com",
        ),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
