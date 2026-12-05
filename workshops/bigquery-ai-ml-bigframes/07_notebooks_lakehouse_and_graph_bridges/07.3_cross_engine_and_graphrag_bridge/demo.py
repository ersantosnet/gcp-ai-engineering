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
"""Lesson 07.3 Demo: Cross-Engine Decision Guide & Hybrid Vector + ISO GQL GraphRAG.

Note: Managed BigQuery MCP `execute_sql_readonly` does not support GQL; execute
GraphRAG queries via `bq_ai_lab.sql_runner` (`google-cloud-bigquery`) or `%%bigquery --graph`.

Supports:
  --print-plan   Offline SQL/GQL render, guardrail validation, and engine selection rubric.
  --sql-dry-run  Live BigQuery dry-run byte estimation (USD 0.00 billed).
  (default)      Guarded live BigQuery Property Graph + VECTOR_SEARCH + GRAPH_TABLE run.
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
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

ENGINE_ROUTING_MATRIX: tuple[tuple[str, str, str], ...] = (
    ("Declarative GenAI SQL / RAG / TabFM / TimesFM", "BigQuery AI SQL", "Serverless SQL & Managed MCP"),
    ("Pythonic pandas / scikit-learn tabular pipelines", "BigFrames", "Compiles to SQL + Storage Read API"),
    ("Distributed PySpark ETL / Iceberg WAP / GPU ML", "Managed Spark / Spark Procedures", "See workshops/apache-spark-ml/"),
    ("Multi-hop entity fraud rings + Vector GraphRAG", "BigQuery Property Graph (ISO GQL)", "BigQuery SDK or %%bigquery --graph (not MCP)"),
)

DEMO_STEPS: tuple[tuple[str, str], ...] = (
    (
        "create_demo_graph_carriers",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carriers` AS
WITH carrier_memos AS (
  SELECT * FROM UNNEST([
    STRUCT(
      'PacificFreight' AS carrier_id,
      'West Coast Intermodal' AS fleet_profile,
      'Repeated bonded customs holds and port chassis bottlenecks reported at coastal freight transfer hubs.' AS risk_memo
    ),
    STRUCT(
      'MetroColdChain',
      'Refrigerated Pharmaceutical Logistics',
      'Temperature-controlled cold chain containers experienced reefer customs inspection delays and shared broker handoffs.'
    ),
    STRUCT(
      'HeartlandExpress',
      'Midwest Dry Van Regional',
      'Standard regional dry-van linehaul with predictable dock turnarounds and low customs exposure.'
    ),
    STRUCT(
      'ApexIntermodal',
      'National Rail and Air Freight',
      'High-value multimodal freight transfers sharing cross-dock terminals with bonded customs carriers.'
    )
  ])
)
SELECT
  carrier_id,
  fleet_profile,
  risk_memo,
  AI.EMBED(risk_memo, endpoint => 'text-embedding-005').result AS memo_embedding
FROM carrier_memos
""".strip(),
    ),
    (
        "create_demo_graph_hubs",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_hubs` AS
SELECT
  origin_hub AS hub_id,
  COUNT(*) AS outbound_shipments,
  ROUND(AVG(transit_hours), 2) AS avg_outbound_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY origin_hub
""".strip(),
    ),
    (
        "create_demo_graph_carrier_hub_edges",
        """
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carrier_hub_edges` AS
SELECT
  CONCAT(carrier, '__', origin_hub) AS edge_id,
  carrier AS carrier_id,
  origin_hub AS hub_id,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  SUM(delay_flag) AS delayed_count
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`
GROUP BY carrier, origin_hub
""".strip(),
    ),
    (
        "create_demo_logistics_fraud_graph",
        """
CREATE OR REPLACE PROPERTY GRAPH `${PROJECT_ID}.${BQ_DATASET}.demo_logistics_fraud_graph`
  NODE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carriers` AS Carrier
      KEY (carrier_id)
      LABEL Carrier
      PROPERTIES (carrier_id, fleet_profile, risk_memo),
    `${PROJECT_ID}.${BQ_DATASET}.demo_graph_hubs` AS Hub
      KEY (hub_id)
      LABEL Hub
      PROPERTIES (hub_id, outbound_shipments, avg_outbound_hours)
  )
  EDGE TABLES (
    `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carrier_hub_edges` AS ShipsThrough
      KEY (edge_id)
      SOURCE KEY (carrier_id) REFERENCES Carrier (carrier_id)
      DESTINATION KEY (hub_id) REFERENCES Hub (hub_id)
      LABEL SHIPS_THROUGH
      PROPERTIES (edge_id, shipment_count, avg_transit_hours, delayed_count)
  )
""".strip(),
    ),
    (
        "run_hybrid_vector_graphrag",
        """
WITH semantic_seeds AS (
  SELECT
    base.carrier_id,
    base.risk_memo,
    ROUND(distance, 4) AS cosine_distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_graph_carriers`,
    'memo_embedding',
    (
      SELECT AI.EMBED(
        'bonded customs hold delays and cold chain broker risk',
        endpoint => 'text-embedding-005'
      ).result AS embedding
    ),
    top_k => 2,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
),
two_hop_rings AS (
  SELECT
    s.carrier_id AS seed_carrier,
    s.cosine_distance,
    g.shared_hub,
    g.counterparty_carrier,
    g.combined_delayed_count
  FROM semantic_seeds AS s
  JOIN GRAPH_TABLE(
    `${PROJECT_ID}.${BQ_DATASET}.demo_logistics_fraud_graph`
    MATCH (c1:Carrier)-[e1:SHIPS_THROUGH]->(h:Hub)<-[e2:SHIPS_THROUGH]-(c2:Carrier)
    WHERE c1.carrier_id != c2.carrier_id
    COLUMNS (
      c1.carrier_id AS src_carrier,
      h.hub_id AS shared_hub,
      c2.carrier_id AS counterparty_carrier,
      e1.delayed_count + e2.delayed_count AS combined_delayed_count
    )
  ) AS g
    ON s.carrier_id = g.src_carrier
  ORDER BY g.combined_delayed_count DESC, s.cosine_distance ASC
  LIMIT 8
),
graph_context AS (
  SELECT
    STRING_AGG(
      CONCAT(
        seed_carrier,
        ' (dist=', CAST(cosine_distance AS STRING), ') --[SHIPS_THROUGH]--> ',
        shared_hub,
        ' <--[SHIPS_THROUGH]-- ',
        counterparty_carrier,
        ' (combined_delays=', CAST(combined_delayed_count AS STRING), ')'
      ),
      '\\n'
    ) AS subgraph_paths
  FROM two_hop_rings
)
SELECT
  subgraph_paths,
  AI.GENERATE(
    CONCAT(
      'You are a Logistics Risk Analyst. Using ONLY these 2-hop graph paths, summarize the top shared-hub concentration risk in two sentences:\\n',
      subgraph_paths
    ),
    endpoint => 'gemini-3.8-flash',
    model_params => JSON '{"generation_config": {"temperature": 0.1, "max_output_tokens": 128}}'
  ).result AS graphrag_risk_brief
FROM graph_context
""".strip(),
    ),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 07.3 Demo: Cross-Engine Decision Guide & ISO GQL GraphRAG."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Render SQL/GQL and engine routing matrix offline without calling GCP APIs.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free BigQuery dry-run byte estimation on independent SQL steps.",
    )
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 07.3 Demo Plan (Offline Render & Guardrail Audit) ===")
    print("Cross-Engine Decision Matrix:")
    for workload, engine, note in ENGINE_ROUTING_MATRIX:
        print(f"  - {workload} -> {engine} ({note})")

    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [guard=OK] ---")
        print(rendered)

    finops = estimate_workload_cost(
        bytes_scanned=10_485_760,
        tables_referenced=3,
        prompt_tokens=600,
        output_tokens=120,
        model=cfg.gemini_model,
    )
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(
        f"=== Lesson 07.3 SQL Dry-Run (USD 0.00 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    deferred = {"create_demo_logistics_fraud_graph", "run_hybrid_vector_graphrag"}
    total_bytes = 0
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        if step_name in deferred:
            print(f"Step {idx} ({step_name}): deferred until node/edge tables exist live.")
            continue
        est = dry_run_query(raw_sql, cfg)
        total_bytes += est.total_bytes_processed
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"est_usd=${est.estimated_usd:.6f}"
        )
    print(f"Total dry-run bytes across independent steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 07.3 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    table_steps = {
        "create_demo_graph_carriers": "demo_graph_carriers",
        "create_demo_graph_hubs": "demo_graph_hubs",
        "create_demo_graph_carrier_hub_edges": "demo_graph_carrier_hub_edges",
    }
    for idx, (step_name, raw_sql) in enumerate(DEMO_STEPS, start=1):
        res = execute_query_guarded(raw_sql, cfg, max_bytes_billed=cfg.max_bytes_billed)
        rows = [dict(r) for r in res] if res is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name in table_steps:
            record_resource(
                "bq_table",
                f"{cfg.project_id}.{cfg.bq_dataset}.{table_steps[step_name]}",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.3", "scope": "demo"},
            )
        elif step_name == "create_demo_logistics_fraud_graph":
            record_resource(
                "bq_property_graph",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_logistics_fraud_graph",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "07.3", "scope": "demo"},
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env())
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
