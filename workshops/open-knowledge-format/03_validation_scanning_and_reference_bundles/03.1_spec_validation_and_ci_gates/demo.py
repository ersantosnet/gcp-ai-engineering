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
"""Lesson 03.1 demo: Deterministic OKF v0.3 spec validation, strict CI gates, and Break-It mutations."""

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

ECOSYSTEM_LINTER_MATRIX: tuple[dict[str, str], ...] = (
    {
        "tool": "okf_lab.validator",
        "scope": "Errors E100-E230, Warnings W120-W150, Info I204-I206 (--json, --strict)",
        "ci_behavior": "Exit 1 on errors; exit 1 on warnings when --strict is set",
    },
    {
        "tool": "okflint",
        "scope": "Core (F001-F002, R001-R002), Profile (F101-F106, S101-S102), Hygiene (L001-L003, S201, R201, F201)",
        "ci_behavior": "validate exits 1 on Core/Profile errors; audit always exits 0",
    },
    {
        "tool": "OKF-Schema",
        "scope": "Per-type JSON, YAML, or JSON5 frontmatter schemas under _schema/",
        "ci_behavior": "Validates domain-specific keys beyond core OKF v0.3",
    },
    {
        "tool": "okf-cli",
        "scope": "35 okf/* spec rules (34 mapped + okf/bundle/version) and 26 kc/* catalog rules",
        "ci_behavior": "Single Go binary supporting okf check --strict and okf migrate",
    },
)


def summarize_report(report: ValidationReport) -> dict[str, Any]:
    """Build a compact JSON-serializable summary of a `ValidationReport`."""
    return {
        "ok": report.ok,
        "strict": report.strict,
        "concept_count": report.concept_count,
        "error_codes": sorted({f.code for f in report.findings if f.severity == "error"}),
        "warning_codes": sorted({f.code for f in report.findings if f.severity == "warning"}),
        "info_codes": sorted({f.code for f in report.findings if f.severity == "info"}),
        "finding_count": len(report.findings),
    }


def run_break_it_mutations(base_bundle: Path = ACME_BUNDLE) -> dict[str, dict[str, Any]]:
    """Run six isolated Break-It mutations in ephemeral temporary directories and capture codes."""
    results: dict[str, dict[str, Any]] = {}

    scenarios: tuple[tuple[str, str], ...] = (
        ("subdir_index_frontmatter", "E201"),
        ("log_out_of_order", "E202"),
        ("missing_computation_runtime", "E220"),
        ("duplicate_yaml_key", "E103"),
        ("superseded_cycle", "E230"),
        ("nonstandard_ttl_key", "W150"),
    )

    for name, expected_code in scenarios:
        with tempfile.TemporaryDirectory(prefix=f"okf_03_1_{name}_") as tmp_dir:
            copy_root = Path(tmp_dir) / "bundle"
            shutil.copytree(base_bundle, copy_root)

            if name == "subdir_index_frontmatter":
                target = copy_root / "tables" / "index.md"
                target.write_text("---\ntitle: Tables\n---\n\n# Tables\n", encoding="utf-8")
            elif name == "log_out_of_order":
                target = copy_root / "log.md"
                target.write_text(
                    "# Bundle Change Log\n\n## 2026-09-01\n\n- **Creation** initial.\n\n"
                    "## 2026-12-01\n\n- **Update** out of descending order.\n",
                    encoding="utf-8",
                )
            elif name == "missing_computation_runtime":
                target = copy_root / "computations" / "revenue-ytd.md"
                text = target.read_text(encoding="utf-8").replace("runtime: bigquery\n", "")
                target.write_text(text, encoding="utf-8")
            elif name == "duplicate_yaml_key":
                target = copy_root / "policies" / "margin-standard.md"
                text = target.read_text(encoding="utf-8").replace(
                    "status: stable\n", "status: stable\nstatus: deprecated\n", 1
                )
                target.write_text(text, encoding="utf-8")
            elif name == "superseded_cycle":
                a_path = copy_root / "metrics" / "cycle-a.md"
                b_path = copy_root / "metrics" / "cycle-b.md"
                a_path.write_text(
                    "---\ntype: Metric\ntitle: Cycle A\nstatus: deprecated\n"
                    "superseded_by: cycle-b.md\n---\n\n# Cycle A\n",
                    encoding="utf-8",
                )
                b_path.write_text(
                    "---\ntype: Metric\ntitle: Cycle B\nstatus: deprecated\n"
                    "superseded_by: cycle-a.md\n---\n\n# Cycle B\n",
                    encoding="utf-8",
                )
            elif name == "nonstandard_ttl_key":
                target = copy_root / "metrics" / "revenue.md"
                text = target.read_text(encoding="utf-8").replace(
                    'stale_after: "2027-12-31"\n', 'stale_after: "2027-12-31"\nttl: 30d\n', 1
                )
                target.write_text(text, encoding="utf-8")

            strict_mode = expected_code.startswith("W")
            report = validate_bundle(copy_root, strict=strict_mode, as_of=REFERENCE_AS_OF)
            all_codes = sorted({f.code for f in report.findings})
            results[name] = {
                "expected_code": expected_code,
                "triggered": expected_code in all_codes,
                "gate_ok": report.ok,
                "observed_codes": all_codes,
            }

    return results


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Execute Lesson 03.1 validation checks and Break-It audit."""
    default_report = validate_bundle(ACME_BUNDLE, strict=False, as_of=REFERENCE_AS_OF)
    strict_report = validate_bundle(ACME_BUNDLE, strict=True, as_of=REFERENCE_AS_OF)
    break_it = run_break_it_mutations(ACME_BUNDLE)

    if not default_report.ok:
        raise RuntimeError(f"Expected acme_retail_v03 strict=False ok=True, got {default_report}")
    if strict_report.ok:
        raise RuntimeError("Expected acme_retail_v03 strict=True ok=False due to W120 on README.md")
    if not all(item["triggered"] and not item["gate_ok"] for item in break_it.values()):
        raise RuntimeError(f"One or more Break-It mutations did not trigger expected gate: {break_it}")

    return {
        "lesson": "03.1_spec_validation_and_ci_gates",
        "dry_run": dry_run,
        "acme_retail_default": summarize_report(default_report),
        "acme_retail_strict": summarize_report(strict_report),
        "break_it_mutations": break_it,
        "ecosystem_linters": list(ECOSYSTEM_LINTER_MATRIX),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.1: OKF v0.3 Spec Validation & CI Gates")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic offline validation and ephemeral Break-It mutations (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    payload = run_demo(dry_run=args.dry_run)
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
