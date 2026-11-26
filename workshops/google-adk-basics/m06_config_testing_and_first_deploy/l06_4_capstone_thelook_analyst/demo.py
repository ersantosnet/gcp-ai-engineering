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
"""Capstone Stage 1 (`l06_4`) 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.artifacts import GcsArtifactService, InMemoryArtifactService
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import load_artifacts
from google.genai import types

from adk_lab.config import AdkLabConfig, is_placeholder_project
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.ledger import record_resource
from adk_lab.sanitizer import sanitize_text

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l06_4_capstone_thelook_analyst"
USER_ID = "analyst_elena"
OWNER_TAG = "basics:l06_4"
BRIEF_FILENAME = "thelook_executive_brief.txt"
ENGINE_NAME_RE = re.compile(r"projects/[^/\s]+/locations/[^/\s]+/reasoningEngines/\d+")


def resolve_deploy_region(cfg: AdkLabConfig) -> str:
    """Resolve regional Agent Runtime deployment target (`cfg.resource_region` when inference uses `global`)."""
    return os.getenv("GOOGLE_CLOUD_REGION", "").strip().lower() or cfg.resource_region


def build_capstone_deploy_command(cfg: AdkLabConfig, lesson_dir: Path = LESSON_DIR) -> list[str]:
    """Return canonical ADK 2.15 deploy CLI command for Capstone Stage 1."""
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
        "thelook-capstone-stage1",
        "--python_version",
        "3.12",
        "--otel_to_cloud",
        "--agent_engine_config_file",
        str(lesson_dir / ".agent_engine_config.json"),
        str(lesson_dir),
    ]


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return live capstone `App`, or an offline `App` backed by `FakeBigQueryClient`."""
    if not offline:
        return lesson_agent.app

    fake_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")

    def execute_sql(query: str) -> dict[str, Any]:
        """Execute read-only SQL against FakeBigQueryClient under 100 MB cap."""
        rows = fake_bq.query(query, maximum_bytes_billed=100_000_000)
        return {"mode": "[offline]", "rows": rows}

    offline_agent = lesson_agent.root_agent.model_copy(
        update={"tools": [lesson_agent.record_analyst_focus, execute_sql, load_artifacts]}
    )
    return App(
        name=APP_NAME,
        root_agent=offline_agent,
        plugins=[SaveFilesAsArtifactsPlugin()],
    )


async def run_capstone_lifecycle(
    target: App,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Capstone Stage 1 with BigQuery, scoped state, GCS artifacts, and optional live deploy."""
    brief_bytes = (LESSON_DIR / BRIEF_FILENAME).read_bytes()
    session_service = InMemorySessionService()

    if offline:
        artifact_service: Any = InMemoryArtifactService()
    else:
        raw_bucket = os.getenv("ADK_ARTIFACTS_BUCKET", "").strip().removeprefix("gs://").strip("/")
        bucket = (
            f"{cfg.project_id}-adk-basics"
            if not raw_bucket
            or is_placeholder_project(raw_bucket)
            or raw_bucket.lower().startswith(("my-project-id-", "your-project-id-"))
            else raw_bucket
        )
        artifact_service = GcsArtifactService(bucket_name=bucket)
        record_resource(
            "gcs_prefix",
            f"gs://{bucket}/{target.name}/",
            owner_tag=OWNER_TAG,
            workshop="google-adk-basics",
            metadata={"project_id": cfg.project_id},
        )

    runner = Runner(
        app=target,
        session_service=session_service,
        artifact_service=artifact_service,
    )
    await session_service.create_session(app_name=target.name, user_id=USER_ID, session_id="capstone_s1")
    await artifact_service.save_artifact(
        app_name=target.name,
        user_id=USER_ID,
        session_id="capstone_s1",
        filename=BRIEF_FILENAME,
        artifact=types.Part.from_bytes(data=brief_bytes, mime_type="text/plain"),
    )

    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id=USER_ID,
            session_id="capstone_s1",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    s1_fresh = await session_service.get_session(
        app_name=target.name,
        user_id=USER_ID,
        session_id="capstone_s1",
    )
    assert s1_fresh is not None
    assert "temp:last_focus_turn" not in s1_fresh.state

    s2 = await session_service.create_session(app_name=target.name, user_id=USER_ID, session_id="capstone_s2")
    if offline:
        assert s2.state.get("user:favorite_category") == "Outerwear & Coats"
        assert s2.state.get("app:scenario_stage") == "stage_1_basics"
        print(f"[offline] Cross-session state verified in Session 2: {dict(s2.state)}")
    else:
        cmd = build_capstone_deploy_command(cfg, LESSON_DIR)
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
        engine_name = match.group(0)
        record_resource(
            "agent_runtime_engine",
            engine_name,
            owner_tag=OWNER_TAG,
            workshop="google-adk-basics",
            metadata={"project_id": cfg.project_id, "location": region},
        )
        print(
            f"[live] Deployed capstone engine recorded in ledger: "
            f"{sanitize_text(engine_name, project_id=cfg.project_id, mode='mask')}"
        )

    keys = await artifact_service.list_artifact_keys(
        app_name=target.name,
        user_id=USER_ID,
        session_id="capstone_s1",
    )
    return {
        "events": events,
        "state": dict(s1_fresh.state),
        "extra": {"session_2_state": dict(s2.state), "artifact_keys": keys},
    }


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify WriteMode.BLOCKED rejects DROP TABLE and byte cap rejects CROSS JOIN."""
    if offline:
        fake_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        write_blocked = False
        bytes_capped = False
        try:
            fake_bq.query("DROP TABLE orders", maximum_bytes_billed=100_000_000)
        except PermissionError:
            write_blocked = True
        try:
            fake_bq.query(
                "SELECT * FROM order_items CROSS JOIN products",
                maximum_bytes_billed=100_000_000,
            )
        except ValueError:
            bytes_capped = True
        assert write_blocked and bytes_capped
        return (
            "Confirmed Capstone Stage 1 guardrails: WriteMode.BLOCKED rejected `DROP TABLE` "
            "(PermissionError) and `maximum_bytes_billed=100_000_000` rejected `CROSS JOIN` (ValueError)."
        )
    return (
        f"Confirmed live BigQueryToolConfig enforces write_mode={lesson_agent.BQ_TOOL_CONFIG.write_mode} "
        f"and maximum_bytes_billed={lesson_agent.BQ_TOOL_CONFIG.maximum_bytes_billed:,} bytes."
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Record Outerwear & Coats with metric revenue_usd, query top TheLook category revenue, "
            "and cross-check against `thelook_executive_brief.txt`."
        ],
        owner_tag=OWNER_TAG,
        runner_fn=run_capstone_lifecycle,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com", "storage.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
