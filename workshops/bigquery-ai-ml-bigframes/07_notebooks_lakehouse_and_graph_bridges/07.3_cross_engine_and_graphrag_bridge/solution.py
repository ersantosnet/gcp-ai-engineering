#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 07.3 Solution: Cross-Engine Selector & Hybrid Vector + ISO GQL GraphRAG.

Uses `solution_` prefixed tables and Property Graph so concurrent runs never collide with `demo_`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)


def recommend_compute_engine(workload_kind: str) -> str:
    """Route a workload kind deterministically to its optimal cloud compute engine."""
    norm = (workload_kind or "").strip().lower()
    mapping = {
        "genai_sql": "bigquery_ai_sql",
        "rag_sql": "bigquery_ai_sql",
        "pandas_ml": "bigframes",
        "bigframes_python": "bigframes",
        "iceberg_wap": "managed_spark",
        "pyspark_etl": "managed_spark",
        "multi_hop_graphrag": "bigquery_graph",
        "fraud_ring": "bigquery_graph",
    }
    if norm not in mapping:
        raise ValueError(f"Unknown workload_kind {workload_kind!r}; expected one of {sorted(mapping)}.")
    return mapping[norm]


def build_graphrag_steps(cfg: BqAiConfig) -> list[tuple[str, str]]:
    """Return validated SQL + ISO GQL steps for `solution_logistics_graph` GraphRAG."""
    del cfg
    return [
        (
            "create_solution_graph_carriers",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_carriers` AS
WITH memos AS (
  SELECT * FROM UNNEST([
    STRUCT('PacificFreight' AS carrier_id, 'Coastal port chassis and customs clearance backlog risk' AS risk_memo),
    STRUCT('MetroColdChain', 'Cold-chain thermal excursion and bonded customs inspection delays'),
    STRUCT('HeartlandExpress', 'Regional dry-van highway routes with stable on-time SLA'),
    STRUCT('ApexIntermodal', 'Intermodal air-rail hub cross-dock transfers with bonded freight overlap')
  ])
)
SELECT
  carrier_id,
  risk_memo,
  AI.EMBED(risk_memo, endpoint => 'text-embedding-005').result AS memo_embedding
FROM memos
""".strip(),
        ),
        (
            "create_solution_graph_hubs",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_hubs` AS
SELECT
  dest_hub AS hub_id,
  COUNT(*) AS inbound_shipments,
  ROUND(AVG(transit_hours), 2) AS avg_inbound_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY dest_hub
""".strip(),
        ),
        (
            "create_solution_graph_edges",
            """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_edges` AS
SELECT
  CONCAT(carrier, '__', dest_hub) AS edge_id,
  carrier AS carrier_id,
  dest_hub AS hub_id,
  COUNT(*) AS shipment_count,
  SUM(delay_flag) AS delayed_count
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY carrier, dest_hub
""".strip(),
        ),
        (
            "create_solution_logistics_graph",
            """
CREATE OR REPLACE PROPERTY GRAPH `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_graph`
  NODE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.solution_graph_carriers` AS Carrier
      KEY (carrier_id)
      LABEL Carrier
      PROPERTIES (carrier_id, risk_memo),
    `${PROJECT_ID}.${BQ_DATASET}.solution_graph_hubs` AS Hub
      KEY (hub_id)
      LABEL Hub
      PROPERTIES (hub_id, inbound_shipments, avg_inbound_hours)
  )
  EDGE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.solution_graph_edges` AS DeliversTo
      KEY (edge_id)
      SOURCE KEY (carrier_id) REFERENCES Carrier (carrier_id)
      DESTINATION KEY (hub_id) REFERENCES Hub (hub_id)
      LABEL DELIVERS_TO
      PROPERTIES (edge_id, shipment_count, delayed_count)
  )
""".strip(),
        ),
        (
            "query_solution_graphrag_rings",
            """
WITH vector_seeds AS (
  SELECT
    base.carrier_id,
    ROUND(distance, 4) AS cosine_distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_graph_carriers`,
    'memo_embedding',
    (
      SELECT AI.EMBED(
        'thermal excursion customs delay bonded cross-dock risk',
        endpoint => 'text-embedding-005'
      ).result AS embedding
    ),
    top_k => 2,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
)
SELECT
  s.carrier_id AS seed_carrier,
  s.cosine_distance,
  g.shared_dest_hub,
  g.linked_carrier,
  g.combined_delays
FROM vector_seeds AS s
JOIN GRAPH_TABLE(
  `${PROJECT_ID}.${BQ_DATASET}.solution_logistics_graph`
  MATCH (c1:Carrier)-[e1:DELIVERS_TO]->(h:Hub)<-[e2:DELIVERS_TO]-(c2:Carrier)
  WHERE c1.carrier_id != c2.carrier_id
  COLUMNS (
    c1.carrier_id AS src_carrier,
    h.hub_id AS shared_dest_hub,
    c2.carrier_id AS linked_carrier,
    e1.delayed_count + e2.delayed_count AS combined_delays
  )
) AS g
  ON s.carrier_id = g.src_carrier
ORDER BY g.combined_delays DESC, s.cosine_distance ASC
LIMIT 10
""".strip(),
        ),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 07.3 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render SQL/GQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        assert recommend_compute_engine("genai_sql") == "bigquery_ai_sql"
        assert recommend_compute_engine("pandas_ml") == "bigframes"
        assert recommend_compute_engine("iceberg_wap") == "managed_spark"
        assert recommend_compute_engine("multi_hop_graphrag") == "bigquery_graph"
        print("=== Lesson 07.3 Solution Plan (Offline) ===")
        for idx, (step_name, raw_sql) in enumerate(build_graphrag_steps(cfg), start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    steps = build_graphrag_steps(cfg)
    if args.sql_dry_run:
        print(f"=== Lesson 07.3 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        for idx, (step_name, raw_sql) in enumerate(steps, start=1):
            if step_name in {"create_solution_logistics_graph", "query_solution_graphrag_rings"}:
                print(f"Step {idx} ({step_name}): deferred until graph node/edge tables exist live.")
                continue
            est = dry_run_query(raw_sql, cfg)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 07.3 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    table_steps = {
        "create_solution_graph_carriers": "solution_graph_carriers",
        "create_solution_graph_hubs": "solution_graph_hubs",
        "create_solution_graph_edges": "solution_graph_edges",
    }
    ring_rows: list[dict[str, object]] = []
    for idx, (step_name, raw_sql) in enumerate(steps, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name in table_steps:
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.{table_steps[step_name]}",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.3", "scope": "solution"},
            )
        elif step_name == "create_solution_logistics_graph":
            record_resource(
                "bq_property_graph",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_logistics_graph",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.3", "scope": "solution"},
            )
        elif step_name == "query_solution_graphrag_rings":
            ring_rows = rows

    assert len(ring_rows) >= 1, "Expected >= 1 multi-hop carrier-hub GraphRAG match."
    print(f"Solution verified across {len(ring_rows)} shared-destination GraphRAG path(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
