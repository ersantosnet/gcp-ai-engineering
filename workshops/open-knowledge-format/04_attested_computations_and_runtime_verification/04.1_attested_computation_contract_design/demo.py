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
"""Lesson 04.1 demo: Inspecting `Attested Computation` contracts, inline vs. external code, and runtime guards."""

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
    EXECUTION_PERMITTED_RUNTIMES,
    INSPECT_ONLY_RUNTIMES,
    AttestationError,
    execute_attested_bq,
    extract_computation_block,
)
from okf_lab.config import load_config  # noqa: E402
from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def inspect_contract(bundle_root: Path, rel_path: str) -> dict[str, Any]:
    """Parse an `Attested Computation` file and return normalized contract metadata."""
    doc = parse_okf_file(bundle_root, bundle_root / rel_path)
    runtime, code = extract_computation_block(doc, bundle_root)
    params = doc.frontmatter.get("parameters") or []
    return {
        "concept_id": doc.concept_id,
        "type": doc.frontmatter.get("type"),
        "runtime": runtime,
        "executable": runtime in EXECUTION_PERMITTED_RUNTIMES,
        "inspect_only": runtime in INSPECT_ONLY_RUNTIMES,
        "parameters": [p.get("name") for p in params if isinstance(p, dict)],
        "has_executor": bool(doc.frontmatter.get("executor")),
        "has_attester": bool(doc.frontmatter.get("attester")),
        "code_char_len": len(code),
    }


def run_ephemeral_contract_checks() -> dict[str, Any]:
    """Verify external `computation:` links, `runtime: python` refusal, and `E220`/`I206` diagnostics."""
    cfg = load_config()
    with tempfile.TemporaryDirectory(prefix="okf_04_1_") as tmp_dir:
        tmp_root = Path(tmp_dir)

        # 1. External computation SQL file resolved inside bundle
        ext_sql = tmp_root / "queries" / "daily_orders.sql"
        ext_sql.parent.mkdir(parents=True, exist_ok=True)
        ext_sql.write_text(
            "SELECT COUNT(*) AS completed_orders FROM okf_workshop.orders WHERE order_date = @run_date\n",
            encoding="utf-8",
        )
        ext_doc_path = tmp_root / "computations" / "daily-orders.md"
        ext_doc_path.parent.mkdir(parents=True, exist_ok=True)
        ext_doc_path.write_text(
            "---\n"
            "type: Attested Computation\n"
            "title: Daily Completed Orders\n"
            "runtime: bigquery\n"
            "computation: ../queries/daily_orders.sql\n"
            "parameters:\n"
            "  - name: run_date\n"
            "    type: date\n"
            "    required: true\n"
            "attester:\n"
            "  resource: ../queries/daily_orders.sql\n"
            "---\n\n# Daily Completed Orders\n",
            encoding="utf-8",
        )
        ext_doc = parse_okf_file(tmp_root, ext_doc_path)
        ext_rt, ext_code = extract_computation_block(ext_doc, tmp_root)

        # 2. Inspect-only `runtime: python` contract (must inspect cleanly, fail closed on execute)
        py_doc_path = tmp_root / "computations" / "churn-score.md"
        py_doc_path.write_text(
            "---\n"
            "type: Attested Computation\n"
            "title: Churn Score Formula (Inspect-Only Python)\n"
            "runtime: python\n"
            "parameters:\n"
            "  - name: horizon_days\n"
            "    type: integer\n"
            "    required: true\n"
            "---\n\n"
            "# Churn Score Formula\n\n"
            "## Computation\n\n"
            "```python\n"
            "def churn_rate(churned: int, active: int) -> float:\n"
            "    return churned / max(active, 1)\n"
            "```\n",
            encoding="utf-8",
        )
        py_doc = parse_okf_file(tmp_root, py_doc_path)
        py_rt, py_code = extract_computation_block(py_doc, tmp_root)
        python_blocked = False
        python_error = ""
        try:
            execute_attested_bq(py_doc, tmp_root, {"horizon_days": 30}, cfg, dry_run=True)
        except AttestationError as exc:
            python_blocked = True
            python_error = str(exc)

        # 3. Missing `runtime` -> E220, missing `attester` -> I206
        bad_doc_path = tmp_root / "computations" / "missing-runtime.md"
        bad_doc_path.write_text(
            "---\ntype: Attested Computation\ntitle: Incomplete Contract\n---\n\n# Incomplete\n",
            encoding="utf-8",
        )
        report = validate_bundle(tmp_root, strict=False)
        codes = sorted({f.code for f in report.findings})

    return {
        "external_file_runtime": ext_rt,
        "external_file_extracted": "completed_orders" in ext_code,
        "python_runtime_inspected": py_rt == "python" and "churn_rate" in py_code,
        "python_runtime_blocked": python_blocked,
        "python_block_reason": python_error,
        "validator_caught_e220": "E220" in codes,
        "validator_caught_i206": "I206" in codes,
    }


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Inspect Acme Retail Attested Computations and enforce runtime allowlist policies."""
    acme_computations = {
        "gross-margin-period": inspect_contract(ACME_BUNDLE, "computations/gross-margin-period.md"),
        "revenue-ytd": inspect_contract(ACME_BUNDLE, "computations/revenue-ytd.md"),
    }
    ephemeral = run_ephemeral_contract_checks()
    if not (
        ephemeral["external_file_extracted"]
        and ephemeral["python_runtime_blocked"]
        and ephemeral["validator_caught_e220"]
        and ephemeral["validator_caught_i206"]
    ):
        raise RuntimeError(f"Contract design checks failed: {ephemeral}")

    return {
        "lesson": "04.1_attested_computation_contract_design",
        "dry_run": dry_run,
        "execution_permitted_runtimes": sorted(EXECUTION_PERMITTED_RUNTIMES),
        "inspect_only_runtimes": sorted(INSPECT_ONLY_RUNTIMES),
        "acme_computations": acme_computations,
        "ephemeral_contract_checks": ephemeral,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.1: Attested Computation Contract Design"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Inspect contracts and runtime allowlists offline (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
