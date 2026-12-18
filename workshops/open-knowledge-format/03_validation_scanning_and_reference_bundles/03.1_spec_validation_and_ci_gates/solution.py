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
"""Lesson 03.1 reference solution: Deterministic OKF v0.3 CI validation gates and Break-It audits."""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.validator import ValidationReport, validate_bundle  # noqa: E402

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)


def evaluate_ci_gate(
    bundle_root: Path,
    *,
    strict: bool = False,
    as_of: datetime.datetime | None = None,
) -> dict[str, Any]:
    """Validate `bundle_root` and return a structured CI gate verdict dictionary."""
    report = validate_bundle(bundle_root, strict=strict, as_of=as_of)
    return {
        "ok": report.ok,
        "exit_code": 0 if report.ok else 1,
        "concept_count": report.concept_count,
        "error_codes": sorted({f.code for f in report.findings if f.severity == "error"}),
        "warning_codes": sorted({f.code for f in report.findings if f.severity == "warning"}),
        "info_codes": sorted({f.code for f in report.findings if f.severity == "info"}),
    }


def classify_findings_by_severity(report: ValidationReport) -> dict[str, list[dict[str, str]]]:
    """Group `report.findings` into `error`, `warning`, and `info` buckets sorted by `(code, path)`."""
    grouped: dict[str, list[dict[str, str]]] = {"error": [], "warning": [], "info": []}
    for finding in sorted(report.findings, key=lambda f: (f.code, f.path, f.message)):
        grouped[finding.severity].append(finding.to_dict())
    return grouped


def audit_mutated_bundle_scenarios(base_bundle_root: Path = ACME_BUNDLE) -> dict[str, bool]:
    """Verify `E201`, `E202`, `E220`, and `E230` using isolated temporary bundle copies."""
    checks: dict[str, bool] = {}

    with tempfile.TemporaryDirectory(prefix="okf_sol_03_1_") as tmp_dir:
        tmp_path = Path(tmp_dir)

        # 1. E201: Frontmatter in subdirectory index.md
        b1 = tmp_path / "e201"
        shutil.copytree(base_bundle_root, b1)
        (b1 / "metrics" / "index.md").write_text("---\ntitle: Bad\n---\n\n# Metrics\n", encoding="utf-8")
        r1 = validate_bundle(b1, strict=False, as_of=REFERENCE_AS_OF)
        checks["E201_subdir_index_frontmatter"] = (not r1.ok) and any(f.code == "E201" for f in r1.findings)

        # 2. E202: Frontmatter in reserved log.md
        b2 = tmp_path / "e202"
        shutil.copytree(base_bundle_root, b2)
        (b2 / "log.md").write_text("---\ntype: Log\n---\n\n## 2026-11-20\n", encoding="utf-8")
        r2 = validate_bundle(b2, strict=False, as_of=REFERENCE_AS_OF)
        checks["E202_log_frontmatter"] = (not r2.ok) and any(f.code == "E202" for f in r2.findings)

        # 3. E220: Missing runtime on Attested Computation
        b3 = tmp_path / "e220"
        shutil.copytree(base_bundle_root, b3)
        comp = b3 / "computations" / "gross-margin-period.md"
        comp.write_text(comp.read_text(encoding="utf-8").replace("runtime: bigquery\n", ""), encoding="utf-8")
        r3 = validate_bundle(b3, strict=False, as_of=REFERENCE_AS_OF)
        checks["E220_missing_runtime"] = (not r3.ok) and any(f.code == "E220" for f in r3.findings)

        # 4. E230: Path escape in Markdown link
        b4 = tmp_path / "e230"
        shutil.copytree(base_bundle_root, b4)
        orders = b4 / "tables" / "orders.md"
        orders.write_text(
            orders.read_text(encoding="utf-8") + "\nSee [Escape](../../../../etc/passwd).\n",
            encoding="utf-8",
        )
        r4 = validate_bundle(b4, strict=False, as_of=REFERENCE_AS_OF)
        checks["E230_escaping_link"] = (not r4.ok) and any(f.code == "E230" for f in r4.findings)

    return checks


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.1 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    default_gate = evaluate_ci_gate(ACME_BUNDLE, strict=False, as_of=REFERENCE_AS_OF)
    strict_gate = evaluate_ci_gate(ACME_BUNDLE, strict=True, as_of=REFERENCE_AS_OF)
    grouped = classify_findings_by_severity(
        validate_bundle(ACME_BUNDLE, strict=False, as_of=REFERENCE_AS_OF)
    )
    mutations = audit_mutated_bundle_scenarios(ACME_BUNDLE)

    assert default_gate["ok"] is True and default_gate["exit_code"] == 0
    assert strict_gate["ok"] is False and "W120" in strict_gate["warning_codes"]
    assert all(mutations.values()), f"Mutation audit failed: {mutations}"

    print(
        json.dumps(
            {
                "lesson": "03.1_spec_validation_and_ci_gates",
                "default_gate": default_gate,
                "strict_gate": strict_gate,
                "finding_counts": {k: len(v) for k, v in grouped.items()},
                "mutation_checks": mutations,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
