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
"""Lesson 01.1 demo: Why OKF v0.3, open concept taxonomy, and zero-ceremony portability."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import dump_okf_document, parse_okf_file, parse_okf_text  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"

HARNESS_POSITIONING: tuple[tuple[str, str, str], ...] = (
    ("AGENTS.md", "How should the agent behave?", "Policy, git hygiene, approval gates"),
    ("SKILL.md", "How do we perform a task?", "Repeatable workflow + validation scripts"),
    ("OKF v0.3 Bundle", "What exists and what do we know?", "Versioned facts, trust, freshness, attestation"),
)


def inspect_open_taxonomy(bundle_root: Path) -> dict[str, Any]:
    """Scan an OKF v0.3 bundle and measure its open `type` distribution and progressive-disclosure footprint."""
    entries = scan_bundle(bundle_root)
    type_counts = Counter(entry.type for entry in entries)
    root_index_chars = (bundle_root / "index.md").read_text(encoding="utf-8")
    total_concept_chars = sum(entry.char_len for entry in entries)
    return {
        "bundle_name": bundle_root.name,
        "concept_count": len(entries),
        "type_counts": dict(sorted(type_counts.items())),
        "root_index_chars": len(root_index_chars),
        "total_concept_chars": total_concept_chars,
        "index_share_pct": round((len(root_index_chars) / max(total_concept_chars, 1)) * 100.0, 1),
    }


def demonstrate_open_type_and_break_it() -> dict[str, Any]:
    """Verify open domain `type` acceptance and missing-`type` (`W120`) classification in a temporary bundle."""
    with tempfile.TemporaryDirectory(prefix="okf_l01_1_") as tmp:
        root = Path(tmp) / "custom_corpus"
        (root / "runbooks").mkdir(parents=True)
        (root / "index.md").write_text(
            dump_okf_document(
                {
                    "okf_version": "0.3",
                    "title": "SRE Operations Corpus",
                    "description": "Demonstrates OKF v0.3 open concept types.",
                },
                "# SRE Operations Corpus\n\n- [Runbooks](runbooks/index.md)\n",
            ),
            encoding="utf-8",
        )
        (root / "runbooks" / "index.md").write_text(
            "# Runbooks\n\n- [Checkout Latency Triage](checkout-latency.md)\n",
            encoding="utf-8",
        )

        # Custom domain type: only `type` is required by OKF v0.3.
        custom_text = dump_okf_document(
            {
                "type": "Incident Runbook",
                "title": "Checkout Latency Triage",
                "x-sre-severity": "sev1",
            },
            "# Checkout Latency Triage\n\nCheck regional load balancer error ratios first.\n",
        )
        runbook_path = root / "runbooks" / "checkout-latency.md"
        runbook_path.write_text(custom_text, encoding="utf-8")

        # Break-It file: frontmatter present, but missing `type:` -> classified as non_concept (W120).
        missing_type_path = root / "notes.md"
        missing_type_path.write_text(
            dump_okf_document(
                {"title": "Unclassified Scratch Note", "tags": ["scratch"]},
                "# Scratch Note\n\nMissing `type:` keeps this out of the concept inventory.\n",
            ),
            encoding="utf-8",
        )

        parsed_custom = parse_okf_file(root, runbook_path)
        parsed_missing = parse_okf_text(
            missing_type_path.read_text(encoding="utf-8"),
            path=missing_type_path,
            bundle_root=root,
        )
        default_report = validate_bundle(root, strict=False)
        strict_report = validate_bundle(root, strict=True)
        return {
            "custom_kind": parsed_custom.kind,
            "custom_type": parsed_custom.frontmatter["type"],
            "preserved_extension": parsed_custom.frontmatter["x-sre-severity"],
            "missing_type_kind": parsed_missing.kind,
            "default_ok": default_report.ok,
            "strict_ok": strict_report.ok,
            "warning_codes": [f.code for f in default_report.findings if f.severity == "warning"],
        }


def build_plan() -> list[str]:
    """Return lesson execution steps."""
    return [
        "1. Contrast AGENTS.md, SKILL.md, and OKF v0.3 across behavior, procedure, and knowledge.",
        "2. Scan `data/bundles/acme_retail_v03/` to inspect its open `type` distribution and root index footprint.",
        "3. Validate custom domain concept `type: Incident Runbook` and confirm missing `type:` emits `W120`.",
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.1: Why OKF v0.3 & Corpus Taxonomy.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run offline against local synthetic fixtures (default behavior).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    print("[01.1] Why OKF v0.3 & Corpus Taxonomy (offline)")
    for step in build_plan():
        print(f"  {step}")
    if args.print_plan and not args.dry_run:
        return 0

    print("\n--- Harness Positioning ---")
    for convention, question, scope in HARNESS_POSITIONING:
        print(f"  {convention:16s} | {question:35s} | {scope}")

    taxonomy = inspect_open_taxonomy(DEFAULT_BUNDLE_DIR)
    print("\n--- Acme Retail OKF v0.3 Taxonomy ---")
    print(
        f"  bundle={taxonomy['bundle_name']} concepts={taxonomy['concept_count']} "
        f"root_index_chars={taxonomy['root_index_chars']} "
        f"total_concept_chars={taxonomy['total_concept_chars']} "
        f"index_share={taxonomy['index_share_pct']}%"
    )
    for concept_type, count in taxonomy["type_counts"].items():
        print(f"  - {concept_type}: {count}")

    probe = demonstrate_open_type_and_break_it()
    print("\n--- Open Type System & Missing-Type Break-It ---")
    print(
        f"  custom_type={probe['custom_type']!r} kind={probe['custom_kind']} "
        f"extension={probe['preserved_extension']!r}"
    )
    print(
        f"  missing_type kind={probe['missing_type_kind']} "
        f"default_ok={probe['default_ok']} strict_ok={probe['strict_ok']} "
        f"warnings={probe['warning_codes']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
