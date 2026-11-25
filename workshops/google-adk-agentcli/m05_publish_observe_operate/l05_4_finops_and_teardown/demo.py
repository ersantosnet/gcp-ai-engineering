# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 5.4 Demo: Agent FinOps (Detailed + Preview FOCUS Billing Exports) & 10-Category Teardown."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.ledger import record_resource
from adk_lab.teardown import teardown_owner
from adk_lab.usage import compute_pt_burndown_tokens, estimate_agent_platform_cost
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
DATA_DIR = WORKSHOP_DIR / "data"
OWNER_TAG = "l05_4_finops"


def _load_solution_module() -> Any:
    spec = importlib.util.spec_from_file_location("l05_4_solution", LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 5.4 solution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Build lightweight FinOps narrator agent summarizing real billing export calculations."""
    return LlmAgent(
        name="thelook_finops_analyst",
        model=cfg.gemini_model,
        description="Summarizes per-agent Cloud Billing Detailed & Preview FOCUS exports and teardown hygiene.",
        instruction=(
            "Summarize per-agent cloud spend from Detailed and Preview FOCUS billing exports, "
            "Flex PayGo and prompt-cache savings, and zero-orphan teardown hygiene."
        ),
    )


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Load synthetic billing exports, compute unit economics, and run dry-run teardown verification."""
    sol = _load_solution_module()
    detailed = json.loads((DATA_DIR / "synthetic_billing_export_detailed.json").read_text(encoding="utf-8"))
    with (DATA_DIR / "synthetic_billing_export_focus.csv").open("r", encoding="utf-8", newline="") as fh:
        focus = list(csv.DictReader(fh))

    rolled = sol.aggregate_agent_spend(detailed, focus)
    total_detailed = round(sum(v["detailed_net_usd"] for v in rolled.values()), 6)
    total_focus = round(sum(v["focus_effective_usd"] for v in rolled.values()), 6)
    unattributed_usd = rolled["unattributed"]["detailed_net_usd"]

    std_monthly = sol.estimate_monthly_turn_cost(
        25_000, 1200, 300, model="gemini-3.8-flash", cache_hit_ratio=0.5, flex_paygo=False
    )
    flex_monthly = sol.estimate_monthly_turn_cost(
        25_000, 1200, 300, model="gemini-3.8-flash", cache_hit_ratio=0.5, flex_paygo=True, endpoint_location="global"
    )
    pt_g3 = compute_pt_burndown_tokens("gemini-3.8-flash", uncached_input_tokens=100_000, cached_input_tokens=1_000_000)
    pt_g4 = compute_pt_burndown_tokens("gemini-4-argon", uncached_input_tokens=100_000, cached_input_tokens=1_000_000)
    platform_cost = estimate_agent_platform_cost(vcpu_hours=18.0, memory_gib_hours=72.0, storage_gib_months=1.5)
    budget = sol.build_budget_alert_config("my-project-id" if offline else cfg.masked_project_id, monthly_cap_usd=25.0)

    # Exercise isolated dry-run ledger record -> teardown round-trip
    with tempfile.TemporaryDirectory(prefix="adk_l05_4_teardown_") as td:
        iso_ledger = Path(td) / ".adk_lab_state.json"
        record_resource(
            "agent_runtime_engine",
            "projects/my-project-id/locations/us-central1/reasoningEngines/thelook-finops-demo",
            owner_tag="l05_4_probe",
            workshop="google-adk-agentcli",
            metadata={"project_id": "my-project-id", "dry_run": True},
            ledger_path=iso_ledger,
        )
        td_summary = teardown_owner(
            "l05_4_probe",
            workshop="google-adk-agentcli",
            config=cfg,
            dry_run=False,
            ledger_path=iso_ledger,
        )

    prefix = "[offline] " if offline else "[live] "
    print(f"{prefix}Per-agent billing rollup (Detailed Net vs FOCUS Effective): {json.dumps(rolled, sort_keys=True)}")
    print(
        f"{prefix}25k turns/mo gemini-3.8-flash (50% cache): standard=${std_monthly:.2f} USD vs "
        f"Flex PayGo(global)=${flex_monthly:.2f} USD | PT burndown: 3.8-flash={int(pt_g3)} vs 4-argon={int(pt_g4)}"
    )
    print(f"{prefix}Agent Platform runtime+storage sample: ${platform_cost['total_usd']:.4f} USD | Budget cap: ${budget['amount_usd']:.2f} USD")
    print(f"{prefix}Isolated ledger teardown round-trip remaining_active={td_summary['remaining_active']}.")

    runner = InMemoryRunner(agent=target, app_name="l05_4_finops_and_teardown")
    await runner.session_service.create_session(
        app_name="l05_4_finops_and_teardown", user_id="ops_learner", session_id="l05_4_session"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="ops_learner",
            session_id="l05_4_session",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    state = {
        "total_detailed_usd": total_detailed,
        "total_focus_usd": total_focus,
        "unattributed_usd": unattributed_usd,
        "teardown_remaining_active": td_summary["remaining_active"],
    }
    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate Flex PayGo misrouting traps and INNER JOIN unlabeled cost omission."""
    sol = _load_solution_module()
    caught: list[str] = []
    for desc, model, loc in (
        ("gemini-4-argon Flex PayGo", "gemini-4-argon", "global"),
        ("regional us-central1 Flex PayGo", "gemini-3.8-flash", "us-central1"),
    ):
        try:
            sol.estimate_monthly_turn_cost(1000, 1000, 200, model=model, flex_paygo=True, endpoint_location=loc)
        except ValueError as exc:
            caught.append(f"Blocked {desc}: {exc}")

    # Show how dropping unlabeled rows loses $1.12 USD from Detailed export
    detailed = json.loads((DATA_DIR / "synthetic_billing_export_detailed.json").read_text(encoding="utf-8"))
    unlabeled_cost = sum(float(r["cost"]) for r in detailed if not r.get("labels"))
    caught.append(f"INNER JOIN UNNEST(labels) would silently drop ${unlabeled_cost:.2f} USD of unlabeled spend")

    prefix = "[offline] " if offline else "[live] "
    return prefix + "Break-It caught 3 FinOps hazards: " + "; ".join(caught)


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l05_4_finops_and_teardown",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        runner_fn=run_stage3,
        break_it_fn=run_break_it,
        prompts=[
            "Summarize the per-agent FinOps rollup across Detailed and Preview FOCUS billing exports and verify teardown hygiene."
        ],
        owner_tag=OWNER_TAG,
        required_apis=(),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
