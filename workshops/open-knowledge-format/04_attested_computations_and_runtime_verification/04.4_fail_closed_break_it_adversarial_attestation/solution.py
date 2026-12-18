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
"""Lesson 04.4 reference solution: All 6 fail-closed Break-It adversarial attestation attacks."""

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
from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)
BASE_ROWS: tuple[dict[str, Any], ...] = ({"gross_margin": 558_250.0, "gross_margin_pct": 0.4466},)
BASE_PARAMS: tuple[dict[str, Any], ...] = (
    {"name": "start_date", "value": "2026-01-01"},
    {"name": "end_date", "value": "2026-03-31"},
)


class JobSnapshotReader:
    """Read-only BigQuery job lookup using stdlib `SimpleNamespace` snapshots."""

    def __init__(self, jobs: Mapping[str, SimpleNamespace]) -> None:
        self._jobs = dict(jobs)

    def get_job(self, job_id: str) -> SimpleNamespace:
        return self._jobs[job_id]


def _job(job_id: str, query: str, rows: Sequence[Mapping[str, Any]] = BASE_ROWS) -> SimpleNamespace:
    snap = [dict(r) for r in rows]
    return SimpleNamespace(
        job_id=job_id,
        query=query,
        query_parameters=[SimpleNamespace(**p) for p in BASE_PARAMS],
        project="acme-retail",
        state="DONE",
        use_legacy_sql=False,
        total_bytes_billed=52_428_800,
        result=lambda: [dict(r) for r in snap],
    )


def run_sql_drift_attacks(
    doc: OkfDocument,
    bundle_root: Path,
    contract_sql: str,
) -> dict[str, bool]:
    """Run Attacks 1–3 (dropped COGS LEFT JOIN, table swap, extra WHERE) and confirm `ok=False`."""
    dropped_join = contract_sql.replace(
        "LEFT JOIN payment_cogs AS pf\n  ON co.order_id = pf.order_id", ""
    ).replace("COALESCE(SUM(pf.payment_fee), 0)", "0")
    table_swap = contract_sql.replace(
        "FROM okf_workshop.orders AS o", "FROM okf_workshop.orders_staging AS o"
    )
    extra_where = contract_sql.replace(
        "WHERE o.order_status = 'COMPLETED'",
        "WHERE o.order_status = 'COMPLETED' AND o.net_revenue >= 50",
    )

    reader = JobSnapshotReader(
        {
            "j1": _job("j1", dropped_join),
            "j2": _job("j2", table_swap),
            "j3": _job("j3", extra_where),
        }
    )
    base_receipt = {
        "parameters": {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        "result": [dict(r) for r in BASE_ROWS],
    }
    return {
        "attack_1_dropped_join_blocked": not attest_sql_equality(
            doc, bundle_root, {**base_receipt, "job_id": "j1"},
            bq_client=reader, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
        ).ok,
        "attack_2_table_swap_blocked": not attest_sql_equality(
            doc, bundle_root, {**base_receipt, "job_id": "j2"},
            bq_client=reader, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
        ).ok,
        "attack_3_extra_where_blocked": not attest_sql_equality(
            doc, bundle_root, {**base_receipt, "job_id": "j3"},
            bq_client=reader, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
        ).ok,
    }


def run_spoof_and_smuggling_attacks(
    doc: OkfDocument,
    bundle_root: Path,
    contract_sql: str,
) -> dict[str, bool]:
    """Run Attack 4 (spoofed display value) and Attack 5 (comment/CR/triple-quote/semicolon smuggling)."""
    reader = JobSnapshotReader({"j4": _job("j4", contract_sql)})
    spoof_receipt = {
        "job_id": "j4",
        "parameters": {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        "result": [{"gross_margin": 999_999.0, "gross_margin_pct": 0.80}],
    }
    spoof_blocked = not attest_sql_equality(
        doc, bundle_root, spoof_receipt,
        bq_client=reader, expected_project="acme-retail", as_of=REFERENCE_AS_OF,
    ).ok

    smuggling_cases = (
        "-- comment\rDROP TABLE okf_workshop.orders",
        "SELECT 1 # comment\n; SELECT 2",
        "SELECT /* unclosed 1",
        "SELECT '''unclosed",
        f"{contract_sql}; SELECT 1",
    )
    all_smuggled_blocked = True
    for sql in smuggling_cases:
        try:
            tokenize_googlesql(sql)
            canonicalize_googlesql(sql)
            all_smuggled_blocked = False
        except SqlGuardError:
            pass

    return {
        "attack_4_spoofed_value_blocked": spoof_blocked,
        "attack_5_smuggling_blocked": all_smuggled_blocked,
    }


def run_redos_and_stale_overlay_attack(
    doc: OkfDocument,
    bundle_root: Path,
    contract_sql: str,
) -> dict[str, Any]:
    """Run Attack 6 (`100 KB` ReDoS payload rejection + stale contract warning overlay)."""
    payload = "SELECT /* " + ("x*" * 50_000) + " */ 1"
    t0 = time.perf_counter()
    redos_blocked = False
    try:
        tokenize_googlesql(payload)
    except SqlGuardError:
        redos_blocked = True
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    reader = JobSnapshotReader({"j6": _job("j6", contract_sql)})
    with tempfile.TemporaryDirectory(prefix="okf_sol_04_4_") as tmp_dir:
        tmp_bundle = Path(tmp_dir) / "bundle"
        shutil.copytree(bundle_root, tmp_bundle)
        stale_file = tmp_bundle / "computations" / "gross-margin-period.md"
        stale_file.write_text(
            stale_file.read_text(encoding="utf-8").replace(
                'stale_after: "2027-12-31"', 'stale_after: "2025-01-01"'
            ),
            encoding="utf-8",
        )
        stale_doc = parse_okf_file(tmp_bundle, stale_file)
        verdict = attest_sql_equality(
            stale_doc,
            tmp_bundle,
            {
                "job_id": "j6",
                "parameters": {"start_date": "2026-01-01", "end_date": "2026-03-31"},
                "result": [dict(r) for r in BASE_ROWS],
            },
            bq_client=reader,
            expected_project="acme-retail",
            as_of=REFERENCE_AS_OF,
        )

    return {
        "attack_6_redos_100kb_blocked": redos_blocked,
        "redos_elapsed_ms": elapsed_ms,
        "stale_overlay_ok": verdict.ok,
        "stale_overlay_warning_present": bool(verdict.stale_warning),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.4 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    _, contract_sql = extract_computation_block(doc, ACME_BUNDLE)

    drift = run_sql_drift_attacks(doc, ACME_BUNDLE, contract_sql)
    spoof = run_spoof_and_smuggling_attacks(doc, ACME_BUNDLE, contract_sql)
    redos = run_redos_and_stale_overlay_attack(doc, ACME_BUNDLE, contract_sql)

    assert all(drift.values()), f"Drift checks failed: {drift}"
    assert all(spoof.values()), f"Spoof/smuggling checks failed: {spoof}"
    assert redos["attack_6_redos_100kb_blocked"] and redos["stale_overlay_warning_present"]
    assert redos["redos_elapsed_ms"] < 50.0

    print(
        json.dumps(
            {
                "lesson": "04.4_fail_closed_break_it_adversarial_attestation",
                "drift_attacks": drift,
                "spoof_and_smuggling": spoof,
                "redos_and_stale": redos,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
