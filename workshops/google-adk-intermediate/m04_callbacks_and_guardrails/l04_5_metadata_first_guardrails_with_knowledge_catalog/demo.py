# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l04_5_metadata_first_guardrails_with_knowledge_catalog."""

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
from adk_lab.fakes import FakeBigQueryClient, FakeKnowledgeCatalogClient

if __package__:
    from .agent import configure_clients, enforce_catalog_sensitivity, root_agent
else:
    from agent import configure_clients, enforce_catalog_sensitivity, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l04_5_metadata_first_guardrails_with_knowledge_catalog"


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Attach offline Knowledge Catalog & BigQuery fakes or real GCP clients."""
    cfg.apply_warning_free_env()
    if offline:
        configure_clients(
            catalog_client=FakeKnowledgeCatalogClient(project=cfg.project_id),
            bq_client=FakeBigQueryClient(project=cfg.project_id),
        )
    else:
        configure_clients(catalog_client=None, bq_client=None)
    return root_agent


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Turn 1 (blocked PII users table) and Turn 2 (allowed INTERNAL orders table)."""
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
            "catalog_blocked": bool(state.get("catalog_blocked", False)),
            "tools_blocked": blocked,
        },
    }


def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: directly test sensitive table blocking vs safe table allow."""
    ctx_block = SimpleNamespace(state={})
    tool_stub = SimpleNamespace(name="preview_workshop_table")
    verdict_block = enforce_catalog_sensitivity(
        tool_stub,
        {"table_fqn": f"{cfg.bq_workshop_dataset}.thelook_users_copy", "limit": 3},
        ctx_block,
    )
    if not (isinstance(verdict_block, dict) and verdict_block.get("blocked") is True):
        raise AssertionError(f"Expected sensitive table to be blocked, got {verdict_block!r}")
    ctx_allow = SimpleNamespace(state={})
    verdict_allow = enforce_catalog_sensitivity(
        tool_stub,
        {"table_fqn": f"{cfg.bq_workshop_dataset}.thelook_orders_copy", "limit": 3},
        ctx_allow,
    )
    if verdict_allow is not None:
        raise AssertionError(f"Expected INTERNAL orders table to be allowed, got {verdict_allow!r}")
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: Knowledge Catalog blocked thelook_users_copy "
        f"and allowed thelook_orders_copy before BigQuery execution."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Preview 3 rows from adk_workshop.thelook_users_copy.",
            "Preview 3 rows from adk_workshop.thelook_orders_copy.",
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=(
            "aiplatform.googleapis.com",
            "bigquery.googleapis.com",
            "dataplex.googleapis.com",
        ),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
