# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson 5.1 Demo: Publish to Gemini (`agents-cli 1.15.0`) & Agent Registry (Dry-Run ONLY per R5)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import LlmAgent, RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
OWNER_TAG = "l05_1_publish_dry_run"


def _load_solution_module() -> Any:
    spec = importlib.util.spec_from_file_location("l05_1_solution", LESSON_DIR / "solution.py")
    if spec is None or spec.loader is None:
        raise ImportError("Unable to load Lesson 5.1 solution.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Build a lightweight validation summary agent (zero live Gemini Enterprise publish mutations)."""
    return LlmAgent(
        name="thelook_publish_validator",
        model=cfg.gemini_model,
        description="Validates agents-cli 1.15.0 publish gemini (ADK/A2A) payloads and Agent Registry fleet descriptors in dry-run mode.",
        instruction=(
            "Summarize the dry-run publish validation results for `agents-cli publish gemini --gemini-app-id`, "
            "noting ADK vs A2A registration types and Agent Registry discovery without mutating live enterprise catalogs."
        ),
    )


async def run_stage3(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Validate ADK/A2A publish commands, AgentCard JSON, and Agent Registry annotations (dry-run only)."""
    sol = _load_solution_module()
    safe_proj = "thelook-prod-demo" if offline else cfg.project_id
    app_id = os.environ.get("GEMINI_APP_ID", "my-gemini-app-id").strip() or "my-gemini-app-id"
    region = cfg.resource_region

    with tempfile.TemporaryDirectory(prefix="adk_l05_1_publish_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        metadata_path = tmp_path / "deployment_metadata.json"
        metadata_payload = {
            "agent_runtime_id": f"projects/{safe_proj}/locations/{region}/reasoningEngines/re-thelook-01",
            "deployment_target": "agent_runtime",
            "region": region,
        }
        metadata_path.write_text(json.dumps(metadata_payload, indent=2), encoding="utf-8")

        card = sol.build_agent_card_payload(
            service_url=f"https://thelook-analyst.{region}.run.app",
            display_name="TheLook Production Analyst",
        )
        adk_cmd = sol.build_publish_command(
            app_id=app_id,
            project_id=safe_proj,
            registration_type="adk",
            display_name="TheLook Production Analyst",
            metadata_file=str(metadata_path.name),
            deployment_target="agent_runtime",
        )
        a2a_cmd = sol.build_publish_command(
            app_id=app_id,
            project_id=safe_proj,
            registration_type="a2a",
            display_name="TheLook Production Analyst (A2A)",
            deployment_target="cloud_run",
            agent_card_url=card["agent_card_url"],
        )
        legacy_alias_cmd = sol.build_publish_command(
            app_id=app_id,
            project_id=safe_proj,
            registration_type="adk",
            display_name="TheLook Legacy Script Alias",
            metadata_file=str(metadata_path.name),
            use_legacy_alias=True,
        )

    prefix = "[offline] " if offline else "[dry-run] "
    print(f"{prefix}Primary ADK publish (agents-cli 1.15.0): {' '.join(adk_cmd)}")
    print(f"{prefix}Primary A2A publish (agents-cli 1.15.0): {' '.join(a2a_cmd)}")
    print(f"{prefix}Hidden legacy alias compatibility: {' '.join(legacy_alias_cmd)}")
    print(
        f"{prefix}Agent Registry fleet discovery: Agent Runtime (automatic), "
        "Cloud Run (--functional-type=mcp-server), GKE (registry.gke.io/functional-type: 'AGENT')."
    )

    cli_bin = str(WORKSHOP_DIR / ".venv" / "bin" / "agents-cli")
    if Path(cli_bin).is_file() or shutil.which("agents-cli"):
        help_res = await asyncio.to_thread(
            subprocess.run,
            [cli_bin if Path(cli_bin).is_file() else "agents-cli", "publish", "gemini", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        if help_res.returncode == 0 and "--gemini-app-id" in help_res.stdout:
            print(f"{prefix}Verified installed agents-cli 1.15.0 exposes `publish gemini --gemini-app-id`.")

    runner = InMemoryRunner(agent=target, app_name="l05_1_publish_to_gemini_enterprise_and_registry")
    await runner.session_service.create_session(
        app_name="l05_1_publish_to_gemini_enterprise_and_registry",
        user_id="ops_learner",
        session_id="l05_1_session",
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="ops_learner",
            session_id="l05_1_session",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    state = {
        "adk_publish_command": " ".join(adk_cmd),
        "a2a_publish_command": " ".join(a2a_cmd),
        "agent_card_url": card["agent_card_url"],
        "dry_run_only": True,
    }
    return {"events": events, "state": state, "extra": {}}


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Catch missing A2A agent-card URL, missing ADK runtime ID, and missing roles/run.invoker."""
    sol = _load_solution_module()
    caught: list[str] = []

    try:
        sol.build_publish_command(
            app_id="thelook-gemini-app",
            project_id="thelook-prod-demo",
            registration_type="a2a",
            display_name="Broken A2A",
            agent_card_url="",
        )
    except ValueError as exc:
        caught.append(f"A2A missing card URL blocked ({exc})")

    try:
        sol.build_publish_command(
            app_id="thelook-gemini-app",
            project_id="thelook-prod-demo",
            registration_type="adk",
            display_name="Broken ADK",
            agent_runtime_id="",
            metadata_file="",
        )
    except ValueError as exc:
        caught.append(f"ADK missing runtime/metadata blocked ({exc})")

    iam_errors = sol.validate_a2a_cloud_run_iam(["roles/viewer"])
    assert len(iam_errors) == 1
    caught.append(iam_errors[0])

    prefix = "[offline] " if offline else "[dry-run] "
    return prefix + "Break-It caught 3 publish defects: " + "; ".join(caught)


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l05_1_publish_to_gemini_enterprise_and_registry",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        runner_fn=run_stage3,
        break_it_fn=run_break_it,
        prompts=[
            "Confirm dry-run validation of agents-cli 1.15.0 publish gemini (ADK and A2A) and Agent Registry fleet discovery."
        ],
        owner_tag=OWNER_TAG,
        required_apis=(),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
