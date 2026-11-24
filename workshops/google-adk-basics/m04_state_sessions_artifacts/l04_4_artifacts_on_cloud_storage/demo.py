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
"""Lesson l04_4 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import os
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.artifacts import GcsArtifactService, InMemoryArtifactService
from google.adk.plugins import SaveFilesAsArtifactsPlugin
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
APP_NAME = "l04_4_artifacts_on_cloud_storage"
USER_ID = "analyst_elena"
OWNER_TAG = "basics:l04_4"
BRIEF_FILENAME = "thelook_q4_brief.txt"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.app


async def run_artifact_lifecycle(
    target: App,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Stage the Q4 brief, save an inline upload via SaveFilesAsArtifactsPlugin, and load it."""
    brief_bytes = (LESSON_DIR / BRIEF_FILENAME).read_bytes()
    session_service = InMemorySessionService()

    if offline:
        artifact_service: Any = InMemoryArtifactService()
        fake_gcs = FakeGcsClient(default_bucket=cfg.artifacts_bucket)
        upload_msg = fake_gcs.upload_text(
            cfg.artifacts_bucket,
            f"{target.name}/{BRIEF_FILENAME}",
            brief_bytes.decode("utf-8"),
        )
        print(upload_msg)
        print(fake_gcs.format_listing(cfg.artifacts_bucket, prefix=f"{target.name}/"))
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
    session_id = "artifact_session_01"
    await session_service.create_session(
        app_name=target.name,
        user_id=USER_ID,
        session_id=session_id,
    )

    version = await artifact_service.save_artifact(
        app_name=target.name,
        user_id=USER_ID,
        session_id=session_id,
        filename=BRIEF_FILENAME,
        artifact=types.Part.from_bytes(data=brief_bytes, mime_type="text/plain"),
    )
    print(f"Staged `{BRIEF_FILENAME}` at version v{version}.")

    inline_upload = types.Part.from_bytes(
        data=b"Q4 flash addendum: Outerwear holiday campaign launches Nov 15.",
        mime_type="text/plain",
    )
    events: list[Any] = []
    for idx, prompt in enumerate(prompts):
        parts = [types.Part.from_text(text=prompt)]
        if idx == 0:
            parts.append(inline_upload)
        msg = types.Content(role="user", parts=parts)
        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=msg,
            run_config=run_config,
        ):
            events.append(event)

    keys = await artifact_service.list_artifact_keys(
        app_name=target.name,
        user_id=USER_ID,
        session_id=session_id,
    )
    print(f"Listed {len(keys)} artifact key(s) in session: {keys}")
    assert BRIEF_FILENAME in keys
    assert len(keys) >= 2, "Expected SaveFilesAsArtifactsPlugin to persist inline user upload"

    fresh = await session_service.get_session(
        app_name=target.name,
        user_id=USER_ID,
        session_id=session_id,
    )
    assert fresh is not None
    return {
        "events": events,
        "state": dict(fresh.state),
        "extra": {"artifact_keys": keys},
    }


async def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify missing artifacts return None safely and App-attached plugins emit 0 warnings."""
    _ = (cfg, offline)
    svc = InMemoryArtifactService()
    missing = await svc.load_artifact(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="missing_sess",
        filename="nonexistent_brief.txt",
    )
    assert missing is None

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        test_app = App(
            name="plugin_check_app",
            root_agent=lesson_agent.root_agent,
            plugins=[SaveFilesAsArtifactsPlugin()],
        )
        _ = Runner(
            app=test_app,
            session_service=InMemorySessionService(),
            artifact_service=svc,
        )
    depr = [w for w in caught if issubclass(w.category, DeprecationWarning)]
    assert not depr, f"Unexpected DeprecationWarning: {depr}"
    return (
        "Confirmed missing artifact lookup returns None safely, and attaching "
        "SaveFilesAsArtifactsPlugin on App(plugins=[...]) emits 0 DeprecationWarnings "
        "(unlike deprecated Runner(plugins=[...]))."
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Load `thelook_q4_brief.txt` and report the Q4 gross margin target and free-shipping threshold."
        ],
        owner_tag=OWNER_TAG,
        runner_fn=run_artifact_lifecycle,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "storage.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
