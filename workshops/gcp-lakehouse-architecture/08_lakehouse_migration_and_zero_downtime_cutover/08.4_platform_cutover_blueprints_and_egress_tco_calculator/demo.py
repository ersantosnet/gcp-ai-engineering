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
"""Lesson 08.4 [LIVE-CORE] — Platform Cutover Blueprints & Egress TCO Calculator (Formula #4)."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import MIN_BYTES_BILLED, LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import cross_cloud_egress_breakeven  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

LESSON_ID = "08.4"
LESSON_TITLE = "Platform Cutover Blueprints & Egress vs. Cache TCO Calculator (Formula #4)"
EXEC_TAG: ExecTag = "LIVE-CORE"
SQL_PATH = LESSON_DIR / "demo.sql"

PLATFORM_BLUEPRINTS: tuple[dict[str, str], ...] = (
    {
        "platform": "databricks",
        "federate_first": "GOOGLE_CLOUD_LAKEHOUSE (GCP) or Unity uniformIcebergRestCatalog",
        "seed_and_cdc": "STS to gs:// (data before _delta_log) -> batch DELTA_LAKE_CDC (Beam 2.77+)",
        "key_gate": "Manual pre-CDC schema DDL gate (Break-It #13) + 7-day Gold KPI shadow burn-in",
    },
    {
        "platform": "aws",
        "federate_first": "BigQuery Cross-Cloud Connections (GA) + Cross-Cloud MV Replicas",
        "seed_and_cdc": "Agentless STS + IcebergAddFiles (or CopyFilesToGCS); Redshift via BQ DTS",
        "key_gate": "Pre-cutover STS delete reconciliation sweep (Break-It #14) + DATEDIFF audit",
    },
    {
        "platform": "snowflake",
        "federate_first": "Horizon / Apache Polaris Iceberg REST federated catalog",
        "seed_and_cdc": "import-iceberg-tables + ICEBERG_CDC, or Parquet unload -> STS -> BigQuery",
        "key_gate": "NUMBER(38, s) -> BIGNUMERIC exact cents + VARIANT NULL semantics",
    },
    {
        "platform": "microsoft_fabric",
        "federate_first": "Cross-cloud reads + Pub/Sub azure-event-hub Import Topics",
        "seed_and_cdc": "Multi-container ADLS Gen2 STS (Event Grid + sweep) -> batch DELTA_LAKE_CDC",
        "key_gate": "Event Grid deletion sweep (Break-It #14) + Entra ID -> WIF/IAM group mapping",
    },
    {
        "platform": "legacy_gce_dataproc_yarn",
        "federate_first": "Data already in GCS (zero cross-cloud egress — comparison source row)",
        "seed_and_cdc": "In-place register-table / IcebergAddFiles + DPMS migrations start CLI",
        "key_gate": "Move YARN jobs to serverless Managed Spark (Lightning Engine); drop hdfs:// scratch",
    },
)


def run_egress_sensitivity_sweep(
    *,
    dataset_size_tb: float = 20.0,
    monthly_scan_tb: float = 120.0,
    hit_rates: Sequence[float] = (0.0, 0.25, 0.50, 0.70, 0.85, 0.95),
) -> list[dict[str, Any]]:
    """Run Formula #4 sensitivity sweep across internet vs Cross-Cloud Interconnect (CCI)."""
    rows: list[dict[str, Any]] = []
    for hr in hit_rates:
        inet = cross_cloud_egress_breakeven(
            dataset_size_tb=dataset_size_tb,
            monthly_scan_tb=monthly_scan_tb,
            cache_hit_rate=hr,
            use_cci=False,
        )
        cci = cross_cloud_egress_breakeven(
            dataset_size_tb=dataset_size_tb,
            monthly_scan_tb=monthly_scan_tb,
            cache_hit_rate=hr,
            use_cci=True,
        )
        rows.append(
            {
                "cache_hit_rate": hr,
                "internet_fed_usd": inet["federated_monthly_usd"],
                "internet_rep_usd": inet["replicated_monthly_usd"],
                "internet_breakeven_hr": inet["breakeven_cache_hit_rate"],
                "internet_strategy": inet["recommended_strategy"],
                "cci_fed_usd": cci["federated_monthly_usd"],
                "cci_rep_usd": cci["replicated_monthly_usd"],
                "cci_breakeven_hr": cci["breakeven_cache_hit_rate"],
                "cci_strategy": cci["recommended_strategy"],
            }
        )
    return rows


def _run_live(cfg: LakehouseConfig) -> int:
    """Execute guarded live `us-central1` read-only Go/No-Go gate query and Formula #4 model."""
    sweep = run_egress_sensitivity_sweep()
    print(f"[MODEL Formula #4] Evaluated {len(sweep)} cache hit-rate points (internet vs CCI).")
    # Run the third statement (pure SELECT cutover gate evaluation) in guarded read-only mode
    statements = [s.strip() for s in SQL_PATH.read_text(encoding="utf-8").split(";") if s.strip()]
    gate_sql = statements[-1]
    rows = execute_query_guarded(
        gate_sql,
        cfg,
        readonly=True,
        max_bytes_billed=max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
        location=cfg.bq_location,
    )
    print(f"[LIVE 08.4] Cutover gate evaluation: {rows}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.4 offline plan, SQL dry-run, or guarded LIVE-CORE execution."""
    inet_60 = cross_cloud_egress_breakeven(
        dataset_size_tb=20.0,
        monthly_scan_tb=120.0,
        cache_hit_rate=0.60,
        use_cci=False,
    )
    cci_60 = cross_cloud_egress_breakeven(
        dataset_size_tb=20.0,
        monthly_scan_tb=120.0,
        cache_hit_rate=0.60,
        use_cci=True,
    )
    steps = (
        (
            "Formula #4 Internet (20 TiB, 120 TiB/mo, 60% hit)",
            f"fed=USD {inet_60['federated_monthly_usd']:.2f} vs "
            f"rep=USD {inet_60['replicated_monthly_usd']:.2f} | "
            f"h*={inet_60['breakeven_cache_hit_rate']:.2%} -> {inet_60['recommended_strategy']}",
        ),
        (
            "Formula #4 Cross-Cloud Interconnect (same load)",
            f"fed=USD {cci_60['federated_monthly_usd']:.2f} vs "
            f"rep=USD {cci_60['replicated_monthly_usd']:.2f} | "
            f"h*={cci_60['breakeven_cache_hit_rate']:.2%} -> {cci_60['recommended_strategy']}",
        ),
        (
            "Platform Cutover Blueprints",
            f"Loaded {len(PLATFORM_BLUEPRINTS)} blueprints: "
            + ", ".join(bp["platform"] for bp in PLATFORM_BLUEPRINTS),
        ),
        (
            "Reversible Cutover & Snapshot SQL",
            "Pre-cutover BQ table snapshot + stable gold_orders_serving_v alias + 6 Go/No-Go gates.",
        ),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=SQL_PATH,
        live_runner=_run_live,
    )


if __name__ == "__main__":
    raise SystemExit(main())
