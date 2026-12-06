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
"""Lesson 06.3 reference solution: `Chat` (v1) vs. `QueryData` (v1beta) routing & stream parser."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

import proto  # noqa: E402
from google.cloud import geminidataanalytics, geminidataanalytics_v1beta  # noqa: E402
from google.protobuf import struct_pb2  # noqa: E402
from kc_ai_lab.ca_client import (  # noqa: E402
    ALLOWED_CHAT_DATASOURCES,
    build_ca_job_labels,
    validate_query_data_engine,
)
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402


def route_analytics_rpc(engine: str) -> str:
    """Return `'chat_v1'` for BigQuery/Looker/Studio or `'query_data_v1beta'` for the 6 operational DBs."""
    normalized = (engine or "").strip().lower().replace("-", "_").replace(" ", "_")
    alias_map = {"bq": "bigquery", "looker_studio": "studio"}
    canonical = alias_map.get(normalized, normalized)
    if canonical in ALLOWED_CHAT_DATASOURCES:
        return "chat_v1"
    validate_query_data_engine(normalized)
    return "query_data_v1beta"


def build_operational_query_data_request(
    project_id: str,
    location: str,
    *,
    engine: str,
    prompt: str,
    resource_spec: Mapping[str, Any],
) -> geminidataanalytics_v1beta.QueryDataRequest:
    """Construct a `geminidataanalytics_v1beta.QueryDataRequest` after validating `engine`."""
    normalized = validate_query_data_engine(engine)
    if normalized == "alloydb_postgresql":
        refs = geminidataanalytics_v1beta.DatasourceReferences(
            alloydb=geminidataanalytics_v1beta.AlloyDbReference(
                database_reference=geminidataanalytics_v1beta.AlloyDbDatabaseReference(
                    project_id=project_id,
                    region=str(resource_spec["region"]),
                    cluster_id=str(resource_spec["cluster_id"]),
                    instance_id=str(resource_spec["instance_id"]),
                    database_id=str(resource_spec["database_id"]),
                    table_ids=list(resource_spec.get("table_ids", ())),
                )
            )
        )
    elif normalized == "spanner_googlesql":
        refs = geminidataanalytics_v1beta.DatasourceReferences(
            spanner_reference=geminidataanalytics_v1beta.SpannerReference(
                database_reference=geminidataanalytics_v1beta.SpannerDatabaseReference(
                    project_id=project_id,
                    instance_id=str(resource_spec["instance_id"]),
                    database_id=str(resource_spec["database_id"]),
                    table_ids=list(resource_spec.get("table_ids", ())),
                )
            )
        )
    else:
        raise ValueError(f"Exercise builder handles alloydb_postgresql and spanner_googlesql, got {normalized!r}.")

    return geminidataanalytics_v1beta.QueryDataRequest(
        parent=f"projects/{project_id}/locations/{location}",
        prompt=prompt,
        context=geminidataanalytics_v1beta.QueryDataContext(datasource_references=refs),
    )


def extract_stream_summary(messages: Iterable[geminidataanalytics.Message]) -> dict[str, list[Any]]:
    """Aggregate streamed `geminidataanalytics.Message` items into texts, SQL, Vega specs, and errors."""
    summary: dict[str, list[Any]] = {
        "texts": [],
        "generated_sql": [],
        "vega_specs": [],
        "errors": [],
    }
    for msg in messages:
        sm = msg.system_message
        if not sm:
            continue
        if sm.text and sm.text.parts:
            summary["texts"].extend(str(p) for p in sm.text.parts)
        if sm.data and sm.data.generated_sql:
            summary["generated_sql"].append(str(sm.data.generated_sql))
        if sm.chart and sm.chart.result and sm.chart.result.vega_config:
            chart_dict = proto.Message.to_dict(sm.chart.result, preserving_proto_field_name=True)
            if isinstance(chart_dict.get("vega_config"), dict):
                summary["vega_specs"].append(chart_dict["vega_config"])
        if sm.error and sm.error.text:
            summary["errors"].append(str(sm.error.text))
    return summary


def _verify_solution(project_id: str, location: str) -> dict[str, Any]:
    assert route_analytics_rpc("bigquery") == "chat_v1"
    assert route_analytics_rpc("looker") == "chat_v1"
    assert route_analytics_rpc("spanner_googlesql") == "query_data_v1beta"

    try:
        build_operational_query_data_request(
            project_id, location, engine="bigquery", prompt="test", resource_spec={}
        )
    except ValueError:
        bq_rejected = True
    else:
        raise AssertionError("BigQuery must be rejected by QueryData builder.")

    spanner_req = build_operational_query_data_request(
        project_id,
        location,
        engine="spanner_googlesql",
        prompt="Count active account holds.",
        resource_spec={
            "instance_id": "kc-ai-spanner",
            "database_id": "ledger_db",
            "table_ids": ["account_holds"],
        },
    )
    vega_struct = struct_pb2.Struct()
    vega_struct.update({"$schema": "https://vega.github.io/schema/vega-lite/v5.json", "mark": "bar"})
    sample_msgs = [
        geminidataanalytics.Message(
            system_message=geminidataanalytics.SystemMessage(
                data=geminidataanalytics.DataMessage(
                    generated_sql="SELECT region, SUM(net_amount) FROM `kc_ai_workshop.retail_fct_orders_certified` GROUP BY region"
                )
            )
        ),
        geminidataanalytics.Message(
            system_message=geminidataanalytics.SystemMessage(
                chart=geminidataanalytics.ChartMessage(
                    result=geminidataanalytics.ChartResult(vega_config=vega_struct)
                )
            )
        ),
    ]
    parsed = extract_stream_summary(sample_msgs)
    assert len(parsed["generated_sql"]) == 1 and parsed["vega_specs"][0]["mark"] == "bar"
    return {
        "bigquery_rejected_for_query_data": bq_rejected,
        "spanner_request_type": type(spanner_req).__name__,
        "labels": build_ca_job_labels(data_agent_id="kc-ai-retail-agent"),
        "parsed_counts": {k: len(v) for k, v in parsed.items()},
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline checks and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else "example-project"
        print(json.dumps({"lesson": "06.3_solution", **_verify_solution(proj, cfg.location)}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {
                "lesson": "06.3_solution",
                "project": cfg.masked_project_id,
                **_verify_solution(cfg.project_id, cfg.location),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
