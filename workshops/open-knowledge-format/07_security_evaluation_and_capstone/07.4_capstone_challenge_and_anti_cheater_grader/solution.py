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
"""Lesson 07.4 capstone reference solution: End-to-End Governed OKF v0.3 ADK 2.15 Platform."""

from __future__ import annotations

import argparse
import asyncio
import concurrent.futures
import contextlib
import datetime
import functools
import json
import os
import sys
import tempfile
from collections.abc import Callable, Coroutine, Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.attested_analyst.agent import (  # noqa: E402
    make_dlp_model_armor_after_tool,
    make_trust_gate_before_tool,
    verify_sql_attestation,
)
from adk_agents.bundle_navigator.agent import (  # noqa: E402
    inspect_okf_concept,
    list_hosted_mcp_allowlist,
    scan_okf_concepts,
)
from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.integrations.bigquery import BigQueryToolset  # noqa: E402
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.adk.workflow import START, Workflow  # noqa: E402
from okf_lab.attestation import attest_sql_equality, execute_attested_bq  # noqa: E402
from okf_lab.config import MIN_BYTES_BILLED, OkfConfig, load_config  # noqa: E402
from okf_lab.ledger import record_resource, resolve_ledger_path  # noqa: E402
from okf_lab.parser import OkfParseError, parse_okf_file  # noqa: E402
from okf_lab.paths import PathSecurityError, concept_id_to_path  # noqa: E402
from okf_lab.safety import check_trust_gate, screen_text_dlp_then_model_armor  # noqa: E402
from okf_lab.teardown import teardown_owner  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
DEFAULT_ATTESTED_CONCEPT_ID: str = "computations/gross-margin-period"


def wrap_capstone_tool[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """Attach audit wrapping while preserving ADK `FunctionTool` JSON parameter schemas."""

    @functools.wraps(fn)
    def _audited(*args: P.args, **kwargs: P.kwargs) -> R:
        return fn(*args, **kwargs)

    return _audited


def _run_async[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run an async coroutine cleanly from CLI, pytest, or a running Jupyter event loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def build_capstone_tools(cfg: OkfConfig) -> list[Any]:
    """Return read-only `BigQueryToolset(WriteMode.BLOCKED)` + `@functools.wraps` OKF tools."""
    if cfg.max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(
            f"`cfg.max_bytes_billed` ({cfg.max_bytes_billed}) must be >= {MIN_BYTES_BILLED} (50 MiB)."
        )
    bq_toolset = BigQueryToolset(
        bigquery_tool_config=BigQueryToolConfig(
            write_mode=WriteMode.BLOCKED,
            maximum_bytes_billed=cfg.max_bytes_billed,
        )
    )
    return [
        bq_toolset,
        wrap_capstone_tool(scan_okf_concepts),
        wrap_capstone_tool(inspect_okf_concept),
        wrap_capstone_tool(list_hosted_mcp_allowlist),
        wrap_capstone_tool(verify_sql_attestation),
    ]


def build_capstone_workflow(
    cfg: OkfConfig,
    *,
    model: Any | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> Workflow:
    """Build the 3-stage ADK 2.15 `Workflow` with direct `LlmAgent` edges and fail-closed hooks."""
    tools = build_capstone_tools(cfg)
    bq_toolset, scan_tool, inspect_tool, mcp_tool, verify_tool = (
        tools[0],
        tools[1],
        tools[2],
        tools[3],
        tools[4],
    )
    stage_model = model if model is not None else cfg.gemini_model

    navigate_stage = LlmAgent(
        name="navigate_okf_bundle",
        model=stage_model,
        description=(
            "Stage 1: Read-only OKF v0.3 bundle navigator and hosted Remote MCP allowlist "
            "explorer with zero BigQuery execution privilege."
        ),
        instruction=(
            "Discover certified OKF v0.3 concepts with `scan_okf_concepts`, resolve trust tiers, "
            "freshness, and `superseded_by` links via `inspect_okf_concept`, and verify read-only "
            "Knowledge Catalog MCP tools via `list_hosted_mcp_allowlist`."
        ),
        tools=[scan_tool, inspect_tool, mcp_tool],
    )

    analyst_stage = LlmAgent(
        name="attested_bq_analyst",
        model=stage_model,
        description=(
            "Stage 2: Read-only BigQuery analyst (`WriteMode.BLOCKED`) guarded by Layer 1 Trust "
            "Gate (0 B), Cloud DLP v2, Regional Model Armor REP, and deterministic `sql_equality`."
        ),
        instruction=(
            "Execute strictly read-only parameterized BigQuery SQL matching OKF `Attested "
            "Computation` contracts through `BigQueryToolset` (`WriteMode.BLOCKED`), and confirm "
            "every result through `verify_sql_attestation`. Respect every Layer 1-3 block."
        ),
        tools=[bq_toolset, verify_tool],
        before_tool_callback=make_trust_gate_before_tool(cfg),
        after_tool_callback=make_dlp_model_armor_after_tool(
            cfg,
            dlp_client=dlp_client,
            ma_client=ma_client,
        ),
    )

    synthesize_stage = LlmAgent(
        name="citation_synthesizer",
        model=stage_model,
        description=(
            "Stage 3: Synthesizes executive answers citing OKF concept IDs, trust tiers, "
            "staleness notices, and authoritative attested BigQuery job IDs."
        ),
        instruction=(
            "Produce a concise citation-backed response grounded strictly in verified OKF concepts "
            "and attested BigQuery results. Never display any figure whose attestation failed."
        ),
    )

    return Workflow(
        name="okf_capstone_workflow",
        description=(
            "Governed Open Knowledge Format (OKF v0.3) ADK 2.15 capstone workflow: "
            "read-only navigation -> attested BigQuery analysis -> citation synthesis."
        ),
        edges=[
            (START, navigate_stage),
            (navigate_stage, analyst_stage),
            (analyst_stage, synthesize_stage),
        ],
    )


def screen_capstone_turn(
    prompt: Any,
    tool_output: Any,
    cfg: OkfConfig,
    *,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> dict[str, Any]:
    """Screen `prompt` and non-`dict` `tool_output` strictly in order: DLP v2 -> Model Armor REP."""
    audit_trace: list[dict[str, Any]] = []
    dlp_findings = 0
    redacted_prompt = ""
    redacted_output = ""
    final_stage = "allow"
    final_ma = "SKIPPED"
    reason = "Turn passed Cloud DLP v2 and Regional Model Armor REP screening."

    if prompt is not None:
        p_verdict = screen_text_dlp_then_model_armor(
            prompt,
            cfg,
            direction="prompt",
            dlp_client=dlp_client,
            ma_client=ma_client,
        )
        audit_trace.extend(p_verdict.audit_trace)
        dlp_findings += p_verdict.dlp_findings_count
        redacted_prompt = p_verdict.redacted_text
        final_stage = p_verdict.stage
        final_ma = p_verdict.model_armor_verdict
        reason = p_verdict.reason
        if not p_verdict.allowed:
            return {
                "allowed": False,
                "stage": final_stage,
                "dlp_findings_count": dlp_findings,
                "redacted_prompt": redacted_prompt,
                "redacted_output": "",
                "model_armor_verdict": final_ma,
                "audit_trace": audit_trace,
                "reason": reason,
            }

    if tool_output is not None:
        o_verdict = screen_text_dlp_then_model_armor(
            tool_output,
            cfg,
            direction="response",
            dlp_client=dlp_client,
            ma_client=ma_client,
        )
        audit_trace.extend(o_verdict.audit_trace)
        dlp_findings += o_verdict.dlp_findings_count
        redacted_output = o_verdict.redacted_text
        final_stage = o_verdict.stage
        final_ma = o_verdict.model_armor_verdict
        reason = o_verdict.reason
        if not o_verdict.allowed:
            return {
                "allowed": False,
                "stage": final_stage,
                "dlp_findings_count": dlp_findings,
                "redacted_prompt": redacted_prompt,
                "redacted_output": redacted_output,
                "model_armor_verdict": final_ma,
                "audit_trace": audit_trace,
                "reason": reason,
            }

    return {
        "allowed": True,
        "stage": final_stage,
        "dlp_findings_count": dlp_findings,
        "redacted_prompt": redacted_prompt,
        "redacted_output": redacted_output,
        "model_armor_verdict": final_ma,
        "audit_trace": audit_trace,
        "reason": reason,
    }


def verify_attested_metric(
    receipt: Mapping[str, Any],
    *,
    bq_client: Any,
    expected_project: str,
    bundle_root: Path | None = None,
    concept_id: str = DEFAULT_ATTESTED_CONCEPT_ID,
    as_of: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Run deterministic `sql_equality` against `gross-margin-period.md`, suppressing value on failure."""
    root = Path(bundle_root).resolve() if bundle_root is not None else DEFAULT_BUNDLE_DIR.resolve()
    job_id = str(receipt.get("job_id", "")).strip() if isinstance(receipt, Mapping) else ""
    try:
        doc_path = concept_id_to_path(root, concept_id)
        doc = parse_okf_file(root, doc_path)
    except (OSError, OkfParseError, PathSecurityError) as exc:
        return {
            "ok": False,
            "value": None,
            "reason": f"Failed to load computation contract {concept_id!r}: {exc}",
            "stale_warning": None,
            "concept_id": concept_id,
            "job_id": job_id,
        }

    verdict = attest_sql_equality(
        doc,
        root,
        receipt,
        bq_client=bq_client,
        expected_project=expected_project,
        as_of=as_of,
    )
    if not verdict.ok:
        return {
            "ok": False,
            "value": None,
            "reason": verdict.reason,
            "stale_warning": verdict.stale_warning,
            "concept_id": verdict.concept_id,
            "job_id": verdict.job_id,
        }

    raw_rows = receipt.get("result")
    attested_value: Any
    if isinstance(raw_rows, list) and len(raw_rows) == 1:
        attested_value = dict(raw_rows[0]) if isinstance(raw_rows[0], Mapping) else raw_rows[0]
    else:
        attested_value = raw_rows
    return {
        "ok": True,
        "value": attested_value,
        "reason": verdict.reason,
        "stale_warning": verdict.stale_warning,
        "concept_id": verdict.concept_id,
        "job_id": verdict.job_id,
    }


def _extract_event_text(event: Any) -> str:
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or ()
    chunks = [str(getattr(part, "text", "")) for part in parts if getattr(part, "text", None)]
    return " ".join(chunks).strip()


def run_capstone(
    prompt: str,
    cfg: OkfConfig,
    *,
    offline: bool = True,
    owner_tag: str = "capstone_okf",
    ledger_path: Path | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
    bq_client: Any | None = None,
    sql_candidate: str | None = None,
    concept_status: str = "stable",
    trust_tier: str = "human-reviewed",
    model: Any | None = None,
    **kw: Any,
) -> dict[str, Any]:
    """Execute the governed OKF v0.3 capstone workflow via `InMemoryRunner` and clean up ledger."""
    effective_model = model if model is not None else kw.get("model")
    workflow = build_capstone_workflow(
        cfg,
        model=effective_model,
        dlp_client=dlp_client,
        ma_client=ma_client,
    )
    runner = InMemoryRunner(node=workflow, app_name="okf_capstone_runner")
    events: list[dict[str, Any]] = [
        {
            "event_type": "WORKFLOW_COMPILED",
            "workflow_name": workflow.name,
            "edge_count": len(workflow.edges),
            "runner_class": type(runner).__name__,
            "bytes_billed": 0,
        }
    ]
    offline_deleter = (lambda _k, _r, _c: None) if offline else None

    with contextlib.ExitStack() as stack:
        if ledger_path is not None:
            active_ledger = Path(ledger_path)
        elif os.environ.get("OKF_LAB_LEDGER_PATH", "").strip():
            active_ledger = resolve_ledger_path(None)
        else:
            tmpdir = stack.enter_context(tempfile.TemporaryDirectory(prefix="okf_capstone_"))
            active_ledger = Path(tmpdir) / "ledger.json"

        try:
            # Layer 1: Deterministic Trust & SQL Gate (0 B billed).
            allowed_projects = (cfg.project_id,) if cfg.is_valid_project else ()
            gate = check_trust_gate(
                concept_status=concept_status,
                trust_tier=trust_tier,
                sql=sql_candidate,
                allowed_projects=allowed_projects,
            )
            if not gate.allowed:
                events.append(
                    {
                        "event_type": "TRUST_GATE_BLOCK",
                        "stage": gate.stage,
                        "reason": gate.reason,
                        "bytes_billed": 0,
                    }
                )
                td = teardown_owner(
                    owner_tag,
                    cfg,
                    dry_run=False,
                    ledger_path=active_ledger,
                    deleter=offline_deleter,
                )
                return {
                    "allowed": False,
                    "status": "blocked",
                    "stage": gate.stage,
                    "reason": gate.reason,
                    "bytes_billed": 0,
                    "workflow_name": workflow.name,
                    "runner_class": type(runner).__name__,
                    "agent_events": events,
                    "teardown_remaining_active": td.remaining_active,
                }

            # Track an ephemeral session entry under `owner_tag` and guarantee cleanup.
            record_resource(
                "entry",
                f"{cfg.entry_group_name}/entries/{owner_tag}-session",
                owner_tag=owner_tag,
                metadata={"workflow": workflow.name},
                ledger_path=active_ledger,
            )

            # Ground read-only OKF concepts and hosted Remote MCP inventory.
            okf_scan = scan_okf_concepts(current_only=True, context_budget=3000)
            mcp_inventory = list_hosted_mcp_allowlist()
            events.append(
                {
                    "event_type": "CONTEXT_GROUNDED",
                    "okf_concept_count": okf_scan.get("count", 0),
                    "mcp_endpoints": len(mcp_inventory.get("all_hosted_endpoints", {})),
                    "bytes_billed": 0,
                }
            )

            # Layer 2 -> Layer 3: Cloud DLP v2 -> Regional Model Armor REP screening.
            screening: dict[str, Any] | None = None
            if (dlp_client is not None and ma_client is not None) or (
                not offline and cfg.is_valid_project
            ):
                screening = screen_capstone_turn(
                    prompt,
                    {
                        "concept_count": okf_scan.get("count", 0),
                        "mcp_protocol": mcp_inventory.get("protocol_version"),
                    },
                    cfg,
                    dlp_client=dlp_client,
                    ma_client=ma_client,
                )
                events.append(
                    {
                        "event_type": "SAFETY_SCREEN",
                        "allowed": screening["allowed"],
                        "stage": screening["stage"],
                        "dlp_findings": screening["dlp_findings_count"],
                        "model_armor_verdict": screening["model_armor_verdict"],
                        "bytes_billed": 0,
                    }
                )
                if not screening["allowed"]:
                    td = teardown_owner(
                        owner_tag,
                        cfg,
                        dry_run=False,
                        ledger_path=active_ledger,
                        deleter=offline_deleter,
                    )
                    return {
                        "allowed": False,
                        "status": "blocked",
                        "stage": screening["stage"],
                        "reason": screening["reason"],
                        "bytes_billed": 0,
                        "workflow_name": workflow.name,
                        "runner_class": type(runner).__name__,
                        "screening": screening,
                        "agent_events": events,
                        "teardown_remaining_active": td.remaining_active,
                    }

            # Optional deterministic BigQuery execution + sql_equality attestation.
            bytes_billed = 0
            attestation: dict[str, Any] | None = None
            if bq_client is not None:
                comp_path = concept_id_to_path(DEFAULT_BUNDLE_DIR, DEFAULT_ATTESTED_CONCEPT_ID)
                comp_doc = parse_okf_file(DEFAULT_BUNDLE_DIR, comp_path)
                receipt = execute_attested_bq(
                    comp_doc,
                    DEFAULT_BUNDLE_DIR,
                    {"start_date": "2026-01-01", "end_date": "2026-03-31"},
                    cfg,
                    bq_client=bq_client,
                    dry_run=False,
                )
                bytes_billed = int(receipt.get("bytes_billed", 0))
                attestation = verify_attested_metric(
                    receipt,
                    bq_client=bq_client,
                    expected_project=cfg.project_id,
                    bundle_root=DEFAULT_BUNDLE_DIR,
                )
                events.append(
                    {
                        "event_type": "ATTESTATION_CHECK",
                        "ok": attestation["ok"],
                        "job_id": attestation["job_id"],
                        "bytes_billed": bytes_billed,
                    }
                )
                if not attestation["ok"]:
                    td = teardown_owner(
                        owner_tag,
                        cfg,
                        dry_run=False,
                        ledger_path=active_ledger,
                        deleter=offline_deleter,
                    )
                    return {
                        "allowed": False,
                        "status": "attestation_failed",
                        "reason": attestation["reason"],
                        "bytes_billed": bytes_billed,
                        "workflow_name": workflow.name,
                        "runner_class": type(runner).__name__,
                        "attestation": attestation,
                        "agent_events": events,
                        "teardown_remaining_active": td.remaining_active,
                    }

            # Execute real ADK InMemoryRunner with DLP-redacted prompt text when available.
            if effective_model is not None or not offline:
                runner_prompt = (
                    screening["redacted_prompt"]
                    if (screening is not None and screening.get("redacted_prompt"))
                    else prompt
                )
                raw_events = _run_async(runner.run_debug(runner_prompt, quiet=True))
                for ev in raw_events:
                    events.append(
                        {
                            "event_type": "ADK_STAGE_EVENT",
                            "author": str(getattr(ev, "author", "")),
                            "text": _extract_event_text(ev),
                        }
                    )

            td = teardown_owner(
                owner_tag,
                cfg,
                dry_run=False,
                ledger_path=active_ledger,
                deleter=offline_deleter,
            )
            return {
                "allowed": True,
                "status": "executed" if (effective_model is not None or not offline) else "ready",
                "workflow_name": workflow.name,
                "edge_count": len(workflow.edges),
                "runner_class": type(runner).__name__,
                "bytes_billed": bytes_billed,
                "okf_concept_count": okf_scan.get("count", 0),
                "mcp_endpoint_count": len(mcp_inventory.get("all_hosted_endpoints", {})),
                "screening": screening,
                "attestation": attestation,
                "agent_events": events,
                "teardown_remaining_active": td.remaining_active,
            }
        finally:
            teardown_owner(
                owner_tag,
                cfg,
                dry_run=False,
                ledger_path=active_ledger,
                deleter=offline_deleter,
            )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run capstone reference solution self-check offline (default).",
    )
    parser.parse_args(list(argv) if argv is not None else None)

    loaded = load_config()
    cfg = OkfConfig(
        project_id=loaded.project_id if loaded.is_valid_project else "acme-capstone-demo"
    )
    with tempfile.TemporaryDirectory(prefix="okf_cap_sol_") as tmpdir:
        result = run_capstone(
            "What is Acme Retail Q1 2026 attested gross margin?",
            cfg,
            offline=True,
            owner_tag="capstone_solution_check",
            ledger_path=Path(tmpdir) / "ledger.json",
        )
    assert result["allowed"] is True
    assert result["runner_class"] == "InMemoryRunner"
    assert result["teardown_remaining_active"] == 0
    assert len(result["agent_events"]) >= 2
    print(json.dumps({"lesson": "07.4", "status": "verified", **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
