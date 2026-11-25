# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage lesson demo for l05_3_parallel_tool_calling."""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient, FakeGcsClient, format_offline_lines

if __package__:
    from .agent import configure_clients, root_agent
else:
    from agent import configure_clients, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l05_3_parallel_tool_calling"
OFFLINE_TOOL_DELAY_SEC = 0.15


def build_target(cfg: AdkLabConfig, offline: bool = False) -> Any:
    """Attach offline fakes + 0.15s per-tool delay offline, or real GCP clients live."""
    cfg.apply_warning_free_env()
    if offline:
        def _offline_monitoring(metric_type: str) -> dict[str, Any]:
            return {
                "source": "cloud_monitoring",
                "metric_type": metric_type,
                "p95_ms": 620,
                "formatted": format_offline_lines(
                    f"Cloud Monitoring {metric_type}: p95_ms=620"
                ),
            }

        configure_clients(
            bq_client=FakeBigQueryClient(project=cfg.project_id),
            gcs_client=FakeGcsClient(default_bucket=cfg.artifacts_bucket),
            mon_fn=_offline_monitoring,
            delay_sec=OFFLINE_TOOL_DELAY_SEC,
        )
    else:
        configure_clients(bq_client=None, gcs_client=None, mon_fn=None, delay_sec=0.0)
    return root_agent


async def run_turns(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run one multi-tool turn and measure ADK's concurrent tool-execution window."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="parallel_session"
    )
    events: list[Any] = []
    t_dispatch: float | None = None
    t_response: float | None = None
    async for ev in runner.run_async(
        user_id="learner_01",
        session_id="parallel_session",
        new_message=types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])]),
        run_config=run_config,
    ):
        events.append(ev)
        parts = getattr(getattr(ev, "content", None), "parts", None) or ()
        if t_dispatch is None and any(getattr(p, "function_call", None) is not None for p in parts):
            t_dispatch = time.monotonic()
        if t_dispatch is not None and t_response is None and any(
            getattr(p, "function_response", None) is not None for p in parts
        ):
            t_response = time.monotonic()

    tool_window_sec = round((t_response - t_dispatch) if (t_dispatch and t_response) else 0.0, 4)
    serial_sum = round(3 * OFFLINE_TOOL_DELAY_SEC, 4)
    if offline and (t_dispatch is None or t_response is None or tool_window_sec >= serial_sum - 0.05):
        raise AssertionError(
            f"Expected concurrent async tools (< {serial_sum - 0.05:.2f}s), got window={tool_window_sec:.3f}s"
        )
    prefix = "[offline] " if offline else "[live] "
    print(
        f"{prefix}Parallel 3-tool execution window: {tool_window_sec:.3f}s "
        f"(vs {serial_sum:.2f}s serial sum at {OFFLINE_TOOL_DELAY_SEC:.2f}s each)."
    )
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="learner_01", session_id="parallel_session"
    )
    state = dict(getattr(session, "state", None) or {})
    return {
        "events": events,
        "state": state,
        "extra": {"tool_window_sec": tool_window_sec, "serial_sum_sec": serial_sum},
    }


async def run_break_it(cfg: AdkLabConfig, offline: bool = False) -> str:
    """Stage 5 Break-It: contrast blocking time.sleep (serializes loop) vs async asyncio.to_thread."""
    def _blocking_io(label: str) -> str:
        time.sleep(0.06)
        return label

    # Blocking direct calls serialize (3 * 0.06s = 0.18s)
    t0 = time.monotonic()
    _ = [_blocking_io("bq"), _blocking_io("gcs"), _blocking_io("mon")]
    serial_sec = round(time.monotonic() - t0, 4)

    # Offloaded via asyncio.to_thread executes concurrently (~0.06s)
    t1 = time.monotonic()
    await asyncio.gather(
        asyncio.to_thread(_blocking_io, "bq"),
        asyncio.to_thread(_blocking_io, "gcs"),
        asyncio.to_thread(_blocking_io, "mon"),
    )
    parallel_sec = round(time.monotonic() - t1, 4)
    if parallel_sec >= serial_sec:
        raise AssertionError(
            f"Expected asyncio.to_thread ({parallel_sec}s) < blocking serial ({serial_sec}s)."
        )
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified: blocking sync calls took {serial_sec:.3f}s vs "
        f"asyncio.to_thread concurrent calls {parallel_sec:.3f}s."
    )


def main(argv: Sequence[str] | None = None) -> int:
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Build an operational brief for Outerwear & Coats combining BigQuery revenue, GCS analytics SLA, and Cloud Monitoring BigQuery latency."
        ],
        runner_fn=run_turns,
        break_it_fn=run_break_it,
        required_apis=(
            "aiplatform.googleapis.com",
            "bigquery.googleapis.com",
            "storage.googleapis.com",
            "monitoring.googleapis.com",
        ),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
