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
"""Lesson 06.3 demo: `Chat` (v1) streaming, Vega-Lite specs, `QueryData` (v1beta) guard, FinOps labels."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

import proto  # noqa: E402
from google.cloud import geminidataanalytics, geminidataanalytics_v1beta  # noqa: E402
from google.protobuf import wrappers_pb2  # noqa: E402
from kc_ai_lab.ca_client import (  # noqa: E402
    ALLOWED_QUERY_DATA_ENGINES,
    build_ca_job_labels,
    get_data_chat_client,
    validate_chat_datasources,
    validate_query_data_engine,
)
from kc_ai_lab.config import MIN_BYTES_BILLED, load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402
from kc_ai_lab.pricing import estimate_bq_scan_cost_usd  # noqa: E402
from kc_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402

FINOPS_SQL_PATH = Path(__file__).resolve().parent / "demo.sql"


def build_inline_bq_chat_request(
    project_id: str,
    location: str,
    dataset: str,
    prompt: str,
    *,
    table_id: str = "retail_fct_orders_certified",
    max_bytes_billed: int = MIN_BYTES_BILLED,
) -> geminidataanalytics.ChatRequest:
    """Build a stateless `v1` `ChatRequest` targeting BigQuery with a billing cap."""
    validate_chat_datasources(["bigquery"])
    if max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(f"max_bytes_billed must be >= {MIN_BYTES_BILLED} (50 MiB).")
    context = geminidataanalytics.Context(
        system_instruction=(
            "Compute Net Realized Margin as SUM((sale_price - unit_cost) * quantity) "
            "excluding status IN ('Cancelled', 'Returned'). Produce a Vega-Lite bar chart "
            "when comparing regions or categories."
        ),
        datasource_references=geminidataanalytics.DatasourceReferences(
            bq=geminidataanalytics.BigQueryTableReferences(
                table_references=[
                    geminidataanalytics.BigQueryTableReference(
                        project_id=project_id,
                        dataset_id=dataset,
                        table_id=table_id,
                    )
                ]
            )
        ),
        options=geminidataanalytics.ConversationOptions(
            datasource=geminidataanalytics.DatasourceOptions(
                big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=max_bytes_billed)
            )
        ),
    )
    return geminidataanalytics.ChatRequest(
        parent=f"projects/{project_id}/locations/{location}",
        messages=[
            geminidataanalytics.Message(
                user_message=geminidataanalytics.UserMessage(text=prompt)
            )
        ],
        inline_context=context,
    )


def build_v1beta_query_data_request(
    project_id: str,
    location: str,
    *,
    engine: str,
    prompt: str,
) -> geminidataanalytics_v1beta.QueryDataRequest:
    """Build a guarded `v1beta` `QueryDataRequest` for the 6 operational DB engines only."""
    normalized = validate_query_data_engine(engine)
    if normalized == "alloydb_postgresql":
        ds_refs = geminidataanalytics_v1beta.DatasourceReferences(
            alloydb=geminidataanalytics_v1beta.AlloyDbReference(
                database_reference=geminidataanalytics_v1beta.AlloyDbDatabaseReference(
                    project_id=project_id,
                    region="us-central1",
                    cluster_id="kc-ai-ops-cluster",
                    instance_id="kc-ai-ops-primary",
                    database_id="orders_oltp",
                    table_ids=["public.order_status_live"],
                )
            )
        )
    elif normalized == "spanner_googlesql":
        ds_refs = geminidataanalytics_v1beta.DatasourceReferences(
            spanner_reference=geminidataanalytics_v1beta.SpannerReference(
                database_reference=geminidataanalytics_v1beta.SpannerDatabaseReference(
                    project_id=project_id,
                    instance_id="kc-ai-spanner-inst",
                    database_id="ledger_db",
                    table_ids=["account_holds"],
                )
            )
        )
    else:
        ds_refs = geminidataanalytics_v1beta.DatasourceReferences(
            cloud_sql_reference=geminidataanalytics_v1beta.CloudSqlReference(
                database_reference=geminidataanalytics_v1beta.CloudSqlDatabaseReference(
                    project_id=project_id,
                    region="us-central1",
                    instance_id="kc-ai-sql-inst",
                    database_id="ops_db",
                    table_ids=["tickets"],
                )
            )
        )
    return geminidataanalytics_v1beta.QueryDataRequest(
        parent=f"projects/{project_id}/locations/{location}",
        prompt=prompt,
        context=geminidataanalytics_v1beta.QueryDataContext(datasource_references=ds_refs),
    )


def parse_chat_stream(messages: Iterable[geminidataanalytics.Message]) -> dict[str, Any]:
    """Parse streamed `v1` `Message` frames into text, SQL, Vega-Lite specs, and errors."""
    texts: list[str] = []
    sql_queries: list[str] = []
    vega_specs: list[dict[str, Any]] = []
    errors: list[str] = []

    for msg in messages:
        sys_msg = msg.system_message
        if not sys_msg:
            continue
        if sys_msg.text and sys_msg.text.parts:
            texts.extend(str(part) for part in sys_msg.text.parts)
        if sys_msg.data and sys_msg.data.generated_sql:
            sql_queries.append(str(sys_msg.data.generated_sql))
        if sys_msg.chart and sys_msg.chart.result and sys_msg.chart.result.vega_config:
            chart_dict = proto.Message.to_dict(
                sys_msg.chart.result, preserving_proto_field_name=True
            )
            if isinstance(chart_dict.get("vega_config"), dict):
                vega_specs.append(chart_dict["vega_config"])
        if sys_msg.error and sys_msg.error.text:
            errors.append(str(sys_msg.error.text))

    return {
        "texts": texts,
        "generated_sql": sql_queries,
        "vega_specs": vega_specs,
        "errors": errors,
    }


def verify_engine_matrix(project_id: str, location: str) -> dict[str, Any]:
    """Confirm all 6 operational engines pass and BigQuery/Looker/Studio raise ValueError."""
    accepted = [validate_query_data_engine(eng) for eng in sorted(ALLOWED_QUERY_DATA_ENGINES)]
    rejected: dict[str, str] = {}
    for disallowed in ("bigquery", "looker", "studio"):
        try:
            validate_query_data_engine(disallowed)
        except ValueError as exc:
            rejected[disallowed] = str(exc)
        else:
            raise AssertionError(f"Expected QueryData guard to reject {disallowed!r}.")

    alloy_req = build_v1beta_query_data_request(
        project_id,
        location,
        engine="alloydb_postgresql",
        prompt="List the 10 most recent pending orders.",
    )
    return {
        "allowed_query_data_engines": accepted,
        "rejected_analytical_engines": rejected,
        "sample_v1beta_request_type": type(alloy_req).__name__,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print RPC routing plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline proto, guard, and SQL checks.")
    parser.add_argument(
        "--prompt",
        default="Show Net Realized Margin by region and plot a bar chart.",
        help="Natural-language prompt for the v1 Chat stream.",
    )
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else "example-project"
        chat_req = build_inline_bq_chat_request(
            proj,
            cfg.location,
            cfg.bq_dataset,
            args.prompt,
            max_bytes_billed=cfg.max_bytes_billed,
        )
        labels = build_ca_job_labels(data_agent_id="kc-ai-retail-agent", extra={"env": "workshop"})
        finops_sql = FINOPS_SQL_PATH.read_text(encoding="utf-8")
        sql_res = validate_sql_guardrails(
            finops_sql,
            readonly_only=True,
            max_bytes_billed=cfg.max_bytes_billed,
        )
        assert sql_res.ok, f"FinOps demo.sql failed sql_guard: {sql_res.errors}"
        report = {
            "lesson": "06.3",
            "chat_v1_request": {
                "type": type(chat_req).__name__,
                "parent": f"projects/{cfg.masked_project_id or 'example-project'}/locations/{cfg.location}",
                "table_count": len(chat_req.inline_context.datasource_references.bq.table_references),
                "max_bytes_billed": int(
                    chat_req.inline_context.options.datasource.big_query_max_billed_bytes
                ),
            },
            "finops_labels": labels,
            "finops_sql_guard_ok": sql_res.ok,
            "cost_per_100mib_usd": estimate_bq_scan_cost_usd(cfg.max_bytes_billed),
            "query_data_v1beta_guard": verify_engine_matrix(proj, cfg.location),
        }
        print(json.dumps(report, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(
            check_live_apis=True,
            required_apis=("geminidataanalytics.googleapis.com", "bigquery.googleapis.com"),
        )
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    chat_client = get_data_chat_client(cfg, use_v1beta_for_query_data=False)
    chat_req = build_inline_bq_chat_request(
        cfg.project_id,
        cfg.location,
        cfg.bq_dataset,
        args.prompt,
        max_bytes_billed=cfg.max_bytes_billed,
    )
    stream = chat_client.chat(request=chat_req, timeout=120.0)
    parsed = parse_chat_stream(stream)
    print(
        json.dumps(
            {
                "project": cfg.masked_project_id,
                "finops_labels": build_ca_job_labels(data_agent_id="kc-ai-retail-agent"),
                **parsed,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
