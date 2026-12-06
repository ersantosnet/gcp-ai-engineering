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
"""Lesson 06.2 demo: `DataAgentServiceClient` (v1) context-as-code & ledger-tracked lifecycle."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

import proto  # noqa: E402
from google.cloud import geminidataanalytics  # noqa: E402
from google.protobuf import wrappers_pb2  # noqa: E402
from kc_ai_lab.ca_client import (  # noqa: E402
    build_bigquery_data_agent,
    build_example_query,
    build_schema_relationship,
    get_data_agent_client,
)
from kc_ai_lab.config import AIP122_ID_RE, MIN_BYTES_BILLED, KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.datasets import (  # noqa: E402
    RESTRICTED_TABLES,
    TRAP_TABLES,
    get_table_fqn,
    load_glossary_seed,
)
from kc_ai_lab.ledger import list_resources, mark_resource_status, record_resource  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402
from kc_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402

OWNER_TAG = "lesson-06.2"

CERTIFIED_DOMAIN_TABLES: tuple[str, ...] = (
    "retail_fct_orders_certified",
    "thelook_products_copy",
    "fintech_loan_ledger",
    "fintech_acct_balances",
    "hc_encounters",
    "hc_readmission_flags",
    "hc_provider_dim",
)

P1_NET_MARGIN_SQL = (
    "SELECT category, ROUND(SUM((sale_price - unit_cost) * quantity), 2) AS net_realized_margin_usd "
    "FROM `kc_ai_workshop.retail_fct_orders_certified` "
    "WHERE region = @region AND status NOT IN ('Cancelled', 'Returned') "
    "GROUP BY category ORDER BY net_realized_margin_usd DESC"
)

P1_DEFAULT_SQL = (
    "SELECT prod_seg_cd, COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1) AS regulatory_defaults, "
    "COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')) AS delinquent_30plus, "
    "ROUND(AVG(int_accr_bp / 10000.0), 4) AS avg_interest_rate_decimal "
    "FROM `kc_ai_workshop.fintech_loan_ledger` "
    "WHERE prod_seg_cd = @prod_seg_cd GROUP BY prod_seg_cd"
)


def build_glossary_term_payloads() -> list[dict[str, Any]]:
    """Map `data/glossary_seed.json` records into verified `GlossaryTerm` kwargs."""
    seed = load_glossary_seed()
    payloads: list[dict[str, Any]] = []
    for term in seed.get("terms", []):
        labels = [str(s) for s in term.get("synonyms", []) if str(s).strip()]
        payloads.append(
            {
                "display_name": str(term["display_name"]),
                "description": str(term["description"]),
                "labels": labels,
            }
        )
    return payloads


def build_create_agent_request(
    project_id: str,
    location: str,
    dataset: str,
    data_agent_id: str,
    *,
    max_bytes_billed: int = MIN_BYTES_BILLED,
) -> geminidataanalytics.CreateDataAgentRequest:
    """Build a fully validated `CreateDataAgentRequest` (`v1`) with explicit relationships."""
    if not AIP122_ID_RE.match(data_agent_id):
        raise ValueError(f"Invalid AIP-122 data_agent_id: {data_agent_id!r}")
    if max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(f"max_bytes_billed must be >= {MIN_BYTES_BILLED} (50 MiB).")

    for sql in (P1_NET_MARGIN_SQL, P1_DEFAULT_SQL):
        guard = validate_sql_guardrails(
            sql,
            readonly_only=True,
            max_bytes_billed=max_bytes_billed,
            blocked_tables=TRAP_TABLES | RESTRICTED_TABLES,
        )
        if not guard.ok:
            raise ValueError(f"ExampleQuery SQL rejected by sql_guard: {guard.errors}")

    example_queries = [
        build_example_query(
            "What is the Net Realized Margin by category for a region?",
            P1_NET_MARGIN_SQL,
            parameters=[
                {
                    "name": "region",
                    "description": "Sales region (North America, EMEA, APAC, LATAM)",
                    "data_type": "STRING",
                }
            ],
        ),
        build_example_query(
            "Show regulatory defaults, 30+ DPD delinquency, and decimal coupon rate by loan segment.",
            P1_DEFAULT_SQL,
            parameters=[
                {
                    "name": "prod_seg_cd",
                    "description": "Loan segment (SME, AUTO, MORTGAGE, PERSONAL)",
                    "data_type": "STRING",
                }
            ],
        ),
    ]

    table_refs = [(project_id, dataset, tbl) for tbl in CERTIFIED_DOMAIN_TABLES]
    agent = build_bigquery_data_agent(
        display_name="KC AI Mesh Certified Analyst",
        description="Context-as-code BigQuery Data Agent grounded in kc_ai_workshop certified tables.",
        system_instruction=(
            "Use verified ExampleQuery templates for Net Realized Margin and Regulatory Default. "
            "Never query tmp_retail_revenue_dump_v2, stg_pii_leak_demo, or RESTRICTED_PII tables. "
            "Round currency to 2 decimals and explain excluded statuses."
        ),
        table_refs=table_refs,
        example_queries=example_queries,
        glossary_terms=build_glossary_term_payloads(),
        data_agent_id=data_agent_id,
    )

    relationships = [
        build_schema_relationship(
            get_table_fqn(project_id, dataset, "hc_encounters"),
            "encounter_id",
            get_table_fqn(project_id, dataset, "hc_readmission_flags"),
            "encounter_id",
        ),
        build_schema_relationship(
            get_table_fqn(project_id, dataset, "hc_encounters"),
            "provider_id",
            get_table_fqn(project_id, dataset, "hc_provider_dim"),
            "provider_id",
        ),
        build_schema_relationship(
            get_table_fqn(project_id, dataset, "fintech_loan_ledger"),
            "acct_id",
            get_table_fqn(project_id, dataset, "fintech_acct_balances"),
            "acct_id",
        ),
    ]
    ctx = agent.data_analytics_agent.published_context
    ctx.schema_relationships.extend(relationships)
    ctx.options = geminidataanalytics.ConversationOptions(
        datasource=geminidataanalytics.DatasourceOptions(
            big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=max_bytes_billed)
        )
    )
    agent.bigquery_agent_analytics_enabled = False

    return geminidataanalytics.CreateDataAgentRequest(
        parent=f"projects/{project_id}/locations/{location}",
        data_agent_id=data_agent_id,
        data_agent=agent,
    )


def summarize_request(req: geminidataanalytics.CreateDataAgentRequest) -> dict[str, Any]:
    """Return a compact JSON-serializable summary of a `CreateDataAgentRequest`."""
    as_dict = proto.Message.to_dict(req, preserving_proto_field_name=True)
    ctx = req.data_analytics_agent.published_context if hasattr(req, "data_analytics_agent") else req.data_agent.data_analytics_agent.published_context
    return {
        "parent": req.parent,
        "data_agent_id": req.data_agent_id,
        "display_name": req.data_agent.display_name,
        "labels": dict(req.data_agent.labels),
        "table_count": len(ctx.datasource_references.bq.table_references),
        "example_query_count": len(ctx.example_queries),
        "glossary_term_count": len(ctx.glossary_terms),
        "schema_relationship_count": len(ctx.schema_relationships),
        "max_bytes_billed": int(ctx.options.datasource.big_query_max_billed_bytes),
        "serialized_bytes": len(json.dumps(as_dict, sort_keys=True).encode("utf-8")),
    }


def run_live_lifecycle(cfg: KcAiConfig) -> dict[str, Any]:
    """Create, retrieve, and deterministically delete a temporary Data Agent with ledger logging."""
    agent_id = f"kc-ai-demo-{uuid.uuid4().hex[:8]}"
    req = build_create_agent_request(
        cfg.project_id,
        cfg.location,
        cfg.bq_dataset,
        agent_id,
        max_bytes_billed=cfg.max_bytes_billed,
    )
    client = get_data_agent_client(cfg)
    expected_name = f"projects/{cfg.project_id}/locations/{cfg.location}/dataAgents/{agent_id}"
    created_name = expected_name
    created = False
    try:
        op_or_agent = client.create_data_agent(request=req)
        agent_obj = op_or_agent.result(timeout=120) if hasattr(op_or_agent, "result") else op_or_agent
        created_name = str(getattr(agent_obj, "name", "") or expected_name)
        created = True
        record_resource(
            "data_agent",
            created_name,
            owner_tag=OWNER_TAG,
            metadata={"display_name": req.data_agent.display_name, "data_agent_id": agent_id},
        )
        fetched = client.get_data_agent(
            request=geminidataanalytics.GetDataAgentRequest(name=created_name)
        )
        return {
            "status": "VERIFIED_AND_CLEANING_UP",
            "agent_id": agent_id,
            "fetched_display_name": fetched.display_name,
            "example_queries": len(fetched.data_analytics_agent.published_context.example_queries),
        }
    finally:
        if created:
            try:
                del_op = client.delete_data_agent(
                    request=geminidataanalytics.DeleteDataAgentRequest(name=created_name)
                )
                if hasattr(del_op, "result"):
                    del_op.result(timeout=120)
                mark_resource_status(
                    "data_agent",
                    created_name,
                    "DELETED",
                    expected_owner_tag=OWNER_TAG,
                )
            except Exception as del_exc:
                mark_resource_status(
                    "data_agent",
                    created_name,
                    "FAILED",
                    expected_owner_tag=OWNER_TAG,
                    error=str(del_exc),
                )
                raise


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print proto spec summary and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Verify protos & temp ledger offline and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else "example-project"
        agent_id = "kc-ai-mesh-analyst"
        req = build_create_agent_request(
            proj,
            cfg.location,
            cfg.bq_dataset,
            agent_id,
            max_bytes_billed=cfg.max_bytes_billed,
        )
        summary = summarize_request(req)
        # Mask project ID in serialized output if a real local .env project was loaded.
        if cfg.is_valid_project:
            summary["parent"] = f"projects/{cfg.masked_project_id}/locations/{cfg.location}"
        if args.dry_run:
            with tempfile.TemporaryDirectory() as tmp_dir:
                tmp_ledger = Path(tmp_dir) / "state.json"
                res_id = f"projects/example-project/locations/{cfg.location}/dataAgents/{agent_id}"
                record_resource("data_agent", res_id, owner_tag=OWNER_TAG, ledger_path=tmp_ledger)
                mark_resource_status(
                    "data_agent",
                    res_id,
                    "DELETED",
                    expected_owner_tag=OWNER_TAG,
                    ledger_path=tmp_ledger,
                )
                rows = list_resources(owner_tag=OWNER_TAG, status="DELETED", ledger_path=tmp_ledger)
                assert len(rows) == 1
            summary["dry_run_checks"] = {
                "proto_round_trip": "PASS",
                "nested_schema_relationship": hasattr(geminidataanalytics.Context, "SchemaRelationship"),
                "ledger_lifecycle": "PASS",
            }
        print(json.dumps({"lesson": "06.2", **summary}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("geminidataanalytics.googleapis.com", "bigquery.googleapis.com"),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    outcome = run_live_lifecycle(cfg)
    print(json.dumps({"project": cfg.masked_project_id, **outcome}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
