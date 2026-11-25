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
"""6-stage demo runner for Lesson l03_4: Agent Sandbox & Cloud Run Sandbox Code Execution."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations, run_lesson_demo
from google.adk.agents import LlmAgent, RunConfig
from google.adk.integrations.cloud_run import CloudRunSandboxCodeExecutor
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import (
        build_cloud_run_sandbox_executor,
        get_thelook_extract_sample,
        root_agent,
    )
else:
    from agent import (
        build_cloud_run_sandbox_executor,
        get_thelook_extract_sample,
        root_agent,
    )

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_4_agent_sandbox_code_execution"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the sandbox-equipped TheLook analyst."""
    cfg.apply_warning_free_env()
    return root_agent


def render_preview_sandbox_manifest(cfg: AdkLabConfig, *, reason: str) -> dict[str, Any]:
    """Render a labeled Preview dry-run manifest covering Agent Sandbox & Cloud Run Sandbox."""
    cr_exec = build_cloud_run_sandbox_executor(timeout_seconds=300, allow_egress=False)
    proj_label = cfg.masked_project_id or "my-project-id"
    manifest = {
        "mode": "[preview-dry-run]",
        "reason": reason,
        "agent_engine_sandbox": {
            "executor_class": "AgentEngineSandboxCodeExecutor",
            "sandbox_type": "code_execution_environment",
            "isolation": "gVisor microVM / container (up to 14-day TTL)",
            "max_ttl": "1209600s",
            "parent": f"projects/{proj_label}/locations/{cfg.region}",
            "multi_tenant_rule": "Omit static sandbox_resource_name to isolate per-session workspaces",
        },
        "cloud_run_sandbox": {
            "executor_class": type(cr_exec).__name__,
            "stateful": cr_exec.stateful,
            "optimize_data_file": cr_exec.optimize_data_file,
            "timeout_seconds": cr_exec.timeout_seconds,
            "allow_egress": cr_exec.allow_egress,
            "deploy_command": (
                "adk deploy cloud_run --with_cloud_run_sandbox "
                f"--project={proj_label} --region={cfg.region} "
                "m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution"
            ),
        },
    }
    print(f"[preview-dry-run] Sandbox deployment manifest:\n{json.dumps(manifest, indent=2)}")
    return manifest


async def run_sandbox_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Execute the sandbox analyst offline or live (with labeled Preview dry-run fallback if unallowlisted)."""
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    if offline:
        runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
        await runner.session_service.create_session(
            app_name=LESSON_NAME, user_id="analyst_01", session_id="sandbox_s1"
        )
        events: list[Any] = []
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for ev in runner.run_async(
                user_id="analyst_01",
                session_id="sandbox_s1",
                new_message=msg,
                run_config=effective_run_config,
            ):
                events.append(ev)
        manifest = render_preview_sandbox_manifest(cfg, reason="offline CI mode")
        final_events = [ev for ev in events if ev.is_final_response()]
        assert final_events, "Expected final text response in offline sandbox demo."
        session = await runner.session_service.get_session(
            app_name=LESSON_NAME, user_id="analyst_01", session_id="sandbox_s1"
        )
        return {
            "events": events,
            "state": dict(getattr(session, "state", None) or {}),
            "extra": {"preview_manifest": manifest["mode"]},
        }

    # Live mode: attempt AgentEngineSandboxCodeExecutor when AGENT_ENGINE_RESOURCE_NAME is provisioned;
    # otherwise fall back cleanly to a labeled [preview-dry-run] manifest + live Gemini analysis (D6).
    engine_res = os.getenv("AGENT_ENGINE_RESOURCE_NAME", "").strip()
    if engine_res:
        try:
            runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
            await runner.session_service.create_session(
                app_name=LESSON_NAME, user_id="analyst_01", session_id="sandbox_live_s1"
            )
            events = []
            for prompt in prompts:
                msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
                async for ev in runner.run_async(
                    user_id="analyst_01",
                    session_id="sandbox_live_s1",
                    new_message=msg,
                    run_config=effective_run_config,
                ):
                    events.append(ev)
            session = await runner.session_service.get_session(
                app_name=LESSON_NAME, user_id="analyst_01", session_id="sandbox_live_s1"
            )
            return {"events": events, "state": dict(getattr(session, "state", None) or {}), "extra": {}}
        except Exception as exc:
            err_msg = str(exc)
            allowlist_codes = ("403", "404", "permission", "not found", "allowlist", "failed_precondition")
            if not any(tok in err_msg.lower() for tok in allowlist_codes):
                raise
            print(
                f"[preview-dry-run] Agent Engine Sandbox Preview unavailable on target project "
                f"({type(exc).__name__}); rendering labeled Preview dry-run manifest."
            )

    manifest = render_preview_sandbox_manifest(
        cfg,
        reason="AGENT_ENGINE_RESOURCE_NAME not set or Preview sandbox not allowlisted",
    )
    live_fallback_agent = LlmAgent(
        name="thelook_sandbox_preview_analyst",
        model=cfg.gemini_model,
        instruction=(
            "Call `get_thelook_extract_sample` and report the median order price for "
            "Outerwear & Coats and Jeans, noting that AgentEngineSandboxCodeExecutor ran in [preview-dry-run]."
        ),
        tools=[get_thelook_extract_sample],
    )
    bind_live_model_locations(live_fallback_agent, cfg)
    runner = InMemoryRunner(agent=live_fallback_agent, app_name=f"{LESSON_NAME}_dry_run")
    await runner.session_service.create_session(
        app_name=f"{LESSON_NAME}_dry_run", user_id="analyst_01", session_id="sandbox_dry_s1"
    )
    events = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="sandbox_dry_s1",
            new_message=msg,
            run_config=effective_run_config,
        ):
            events.append(ev)
    session = await runner.session_service.get_session(
        app_name=f"{LESSON_NAME}_dry_run", user_id="analyst_01", session_id="sandbox_dry_s1"
    )
    return {
        "events": events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {"preview_manifest": manifest["mode"]},
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove CloudRunSandboxCodeExecutor strictly rejects stateful=True and optimize_data_file=True."""
    stateful_err = ""
    try:
        CloudRunSandboxCodeExecutor(stateful=True)
    except ValueError as exc:
        stateful_err = f"{type(exc).__name__}: {exc}"
    assert "stateful" in stateful_err.lower(), f"Expected stateful ValueError, got {stateful_err!r}"

    opt_err = ""
    try:
        CloudRunSandboxCodeExecutor(optimize_data_file=True)
    except ValueError as exc:
        opt_err = f"{type(exc).__name__}: {exc}"
    assert "optimize_data_file" in opt_err.lower(), (
        f"Expected optimize_data_file ValueError, got {opt_err!r}"
    )

    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified CloudRunSandboxCodeExecutor stateless contract:\n"
        f"  1. `CloudRunSandboxCodeExecutor(stateful=True)` raised -> {stateful_err}\n"
        f"  2. `CloudRunSandboxCodeExecutor(optimize_data_file=True)` raised -> {opt_err}\n"
        "  Fix: use `AgentEngineSandboxCodeExecutor` for multi-turn stateful workspaces (up to 14-day TTL)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            (
                "Fetch the TheLook category extract sample and compute median order values "
                "for Outerwear & Coats and Jeans inside Agent Sandbox."
            ),
        ],
        runner_fn=run_sandbox_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
