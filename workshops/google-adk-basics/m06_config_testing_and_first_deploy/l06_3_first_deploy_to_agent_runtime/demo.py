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
"""Lesson l06_3 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.ledger import record_resource
from adk_lab.sanitizer import sanitize_text
from adk_lab.teardown import teardown_owner

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l06_3_first_deploy_to_agent_runtime"
OWNER_TAG = "basics:l06_3"
ENGINE_NAME_RE = re.compile(r"projects/[^/\s]+/locations/[^/\s]+/reasoningEngines/\d+")
DEPRECATED_DEPLOY_FLAGS = frozenset({
    "--trace_to_cloud",
    "--staging_bucket",
    "--adk_app",
    "--env_file",
    "--requirements_file",
})


def resolve_deploy_region(cfg: AdkLabConfig) -> str:
    """Resolve regional Agent Runtime deployment target (`us-central1` when inference uses `global`)."""
    explicit = os.getenv("GOOGLE_CLOUD_REGION", "").strip()
    if explicit:
        return explicit
    return "us-central1" if cfg.location.strip().lower() == "global" else cfg.location


def build_deploy_command(cfg: AdkLabConfig, lesson_dir: Path = LESSON_DIR) -> list[str]:
    """Construct the canonical ADK 2.15 `adk deploy agent_engine` CLI command."""
    project_id = cfg.project_id or "my-project-id"
    region = resolve_deploy_region(cfg)
    return [
        "adk",
        "deploy",
        "agent_engine",
        "--project",
        project_id,
        "--region",
        region,
        "--display_name",
        "thelook-basics-l06-3",
        "--python_version",
        "3.12",
        "--otel_to_cloud",
        "--agent_engine_config_file",
        str(lesson_dir / ".agent_engine_config.json"),
        str(lesson_dir),
    ]


def validate_runtime_package(cfg: AdkLabConfig) -> list[str]:
    """Validate `.agent_engine_config.json` privacy defaults and non-deprecated deploy flags."""
    config_data = json.loads((LESSON_DIR / ".agent_engine_config.json").read_text(encoding="utf-8"))
    env_vars = config_data.get("env_vars", {})
    assert env_vars.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS") == "false"
    assert env_vars.get("GOOGLE_GENAI_USE_ENTERPRISE") == "TRUE"
    assert env_vars.get("GOOGLE_GENAI_USE_VERTEXAI") == "TRUE"
    cmd = build_deploy_command(cfg, LESSON_DIR)
    assert "--otel_to_cloud" in cmd
    assert DEPRECATED_DEPLOY_FLAGS.isdisjoint(cmd)
    return cmd


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = offline
    cmd = validate_runtime_package(cfg)
    print(f"Validated deploy command flags ({len(cmd)} tokens; --otel_to_cloud enabled, 0 deprecated flags).")
    return lesson_agent.root_agent


async def run_deploy_or_offline_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run offline package+ledger verification, or deploy/query a live Agent Runtime engine."""
    if offline:
        runner = InMemoryRunner(agent=target, app_name=APP_NAME)
        await runner.session_service.create_session(app_name=APP_NAME, user_id="u1", session_id="deploy_01")
        events: list[Any] = []
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for ev in runner.run_async(
                user_id="u1",
                session_id="deploy_01",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(ev)

        with tempfile.TemporaryDirectory(prefix="adk_l06_3_ledger_") as tmp_dir:
            tmp_ledger = Path(tmp_dir) / ".adk_lab_state.json"
            record_resource(
                "agent_runtime_engine",
                "projects/my-project-id/locations/us-central1/reasoningEngines/demo-engine",
                owner_tag="l06_3_offline_check",
                workshop="google-adk-basics",
                metadata={"project_id": "my-project-id", "location": "us-central1", "dry_run": True},
                ledger_path=tmp_ledger,
            )
            summary = teardown_owner(
                "l06_3_offline_check",
                config=cfg,
                dry_run=False,
                ledger_path=tmp_ledger,
            )
            assert summary["remaining_active"] == 0
            print(f"[offline] Isolated ledger teardown verified: remaining_active={summary['remaining_active']}")

        fresh = await runner.session_service.get_session(app_name=APP_NAME, user_id="u1", session_id="deploy_01")
        return {"events": events, "state": dict(fresh.state) if fresh else {}, "extra": {}}

    # Live Agent Runtime deploy + query + ledger tracking (Stage 6 tears down unless --keep)
    cmd = validate_runtime_package(cfg)
    region = resolve_deploy_region(cfg)
    adk_bin = Path(sys.executable).parent / "adk"
    if adk_bin.is_file():
        cmd[0] = str(adk_bin)

    proc = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=600)
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    match = ENGINE_NAME_RE.search(combined)
    if not match:
        raise RuntimeError(
            "Unable to extract deployed reasoningEngine resource name from `adk deploy agent_engine` output."
        )
    resource_name = match.group(0)
    record_resource(
        "agent_runtime_engine",
        resource_name,
        owner_tag=OWNER_TAG,
        workshop="google-adk-basics",
        metadata={"project_id": cfg.project_id, "location": region},
    )
    print(f"[live] Recorded deployed engine in ledger: {sanitize_text(resource_name, project_id=cfg.project_id, mode='mask')}")

    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    authed = AuthorizedSession(creds)
    query_url = f"https://{region}-aiplatform.googleapis.com/v1beta1/{resource_name}:streamQuery"
    resp = authed.post(
        query_url,
        headers={"x-goog-user-project": cfg.project_id},
        json={
            "class_method": "async_stream_query",
            "input": {"message": prompts[0], "user_id": "learner_01"},
        },
        timeout=120,
    )
    resp.raise_for_status()
    print(f"[live] Remote streamQuery HTTP {resp.status_code}: {sanitize_text(resp.text[:300], project_id=cfg.project_id, mode='mask')}")

    # Also run a lightweight local Runner turn for consistent Stage 4 event inspection
    runner = InMemoryRunner(agent=target, app_name=APP_NAME)
    await runner.session_service.create_session(app_name=APP_NAME, user_id="u1", session_id="deploy_live_01")
    events = []
    msg = types.Content(role="user", parts=[types.Part.from_text(text=prompts[0])])
    async for ev in runner.run_async(
        user_id="u1",
        session_id="deploy_live_01",
        new_message=msg,
        run_config=run_config,
    ):
        events.append(ev)
    return {"events": events, "state": {"deployed_engine": sanitize_text(resource_name, project_id=cfg.project_id, mode="mask")}, "extra": {}}


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Reject deprecated `--trace_to_cloud` and explain `--keep` ledger retention."""
    _ = offline
    cmd = build_deploy_command(cfg, LESSON_DIR)
    assert "--trace_to_cloud" not in cmd
    assert "--otel_to_cloud" in cmd
    return (
        "Confirmed deprecated `--trace_to_cloud` is absent in favor of `--otel_to_cloud`. "
        "Passing `--keep` leaves an ACTIVE `agent_runtime_engine` ledger entry until "
        "`python infra/teardown.py --owner basics:l06_3` purges Sessions storage ($0.30/GiB-month) "
        "and deletes the Reasoning Engine."
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["What is TheLook's Stage 1 gross margin SLA target?"],
        owner_tag=OWNER_TAG,
        runner_fn=run_deploy_or_offline_demo,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "storage.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
