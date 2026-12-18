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
"""Lesson 04.2 demo: Safe parameterized BigQuery execution, billing floor, and ephemeral receipts."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402
    AttestationError,
    SqlGuardError,
    build_bq_query_job_config,
    canonicalize_googlesql,
    check_fqn_allowed,
    execute_attested_bq,
    extract_computation_block,
    validate_bq_identifier,
)
from okf_lab.config import MIN_BYTES_BILLED, load_config  # noqa: E402
from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.pricing import estimate_bq_scan_cost_usd  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
DEMO_SQL_PATH = Path(__file__).resolve().parent / "demo.sql"


def split_demo_sql(sql_path: Path = DEMO_SQL_PATH) -> list[str]:
    """Split `demo.sql` statements after stripping full-line `--` comments."""
    lines = [
        ln for ln in sql_path.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("--")
    ]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Execute Lesson 04.2 parameterized BigQuery dry-run, receipt archival in temp dir, and guard checks."""
    cfg = load_config()
    margin_doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    _, contract_sql = extract_computation_block(margin_doc, ACME_BUNDLE)

    sql_stmts = split_demo_sql(DEMO_SQL_PATH)
    sql_matches_contract = canonicalize_googlesql(sql_stmts[0]) == canonicalize_googlesql(contract_sql)
    if not sql_matches_contract:
        raise RuntimeError("demo.sql Statement 1 drifted from computations/gross-margin-period.md!")

    declared_params = margin_doc.frontmatter["parameters"]
    job_config = build_bq_query_job_config(
        margin_doc.concept_id,
        {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        declared_params,
        max_bytes_billed=cfg.max_bytes_billed,
    )

    receipt = execute_attested_bq(
        margin_doc,
        ACME_BUNDLE,
        {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        cfg,
        dry_run=True,
    )

    # Write ephemeral receipt strictly inside TemporaryDirectory (zero repo residue!).
    with tempfile.TemporaryDirectory(prefix="okf_04_2_receipt_") as tmp_dir:
        receipt_file = Path(tmp_dir) / "gross-margin-period.receipt.json"
        receipt_file.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        ephemeral_receipt_bytes = receipt_file.stat().st_size

    # Negative security guardrail checks
    sqli_rejected = False
    try:
        build_bq_query_job_config(
            margin_doc.concept_id,
            {"start_date": "2026-01-01' OR 1=1 --", "end_date": "2026-03-31"},
            declared_params,
        )
    except AttestationError:
        sqli_rejected = True

    undeclared_rejected = False
    try:
        build_bq_query_job_config(
            margin_doc.concept_id,
            {"start_date": "2026-01-01", "end_date": "2026-03-31", "inject": "x"},
            declared_params,
        )
    except AttestationError:
        undeclared_rejected = True

    sub_floor_rejected = False
    try:
        build_bq_query_job_config(
            margin_doc.concept_id,
            {"start_date": "2026-01-01", "end_date": "2026-03-31"},
            declared_params,
            max_bytes_billed=10_485_760,
        )
    except AttestationError:
        sub_floor_rejected = True

    cross_proj_rejected = False
    try:
        check_fqn_allowed("untrusted-proj.secret.payroll", allowed_projects={"acme-retail"})
    except SqlGuardError:
        cross_proj_rejected = True

    info_schema_rejected = False
    try:
        check_fqn_allowed("okf_workshop.INFORMATION_SCHEMA.TABLES", allowed_projects={"acme-retail"})
    except SqlGuardError:
        info_schema_rejected = True

    valid_table_ident = validate_bq_identifier("orders", kind="table")

    if not all(
        (
            sqli_rejected,
            undeclared_rejected,
            sub_floor_rejected,
            cross_proj_rejected,
            info_schema_rejected,
        )
    ):
        raise RuntimeError("Expected all Lesson 04.2 negative security checks to fail closed.")

    return {
        "lesson": "04.2_safe_bigquery_parameterized_execution",
        "dry_run": dry_run,
        "demo_sql_statement_count": len(sql_stmts),
        "demo_sql_matches_contract_tokens": sql_matches_contract,
        "validated_identifier": valid_table_ident,
        "job_config": job_config,
        "cost_guard": {
            "min_bytes_billed_floor": MIN_BYTES_BILLED,
            "configured_max_bytes_billed": cfg.max_bytes_billed,
            "max_cost_usd_at_default_cap": round(
                estimate_bq_scan_cost_usd(cfg.max_bytes_billed), 6
            ),
        },
        "ephemeral_receipt": {
            "job_id": receipt["job_id"],
            "dry_run": receipt["dry_run"],
            "bytes_billed": receipt["bytes_billed"],
            "temp_serialized_bytes": ephemeral_receipt_bytes,
        },
        "guardrail_rejections": {
            "sqli_date_rejected": sqli_rejected,
            "undeclared_param_rejected": undeclared_rejected,
            "sub_50mib_cap_rejected": sub_floor_rejected,
            "cross_project_fqn_rejected": cross_proj_rejected,
            "information_schema_rejected": info_schema_rejected,
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.2: Safe BigQuery Parameterized Execution"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Validate named parameters, billing floor, and ephemeral receipt offline (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
