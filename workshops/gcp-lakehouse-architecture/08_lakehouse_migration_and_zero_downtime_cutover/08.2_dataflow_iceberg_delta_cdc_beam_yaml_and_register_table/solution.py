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
"""Lesson 08.2 [LIVE-OPT-IN] — Reference Solution (Break-It #13 CDC Migration Spec Auditor)."""

from __future__ import annotations

import importlib.util
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import ExecTag, run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402


def _load_sibling_demo() -> Any:
    mod_name = "lakehouse_lesson_08_2_demo"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, LESSON_DIR / "demo.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


_DEMO = _load_sibling_demo()
REQUIRED_DELTA_CHANGE_TYPE_MAP = _DEMO.REQUIRED_DELTA_CHANGE_TYPE_MAP
CdcMigrationConfigError = _DEMO.CdcMigrationConfigError
enforce_break_it_13_guard = _DEMO.enforce_break_it_13_guard
load_and_verify_beam_yaml = _DEMO.load_and_verify_beam_yaml

LESSON_ID = "08.2"
LESSON_TITLE = "Solution — Break-It #13 CDC Spec Auditor & Schema-Evolution DDL Generator"
EXEC_TAG: ExecTag = "LIVE-OPT-IN"
SQL_PATH = LESSON_DIR / "solution.sql"

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_ALLOWED_TYPES = frozenset(
    {"STRING", "INT64", "FLOAT64", "NUMERIC", "BIGNUMERIC", "BOOL", "DATE", "TIMESTAMP", "BYTES"}
)


def audit_cdc_migration_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Audit a Dataflow ICEBERG_CDC / DELTA_LAKE_CDC spec and emit manual remediation DDL."""
    violations: list[str] = []
    try:
        enforce_break_it_13_guard(spec)
    except CdcMigrationConfigError as exc:
        violations.extend(part.strip() for part in str(exc).split("|") if part.strip())

    source_schema: Mapping[str, str] = spec.get("source_schema", {})
    target_schema: Mapping[str, str] = spec.get("target_schema", {})
    target_fqn = str(
        spec.get(
            "target_table_fqn",
            "my-project-id.lakehouse_catalog.medallion.silver_migrated_orders",
        )
    )

    required_ddl: list[str] = []
    for col in sorted(set(source_schema) - set(target_schema)):
        col_type = str(source_schema[col]).upper()
        if not _IDENT_RE.match(col) or col_type not in _ALLOWED_TYPES:
            violations.append(f"Unsafe schema evolution identifier or type: {col!r} {col_type!r}")
            continue
        required_ddl.append(
            f"ALTER TABLE `{target_fqn}` ADD COLUMN IF NOT EXISTS {col} {col_type};"
        )

    connector = str(spec.get("connector", "")).upper()
    stage_order = (
        ["parquet_and_change_data", "_delta_log_commits"]
        if connector == "DELTA_LAKE_CDC"
        else ["direct_iceberg_cdc_snapshots"]
    )
    return {
        "valid": len(violations) == 0,
        "violations": violations,
        "required_ddl": required_ddl,
        "stage_order": stage_order,
    }


def _run_solution_checks(cfg: LakehouseConfig) -> int:
    """Verify Beam YAML, broken S3+drift spec rejection, and remediated GCS batch spec."""
    yaml_info = load_and_verify_beam_yaml()
    target_fqn = (
        f"{cfg.project_id}.{cfg.lakehouse_catalog}.{cfg.iceberg_namespace}.silver_migrated_orders"
    )
    broken = audit_cdc_migration_spec(
        {
            "connector": "DELTA_LAKE_CDC",
            "source_uri": "s3://acme-legacy-lake/delta/orders",
            "target_table_fqn": target_fqn,
            "streaming": True,
            "beam_sdk_version": "2.77.0",
            "delta_version": "1.2.1",
            "enable_change_data_feed": False,
            "use_automatic_cdf": True,
            "write_mode": "merge-on-read",
            "equality_columns": ["order_id"],
            "change_type_map": REQUIRED_DELTA_CHANGE_TYPE_MAP,
            "source_schema": {
                "order_id": "STRING",
                "total_usd": "FLOAT64",
                "discount_usd": "FLOAT64",
                "source_commit_version": "INT64",
            },
            "target_schema": {"order_id": "STRING", "total_usd": "FLOAT64"},
        }
    )
    assert broken["valid"] is False
    assert len(broken["violations"]) >= 5
    assert len(broken["required_ddl"]) == 2
    assert broken["stage_order"] == ["parquet_and_change_data", "_delta_log_commits"]

    fixed = audit_cdc_migration_spec(
        {
            "connector": "DELTA_LAKE_CDC",
            "source_uri": f"gs://{cfg.gcs_bucket}/staging/delta/orders",
            "target_table_fqn": target_fqn,
            "streaming": False,
            "beam_sdk_version": "2.77.0",
            "delta_version": "3.2.0",
            "enable_change_data_feed": True,
            "use_automatic_cdf": False,
            "write_mode": "merge-on-read",
            "equality_columns": ["order_id"],
            "change_type_map": REQUIRED_DELTA_CHANGE_TYPE_MAP,
            "source_schema": {
                "order_id": "STRING",
                "total_usd": "FLOAT64",
                "discount_usd": "FLOAT64",
                "source_commit_version": "INT64",
            },
            "target_schema": {
                "order_id": "STRING",
                "total_usd": "FLOAT64",
                "discount_usd": "FLOAT64",
                "source_commit_version": "INT64",
            },
        }
    )
    assert fixed["valid"] is True
    assert fixed["required_ddl"] == []
    print(f"[PASS] Beam YAML: {yaml_info['transform_count']} transforms valid")
    print(f"[PASS] Broken Break-It #13 caught {len(broken['violations'])} violations")
    print(f"[PASS] Generated {len(broken['required_ddl'])} manual ALTER TABLE DDL statements")
    print("[PASS] Fixed GCS-staged batch DELTA_LAKE_CDC spec valid=True")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 08.2 solution CLI."""
    cfg = LakehouseConfig.from_env()
    steps = (
        ("Verify Beam YAML", "Parses 08.2/beam_pipeline.yaml (IcebergAddFiles + CopyFilesToGCS)."),
        ("Reject Broken S3 + Drift Spec", "Flags s3://, streaming, CDF, Delta <= 1.2.1, schema drift."),
        ("Emit Manual ALTER TABLE DDL", "Generates safe additive DDL prior to resuming CDC."),
        ("Accept Staged GCS Batch Spec", f"Validates gs://{cfg.gcs_bucket}/staging/delta/orders."),
    )
    return run_lesson_cli(
        lesson_id=LESSON_ID,
        title=LESSON_TITLE,
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        sql_path=SQL_PATH,
        prerequisite_note=(
            "Live Dataflow execution requires opt-in Dataflow API and worker quota in us-central1."
        ),
        live_runner=_run_solution_checks,
    )


if __name__ == "__main__":
    raise SystemExit(main())
