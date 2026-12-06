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
"""Lesson 08.1 [LIVE-CORE] — Migration Assessment, SQL Translator & Parity Validation."""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import MIN_BYTES_BILLED, LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import bigquery_join_billing_floor  # noqa: E402
from lakehouse_lab.sql_runner import dry_run_query, execute_query_guarded  # noqa: E402

LESSON_ID = "08.1"
LESSON_TITLE = "Migration Assessment, SQL Translator & Parity Validation"
EXEC_TAG: ExecTag = "LIVE-CORE"
SQL_PATH = LESSON_DIR / "demo.sql"


@dataclass(frozen=True, slots=True)
class WorkloadProfile:
    """Four-axis workload complexity profile for migration wave planning."""

    name: str
    source_dialect: str
    gravity_score: float
    dialect_score: float
    fanout_score: float
    governance_score: float


DIALECT_TRANSLATION_RULES: tuple[dict[str, str], ...] = (
    {
        "dialect": "databricks_spark",
        "source_idiom": "LATERAL VIEW explode_outer(items) e AS item",
        "googlesql": "LEFT JOIN UNNEST(items) AS item",
        "trap": "Inner UNNEST drops rows with empty or NULL arrays.",
    },
    {
        "dialect": "snowflake",
        "source_idiom": "CAST(amount AS NUMBER(38, 10))",
        "googlesql": "CAST(amount AS BIGNUMERIC)",
        "trap": "NUMERIC caps scale at 9 digits; FLOAT64 loses exact cents.",
    },
    {
        "dialect": "apache_hive",
        "source_idiom": "NVL(CAST(raw_code AS INT), -1)",
        "googlesql": "COALESCE(SAFE_CAST(raw_code AS INT64), -1)",
        "trap": "Hive returns NULL on invalid numeric strings instead of raising.",
    },
    {
        "dialect": "amazon_redshift",
        "source_idiom": "DATEDIFF(day, start_dt, end_dt)",
        "googlesql": "DATE_DIFF(end_dt, start_dt, DAY)",
        "trap": "Start and end date parameters are reversed, flipping interval signs.",
    },
    {
        "dialect": "teradata",
        "source_idiom": "total_units / box_size -- INTEGER operands",
        "googlesql": "DIV(total_units, box_size)",
        "trap": "GoogleSQL / promotes integer division to FLOAT64 instead of truncating.",
    },
)


def score_migration_wave(profile: WorkloadProfile) -> dict[str, Any]:
    """Compute weighted 4-axis migration complexity score and assign execution wave."""
    for field_name, val in (
        ("gravity_score", profile.gravity_score),
        ("dialect_score", profile.dialect_score),
        ("fanout_score", profile.fanout_score),
        ("governance_score", profile.governance_score),
    ):
        if not (0.0 <= val <= 100.0):
            raise ValueError(f"{field_name} must be in [0, 100], got {val}.")

    composite = round(
        0.25 * profile.gravity_score
        + 0.30 * profile.dialect_score
        + 0.25 * profile.fanout_score
        + 0.20 * profile.governance_score,
        2,
    )
    if composite < 35.0:
        wave = "Wave 1 (Fast Pilot)"
    elif composite < 70.0:
        wave = "Wave 2 (Core CDC)"
    else:
        wave = "Wave 3 (Mission-Critical)"
    return {
        "workload": profile.name,
        "source_dialect": profile.source_dialect,
        "composite_score": composite,
        "assigned_wave": wave,
    }


def build_batch_translator_mapping(
    cfg: LakehouseConfig,
    *,
    source_database: str = "LEGACY_EDW",
    source_schema: str = "CORE_SALES",
    source_relation: str = "FACT_ORDERS",
    target_schema: str = "lakehouse_bronze",
    target_relation: str = "orders_raw",
) -> dict[str, Any]:
    """Build a BigQuery Batch SQL Translator `object_name_mapping` config dict."""
    return {
        "type": "object_name_mapping",
        "name_map": [
            {
                "source": {
                    "type": "RELATION",
                    "database": source_database,
                    "schema": source_schema,
                    "relation": source_relation,
                },
                "target": {
                    "database": cfg.project_id,
                    "schema": target_schema,
                    "relation": target_relation,
                },
            }
        ],
    }


def _canonical_row_digest64(row: Mapping[str, Any], columns: Sequence[str]) -> int:
    """Compute a deterministic signed-64-bit-equivalent digest for a canonicalized row."""
    normalized: dict[str, str | None] = {}
    for col in columns:
        val = row.get(col)
        if val is None:
            normalized[col] = None
        elif isinstance(val, Decimal):
            normalized[col] = f"{val:.2f}"
        elif isinstance(val, float):
            normalized[col] = f"{val:.6f}"
        else:
            normalized[col] = str(val).strip()
    payload = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode("utf-8")
    raw_u64 = int.from_bytes(hashlib.blake2b(payload, digest_size=8).digest(), "big")
    return raw_u64 - (1 << 64) if raw_u64 >= (1 << 63) else raw_u64


def compute_composite_parity_signature(
    rows: Sequence[Mapping[str, Any]],
    *,
    pk_column: str,
    columns: Sequence[str],
    amount_column: str,
) -> dict[str, Any]:
    """Compute single-pass count, distinct PK, exact Decimal sum, BIT_XOR, and SUM(hash)."""
    xor_acc = 0
    sum_hash_acc = 0
    amount_sum = Decimal("0.00")
    pks: set[str] = set()
    for row in rows:
        pks.add(str(row.get(pk_column, "")))
        raw_amt = row.get(amount_column)
        if raw_amt is not None:
            try:
                amount_sum += Decimal(str(raw_amt))
            except InvalidOperation as exc:
                raise ValueError(f"Invalid numeric amount in {amount_column}: {raw_amt!r}") from exc
        h = _canonical_row_digest64(row, columns)
        xor_acc ^= h
        sum_hash_acc += h
    return {
        "row_count": len(rows),
        "distinct_pk_count": len(pks),
        "sum_amount": amount_sum.quantize(Decimal("0.01")),
        "xor_hash": xor_acc,
        "sum_hash": sum_hash_acc,
    }


def compare_single_pass_vs_split_billing(
    table_bytes: int = 48_000,
    *,
    split_query_count: int = 10,
) -> dict[str, Any]:
    """Quantify BigQuery's `10 MiB`/table billing floor for single-pass vs split parity queries."""
    single_pass = bigquery_join_billing_floor(table_actual_bytes=[table_bytes, table_bytes])
    split = bigquery_join_billing_floor(
        table_actual_bytes=[table_bytes] * (2 * split_query_count)
    )
    ratio = round(split["billed_bytes"] / single_pass["billed_bytes"], 2)
    return {
        "single_pass_billed_bytes": single_pass["billed_bytes"],
        "split_queries_billed_bytes": split["billed_bytes"],
        "billing_multiplier": ratio,
        "single_pass_estimated_usd": single_pass["estimated_usd"],
        "split_estimated_usd": split["estimated_usd"],
    }


def _run_live(cfg: LakehouseConfig) -> int:
    """Execute guarded live `us-central1` parity validation against seeded workshop tables."""
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    statements = [stmt.strip() for stmt in sql_text.split(";") if stmt.strip()]
    for idx, stmt in enumerate(statements, start=1):
        est = dry_run_query(stmt, cfg, location=cfg.bq_location)
        print(
            f"[LIVE DRY-RUN #{idx}] location={est.location} | "
            f"processed={est.total_bytes_processed:,}B | billed={est.billed_bytes:,}B | "
            f"est=USD {est.estimated_usd:.6f}"
        )
        rows = execute_query_guarded(
            stmt,
            cfg,
            readonly=True,
            max_bytes_billed=max(cfg.max_bytes_billed, MIN_BYTES_BILLED),
            location=cfg.bq_location,
        )
        print(f"[LIVE RESULT #{idx}] returned {len(rows)} row(s): {rows[:3]}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.1 offline plan, SQL dry-run, or guarded live parity check."""
    cfg = LakehouseConfig.from_env()
    sample_workloads = (
        WorkloadProfile("marketing_dim_archive", "snowflake", 18, 22, 15, 20),
        WorkloadProfile("core_retail_orders", "databricks_spark", 62, 55, 68, 50),
        WorkloadProfile("gl_financial_close", "teradata", 78, 88, 92, 85),
    )
    waves = [score_migration_wave(w) for w in sample_workloads]
    billing = compare_single_pass_vs_split_billing()
    mapping = build_batch_translator_mapping(cfg)

    steps: list[tuple[str, str]] = [
        (
            "4-Axis Migration Assessment",
            ", ".join(
                f"{w['workload']}={w['composite_score']} ({w['assigned_wave']})" for w in waves
            ),
        ),
        (
            "Batch & Interactive SQL Translator",
            f"Prepared {len(DIALECT_TRANSLATION_RULES)} cross-dialect semantic rules + "
            f"{len(mapping['name_map'])} object_name_mapping rule (with metadata ZIP + MCP dry-run loop).",
        ),
        (
            "4-Tier Single-Pass Parity SQL",
            "Schema parity (INFORMATION_SCHEMA.COLUMNS) + COUNT/DISTINCT PK + NUMERIC SUM + "
            "BIT_XOR & SUM(BIGNUMERIC) FARM_FINGERPRINT.",
        ),
        (
            "10 MiB/Table Billing Floor Check",
            f"Single-pass bills {billing['single_pass_billed_bytes']:,} B vs "
            f"{billing['split_queries_billed_bytes']:,} B for 10 split checks "
            f"({billing['billing_multiplier']}x savings).",
        ),
    ]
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
