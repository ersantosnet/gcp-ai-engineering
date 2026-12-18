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
"""Lesson 04.3 reference solution: Deterministic GoogleSQL canonicalization and job attestation."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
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
)
from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)


class AuthoritativeJobLookup:
    """Minimal read-only BigQuery job lookup backed by `types.SimpleNamespace` records."""

    def __init__(self, jobs: Mapping[str, SimpleNamespace]) -> None:
        self._jobs = dict(jobs)

    def get_job(self, job_id: str) -> SimpleNamespace:
        return self._jobs[job_id]


def compare_sql_canonically(sql_a: str, sql_b: str) -> dict[str, Any]:
    """Canonicalize `sql_a` and `sql_b` and return exact token-tuple equality details."""
    tok_a = canonicalize_googlesql(sql_a)
    tok_b = canonicalize_googlesql(sql_b)
    return {
        "equal": tok_a == tok_b,
        "token_count_a": len(tok_a),
        "token_count_b": len(tok_b),
    }


def verify_job_provenance_and_fidelity(
    doc: OkfDocument,
    bundle_root: Path,
    receipt: Mapping[str, Any],
    job_client: Any,
    *,
    expected_project: str,
    as_of: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Run `attest_sql_equality` and return fail-closed display authorization."""
    verdict = attest_sql_equality(
        doc,
        bundle_root,
        receipt,
        bq_client=job_client,
        expected_project=expected_project,
        as_of=as_of,
    )
    return {
        "ok": verdict.ok,
        "display_permitted": bool(verdict.ok),
        "reason": verdict.reason,
        "stale_warning": verdict.stale_warning,
        "receipt_summary": verdict.receipt_summary,
    }


def audit_metadata_and_dml_blocks(sql_probes: Sequence[str]) -> dict[str, bool]:
    """Verify every unsafe SQL probe raises `SqlGuardError` in `canonicalize_googlesql`."""
    blocked: dict[str, bool] = {}
    for idx, probe in enumerate(sql_probes, start=1):
        did_block = False
        try:
            canonicalize_googlesql(probe)
        except SqlGuardError:
            did_block = True
        blocked[f"probe_{idx}"] = did_block
    return blocked


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.3 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    _, contract_sql = extract_computation_block(doc, ACME_BUNDLE)

    reformatted = (
        "/* ok */\n"
        + contract_sql.replace("SELECT", "select").replace("FROM", "from")
        + ";"
    )
    cmp_res = compare_sql_canonically(contract_sql, reformatted)
    rows = [{"gross_margin": 558_250.0, "gross_margin_pct": 0.4466}]
    job = SimpleNamespace(
        job_id="job-043-verified",
        query=contract_sql,
        query_parameters=[
            SimpleNamespace(name="start_date", value="2026-01-01"),
            SimpleNamespace(name="end_date", value="2026-03-31"),
        ],
        project="acme-retail",
        state="DONE",
        use_legacy_sql=False,
        total_bytes_billed=52_428_800,
        result=lambda: [dict(r) for r in rows],
    )
    client = AuthoritativeJobLookup({"job-043-verified": job})
    receipt = {
        "job_id": "job-043-verified",
        "parameters": {"start_date": "2026-01-01", "end_date": "2026-03-31"},
        "result": [dict(r) for r in rows],
    }
    verdict = verify_job_provenance_and_fidelity(
        doc,
        ACME_BUNDLE,
        receipt,
        client,
        expected_project="acme-retail",
        as_of=REFERENCE_AS_OF,
    )
    blocks = audit_metadata_and_dml_blocks(
        [
            "DELETE FROM okf_workshop.orders WHERE TRUE",
            "SELECT 1; DROP TABLE okf_workshop.orders",
            "SELECT * FROM okf_workshop.INFORMATION_SCHEMA.TABLES",
            "SELECT * FROM `acme-retail.okf_workshop.INFORMATION_SCHEMA.COLUMNS`",
        ]
    )

    assert cmp_res["equal"] is True
    assert verdict["ok"] is True and verdict["display_permitted"] is True
    assert all(blocks.values()), f"Expected all unsafe SQL probes blocked: {blocks}"

    print(
        json.dumps(
            {
                "lesson": "04.3_deterministic_attesters_and_provenance_fidelity",
                "canonical_compare": cmp_res,
                "verdict": verdict,
                "unsafe_probes_blocked": blocks,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
