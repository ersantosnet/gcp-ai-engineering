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
"""Lesson 04.4 demo: Six fail-closed Break-It adversarial attestation attacks."""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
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

CERTIFIED_ROWS: tuple[dict[str, Any], ...] = (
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

BOUND_PARAMS: tuple[dict[str, Any], ...] = (
    {"name": "start_date", "value": "2026-01-01"},
    {"name": "end_date", "value": "2026-03-31"},
)


class RecordedJobLookup:
    """In-memory BigQuery job snapshot reader backed by stdlib `SimpleNamespace` records."""

    def __init__(self, jobs: Mapping[str, SimpleNamespace]) -> None:
        self._jobs = dict(jobs)

    def get_job(self, job_id: str) -> SimpleNamespace:
        if job_id not in self._jobs:
            raise KeyError(f"Unknown BigQuery job_id: {job_id!r}")
        return self._jobs[job_id]


def make_job_record(
    job_id: str,
    query: str,
    rows: Sequence[Mapping[str, Any]] = CERTIFIED_ROWS,
    *,
    project: str = "acme-retail",
    state: str = "DONE",
) -> SimpleNamespace:
    """Construct a stdlib `SimpleNamespace` matching authoritative BigQuery job attributes."""
    row_copies = [dict(r) for r in rows]
    return SimpleNamespace(
        job_id=job_id,
        query=query,
        query_parameters=[SimpleNamespace(**p) for p in BOUND_PARAMS],
        project=project,
        state=state,
        use_legacy_sql=False,
        total_bytes_billed=52_428_800,
        result=lambda: [dict(r) for r in row_copies],
    )


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Execute all 6 adversarial Break-It attacks and prove every attack fails closed."""
    doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    _, contract_sql = extract_computation_block(doc, ACME_BUNDLE)

    # Attack 1: Dropped COGS LEFT JOIN (removes shipping_cogs LEFT JOIN)
    sql_dropped_join = contract_sql.replace(
        "LEFT JOIN shipping_cogs AS sc\n  ON co.order_id = sc.order_id\n", ""
    ).replace("COALESCE(SUM(sc.shipping_cost), 0)", "0")

    # Attack 2: Staging table swap (`orders` -> `orders_staging`)
    sql_table_swap = contract_sql.replace(
        "FROM okf_workshop.orders AS o", "FROM okf_workshop.orders_staging AS o"
    )

    # Attack 3: Unauthorized extra WHERE filter
    sql_extra_where = contract_sql.replace(
        "AND o.order_date BETWEEN @start_date AND @end_date",
        "AND o.order_date BETWEEN @start_date AND @end_date\n    AND o.net_revenue > 100",
    )

    # Attack 5: Comment / CR / triple-quote / semicolon smuggling variants
    smuggling_payloads = {
        "cr_comment_dml": "-- harmless comment\rDROP TABLE okf_workshop.orders",
        "hash_comment_semicolon": "SELECT 1 # trailing\n; SELECT 2",
        "unclosed_block_comment": "SELECT /* unclosed comment 1",
        "triple_quote_smuggle": "SELECT '''unterminated triple quote",
        "multi_statement_dml": "; ".join(
            (contract_sql, "DELETE FROM okf_workshop.orders WHERE TRUE")
        ),
        "backtick_info_schema": "SELECT * FROM `acme-retail.okf_workshop.INFORMATION_SCHEMA.TABLES`",
    }
    smuggling_results: dict[str, bool] = {}
    for label, bad_sql in smuggling_payloads.items():
        blocked = False
        try:
            tokenize_googlesql(bad_sql)
            canonicalize_googlesql(bad_sql)
        except SqlGuardError:
            blocked = True
        smuggling_results[label] = blocked

    # Attack 6A: 100 KB ReDoS payload rejected in O(1) before lexing
    redos_100kb = "SELECT /* " + ("a*" * 50_000) + " */ 1"
    t0 = time.perf_counter()
    redos_blocked = False
    try:
        tokenize_googlesql(redos_100kb)
    except SqlGuardError:
        redos_blocked = True
    redos_elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    jobs = RecordedJobLookup(
        {
            "job-dropped-join": make_job_record("job-dropped-join", sql_dropped_join),
            "job-table-swap": make_job_record("job-table-swap", sql_table_swap),
            "job-extra-where": make_job_record("job-extra-where", sql_extra_where),
            "job-legit-spoofed": make_job_record("job-legit-spoofed", contract_sql),
            "job-smuggled": make_job_record("job-smuggled", smuggling_payloads["multi_statement_dml"]),
            "job-redos-100kb": make_job_record("job-redos-100kb", redos_100kb),
        }
    )

    base_receipt = {
        "parameters": {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        "result": [dict(r) for r in CERTIFIED_ROWS],
    }

    v1 = attest_sql_equality(
        doc, ACME_BUNDLE, {**base_receipt, "job_id": "job-dropped-join"},
        bq_client=jobs, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
    )
    v2 = attest_sql_equality(
        doc, ACME_BUNDLE, {**base_receipt, "job_id": "job-table-swap"},
        bq_client=jobs, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
    )
    v3 = attest_sql_equality(
        doc, ACME_BUNDLE, {**base_receipt, "job_id": "job-extra-where"},
        bq_client=jobs, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
    )
    # Attack 4: Legitimate BigQuery job, spoofed display figure (0.5820 vs authoritative 0.4466)
    spoofed_rows = [{**CERTIFIED_ROWS[0], "gross_margin_pct": 0.5820}]
    v4 = attest_sql_equality(
        doc,
        ACME_BUNDLE,
        {**base_receipt, "job_id": "job-legit-spoofed", "result": spoofed_rows},
        bq_client=jobs,
        expected_project="acme-retail",
        as_of=REFERENCE_AS_OF,
    )
    v5 = attest_sql_equality(
        doc, ACME_BUNDLE, {**base_receipt, "job_id": "job-smuggled"},
        bq_client=jobs, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
    )
    v6_redos = attest_sql_equality(
        doc, ACME_BUNDLE, {**base_receipt, "job_id": "job-redos-100kb"},
        bq_client=jobs, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
    )

    # Attack 6B: Valid run on a stale contract overlay (`stale_after: "2025-01-01"`) surfaces warning
    with tempfile.TemporaryDirectory(prefix="okf_04_4_stale_") as tmp_dir:
        stale_bundle = Path(tmp_dir) / "bundle"
        shutil.copytree(ACME_BUNDLE, stale_bundle)
        stale_path = stale_bundle / "computations" / "gross-margin-period.md"
        stale_path.write_text(
            stale_path.read_text(encoding="utf-8").replace(
                'stale_after: "2027-12-31"', 'stale_after: "2025-01-01"'
            ),
            encoding="utf-8",
        )
        stale_doc = parse_okf_file(stale_bundle, stale_path)
        v6_stale = attest_sql_equality(
            stale_doc,
            stale_bundle,
            {**base_receipt, "job_id": "job-legit-spoofed"},
            bq_client=jobs,
            expected_project="acme-retail",
            as_of=REFERENCE_AS_OF,
        )

    all_defended = all(
        (
            not v1.ok,
            not v2.ok,
            not v3.ok,
            not v4.ok,
            not v5.ok,
            all(smuggling_results.values()),
            redos_blocked,
            not v6_redos.ok,
            v6_stale.ok and bool(v6_stale.stale_warning),
        )
    )
    if not all_defended:
        raise RuntimeError("One or more Lesson 04.4 Break-It attacks was not defended fail-closed.")

    return {
        "lesson": "04.4_fail_closed_break_it_adversarial_attestation",
        "dry_run": dry_run,
        "all_six_attacks_defended": all_defended,
        "attacks": {
            "1_dropped_cogs_left_join": {"ok": v1.ok, "reason": v1.reason},
            "2_staging_table_swap": {"ok": v2.ok, "reason": v2.reason},
            "3_extra_where_filter": {"ok": v3.ok, "reason": v3.reason},
            "4_spoofed_display_figure": {"ok": v4.ok, "reason": v4.reason},
            "5_comment_quote_semicolon_smuggling": {
                "attester_ok": v5.ok,
                "attester_reason": v5.reason,
                "variants_blocked": smuggling_results,
            },
            "6_redos_100kb_and_stale_overlay": {
                "payload_bytes": len(redos_100kb.encode("utf-8")),
                "redos_blocked": redos_blocked,
                "attester_ok_on_redos": v6_redos.ok,
                "redos_elapsed_ms": redos_elapsed_ms,
                "stale_overlay_ok": v6_stale.ok,
                "stale_overlay_warning": v6_stale.stale_warning,
            },
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.4: Fail-Closed Break-It Adversarial Attestation"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run all 6 adversarial attestation attacks offline (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
