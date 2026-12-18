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
"""Lesson 07.3 demo: Four separated ADK 2.15 packages, Workflow DAG, callbacks, and Break-It probes."""

from __future__ import annotations

import argparse
import asyncio
import json
import secrets
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.attested_analyst import agent as analyst_mod  # noqa: E402
from adk_agents.bundle_navigator import agent as navigator_mod  # noqa: E402
from adk_agents.okf_capstone_workflow import agent as workflow_mod  # noqa: E402
from adk_agents.okf_enricher import agent as enricher_mod  # noqa: E402
from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.integrations.bigquery import BigQueryToolset  # noqa: E402
from google.adk.integrations.bigquery.config import WriteMode  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.adk.tools.function_tool import FunctionTool  # noqa: E402
from google.adk.workflow import START, Workflow  # noqa: E402
from google.cloud import modelarmor_v1  # noqa: E402
from okf_lab.config import MIN_BYTES_BILLED, OkfConfig, load_config  # noqa: E402


def inspect_four_packages() -> dict[str, Any]:
    """Audit privilege isolation across all 4 separated ADK 2.15 agent packages."""
    nav = navigator_mod.root_agent
    nav_tools = list(nav.tools or ())
    nav_has_bq = any(isinstance(t, BigQueryToolset) for t in nav_tools)

    analyst = analyst_mod.root_agent
    analyst_bq = [t for t in (analyst.tools or ()) if isinstance(t, BigQueryToolset)]
    bq_write_blocked = bool(analyst_bq) and all(
        t._tool_settings.write_mode == WriteMode.BLOCKED for t in analyst_bq
    )

    enricher_decl = FunctionTool(enricher_mod.plan_enrichment_write)._get_declaration()
    enricher_props = sorted((enricher_decl.parameters_json_schema or {}).get("properties", {}).keys())

    wf = workflow_mod.root_agent
    direct_llm_edges = True
    for edge in wf.edges:
        for endpoint in edge:
            if endpoint != START and not isinstance(endpoint, LlmAgent):
                direct_llm_edges = False

    return {
        "bundle_navigator_zero_bq": not nav_has_bq,
        "attested_analyst_write_mode_blocked": bq_write_blocked,
        "attested_analyst_has_callbacks": analyst.before_tool_callback is not None
        and analyst.after_tool_callback is not None,
        "okf_enricher_plan_write_props": enricher_props,
        "workflow_is_adk_workflow": isinstance(wf, Workflow),
        "workflow_edge_count": len(wf.edges),
        "workflow_direct_llm_edges_only": direct_llm_edges,
    }


def run_break_it_probes(cfg: OkfConfig) -> dict[str, Any]:
    """Demonstrate 4 governance Break-It probes failing fast offline."""
    # 1. Naive decorator missing @functools.wraps clobbers FunctionTool schema.
    def _naive_decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        def _clobbered(*args: Any, **kwargs: Any) -> Any:
            return fn(*args, **kwargs)

        return _clobbered

    clobbered_decl = FunctionTool(_naive_decorator(navigator_mod.scan_okf_concepts))._get_declaration()
    proper_decl = FunctionTool(navigator_mod.scan_okf_concepts)._get_declaration()
    clobbered_props = sorted((clobbered_decl.parameters_json_schema or {}).get("properties", {}).keys())
    proper_props = sorted((proper_decl.parameters_json_schema or {}).get("properties", {}).keys())

    # 2. Billing cap below 50 MiB floor raises ValueError immediately.
    below_floor_rejected = False
    try:
        analyst_mod.build_bigquery_toolset(max_bytes_billed=MIN_BYTES_BILLED - 1)
    except ValueError:
        below_floor_rejected = True

    # 3. Stage 2 before_tool_callback blocks deprecated concept & DROP TABLE at 0 B.
    before_cb = analyst_mod.make_trust_gate_before_tool(cfg)
    drop_block = before_cb(None, {"query": "DROP TABLE okf_workshop.orders"}, None)
    legacy_block = before_cb(None, {"concept_id": "metrics/gross-margin-legacy"}, None)

    # 4. okf_enricher blocks fabricated `verified` & dropped `# Schema` / `sources`.
    bad_enrich = enricher_mod.plan_enrichment_write(
        concept_id="tables/orders",
        proposed_frontmatter={
            "type": "BigQuery Table",
            "title": "Orders",
            "verified": [{"by": "human:fabricated", "at": "2026-12-11T00:00:00Z"}],
        },
        proposed_body="# Orders\n\nShortened body missing Schema heading.\n",
        dry_run=True,
    )

    return {
        "naive_decorator_name": clobbered_decl.name,
        "naive_decorator_props": clobbered_props,
        "wrapped_tool_name": proper_decl.name,
        "wrapped_tool_prop_count": len(proper_props),
        "below_50mib_floor_rejected": below_floor_rejected,
        "drop_table_blocked_0b": bool(drop_block and drop_block.get("blocked") and drop_block.get("bytes_billed") == 0),
        "deprecated_concept_blocked_0b": bool(
            legacy_block and legacy_block.get("blocked") and legacy_block.get("bytes_billed") == 0
        ),
        "enricher_guard_blocked": not bad_enrich["allowed"],
        "enricher_violation_count": len(bad_enrich["violations"]),
    }


def run_workflow_offline(cfg: OkfConfig) -> dict[str, Any]:
    """Execute the 3-stage ADK 2.15 Workflow through InMemoryRunner with ScriptedLlm and safety spies."""
    from tests.fakes import FakeModelArmorClient, NonceDlpSpy, ScriptedLlm

    call_log: list[tuple[int, str, str]] = []
    ctr = [0]
    dlp = NonceDlpSpy(call_log, ctr, secrets.token_hex(4))
    ma = FakeModelArmorClient(call_log, ctr, modelarmor_v1.FilterMatchState.NO_MATCH_FOUND)
    llm = ScriptedLlm(
        responses=[
            "Stage 1: Located computations/gross-margin-period (stable, human-reviewed).",
            "Stage 2: Executed read-only 4-COGS BigQuery query and verified sql_equality.",
            "Stage 3: Q1 Gross Margin is 44.66% ($558,250) per computations/gross-margin-period.",
        ]
    )
    wf = workflow_mod.build_workflow(model=llm, cfg=cfg, dlp_client=dlp, ma_client=ma)

    async def _exec() -> list[Any]:
        runner = InMemoryRunner(node=wf, app_name="okf_l07_3_demo")
        return await runner.run_debug("What is Acme Retail Q1 gross margin?", quiet=True)

    events = asyncio.run(_exec())

    # Also exercise Stage 2 after_tool_callback directly to verify DLP -> Model Armor causal trace.
    analyst_stage = wf.edges[1][1]
    after_cb = analyst_stage.after_tool_callback
    after_res = after_cb(
        None,
        {},
        None,
        {"concept_id": "computations/gross-margin-period", "contact": "alice@example.com"},
    )

    return {
        "workflow_name": wf.name,
        "runner_class": InMemoryRunner.__name__,
        "event_count": len(events),
        "scripted_llm_requests": len(llm.recorded_requests),
        "after_tool_causal_order": [kind for _, kind, _ in call_log],
        "after_tool_nonce_in_ma": dlp.nonce_token in call_log[1][2]
        and "alice@example.com" not in call_log[1][2],
        "after_tool_dlp_findings": after_res.get("dlp_findings", 0),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic offline ADK 2.15 Workflow consumer demo (default).",
    )
    parser.parse_args(list(argv) if argv is not None else None)

    loaded = load_config()
    cfg = OkfConfig(project_id=loaded.project_id if loaded.is_valid_project else "acme-analytics-prod")

    audit = inspect_four_packages()
    break_it = run_break_it_probes(cfg)
    wf_trace = run_workflow_offline(cfg)

    assert audit["bundle_navigator_zero_bq"] is True
    assert audit["attested_analyst_write_mode_blocked"] is True
    assert audit["workflow_direct_llm_edges_only"] is True
    assert break_it["below_50mib_floor_rejected"] is True
    assert break_it["drop_table_blocked_0b"] is True
    assert break_it["deprecated_concept_blocked_0b"] is True
    assert break_it["enricher_guard_blocked"] is True
    assert wf_trace["event_count"] >= 3
    assert wf_trace["after_tool_nonce_in_ma"] is True

    print(
        json.dumps(
            {
                "lesson": "07.3",
                "package_audit": audit,
                "break_it": break_it,
                "workflow_trace": wf_trace,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
