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
"""Lesson 04.3 demo: Linear-time O(n) GoogleSQL canonicalization and authoritative job attestation."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402
    SqlGuardError,
    attest_sql_equality,
    canonicalize_googlesql,
    extract_computation_block,
    tokenize_googlesql,
)
from okf_lab.parser import parse_okf_file  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)

AUTHORITATIVE_ROWS: tuple[dict[str, Any], ...] = (
    {
        "revenue": 1_250_000.0,
        "product_cost": 540_000.0,
        "fulfillment_cost": 72_500.0,
        "shipping_cost": 48_000.0,
        "payment_fee": 31_250.0,
        "gross_margin": 558_250.0,
        "gross_margin_pct": 0.4466,
    },
)


class RecordedJobArchive:
    """In-memory BigQuery job snapshot reader exposing `get_job(job_id)` for offline walkthroughs."""

    def __init__(self, jobs: dict[str, SimpleNamespace]) -> None:
        self._jobs = dict(jobs)

    def get_job(self, job_id: str) -> SimpleNamespace:
        if job_id not in self._jobs:
            raise KeyError(f"Authoritative job {job_id!r} not found.")
        return self._jobs[job_id]


def build_job_record(
    *,
    job_id: str,
    query: str,
    params: Sequence[dict[str, Any]],
    rows: Sequence[dict[str, Any]],
    project: str = "acme-retail",
    state: str = "DONE",
    use_legacy_sql: bool = False,
    total_bytes_billed: int = 52_428_800,
) -> SimpleNamespace:
    """Create a stdlib `SimpleNamespace` matching the BigQuery `QueryJob` attributes read by the attester."""
    row_snapshot = [dict(r) for r in rows]
    return SimpleNamespace(
        job_id=job_id,
        query=query,
        query_parameters=[SimpleNamespace(**p) for p in params],
        project=project,
        state=state,
        use_legacy_sql=use_legacy_sql,
        total_bytes_billed=total_bytes_billed,
        result=lambda: [dict(r) for r in row_snapshot],
    )


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Verify canonical SQL equality, backticked INFORMATION_SCHEMA blocking, and job provenance checks."""
    margin_doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    _, contract_sql = extract_computation_block(margin_doc, ACME_BUNDLE)

    # 1. Cosmetic SQL reformats (comments, keyword case, trailing semicolon) canonicalize identically,
    #    while preserving exact case inside string literals (`'COMPLETED'`).
    reformatted_sql = (
        "-- Certified 4-component COGS execution\n"
        + contract_sql.replace("SELECT", "select /* audited */").replace("FROM", "from").replace("WHERE", "where")
        + ";\n# trailing hash comment\n"
    )
    tokens_contract = tokenize_googlesql(contract_sql)
    cosmetic_equal = canonicalize_googlesql(contract_sql) == canonicalize_googlesql(reformatted_sql)

    # 2. Backticked INFORMATION_SCHEMA must fail closed.
    backtick_blocked = False
    try:
        canonicalize_googlesql(
            "SELECT table_name FROM `acme-retail.okf_workshop.INFORMATION_SCHEMA.TABLES`"
        )
    except SqlGuardError:
        backtick_blocked = True

    # 3. Authoritative job re-read passes on matching job and fails on project/state/param mismatch.
    valid_params = [
        {"name": "start_date", "value": "2026-01-01"},
        {"name": "end_date", "value": "2026-03-31"},
    ]
    archive = RecordedJobArchive(
        {
            "bq-job-ok": build_job_record(
                job_id="bq-job-ok",
                query=reformatted_sql,
                params=valid_params,
                rows=AUTHORITATIVE_ROWS,
                project="acme-retail",
                state="DONE",
            ),
            "bq-job-wrong-proj": build_job_record(
                job_id="bq-job-wrong-proj",
                query=contract_sql,
                params=valid_params,
                rows=AUTHORITATIVE_ROWS,
                project="sandbox-unverified",
                state="DONE",
            ),
            "bq-job-running": build_job_record(
                job_id="bq-job-running",
                query=contract_sql,
                params=valid_params,
                rows=AUTHORITATIVE_ROWS,
                project="acme-retail",
                state="RUNNING",
            ),
            "bq-job-old-dates": build_job_record(
                job_id="bq-job-old-dates",
                query=contract_sql,
                params=[
                    {"name": "start_date", "value": "2025-01-01"},
                    {"name": "end_date", "value": "2025-03-31"},
                ],
                rows=AUTHORITATIVE_ROWS,
                project="acme-retail",
                state="DONE",
            ),
        }
    )

    base_receipt = {
        "job_id": "bq-job-ok",
        "parameters": {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        "result": [dict(r) for r in AUTHORITATIVE_ROWS],
    }

    verdict_ok = attest_sql_equality(
        margin_doc,
        ACME_BUNDLE,
        base_receipt,
        bq_client=archive,
        expected_project="acme-retail",
        as_of=REFERENCE_AS_OF,
    )
    verdict_proj = attest_sql_equality(
        margin_doc,
        ACME_BUNDLE,
        {**base_receipt, "job_id": "bq-job-wrong-proj"},
        bq_client=archive,
        expected_project="acme-retail",
        as_of=REFERENCE_AS_OF,
    )
    verdict_state = attest_sql_equality(
        margin_doc,
        ACME_BUNDLE,
        {**base_receipt, "job_id": "bq-job-running"},
        bq_client=archive,
        expected_project="acme-retail",
        as_of=REFERENCE_AS_OF,
    )
    verdict_params = attest_sql_equality(
        margin_doc,
        ACME_BUNDLE,
        {**base_receipt, "job_id": "bq-job-old-dates"},
        bq_client=archive,
        expected_project="acme-retail",
        as_of=REFERENCE_AS_OF,
    )

    if not (
        cosmetic_equal
        and backtick_blocked
        and verdict_ok.ok
        and not verdict_proj.ok
        and not verdict_state.ok
        and not verdict_params.ok
    ):
        raise RuntimeError("Lesson 04.3 deterministic attestation invariant failed.")

    return {
        "lesson": "04.3_deterministic_attesters_and_provenance_fidelity",
        "dry_run": dry_run,
        "contract_token_count": len(tokens_contract),
        "cosmetic_variants_equal": cosmetic_equal,
        "backticked_information_schema_blocked": backtick_blocked,
        "authoritative_verdict": {
            "ok": verdict_ok.ok,
            "reason": verdict_ok.reason,
            "concept_id": verdict_ok.concept_id,
            "job_id": verdict_ok.job_id,
            "stale_warning": verdict_ok.stale_warning,
            "receipt_summary": verdict_ok.receipt_summary,
        },
        "provenance_mismatch_checks": {
            "wrong_project_blocked": not verdict_proj.ok,
            "running_state_blocked": not verdict_state.ok,
            "param_mismatch_blocked": not verdict_params.ok,
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.3: Deterministic Attesters & Provenance Fidelity"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic SQL canonicalization and job provenance checks offline (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
