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
"""Lesson 09.1 [LIVE-CORE]: Unified Semantic Layer — LookML, dbt MetricFlow & Context Sets."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import validate_dataplex_fqn  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded, render_sql_template  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
MAX_LOOKUP_CONTEXT_RESOURCES = 10
FORMAT_TOKEN_MULTIPLIERS: dict[str, float] = {
    "yaml": 1.00,
    "json": 1.22,
    "xml": 1.35,
}
REQUIRED_CONTEXT_SET_SLOTS: tuple[str, ...] = (
    "agents",
    "table-context",
    "concept",
    "knowledge-base",
    "learnings",
)


def build_lookml_model_spec(cfg: LakehouseConfig) -> dict[str, Any]:
    """Return a structured Looker LookML model, Explore, PDT, and datagroup specification."""
    return {
        "model": "lakehouse_retail_revenue",
        "connection": f"bigquery_{cfg.bq_location.replace('-', '_')}_oauth",
        "pdt_overrides": {
            "required_for_oauth": True,
            "temp_project": cfg.project_id,
            "temp_database": f"{cfg.bq_dataset}_looker_pdt_scratch",
            "service_account_note": (
                "Dedicated BigQuery SA required when connection uses OAuth so Looker's "
                "background regenerator can rebuild PDTs without an interactive user token."
            ),
        },
        "datagroup": {
            "name": "orders_gold_watermark",
            "sql_trigger": render_sql_template(
                "SELECT COALESCE(MAX(order_date), DATE '1970-01-01') "
                "FROM `${PROJECT_ID}.${BQ_DATASET}.sem_orders_metrics_v`",
                cfg,
            ),
            "max_cache_age": "4 hours",
        },
        "explore": {
            "name": "orders_semantic",
            "from": "orders_raw",
            "persist_with": "orders_gold_watermark",
            "joins": [
                {
                    "name": "customers",
                    "type": "inner",
                    "relationship": "many_to_one",
                    "sql_on": "${orders_raw.customer_id} = ${customers.customer_id}",
                }
            ],
            "pdt": {
                "kind": "native_derived_table",
                "explore_source": "orders_semantic",
                "persistence": "datagroup_trigger: orders_gold_watermark",
                "incremental": True,
                "increment_key": "order_date",
                "materialized_view_supported": True,
            },
            "measures": {
                "recognized_revenue_usd": {
                    "type": "sum",
                    "sql": "${TABLE}.total_usd",
                    "filters": {"status": "COMPLETED"},
                    "synonyms": ["net revenue", "recognized sales", "booked revenue"],
                },
                "completed_order_count": {
                    "type": "count_distinct",
                    "sql": "${TABLE}.order_id",
                    "filters": {"status": "COMPLETED"},
                },
            },
            "hidden_fields": ["payload_json", "internal_ingest_offset"],
        },
    }


def build_metricflow_import_spec(cfg: LakehouseConfig) -> dict[str, Any]:
    """Build a Knowledge Catalog Managed Connectivity dbt + MetricFlow IMPORT payload."""
    parent = f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
    return {
        "method": "POST",
        "url": f"https://dataplex.googleapis.com/v1/{parent}/metadataJobs?metadataJobId=dbt-metricflow-sync",
        "headers": {
            "x-goog-user-project": cfg.project_id,
            "Content-Type": "application/json",
        },
        "cli_equivalent": (
            f"gcloud alpha dataplex dbt metadata-jobs create dbt-metricflow-sync "
            f"--location={cfg.bq_location} --entry-group=dbt-semantic-layer "
            f"--manifest-uri=gs://{cfg.gcs_bucket}/dbt/manifest.json "
            f"--catalog-uri=gs://{cfg.gcs_bucket}/dbt/catalog.json"
        ),
        "body": {
            "type": "IMPORT",
            "importSpec": {
                "sourceStorageUri": f"gs://{cfg.gcs_bucket}/dbt/",
                "entrySyncMode": "FULL",
                "aspectSyncMode": "INCREMENTAL",
                "artifacts": [
                    "manifest.json",
                    "catalog.json",
                    "run_results.json",
                    "sources.json",
                ],
                "scope": {
                    "entryGroups": [f"{parent}/entryGroups/dbt-semantic-layer"],
                    "entryTypes": [
                        "dbt-model",
                        "metricflow-semantic-model",
                        "metricflow-metric",
                    ],
                },
            },
        },
    }


def build_context_set_manifest(cfg: LakehouseConfig) -> dict[str, Any]:
    """Construct a Knowledge Studio Context Set (`EntryGroup.type = 'context-set'`)."""
    parent = f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
    group_name = f"{parent}/entryGroups/retail-revenue-context"
    return {
        "entryGroup": {
            "name": group_name,
            "type": "context-set",
            "displayName": "Retail Revenue Certified Context Set",
        },
        "entries": {
            "agents": {
                "path": "agents",
                "entryType": "document",
                "summary": "Authoritative retail revenue grounding index; prefer Gold semantic views.",
            },
            "table-context": {
                "path": "assets/sem_orders_metrics_v",
                "linkType": "entryLinkTypes/reference",
                "targetFqn": f"{cfg.project_id}.{cfg.bq_dataset}.sem_orders_metrics_v",
                "icebergFqn": (
                    f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.gold_orders"
                ),
            },
            "concept": {
                "path": "documents/concepts/recognized_revenue_usd",
                "entryType": "document",
                "formula": "SUM(total_usd)",
                "requiredStatus": "COMPLETED",
                "joinKey": "orders_raw.customer_id = customers.customer_id",
            },
            "knowledge-base": {
                "path": "documents/policies/revenue_recognition_sop",
                "entryType": "document",
                "policy": "Exclude CANCELLED and PENDING orders; never join US public tables with us-central1.",
            },
            "learnings": {
                "path": "documents/learnings/prevent_region_join_fanout",
                "entryType": "document",
                "rule": "Never join orders_raw to customers on region; always join on customer_id.",
            },
        },
    }


def build_lookup_context_request(
    cfg: LakehouseConfig,
    resource_fqns: Sequence[str],
    *,
    context_budget: int = 4_000,
    output_format: Literal["yaml", "json", "xml"] = "yaml",
) -> dict[str, Any]:
    """Validate resources fail-closed and build a `projects.locations.lookupContext` REST request."""
    if output_format not in FORMAT_TOKEN_MULTIPLIERS:
        raise ValueError(f"Unsupported format {output_format!r}; choose yaml, json, or xml.")
    if not (1 <= len(resource_fqns) <= MAX_LOOKUP_CONTEXT_RESOURCES):
        raise ValueError(
            f"lookupContext accepts 1..{MAX_LOOKUP_CONTEXT_RESOURCES} resources; "
            f"got {len(resource_fqns)}."
        )
    if context_budget < 500:
        raise ValueError("context_budget must be >= 500 tokens.")

    validated: list[str] = []
    for fqn in resource_fqns:
        ok, reason = validate_dataplex_fqn(fqn)
        if not ok:
            raise ValueError(f"Blocked lookupContext resource {fqn!r}: {reason}")
        validated.append(fqn)

    parent = f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
    return {
        "method": "POST",
        "url": f"https://dataplex.googleapis.com/v1/{parent}:lookupContext",
        "mcp_endpoint": "https://dataplex.googleapis.com/mcp",
        "mcp_tool": "lookup_context",
        "headers": {
            "x-goog-user-project": cfg.project_id,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        "body": {
            "resources": validated,
            "options": {
                "format": output_format,
                "contextBudget": context_budget,
            },
        },
    }


def estimate_context_tokens(
    assets: Sequence[Mapping[str, Any]],
    *,
    index_tokens: int = 240,
    output_format: Literal["yaml", "json", "xml"] = "yaml",
    soft_budget: int = 4_000,
) -> dict[str, Any]:
    """Deterministically pack up to 10 prioritized assets inside `soft_budget` tokens."""
    mult = FORMAT_TOKEN_MULTIPLIERS[output_format]
    ranked = sorted(assets, key=lambda a: (int(a.get("priority", 99)), str(a.get("name", ""))))
    used = int(round(index_tokens * mult))
    included: list[str] = []
    dropped: list[str] = []

    for asset in ranked:
        raw_cost = (
            int(asset.get("schema_tokens", 0))
            + int(asset.get("join_tokens", 0))
            + int(asset.get("concept_tokens", 0))
            + int(asset.get("golden_tokens", 0))
        )
        scaled = int(round(raw_cost * mult))
        name = str(asset["name"])
        if len(included) < MAX_LOOKUP_CONTEXT_RESOURCES and (used + scaled) <= soft_budget:
            included.append(name)
            used += scaled
        else:
            dropped.append(name)

    return {
        "format": output_format,
        "soft_budget": soft_budget,
        "tokens_used": used,
        "utilization_pct": round((used / soft_budget) * 100.0, 2),
        "included_count": len(included),
        "included": included,
        "dropped": dropped,
    }


def compare_semantic_contracts(
    contracts: Sequence[Mapping[str, str]],
    *,
    canonical_layer: str = "context_set",
) -> list[dict[str, Any]]:
    """Compare LookML, MetricFlow, and SQL contracts against the canonical Context Set entry."""
    canon_by_metric = {
        c["metric"]: c for c in contracts if c.get("layer") == canonical_layer
    }
    findings: list[dict[str, Any]] = []
    for entry in contracts:
        if entry.get("layer") == canonical_layer:
            continue
        metric = entry["metric"]
        base = canon_by_metric.get(metric)
        if base is None:
            findings.append(
                {
                    "metric": metric,
                    "layer": entry["layer"],
                    "drifted_fields": ["missing_canonical_contract"],
                }
            )
            continue
        diffs = [
            field
            for field in ("formula", "required_status", "join_key")
            if entry.get(field, "").strip() != base.get(field, "").strip()
        ]
        if diffs:
            findings.append(
                {
                    "metric": metric,
                    "layer": entry["layer"],
                    "drifted_fields": diffs,
                }
            )
    return findings


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in sql_text.split(";") if s.strip()]
    for idx, stmt in enumerate(statements, start=1):
        rows = execute_query_guarded(stmt, cfg, readonly=(idx > 1))
        print(f"[LIVE] Statement {idx}/{len(statements)} succeeded ({len(rows)} rows returned).")
        if idx == len(statements) and rows:
            print(json.dumps(rows[:5], indent=2, default=str))

    req = build_lookup_context_request(
        cfg,
        [
            f"{cfg.project_id}.{cfg.bq_dataset}.sem_orders_metrics_v",
            f"{cfg.project_id}.lakehouse_silver.customers",
        ],
        context_budget=4_000,
        output_format="yaml",
    )
    print(f"[INFO] Validated lookupContext REST target: {req['url']} (format=yaml, max<=10)")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    lookml = build_lookml_model_spec(cfg)
    dbt_spec = build_metricflow_import_spec(cfg)
    ctx_set = build_context_set_manifest(cfg)
    assert tuple(ctx_set["entries"].keys()) == REQUIRED_CONTEXT_SET_SLOTS

    sample_assets = [
        {"name": "sem_orders_metrics_v", "priority": 1, "schema_tokens": 220, "join_tokens": 110, "concept_tokens": 180, "golden_tokens": 260},
        {"name": "customers", "priority": 2, "schema_tokens": 160, "join_tokens": 90, "concept_tokens": 80, "golden_tokens": 120},
        {"name": "gold_orders_iceberg", "priority": 3, "schema_tokens": 200, "join_tokens": 100, "concept_tokens": 140, "golden_tokens": 180},
    ]
    budget_yaml = estimate_context_tokens(sample_assets, output_format="yaml", soft_budget=4_000)
    drift = compare_semantic_contracts(
        [
            {"metric": "recognized_revenue_usd", "layer": "context_set", "formula": "SUM(total_usd)", "required_status": "COMPLETED", "join_key": "customer_id"},
            {"metric": "recognized_revenue_usd", "layer": "lookml", "formula": "SUM(total_usd)", "required_status": "COMPLETED", "join_key": "customer_id"},
            {"metric": "recognized_revenue_usd", "layer": "metricflow", "formula": "SUM(total_usd)", "required_status": "COMPLETED", "join_key": "customer_id"},
        ]
    )
    assert drift == []

    steps = (
        (
            "Looker LookML Model",
            f"model={lookml['model']} | datagroup={lookml['datagroup']['name']} | OAuth PDT overrides={lookml['pdt_overrides']['required_for_oauth']}",
        ),
        (
            "dbt MetricFlow Import",
            f"POST metadataJobs IMPORT ({len(dbt_spec['body']['importSpec']['artifacts'])} artifacts -> dbt-semantic-layer)",
        ),
        (
            "Knowledge Studio Context Set",
            f"type={ctx_set['entryGroup']['type']} | slots={', '.join(ctx_set['entries'].keys())}",
        ),
        (
            "lookupContext Budget (yaml)",
            f"{budget_yaml['tokens_used']}/{budget_yaml['soft_budget']} tokens ({budget_yaml['utilization_pct']}%) | included={budget_yaml['included_count']}/10 max",
        ),
        (
            "Cross-Layer Drift Gate",
            "0 drifted fields across context_set, lookml, and metricflow",
        ),
    )
    return run_lesson_cli(
        lesson_id="09.1",
        title="Unified Semantic Layer: LookML, dbt MetricFlow & Context Sets",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
