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
"""Lesson 04.2 reference solution: Parameterized BigQuery job configs, FQN guards, and ephemeral receipts."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402
    SqlGuardError,
    build_bq_query_job_config,
    check_fqn_allowed,
    execute_attested_bq,
)
from okf_lab.config import DEFAULT_MAX_BYTES_BILLED, MIN_BYTES_BILLED, OkfConfig, load_config  # noqa: E402
from okf_lab.parser import parse_okf_file  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def prepare_guarded_margin_job(
    start_date: str,
    end_date: str,
    *,
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
) -> dict[str, Any]:
    """Build a named-parameter BigQuery job config for `computations/gross-margin-period.md`."""
    doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    job_cfg = build_bq_query_job_config(
        doc.concept_id,
        {"start_date": start_date, "end_date": end_date},
        doc.frontmatter["parameters"],
        max_bytes_billed=max_bytes_billed,
    )
    if job_cfg["use_legacy_sql"] is not False or job_cfg["maximum_bytes_billed"] < MIN_BYTES_BILLED:
        raise ValueError("Invalid job config invariants.")
    return job_cfg


def audit_fqn_boundaries(
    candidate_fqns: Sequence[str],
    allowed_projects: Collection[str],
) -> dict[str, list[str]]:
    """Classify each candidate FQN into `allowed` or `blocked` via `check_fqn_allowed()`."""
    allowed: list[str] = []
    blocked: list[str] = []
    for fqn in candidate_fqns:
        try:
            normalized = check_fqn_allowed(fqn, allowed_projects)
            allowed.append(normalized)
        except SqlGuardError:
            blocked.append(fqn)
    return {"allowed": allowed, "blocked": blocked}


def execute_and_archive_ephemeral_receipt(
    start_date: str,
    end_date: str,
    cfg: OkfConfig | None = None,
) -> dict[str, Any]:
    """Execute dry-run attested query and round-trip its receipt strictly inside `TemporaryDirectory`."""
    active_cfg = cfg if cfg is not None else load_config()
    doc = parse_okf_file(ACME_BUNDLE, ACME_BUNDLE / "computations" / "gross-margin-period.md")
    receipt = execute_attested_bq(
        doc,
        ACME_BUNDLE,
        {"start_date": start_date, "end_date": end_date},
        active_cfg,
        dry_run=True,
    )
    with tempfile.TemporaryDirectory(prefix="okf_sol_04_2_") as tmp_dir:
        receipt_path = Path(tmp_dir) / "margin.receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        return json.loads(receipt_path.read_text(encoding="utf-8"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 04.2 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    job_cfg = prepare_guarded_margin_job("2026-01-01", "2026-03-31")
    fqn_audit = audit_fqn_boundaries(
        [
            "okf_workshop.orders",
            "acme-retail.okf_workshop.orders",
            "rogue-project.okf_workshop.orders",
            "okf_workshop.INFORMATION_SCHEMA.TABLES",
        ],
        allowed_projects={"acme-retail"},
    )
    archived = execute_and_archive_ephemeral_receipt("2026-01-01", "2026-03-31")

    assert job_cfg["labels"]["okf_concept"] == "computations-gross-margin-period"
    assert len(fqn_audit["allowed"]) == 2 and len(fqn_audit["blocked"]) == 2
    assert archived["dry_run"] is True and archived["bytes_billed"] == 0

    print(
        json.dumps(
            {
                "lesson": "04.2_safe_bigquery_parameterized_execution",
                "job_config": job_cfg,
                "fqn_audit": fqn_audit,
                "ephemeral_receipt_summary": {
                    "concept_id": archived["concept_id"],
                    "job_id": archived["job_id"],
                    "parameters": archived["parameters"],
                },
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
