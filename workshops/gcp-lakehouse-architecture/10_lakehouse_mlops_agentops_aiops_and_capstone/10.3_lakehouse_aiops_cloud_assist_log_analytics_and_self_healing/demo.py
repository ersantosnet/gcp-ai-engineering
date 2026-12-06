#!/usr/bin/env python3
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
"""Lesson 10.3 [LIVE-CORE]: Cloud Assist, FOCUS FinOps, SecOps Log Analytics & Self-Healing."""

from __future__ import annotations

import json
import math
import sys
from collections import deque
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.catalog_ops import validate_dataplex_fqn  # noqa: E402
from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import iceberg_compaction_cost  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent


def compute_metric_zscore(
    baseline: Sequence[float],
    current_value: float,
    *,
    z_threshold: float = 3.0,
) -> dict[str, Any]:
    """Compute population z-score for FinOps or SecOps audit volume anomaly detection."""
    if len(baseline) < 2:
        raise ValueError("baseline requires at least 2 observations.")
    mean = sum(baseline) / len(baseline)
    variance = sum((x - mean) ** 2 for x in baseline) / len(baseline)
    std = math.sqrt(variance)
    if std == 0.0:
        z = 0.0 if current_value == mean else math.copysign(float("inf"), current_value - mean)
    else:
        z = (current_value - mean) / std
    return {
        "mean": round(mean, 3),
        "std": round(std, 3),
        "current": round(current_value, 3),
        "z_score": round(z, 2) if math.isfinite(z) else z,
        "anomalous": z >= z_threshold,
    }


def trace_lineage_blast_radius(
    root_fqn: str,
    edges: Sequence[tuple[str, str]],
) -> dict[str, Any]:
    """Fail-closed FQN validation followed by cycle-safe OpenLineage downstream BFS."""
    ok, reason = validate_dataplex_fqn(root_fqn)
    if not ok:
        raise ValueError(f"Refusing lineage RCA for {root_fqn!r}: {reason}")
    adj: dict[str, list[str]] = {}
    for src, dst in edges:
        adj.setdefault(src, []).append(dst)
    seen: set[str] = set()
    queue: deque[str] = deque([root_fqn])
    while queue:
        node = queue.popleft()
        for nxt in adj.get(node, ()):
            if nxt != root_fqn and nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return {
        "root_fqn": root_fqn,
        "impacted_assets": sorted(seen),
        "blast_radius": len(seen),
    }


def plan_self_healing_runbook(
    table_fqn: str,
    *,
    dq_passed: bool,
    file_count: int,
    avg_file_mb: float,
    table_size_gb: float,
    last_verified_snapshot_id: int,
    edges: Sequence[tuple[str, str]],
    retry_count: int = 0,
    max_auto_compaction_usd: float = 25.0,
) -> dict[str, Any]:
    """Closed-loop Auto-DQ -> OpenLineage RCA -> Iceberg compaction / WAP branch rollback."""
    rca = trace_lineage_blast_radius(table_fqn, edges)
    if retry_count >= 2:
        return {
            "action": "ESCALATE_CLOUD_ASSIST_INVESTIGATION",
            "reason": f"Retry budget exhausted ({retry_count} >= 2).",
            "rca": rca,
        }
    if not dq_passed:
        return {
            "action": "ROLLBACK_WAP_BRANCH",
            "target_snapshot_id": last_verified_snapshot_id,
            "reason": "Auto-DQ contract failed; abort fast-forward and revert branch tag.",
            "rca": rca,
        }
    if file_count > 1_000 and avg_file_mb < 32.0:
        comp = iceberg_compaction_cost(
            table_size_gb=table_size_gb,
            update_fraction=0.15,
            file_size_mb=256.0,
            mode="v3_dv",
        )
        cost_usd = float(comp["compaction_usd"])
        if cost_usd > max_auto_compaction_usd:
            return {
                "action": "ESCALATE_CLOUD_ASSIST_INVESTIGATION",
                "reason": (
                    f"Estimated compaction cost ${cost_usd:.2f} exceeds auto cap "
                    f"${max_auto_compaction_usd:.2f}."
                ),
                "compaction_estimate": comp,
                "rca": rca,
            }
        return {
            "action": "SCHEDULE_ICEBERG_COMPACTION",
            "target_file_size_mb": 256,
            "compaction_estimate": comp,
            "rca": rca,
        }
    return {"action": "NO_ACTION_HEALTHY", "rca": rca}


def build_aiops_integration_manifest(cfg: LakehouseConfig) -> dict[str, Any]:
    """Return canonical FOCUS, FinOps Hub, Composer Agent, SecOps, & OTel AIOps contracts."""
    return {
        "finops_focus": {
            "dataset_pattern": "gcp_billing_immutable_<BILLING_ACCOUNT_ID>_<Location>",
            "table_pattern": "gcp_billing_export_focus_<BILLING_ACCOUNT_ID>",
            "storage_cost": 0.0,
            "query_via_view": True,
            "spend_cap_thresholds_pct": [50, 80, 100],
            "gemini_cost_levers": {
                "flex_paygo_discount_pct": 50,
                "flex_header": "X-Vertex-AI-LLM-Shared-Request-Type: flex",
                "implicit_context_cache_max_discount_pct": 90,
                "batch_plus_implicit_cache_gemini3_pct": 95,
            },
        },
        "composer_agent": {
            "mcp_endpoint": f"https://composer.{cfg.region}.rep.googleapis.com/mcp",
            "role": "DAG failure diagnostics and targeted task retry",
        },
        "secops_bigquery": {
            "byobq_table": "datalake.udm_events",
            "enterprise_plus_linked_table": "secops_linked_datalake.events",
            "partition_column": "hour_time_bucket",
            "cluster_columns": ["hour_time_bucket", "log_type", "event_type", "id"],
            "target_freshness_minutes": 5,
            "context_feeds": [
                "GCP_CLOUDAUDIT",
                "GCP_BIGQUERY_CONTEXT",
                "GCP_IAM_CONTEXT",
                "GCP_DLP_CONTEXT",
            ],
            "yaral_max_window_days": 14,
            "agentic_soc": ["TIN", "ThreatHuntAgent", "DetectionEngineeringAgent_MCP", "SecOpsChat"],
        },
        "agent_observability": {
            "online_monitors": "asynchronous trace quality-drift scoring",
            "agent_anomaly_detection": "3-layer out-of-band OpenTelemetry analyzer",
        },
    }


def _run_live(cfg: LakehouseConfig) -> int:
    fqn = f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.gold_orders"
    edges = [
        (fqn, f"{cfg.project_id}.lakehouse_gold.customer_demand_features_v"),
        (
            f"{cfg.project_id}.lakehouse_gold.customer_demand_features_v",
            f"{cfg.project_id}.lakehouse_gold.executive_forecast_v",
        ),
    ]
    runbook = plan_self_healing_runbook(
        fqn,
        dq_passed=True,
        file_count=12_400,
        avg_file_mb=18.5,
        table_size_gb=220.0,
        last_verified_snapshot_id=8492017462910441201,
        edges=edges,
    )
    z_check = compute_metric_zscore([120.0, 115.0, 128.0, 122.0, 118.0], 4850.0)
    sql = (
        "SELECT cost_center, COUNT(*) AS rows_cnt "
        "FROM `${PROJECT_ID}.lakehouse_silver.finance_ledger` "
        "GROUP BY cost_center ORDER BY cost_center LIMIT 20"
    )
    rows = execute_query_guarded(sql, cfg, readonly=True)
    print(
        json.dumps(
            {
                "project": cfg.masked_project,
                "zscore_anomaly": z_check,
                "self_healing_plan": runbook,
                "ledger_groups": len(rows),
            },
            indent=2,
        )
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    steps = (
        (
            "FOCUS FinOps & Gemini Cost Levers",
            "Insulate gcp_billing_export_focus via BigQuery views; evaluate Flex PayGo (50%), Caching (90%), Batch+Cache (95%)",
        ),
        (
            "Log Analytics & SecOps UDM",
            "Correlate _AllLogs / secops_linked_datalake.events (partitioned by hour_time_bucket) with DLP/IAM context",
        ),
        (
            "Composer Agent & OTel Anomaly",
            "Wire regional Composer MCP + 3-layer out-of-band Agent Anomaly Detection & Online Monitors",
        ),
        (
            "Closed-Loop Self-Healing",
            "Run Auto-DQ -> FQN-guarded OpenLineage BFS -> WAP branch rollback or Iceberg v3 DV compaction",
        ),
    )
    return run_lesson_cli(
        lesson_id="10.3",
        title="Lakehouse AIOps: Cloud Assist, FOCUS FinOps, SecOps & Self-Healing",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
