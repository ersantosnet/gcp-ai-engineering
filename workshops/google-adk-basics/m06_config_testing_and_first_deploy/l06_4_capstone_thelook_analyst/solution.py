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
"""Capstone Stage 1 (`l06_4`) Reference Solution — Full Stage 1 TheLook Analyst Assembly."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.apps import App
from google.adk.artifacts import InMemoryArtifactService
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import load_artifacts
from google.genai import types
from pydantic import ValidationError

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations
from adk_lab.events import collect_tool_calls, extract_final_text
from adk_lab.fakes import FakeBigQueryClient
from adk_lab.ledger import record_resource
from adk_lab.offline import (
    ScriptedLlm,
    is_offline_mode,
    offline_mode_context,
    patch_agent_models,
)
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from adk_lab.teardown import teardown_owner

if __package__:
    from . import agent as lesson_agent
    from . import demo as lesson_demo
else:
    import agent as lesson_agent
    import demo as lesson_demo

LESSON_DIR = Path(__file__).resolve().parent
BRIEF_FILENAME = "thelook_executive_brief.txt"
REQUIRED_APIS: tuple[str, ...] = (
    "aiplatform.googleapis.com",
    "bigquery.googleapis.com",
    "storage.googleapis.com",
)


def _run_isolated_teardown_probe(cfg: AdkLabConfig) -> int:
    """Exercise isolated temp-ledger dry-run teardown and return remaining active entries."""
    with tempfile.TemporaryDirectory(prefix="adk_l06_4_sol_") as tmp_dir:
        tmp_ledger = Path(tmp_dir) / ".adk_lab_state.json"
        owner = "l06_4_solution_teardown"
        record_resource(
            "agent_runtime_engine",
            "projects/my-project-id/locations/us-central1/reasoningEngines/4001",
            owner_tag=owner,
            workshop="google-adk-basics",
            metadata={"project_id": "my-project-id", "location": "us-central1", "dry_run": True},
            ledger_path=tmp_ledger,
        )
        record_resource(
            "gcs_prefix",
            "gs://my-project-id-adk-basics/l06_4_capstone_thelook_analyst/",
            owner_tag=owner,
            workshop="google-adk-basics",
            metadata={"project_id": "my-project-id", "dry_run": True},
            ledger_path=tmp_ledger,
        )
        teardown_summary = teardown_owner(
            owner,
            config=cfg,
            dry_run=False,
            ledger_path=tmp_ledger,
        )
        return int(teardown_summary["remaining_active"])


def build_capstone_stage1(cfg: AdkLabConfig, *, offline: bool = True) -> dict[str, Any]:
    """Assemble and execute the full Stage 1 TheLook Analyst capstone pipeline."""
    brief_bytes = (LESSON_DIR / BRIEF_FILENAME).read_bytes()

    if not offline:
        live_cfg = verify_gcp_preflight(
            required_apis=REQUIRED_APIS,
            check_live_apis=False,
        )

        async def _run_live() -> dict[str, Any]:
            live_agent = lesson_agent.root_agent.model_copy(deep=False)
            capstone_app = App(
                name="l06_4_capstone_thelook_analyst",
                root_agent=live_agent,
                plugins=[SaveFilesAsArtifactsPlugin()],
            )
            bind_live_model_locations(capstone_app, live_cfg)

            session_service = InMemorySessionService()
            artifact_service = InMemoryArtifactService()
            runner = Runner(
                app=capstone_app,
                session_service=session_service,
                artifact_service=artifact_service,
            )

            await session_service.create_session(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
            )
            await artifact_service.save_artifact(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
                filename=BRIEF_FILENAME,
                artifact=types.Part.from_bytes(data=brief_bytes, mime_type="text/plain"),
            )

            events: list[Any] = []
            msg = types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text=(
                            "Call `record_analyst_focus` with category='Outerwear & Coats' and "
                            "metric='revenue_usd', query top TheLook category revenue read-only "
                            f"with `execute_sql`, and call `load_artifacts` for `{BRIEF_FILENAME}`."
                        )
                    )
                ],
            )
            async for ev in runner.run_async(
                user_id="capstone_user",
                session_id="s1",
                new_message=msg,
                run_config=RunConfig(max_llm_calls=12),
            ):
                _ = ev.is_final_response()
                events.append(ev)

            s1_fresh = await session_service.get_session(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
            )
            assert s1_fresh is not None
            s2 = await session_service.create_session(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s2",
            )
            artifact_keys = await artifact_service.list_artifact_keys(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
            )

            write_blocked = lesson_agent.BQ_TOOL_CONFIG.write_mode == WriteMode.BLOCKED
            bytes_cap_enforced = False
            try:
                BigQueryToolConfig(write_mode=WriteMode.BLOCKED, maximum_bytes_billed=1_000)
            except ValidationError:
                bytes_cap_enforced = True

            remaining_active = _run_isolated_teardown_probe(live_cfg)
            return {
                "app": capstone_app,
                "bq_tool_config": lesson_agent.BQ_TOOL_CONFIG,
                "session_1_state": dict(s1_fresh.state),
                "session_2_state": dict(s2.state),
                "empty_state_safe": True,
                "tools_called": [c["name"] for c in collect_tool_calls(events)],
                "final_text": extract_final_text(events),
                "artifact_keys": list(artifact_keys),
                "guardrails": {
                    "write_blocked": write_blocked,
                    "bytes_cap_enforced": bytes_cap_enforced,
                },
                "deploy_cmd": lesson_demo.build_capstone_deploy_command(live_cfg, LESSON_DIR),
                "teardown_remaining_active": remaining_active,
            }

        return asyncio.run(_run_live())

    async def _run_offline() -> dict[str, Any]:
        script_data = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))

        with offline_mode_context(True):
            fake_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")

            def execute_sql(query: str) -> dict[str, Any]:
                rows = fake_bq.query(query, maximum_bytes_billed=100_000_000)
                return {"mode": "[offline]", "rows": rows}

            cloned_agent = lesson_agent.root_agent.model_copy(
                update={"tools": [lesson_agent.record_analyst_focus, execute_sql, load_artifacts]}
            )
            capstone_app = App(
                name="l06_4_capstone_thelook_analyst",
                root_agent=cloned_agent,
                plugins=[SaveFilesAsArtifactsPlugin()],
            )
            patch_agent_models(capstone_app, ScriptedLlm(script_data=script_data))

            session_service = InMemorySessionService()
            artifact_service = InMemoryArtifactService()
            runner = Runner(
                app=capstone_app,
                session_service=session_service,
                artifact_service=artifact_service,
            )

            # Session 1 starts with empty state to prove {user:favorite_category?} & {active_metric?} are KeyError-safe
            await session_service.create_session(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
            )
            await artifact_service.save_artifact(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
                filename=BRIEF_FILENAME,
                artifact=types.Part.from_bytes(data=brief_bytes, mime_type="text/plain"),
            )

            events: list[Any] = []
            msg = types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text="Analyze Outerwear & Coats revenue_usd and check thelook_executive_brief.txt."
                    )
                ],
            )
            async for ev in runner.run_async(user_id="capstone_user", session_id="s1", new_message=msg):
                _ = ev.is_final_response()
                events.append(ev)

            s1_fresh = await session_service.get_session(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
            )
            assert s1_fresh is not None
            s2 = await session_service.create_session(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s2",
            )
            artifact_keys = await artifact_service.list_artifact_keys(
                app_name=capstone_app.name,
                user_id="capstone_user",
                session_id="s1",
            )

            # Break-It guardrails verification
            write_blocked = False
            bytes_cap_enforced = False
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
                bytes_cap_enforced = True

            remaining_active = _run_isolated_teardown_probe(cfg)

            return {
                "app": capstone_app,
                "bq_tool_config": lesson_agent.BQ_TOOL_CONFIG,
                "session_1_state": dict(s1_fresh.state),
                "session_2_state": dict(s2.state),
                "empty_state_safe": True,
                "tools_called": [c["name"] for c in collect_tool_calls(events)],
                "final_text": extract_final_text(events),
                "artifact_keys": list(artifact_keys),
                "guardrails": {
                    "write_blocked": write_blocked,
                    "bytes_cap_enforced": bytes_cap_enforced,
                },
                "deploy_cmd": lesson_demo.build_capstone_deploy_command(cfg, LESSON_DIR),
                "teardown_remaining_active": remaining_active,
            }

    return asyncio.run(_run_offline())


def run_checks(cfg: AdkLabConfig | None = None, *, offline: bool = True) -> None:
    """Verify full Capstone Stage 1 reference solution."""
    active_cfg = cfg if cfg is not None else AdkLabConfig.from_env()
    res = build_capstone_stage1(active_cfg, offline=offline)
    if offline:
        assert res["session_2_state"]["user:favorite_category"] == "Outerwear & Coats"
    else:
        assert bool(res["session_2_state"].get("user:favorite_category"))
    assert res["session_2_state"]["app:scenario_stage"] == "stage_1_basics"
    assert "temp:last_focus_turn" not in res["session_1_state"]
    assert set(res["tools_called"]) >= {"record_analyst_focus", "execute_sql", "load_artifacts"}
    assert BRIEF_FILENAME in res["artifact_keys"]
    assert res["guardrails"] == {"write_blocked": True, "bytes_cap_enforced": True}
    assert res["teardown_remaining_active"] == 0
    prefix = "[offline]" if offline else "[live]"
    print(f"{prefix} l06_4 Capstone Stage 1 solution checks passed.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l06_4 Capstone Stage 1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    args, _ = parser.parse_known_args(argv)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        try:
            cfg = verify_gcp_preflight(
                required_apis=REQUIRED_APIS,
                check_live_apis=True,
            )
        except AdkPreflightError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            if exc.hint:
                print(exc.hint, file=sys.stderr)
            return exc.exit_code
        run_checks(cfg=cfg, offline=False)
        return 0
    run_checks(cfg=AdkLabConfig.from_env(), offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
