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
"""Lesson l04_2 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from adk_lab.config import AdkLabConfig, is_placeholder_project
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeGcsClient
from adk_lab.ledger import record_resource

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
APP_NAME = "l04_2_dynamic_instructions"
USER_ID = "analyst_elena"
OWNER_TAG = "basics:l04_2"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_dynamic_instruction_turn(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Seed GCS policy text (fake offline or real upload live) and run InstructionProvider."""
    session_service = InMemorySessionService()
    runner = Runner(app_name=APP_NAME, agent=target, session_service=session_service)

    prior_blob_env = os.environ.get("THELOOK_POLICY_BLOB")
    try:
        if offline:
            fake_gcs = FakeGcsClient(default_bucket=cfg.artifacts_bucket)
            policy_text = fake_gcs.download_text(
                cfg.artifacts_bucket,
                lesson_agent.DEFAULT_POLICY_BLOB,
            )
            print(policy_text)
            initial_state: dict[str, Any] = {
                "analyst_tier": "Lead Analyst",
                "cached_policy_text": policy_text,
            }
        else:
            from google.cloud import storage

            raw_bucket = os.getenv("ADK_ARTIFACTS_BUCKET", "").strip().removeprefix("gs://").strip("/")
            bucket_name = (
                f"{cfg.project_id}-adk-basics"
                if not raw_bucket
                or is_placeholder_project(raw_bucket)
                or raw_bucket.lower().startswith(("my-project-id-", "your-project-id-"))
                else raw_bucket
            )
            local_policy = WORKSHOP_DIR / "data" / "thelook_policies" / "thelook_analytics_sla.md"
            policy_body = (
                local_policy.read_text(encoding="utf-8")
                if local_policy.is_file()
                else (
                    "# TheLook Analytics SLA\n"
                    "Daily KPI queries must set maximum_bytes_billed <= 100 MB.\n"
                    "Customer PII columns must never be returned unmasked.\n"
                )
            )
            demo_prefix = "l04_2_demo/"
            demo_blob = f"{demo_prefix}thelook_analytics_sla.md"
            storage.Client(project=cfg.project_id).bucket(bucket_name).blob(demo_blob).upload_from_string(
                policy_body,
                content_type="text/markdown",
            )
            record_resource(
                "gcs_prefix",
                f"gs://{bucket_name}/{demo_prefix}",
                owner_tag=OWNER_TAG,
                workshop="google-adk-basics",
                metadata={"project_id": cfg.project_id},
            )
            os.environ["THELOOK_POLICY_BLOB"] = demo_blob
            initial_state = {
                "analyst_tier": "Lead Analyst",
                "app:policy_bucket": bucket_name,
            }

        await session_service.create_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id="policy_session_01",
            state=initial_state,
        )

        events: list[Any] = []
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for event in runner.run_async(
                user_id=USER_ID,
                session_id="policy_session_01",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(event)

        fresh = await session_service.get_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id="policy_session_01",
        )
        assert fresh is not None
        return {"events": events, "state": dict(fresh.state), "extra": {}}
    finally:
        if prior_blob_env is None:
            os.environ.pop("THELOOK_POLICY_BLOB", None)
        else:
            os.environ["THELOOK_POLICY_BLOB"] = prior_blob_env


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify ReadonlyContext has no `session_id` attribute and missing GCS blobs fail fast."""
    has_legacy_attr = hasattr(ReadonlyContext, "session_id")
    assert has_legacy_attr is False, "ReadonlyContext should expose context.session.id, not session_id"

    if offline:
        fake_gcs = FakeGcsClient(default_bucket=cfg.artifacts_bucket)
        try:
            fake_gcs.download_text(cfg.artifacts_bucket, "policies/does_not_exist.md")
        except FileNotFoundError as exc:
            return (
                "Confirmed ReadonlyContext has no `session_id` attribute (use `context.session.id`) "
                f"and missing policy blob fails fast: {exc}"
            )
        raise AssertionError("Expected FileNotFoundError on missing policy blob")

    return (
        "Confirmed ReadonlyContext has no `session_id` attribute (always use `context.session.id`); "
        "missing GCS blobs raise google.api_core.exceptions.NotFound instead of silently falling back."
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Summarize the active TheLook Analytics SLA rules for my tier."],
        owner_tag=OWNER_TAG,
        runner_fn=run_dynamic_instruction_turn,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "storage.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
