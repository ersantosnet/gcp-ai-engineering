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
"""Lesson 07.3 reference solution: Separated ADK 2.15 packages, schema checks, and Workflow execution."""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import sys
from collections.abc import Callable, Mapping, Sequence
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
from okf_lab.config import MIN_BYTES_BILLED, OkfConfig, load_config  # noqa: E402

_GENERIC_WRAPPER_NAMES: frozenset[str] = frozenset(
    {"wrapper", "_wrapper", "inner", "_inner", "wrapped", "_wrapped", "<lambda>"}
)


def audit_adk_package_boundaries() -> dict[str, bool]:
    """Verify privilege boundaries across all 4 packages under `adk_agents/`."""
    nav = navigator_mod.root_agent
    navigator_zero_bq = not any(isinstance(t, BigQueryToolset) for t in (nav.tools or ()))

    analyst = analyst_mod.root_agent
    bq_sets = [t for t in (analyst.tools or ()) if isinstance(t, BigQueryToolset)]
    analyst_write_blocked = bool(bq_sets) and all(
        t._tool_settings.write_mode == WriteMode.BLOCKED
        and (
            t._tool_settings.maximum_bytes_billed is None
            or t._tool_settings.maximum_bytes_billed >= MIN_BYTES_BILLED
        )
        for t in bq_sets
    )

    sig = inspect.signature(enricher_mod.plan_enrichment_write)
    enricher_dry_run_default = (
        "dry_run" in sig.parameters and sig.parameters["dry_run"].default is True
    )

    wf = workflow_mod.root_agent
    direct_edges = isinstance(wf, Workflow) and len(wf.edges) >= 3
    if direct_edges:
        for edge in wf.edges:
            for ep in edge:
                if ep != START and not isinstance(ep, LlmAgent):
                    direct_edges = False
                    break

    return {
        "navigator_zero_bq": navigator_zero_bq,
        "analyst_write_blocked": analyst_write_blocked,
        "enricher_dry_run_default": enricher_dry_run_default,
        "workflow_direct_llm_edges": direct_edges,
    }


def verify_tool_schema_preservation(tools: Sequence[Callable[..., Any]]) -> dict[str, list[str]]:
    """Inspect `FunctionTool(fn)._get_declaration().parameters_json_schema` for wrapped tools."""
    schemas: dict[str, list[str]] = {}
    for fn in tools:
        decl = FunctionTool(fn)._get_declaration()
        if decl is None or not decl.name:
            raise AssertionError(f"Missing FunctionTool declaration for {fn!r}")
        if decl.name in _GENERIC_WRAPPER_NAMES:
            raise AssertionError(f"Clobbered tool declaration name: {decl.name!r}")
        raw_schema = decl.parameters_json_schema or {}
        props = raw_schema.get("properties", {}) if isinstance(raw_schema, Mapping) else {}
        if "args" in props or "kwargs" in props:
            raise AssertionError(f"Tool {decl.name!r} leaked *args/**kwargs in schema")
        schemas[decl.name] = sorted(props.keys())
    return schemas


def run_scripted_workflow_trace(
    prompt: str,
    cfg: OkfConfig,
    *,
    model: Any,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> dict[str, Any]:
    """Build `okf_capstone_workflow` with `model` and execute it through `InMemoryRunner`."""
    wf = workflow_mod.build_workflow(
        model=model,
        cfg=cfg,
        dlp_client=dlp_client,
        ma_client=ma_client,
    )

    async def _run() -> list[Any]:
        runner = InMemoryRunner(node=wf, app_name="okf_l07_3_solution")
        return await runner.run_debug(prompt, quiet=True)

    events = asyncio.run(_run())
    authors = [str(getattr(ev, "author", "")) for ev in events]
    return {
        "workflow_name": wf.name,
        "runner_class": InMemoryRunner.__name__,
        "event_count": len(events),
        "stage_authors": authors,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline check.")
    parser.parse_args(list(argv) if argv is not None else None)

    from tests.fakes import ScriptedLlm

    loaded = load_config()
    cfg = OkfConfig(project_id=loaded.project_id if loaded.is_valid_project else "acme-analytics-prod")

    boundaries = audit_adk_package_boundaries()
    assert all(boundaries.values()), f"Package boundary check failed: {boundaries}"

    schemas = verify_tool_schema_preservation(
        (
            navigator_mod.scan_okf_concepts,
            navigator_mod.inspect_okf_concept,
            navigator_mod.list_hosted_mcp_allowlist,
            analyst_mod.verify_sql_attestation,
            enricher_mod.plan_enrichment_write,
        )
    )
    assert "context_budget" in schemas["scan_okf_concepts"]
    assert "dry_run" in schemas["plan_enrichment_write"]

    llm = ScriptedLlm(
        responses=[
            "Located computations/gross-margin-period.",
            "Attested 4-COGS query passed sql_equality.",
            "Q1 gross margin is 44.66% with attested provenance.",
        ]
    )
    trace = run_scripted_workflow_trace("Report Q1 gross margin.", cfg, model=llm)
    assert trace["event_count"] >= 3 and len(llm.recorded_requests) >= 3

    print(
        json.dumps(
            {
                "lesson": "07.3",
                "status": "verified",
                "boundaries": boundaries,
                "schemas": schemas,
                "trace": trace,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
