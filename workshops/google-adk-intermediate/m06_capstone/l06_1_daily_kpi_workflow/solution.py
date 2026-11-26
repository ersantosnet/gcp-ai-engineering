# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Stage 2 Capstone l06_1_daily_kpi_workflow."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import bind_live_model_locations
from adk_lab.fakes import FakeBigQueryClient, FakeDlpClient, FakeKnowledgeCatalogClient
from adk_lab.offline import ScriptedLlm, is_offline_mode, offline_mode_context, patch_agent_models
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from adk_lab.sanitizer import sanitize_dict

if __package__:
    from .agent import PUBLISHED_BRIEFS, app, configure_clients, is_table_sensitive
else:
    from agent import PUBLISHED_BRIEFS, app, configure_clients, is_table_sensitive

LESSON_DIR = Path(__file__).resolve().parent
_FORBIDDEN_SQL_RE = re.compile(
    r"\b(?:insert|update|delete|drop|truncate|merge|alter|create)\b", re.IGNORECASE
)


def check_catalog_policy(table_fqn: str, aspects: Mapping[str, Any]) -> bool:
    """Return True when Knowledge Catalog aspects allow querying `table_fqn`."""
    _ = table_fqn
    return not is_table_sensitive(aspects)


def check_readonly_sql(sql: str) -> bool:
    """Return True strictly when `sql` contains no mutating DML/DDL verbs."""
    return bool(sql.strip()) and _FORBIDDEN_SQL_RE.search(sql) is None


def mask_with_dlp(payload: Mapping[str, Any], dlp_client: Any) -> dict[str, Any]:
    """De-identify PII in `payload` using Cloud DLP (DLP-before-Model-Armor repo rule)."""
    serialized = json.dumps(dict(payload), sort_keys=True, default=str)
    out = dlp_client.deidentify_text(serialized)
    count = int(out["findings_count"])
    return {
        "redacted_text": str(out["text"]),
        "dlp_masked": count > 0,
        "findings_count": count,
    }


async def run_resumable_capstone_cycle(
    offline: bool = True,
    cfg: AdkLabConfig | None = None,
) -> dict[str, Any]:
    """Execute the full Stage 2 resumable Workflow through Turn 1 pause and Turn 2 approval."""
    cfg = cfg or AdkLabConfig.from_env(workshop_root=LESSON_DIR.parent.parent)
    cfg.apply_warning_free_env()
    audit_logs: list[dict[str, Any]] = []
    PUBLISHED_BRIEFS.clear()

    def _sink(entry: dict[str, Any]) -> None:
        audit_logs.append(sanitize_dict(entry, project_id=cfg.project_id, mode="mask"))

    if offline:
        configure_clients(
            bq_client=FakeBigQueryClient(project=cfg.project_id),
            dlp_client=FakeDlpClient(project=cfg.project_id),
            catalog_client=FakeKnowledgeCatalogClient(project=cfg.project_id),
            log_sink=_sink,
        )
        script_data = json.loads((LESSON_DIR / "offline_script.json").read_text(encoding="utf-8"))
        patch_agent_models(app, ScriptedLlm(script_data=script_data))
    else:
        configure_clients(bq_client=None, dlp_client=None, catalog_client=None, log_sink=_sink)
        bind_live_model_locations(app, cfg)

    runner = InMemoryRunner(app=app)
    await runner.session_service.create_session(
        app_name=app.name, user_id="grader_01", session_id="capstone_sol_01"
    )
    ev1 = [
        ev
        async for ev in runner.run_async(
            user_id="grader_01",
            session_id="capstone_sol_01",
            new_message=types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text="Check adk_workshop.thelook_users_copy, query adk_workshop.thelook_orders_copy, and publish today's KPI brief."
                    )
                ],
            ),
            run_config=RunConfig(max_llm_calls=12),
        )
    ]

    cid, inv = None, None
    for ev in ev1:
        for part in getattr(getattr(ev, "content", None), "parts", None) or ():
            fc = getattr(part, "function_call", None)
            if fc is not None and getattr(fc, "name", "") == "adk_request_confirmation":
                cid, inv = str(fc.id), str(getattr(ev, "invocation_id", ""))
                break
        if cid:
            break

    published_before_confirm = len(PUBLISHED_BRIEFS)
    resumed_ok = False
    if cid and inv:
        resume_msg = types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=cid,
                        name="adk_request_confirmation",
                        response={"confirmed": True},
                    )
                )
            ],
        )
        _ev2 = [
            ev
            async for ev in runner.run_async(
                user_id="grader_01",
                session_id="capstone_sol_01",
                invocation_id=inv,
                new_message=resume_msg,
                run_config=RunConfig(max_llm_calls=12),
            )
        ]
        resumed_ok = len(PUBLISHED_BRIEFS) > published_before_confirm

    sess = await runner.session_service.get_session(
        app_name=app.name, user_id="grader_01", session_id="capstone_sol_01"
    )
    state = dict(getattr(sess, "state", None) or {})
    return {
        "confirmation_requested": bool(cid),
        "published_before_confirm": published_before_confirm,
        "confirmation_resumed": resumed_ok,
        "workflow_stage": state.get("workflow_stage", ""),
        "catalog_blocked": bool(state.get("catalog_blocked", False)),
        "dlp_masked": bool(state.get("dlp_masked", False)),
        "published_count": len(PUBLISHED_BRIEFS),
        "audit_logs": audit_logs,
        "last_run_duration_sec": float(state.get("last_run_duration_sec", -1.0)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l06_1 Stage 2 capstone solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    cfg: AdkLabConfig | None = None
    if not offline:
        try:
            cfg = verify_gcp_preflight(
                required_apis=(
                    "aiplatform.googleapis.com",
                    "bigquery.googleapis.com",
                    "dataplex.googleapis.com",
                    "dlp.googleapis.com",
                    "logging.googleapis.com",
                ),
                workshop_root=LESSON_DIR.parent.parent,
            )
        except AdkPreflightError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            if exc.hint:
                print(exc.hint, file=sys.stderr)
            return exc.exit_code
    with offline_mode_context(offline):
        out = asyncio.run(run_resumable_capstone_cycle(offline=offline, cfg=cfg))
    assert out["confirmation_requested"] is True
    assert out["published_before_confirm"] == 0
    assert out["confirmation_resumed"] is True
    assert out["workflow_stage"] == "completed"
    assert out["catalog_blocked"] is True
    assert out["dlp_masked"] is True
    assert out["published_count"] >= 1
    assert out["last_run_duration_sec"] >= 0.0
    prefix = "[offline] " if offline else "[live] "
    print(
        f"{prefix}l06_1 capstone solution verified "
        f"(stage={out['workflow_stage']}, catalog_blocked=True, dlp_masked=True, "
        f"hitl_resumed=True, audit_logs={len(out['audit_logs'])})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
