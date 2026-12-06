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
"""Lesson 09.3 [LIVE-OPT-IN]: Gemini Enterprise Federated Query, Workflows, acl_info & Traces."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GEMINI_PRO_MODEL,
    LakehouseConfig,
    resolve_model_location,
)

EXEC_TAG = "LIVE-OPT-IN"
LESSON_DIR = Path(__file__).resolve().parent
MAX_BLENDED_DATA_STORES = 50
REQUIRED_VPCSC_SERVICES: frozenset[str] = frozenset(
    {
        "discoveryengine.googleapis.com",
        "bigquery.googleapis.com",
        "biglake.googleapis.com",
        "dataplex.googleapis.com",
        "storage.googleapis.com",
    }
)
KC_DUAL_LIST_SERVICES: frozenset[str] = frozenset(
    {"bigquery.googleapis.com", "storage.googleapis.com"}
)
CANONICAL_TRACE_SPAN_NAMES: tuple[str, ...] = (
    "/AssistantService.StreamAssist",
    "invoke_agent",
    "execute_tool federated_search",
    "invoke_connector bigquery_federated_mcp",
    'apply_guardrail "Google Cloud Model Armor"',
)
PREREQUISITE_NOTE = (
    "Live Gemini Enterprise Federated Query apps, Workforce Identity Pools, custom MCP "
    "organization-policy exemptions, and VPC-SC perimeters require an active Gemini Enterprise "
    "license, discoveryengine.googleapis.com, and Org Policy Admin permissions. "
    "Executing local contract validations only; no cloud mutations performed."
)


def build_federated_query_connector_spec(cfg: LakehouseConfig) -> dict[str, Any]:
    """Build a zero-copy Gemini Enterprise Federated Query Mode connector contract."""
    return {
        "connector_mode": "FEDERATED_QUERY_MCP",
        "zero_copy": True,
        "supported_data_cloud_sources": ["bigquery", "spanner", "cloud_sql", "alloydb"],
        "auth_delegation": "end_user_credentials",
        "knowledge_catalog_auto_enabled": True,
        "knowledge_catalog_access": "read_only",
        "context_set_uri": (
            f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
            "/entryGroups/retail-revenue-context"
        ),
        "data_store_access_control_enabled": True,
        "required_user_role": "roles/discoveryengine.agentspaceUser",
        "custom_mcp_policy": {
            "disabled_by_default": True,
            "requires_org_policy_admin_exemption": True,
            "discovery_method": "tools/list",
            "agent_registry_endpoint": "https://agentregistry.googleapis.com/mcp",
            "required_caller_role": "roles/mcp.toolUser",
        },
        "ingested_doc_store_acl": {
            "aclEnabled": "true",
            "identity_provider": "workforce_identity_pool",
            "acl_column": "acl_info",
            "cross_project_discovery_sa_role": "roles/bigquery.dataViewer",
        },
        "models": {
            "routing_model": DEFAULT_GEMINI_MODEL,
            "routing_location": resolve_model_location(DEFAULT_GEMINI_MODEL, default_region=cfg.region),
            "synthesis_model": DEFAULT_GEMINI_PRO_MODEL,
            "synthesis_location": resolve_model_location(DEFAULT_GEMINI_PRO_MODEL, default_region=cfg.region),
        },
    }


def build_workflow_builder_spec(cfg: LakehouseConfig) -> dict[str, Any]:
    """Build a Workflow Builder blueprint published to Agent Gallery with HITL approval."""
    return {
        "name": "executive_variance_triage_workflow",
        "gallery_scope": "From your organization",
        "gallery_filters": [
            "Made by Google",
            "From your organization",
            "Your agents",
            "Marketplace",
        ],
        "trigger": {"type": "connector_event", "source": "looker_triggered_alert"},
        "steps": [
            {
                "id": "fetch_context",
                "kind": "mcp_tool_step",
                "server": "https://dataplex.googleapis.com/mcp",
                "tool": "lookup_context",
                "read_only": True,
            },
            {
                "id": "federated_analysis",
                "kind": "gemini_agent_step",
                "model": DEFAULT_GEMINI_MODEL,
                "dynamic_mcp_tools": ["https://bigquery.googleapis.com/mcp"],
                "region": cfg.bq_location,
            },
            {
                "id": "synthesis_review",
                "kind": "gemini_agent_step",
                "model": DEFAULT_GEMINI_PRO_MODEL,
                "branch_on": "abs(variance_pct) >= 15.0",
            },
            {
                "id": "finance_hitl_approval",
                "kind": "human_in_the_loop",
                "approver_group": "global-finance-auditors@acme.example.com",
                "required_before_writeback": True,
            },
        ],
    }


def validate_blended_search_app(data_stores: Sequence[Mapping[str, Any]]) -> tuple[bool, list[str]]:
    """Verify blended search honors the 50-store cap and excludes unstructured BQ imports."""
    errors: list[str] = []
    if len(data_stores) > MAX_BLENDED_DATA_STORES:
        errors.append(
            f"Blended search supports at most {MAX_BLENDED_DATA_STORES} data stores; "
            f"got {len(data_stores)}."
        )
    for store in data_stores:
        if (
            store.get("source") == "bigquery"
            and store.get("mode") == "ingested"
            and store.get("data_type") == "unstructured"
        ):
            errors.append(
                f"Data store {store.get('id')!r}: blended search does not support unstructured "
                "data imported from BigQuery."
            )
    return (len(errors) == 0, errors)


def validate_trace_span_tree(spans: Sequence[Mapping[str, Any]]) -> tuple[bool, list[str]]:
    """Validate canonical Trace Explorer W3C span nesting, Model Armor link, and redaction."""
    errors: list[str] = []
    by_id = {str(s["span_id"]): s for s in spans}
    names = {str(s["name"]) for s in spans}

    for required in (
        "/AssistantService.StreamAssist",
        "invoke_agent",
        "execute_tool federated_search",
    ):
        if required not in names:
            errors.append(f"Missing required trace span: {required}")

    for span in spans:
        parent_id = span.get("parent_span_id")
        if parent_id is not None and str(parent_id) not in by_id:
            errors.append(f"Orphan span {span['span_id']!r} references missing parent {parent_id!r}.")
        if not bool(span.get("payload_redacted", False)):
            errors.append(
                f"Span {span['name']!r} has unredacted payload; keep sensitive-content logging off."
            )
        if str(span["name"]).startswith("apply_guardrail") and not span.get("sanitize_trace_id"):
            errors.append(
                f"Guardrail span {span['span_id']!r} missing SanitizeOperation trace correlation."
            )
    return (len(errors) == 0, errors)


def _sample_trace_contract() -> list[dict[str, Any]]:
    trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
    return [
        {"trace_id": trace_id, "span_id": "s1", "parent_span_id": None, "name": "/AssistantService.StreamAssist", "duration_ms": 840, "payload_redacted": True},
        {"trace_id": trace_id, "span_id": "s2", "parent_span_id": "s1", "name": "invoke_agent", "duration_ms": 790, "payload_redacted": True},
        {"trace_id": trace_id, "span_id": "s3", "parent_span_id": "s2", "name": 'apply_guardrail "Google Cloud Model Armor"', "duration_ms": 48, "payload_redacted": True, "sanitize_trace_id": trace_id},
        {"trace_id": trace_id, "span_id": "s4", "parent_span_id": "s2", "name": "execute_tool federated_search", "duration_ms": 410, "payload_redacted": True},
        {"trace_id": trace_id, "span_id": "s5", "parent_span_id": "s4", "name": "invoke_connector bigquery_federated_mcp", "duration_ms": 385, "payload_redacted": True},
    ]


def _run_local_contracts(cfg: LakehouseConfig) -> int:
    spec = build_federated_query_connector_spec(cfg)
    wf = build_workflow_builder_spec(cfg)
    blend_ok, blend_errs = validate_blended_search_app(
        [
            {"id": "bq_fed_gold", "source": "bigquery", "mode": "federated", "data_type": "structured"},
            {"id": "spanner_fed_ops", "source": "spanner", "mode": "federated", "data_type": "structured"},
        ]
    )
    bad_blend_ok, _ = validate_blended_search_app(
        [{"id": "bq_raw_pdfs", "source": "bigquery", "mode": "ingested", "data_type": "unstructured"}]
    )
    trace_ok, trace_errs = validate_trace_span_tree(_sample_trace_contract())
    assert blend_ok, blend_errs
    assert not bad_blend_ok
    assert trace_ok, trace_errs
    print(
        f"[CONTRACT PASS] mode={spec['connector_mode']} | auto_kc={spec['knowledge_catalog_auto_enabled']} "
        f"| workflow_steps={len(wf['steps'])} | blended_search_guard=OK | w3c_trace_spans=5/5 redacted"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    spec = build_federated_query_connector_spec(cfg)
    wf = build_workflow_builder_spec(cfg)
    trace_ok, _ = validate_trace_span_tree(_sample_trace_contract())
    assert trace_ok

    steps = (
        (
            "Federated Query Mode",
            f"Zero-copy MCP over {', '.join(spec['supported_data_cloud_sources'])} | auto Knowledge Catalog={spec['knowledge_catalog_auto_enabled']}",
        ),
        (
            "Custom MCP & Agent Registry",
            "disabled_by_default=True (requires Org Policy Admin) | tools/list discovery | roles/mcp.toolUser",
        ),
        (
            "Workflow Builder & Gallery",
            f"{wf['name']} ({len(wf['steps'])} steps incl. HITL approval) | models={DEFAULT_GEMINI_MODEL} + {DEFAULT_GEMINI_PRO_MODEL}",
        ),
        (
            "ACL & VPC-SC Perimeter",
            f"data_store_access_control=True + acl_info/aclEnabled='true' | {len(REQUIRED_VPCSC_SERVICES)} restricted APIs incl. discoveryengine.googleapis.com",
        ),
        (
            "Trace Explorer W3C Spans",
            "30-day Core Assistant retention | redacted payloads=True | Model Armor SanitizeOperation trace/spanId linked",
        ),
    )
    return run_lesson_cli(
        lesson_id="09.3",
        title="Gemini Enterprise Federated Query Mode, Workflows & Trace Explorer",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note=PREREQUISITE_NOTE,
        live_runner=_run_local_contracts,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
