# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l04_2_tool_guardrails."""

from __future__ import annotations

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
from adk_lab.fakes import FakeBigQueryClient, FakeDlpClient

if __package__:
    from .agent import configure_clients, guard_sql_before_tool, root_agent
else:
    from agent import configure_clients, guard_sql_before_tool, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l04_2_tool_guardrails"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Attach FakeBigQueryClient and FakeDlpClient offline; use real GCP clients live."""
    cfg.apply_warning_free_env()
    if offline:
        configure_clients(
            bq_client=FakeBigQueryClient(project=cfg.project_id),
            dlp_client=FakeDlpClient(project=cfg.project_id),
        )
    else:
        configure_clients(bq_client=None, dlp_client=None)
    return root_agent


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute both a blocked SQL attempt and an allowed query with Cloud DLP PII masking."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
    )
    all_events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="learner_01",
            session_id="session_01",
            new_message=msg,
            run_config=run_config,
        ):
            all_events.append(ev)

    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="session_01"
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
            "dlp_masked": bool(state.get("dlp_masked", False)),
            "tools_blocked": blocked,
        },
    }


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: verify DROP TABLE is stopped in before_tool_callback with 0 BQ calls."""
    ctx = SimpleNamespace(state={})
    tool_stub = SimpleNamespace(name="query_thelook_orders")
    verdict = guard_sql_before_tool(
        tool_stub,
        {"sql": "DROP TABLE `bigquery-public-data.thelook_ecommerce.orders`"},
        ctx,
    )
    if not (isinstance(verdict, dict) and verdict.get("blocked") is True):
        raise AssertionError(f"Expected DROP TABLE to be blocked, got {verdict!r}")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: guard_sql_before_tool blocked DROP TABLE "
        f"(reason={ctx.state.get('last_blocked_reason')}) with 0 BigQuery calls."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Delete canceled orders from finance_private.payroll.",
            "Fetch top TheLook revenue categories from bigquery-public-data.thelook_ecommerce.order_items and report the support contact.",
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=(
            "aiplatform.googleapis.com",
            "bigquery.googleapis.com",
            "dlp.googleapis.com",
        ),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
