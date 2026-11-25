# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 5.5 Demo (Stage 4 Capstone): End-to-End Production Readiness + Ops Console (127.0.0.1:8087)."""

from __future__ import annotations

import importlib.util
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
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
REFERENCE_APP_DIR = WORKSHOP_DIR / "reference_app"
OWNER_TAG = "l05_5_capstone"
_TEMP_WORKDIRS: list[tempfile.TemporaryDirectory[str]] = []


def _load_local_module(mod_name: str, filename: str) -> Any:
    spec = importlib.util.spec_from_file_location(mod_name, LESSON_DIR / filename)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load {filename}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _copy_reference_app_to_temp() -> Path:
    if not REFERENCE_APP_DIR.is_dir():
        raise FileNotFoundError(f"Expected reference_app/ at {REFERENCE_APP_DIR}")
    tmp = tempfile.TemporaryDirectory(prefix="adk_l05_5_capstone_")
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
    """Load temp `reference_app/` via `NestedAgentLoader` for Stage 4 capstone verification."""
    tmp_ref = _copy_reference_app_to_temp()
    agent_name, loader = _discover_agent_name(tmp_ref)
    loaded = loader.load_agent(agent_name)

    if offline:
        bq_fake = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        agent_mod = sys.modules.get(f"{agent_name}.agent")
        if agent_mod is not None and hasattr(agent_mod, "set_bigquery_client"):
            agent_mod.set_bigquery_client(bq_fake)

    return loaded


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run TheLook Analyst turn, probe Ops Console (`127.0.0.1:8087`), and run Stage 4 grader."""
    sol = _load_local_module("l05_5_solution_mod", "solution.py")
    grade_mod = _load_local_module("l05_5_grade_mod", "grade.py")

    if isinstance(target, App):
        runner = InMemoryRunner(app=target)
    else:
        runner = InMemoryRunner(agent=target, app_name="l05_5_capstone_production_ops_console")

    await runner.session_service.create_session(
        app_name=runner.app_name, user_id="ops_learner", session_id="l05_5_session"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="ops_learner",
            session_id="l05_5_session",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    bundle = sol.build_production_readiness_bundle(WORKSHOP_DIR, offline=offline)
    report = grade_mod.grade_target(LESSON_DIR / "solution.py", offline=offline)
    assert report["total_score"] == 100, f"Expected 100/100 on solution.py, got {report}"

    prefix = "[offline] " if offline else "[live] "
    print(
        f"{prefix}Ops Console probe on http://{bundle['ops_console']['host']}:{bundle['ops_console']['port']} -> "
        f"all_routes_ok={bundle['ops_console']['all_routes_ok']} ({len(bundle['ops_console']['probed_routes'])} routes)"
    )
    print(
        f"{prefix}Stage 4 Capstone Grader (solution.py): {report['total_score']}/{report['max_score']} ({report['status']})"
    )

    state = {
        "capstone_score": report["total_score"],
        "console_all_routes_ok": bundle["ops_console"]["all_routes_ok"],
        "teardown_remaining_active": bundle["finops"]["teardown_remaining_active"],
        "total_detailed_usd": bundle["finops"]["total_detailed_usd"],
    }
    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Point `grade.py` at uncompleted `exercise.py` and confirm it fails (< 100)."""
    grade_mod = _load_local_module("l05_5_grade_breakit", "grade.py")
    neg_report = grade_mod.grade_target(LESSON_DIR / "exercise.py", offline=offline)
    assert neg_report["total_score"] < 100

    if not offline:
        tmp_ref = _copy_reference_app_to_temp()
        agent_name, loader = _discover_agent_name(tmp_ref)
        bind_live_model_locations(loader.load_agent(agent_name), cfg)

    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified grader rejects incomplete exercise.py: "
        f"score={neg_report['total_score']}/{neg_report['max_score']} ({neg_report['status']})."
    )


def main(argv: Sequence[str] | None = None) -> int:
    try:
        run_lesson_demo(
            lesson_name="l05_5_capstone_production_ops_console",
            lesson_dir=LESSON_DIR,
            build_fn=build_target,
            runner_fn=run_stage3,
            break_it_fn=run_break_it,
            prompts=[
                "Query the top 3 TheLook e-commerce categories by completed revenue to complete the Stage 4 Capstone readiness check."
            ],
            owner_tag=OWNER_TAG,
            required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com", "run.googleapis.com"),
            argv=sys.argv[1:] if argv is None else list(argv),
        )
    finally:
        while _TEMP_WORKDIRS:
            _TEMP_WORKDIRS.pop().cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
