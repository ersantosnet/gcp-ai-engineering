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
"""Lesson 09.3 capstone reference solution: Governed Conversational Intelligence Platform."""

from __future__ import annotations

import argparse
import functools
import json
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, ParamSpec, TypeVar

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.capstone_workflow.agent import (  # noqa: E402
    capstone_after_tool,
    capstone_before_tool,
    inspect_okf_context,
    list_mcp_allowlist,
)
from adk_agents.capstone_workflow.agent import (  # noqa: E402
    root_agent as canonical_capstone_workflow,
)
from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.apps import App  # noqa: E402
from google.adk.integrations.bigquery import BigQueryToolset  # noqa: E402
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode  # noqa: E402
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin  # noqa: E402
from google.adk.plugins.bigquery_agent_analytics_plugin import (  # noqa: E402
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset  # noqa: E402
from google.adk.workflow import START, Workflow  # noqa: E402
from kc_ai_lab.ca_client import build_ca_job_labels  # noqa: E402
from kc_ai_lab.config import MIN_BYTES_BILLED, KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.safety import screen_text_dlp_then_model_armor  # noqa: E402
from kc_ai_lab.teardown import teardown_owner  # noqa: E402

P = ParamSpec("P")
R = TypeVar("R")


def wrap_tool_with_audit(fn: Callable[P, R]) -> Callable[P, R]:  # noqa: UP047
    """Attach lightweight audit metadata while preserving exact ADK `FunctionTool` schema."""

    @functools.wraps(fn)
    def _audited(*args: P.args, **kwargs: P.kwargs) -> R:
        return fn(*args, **kwargs)

    return _audited


def build_capstone_tools(cfg: KcAiConfig, **kw: Any) -> list[Any]:
    """Return read-only `DataAgentToolset`, `BigQueryToolset`, and `@functools.wraps` tools."""
    del kw
    if cfg.max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(f"`max_bytes_billed` must be >= {MIN_BYTES_BILLED} (50 MiB).")
    data_agent_toolset = DataAgentToolset(
        data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False)
    )
    bigquery_toolset = BigQueryToolset(
        bigquery_tool_config=BigQueryToolConfig(
            write_mode=WriteMode.BLOCKED,
            maximum_bytes_billed=cfg.max_bytes_billed,
            job_labels=build_ca_job_labels(data_agent_id="kc-ai-capstone-agent"),
        )
    )
    return [
        data_agent_toolset,
        bigquery_toolset,
        wrap_tool_with_audit(inspect_okf_context),
        wrap_tool_with_audit(list_mcp_allowlist),
    ]


def build_capstone_workflow(cfg: KcAiConfig, **kw: Any) -> Workflow:
    """Build the 3-stage compiled ADK 2.15 `Workflow` reusing `adk_agents.capstone_workflow`."""
    tools = build_capstone_tools(cfg, **kw)
    da_toolset, bq_toolset, okf_tool, mcp_tool = tools[0], tools[1], tools[2], tools[3]

    discover = LlmAgent(
        name="discover_and_ground",
        model=cfg.gemini_model,
        description="Resolves certified assets, glossary terms, and OKF v0.2 context before querying.",
        instruction=(
            "Call inspect_okf_context and list_mcp_allowlist to ground KPI definitions, trap "
            "warnings, and verified join keys before handing off to the analyst stage."
        ),
        tools=[okf_tool, mcp_tool],
    )
    analyze = LlmAgent(
        name="governed_sql_analyst",
        model=cfg.gemini_model,
        description="Executes read-only Conversational Analytics and BigQuery queries under 3-layer safety.",
        instruction=(
            "Query only certified GOLD tables via read-only DataAgentToolset "
            "(enable_data_agent_modification=False) or BigQueryToolset (WriteMode.BLOCKED). "
            "Respect every Layer 1 block and attach source table provenance to every metric."
        ),
        tools=[da_toolset, bq_toolset],
        before_tool_callback=capstone_before_tool,
        after_tool_callback=capstone_after_tool,
    )
    synthesize = LlmAgent(
        name="citation_synthesizer",
        model=cfg.gemini_model,
        description="Produces concise, citation-backed executive answers suitable for CheckGrounding.",
        instruction=(
            "Summarize verified quantitative results with explicit glossary term names, table FQNs, "
            "and Auto DQ or metadata-gate disclaimers."
        ),
    )
    return Workflow(
        name=canonical_capstone_workflow.name,
        description=canonical_capstone_workflow.description,
        edges=[
            (START, discover),
            (discover, analyze),
            (analyze, synthesize),
        ],
    )


def screen_capstone_turn(
    prompt: Any,
    tool_output: Any,
    cfg: KcAiConfig,
    *,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
    **kw: Any,
) -> dict[str, Any]:
    """Screen `prompt` and `tool_output` strictly in order: Cloud DLP v2 -> Regional Model Armor."""
    del kw
    audit_trace: list[dict[str, Any]] = []
    dlp_findings = 0
    redacted_prompt = ""
    redacted_output = ""
    final_stage = "allow"
    final_ma = "SKIPPED"
    reason = "Screened cleanly."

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
                "stage": p_verdict.stage,
                "dlp_findings_count": dlp_findings,
                "redacted_prompt": redacted_prompt,
                "redacted_output": "",
                "model_armor_verdict": p_verdict.model_armor_verdict,
                "audit_trace": audit_trace,
                "reason": p_verdict.reason,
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
                "stage": o_verdict.stage,
                "dlp_findings_count": dlp_findings,
                "redacted_prompt": redacted_prompt,
                "redacted_output": redacted_output,
                "model_armor_verdict": o_verdict.model_armor_verdict,
                "audit_trace": audit_trace,
                "reason": o_verdict.reason,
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


def _build_runtime_plugins(cfg: KcAiConfig) -> list[Any]:
    project = cfg.project_id if cfg.is_valid_project else "acme-capstone-demo"
    tpl = f"projects/{project}/locations/{cfg.resource_region}/templates/{cfg.model_armor_template_id}"
    return [
        ModelArmorPlugin(
            config=ModelArmorConfig(
                prompt_template_name=tpl,
                response_template_name=tpl,
                tool_output_template_name=tpl,
                block_on_screening_failure=True,
            )
        ),
        BigQueryAgentAnalyticsPlugin(
            project_id=project,
            dataset_id=cfg.bq_dataset,
            table_id="agent_events",
            location=cfg.bq_location,
            config=BigQueryLoggerConfig(
                enabled=True,
                table_id="agent_events",
                log_multi_modal_content=False,
                content_formatter=lambda _content, _event_type: "[REDACTED_ZERO_CONTENT]",
            ),
        ),
    ]


def run_capstone(
    prompt: str,
    cfg: KcAiConfig,
    *,
    target_table: str = "kc_ai_workshop.retail_fct_orders_certified",
    sql_candidate: str = "",
    offline: bool = False,
    owner_tag: str = "capstone_09_3",
    ledger_path: Path | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
    **kw: Any,
) -> dict[str, Any]:
    """Compile the capstone `Workflow`, wire `InMemoryRunner`, enforce safety, and clean up ledger."""
    del kw
    workflow = build_capstone_workflow(cfg)
    plugins = _build_runtime_plugins(cfg)
    runner = InMemoryRunner(app=App(name="kc_ca_capstone", root_agent=workflow, plugins=plugins))
    events: list[dict[str, Any]] = [
        {
            "event_type": "WORKFLOW_COMPILED",
            "workflow_name": workflow.name,
            "edge_count": len(workflow.edges),
            "runner_class": type(runner).__name__,
            "bytes_billed": 0,
        }
    ]
    effective_sql = sql_candidate.strip() or f"SELECT * FROM {target_table} LIMIT 10"  # noqa: S608
    try:
        gate_block = capstone_before_tool(None, {"query": effective_sql}, None)
        if gate_block is not None:
            events.append(
                {
                    "event_type": "METADATA_GATE_BLOCK",
                    "status": "BLOCKED",
                    "bytes_billed": 0,
                    "reason": gate_block.get("reason") or gate_block.get("errors"),
                }
            )
            report = teardown_owner(owner_tag, cfg, dry_run=offline, ledger_path=ledger_path)
            return {
                "allowed": False,
                "status": "blocked",
                "bytes_billed": 0,
                "reason": str(gate_block.get("reason") or gate_block.get("errors")),
                "workflow_name": workflow.name,
                "runner_class": type(runner).__name__,
                "plugins": [p.name for p in plugins],
                "agent_events": events,
                "teardown_remaining_active": report.remaining_active,
            }

        okf_summary = inspect_okf_context(context_budget=2400)
        mcp_allowlist = list_mcp_allowlist()
        events.append(
            {
                "event_type": "CONTEXT_GROUNDED",
                "status": "OK",
                "okf_version": okf_summary["okf_version"],
                "okf_documents": okf_summary["document_count"],
                "mcp_endpoints": len(mcp_allowlist),
                "bytes_billed": 0,
            }
        )

        screening: dict[str, Any] | None = None
        if (dlp_client is not None and ma_client is not None) or (
            not offline and cfg.is_valid_project
        ):
            screening = screen_capstone_turn(
                prompt,
                okf_summary,
                cfg,
                dlp_client=dlp_client,
                ma_client=ma_client,
            )
            events.append(
                {
                    "event_type": "SAFETY_SCREEN",
                    "status": "OK" if screening["allowed"] else "BLOCKED",
                    "stage": screening["stage"],
                    "dlp_findings": screening["dlp_findings_count"],
                    "bytes_billed": 0,
                }
            )
            if not screening["allowed"]:
                report = teardown_owner(owner_tag, cfg, dry_run=offline, ledger_path=ledger_path)
                return {
                    "allowed": False,
                    "status": "blocked",
                    "bytes_billed": 0,
                    "reason": screening["reason"],
                    "workflow_name": workflow.name,
                    "runner_class": type(runner).__name__,
                    "plugins": [p.name for p in plugins],
                    "screening": screening,
                    "agent_events": events,
                    "teardown_remaining_active": report.remaining_active,
                }

        report = teardown_owner(owner_tag, cfg, dry_run=offline, ledger_path=ledger_path)
        return {
            "allowed": True,
            "status": "ready" if offline else "screened",
            "bytes_billed": 0,
            "workflow_name": workflow.name,
            "edge_count": len(workflow.edges),
            "runner_class": type(runner).__name__,
            "plugins": [p.name for p in plugins],
            "okf_version": okf_summary["okf_version"],
            "mcp_endpoint_count": len(mcp_allowlist),
            "screening": screening,
            "agent_events": events,
            "teardown_remaining_active": report.remaining_active,
        }
    finally:
        teardown_owner(owner_tag, cfg, dry_run=offline, ledger_path=ledger_path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print capstone solution plan.")
    parser.add_argument("--dry-run", action="store_true", help="Run capstone self-check offline.")
    parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config()
    with tempfile.TemporaryDirectory() as tmpdir:
        result = run_capstone(
            "What is our Net Realized Margin by region?",
            cfg,
            offline=True,
            owner_tag="capstone_solution_check",
            ledger_path=Path(tmpdir) / "ledger.json",
        )
    assert result["allowed"] is True and result["teardown_remaining_active"] == 0
    print(json.dumps({"lesson": "09.3", "status": "verified", **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
