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
"""Lesson 01.1 reference solution: OKF v0.3 open taxonomy and minimal concept authoring."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import dump_okf_document, parse_okf_file  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402


def summarize_corpus_taxonomy(bundle_root: Path) -> dict[str, Any]:
    """Return concept counts grouped by open `type` plus character footprint stats."""
    entries = scan_bundle(bundle_root)
    counts = Counter(entry.type for entry in entries)
    return {
        "concept_count": len(entries),
        "types": dict(sorted(counts.items())),
        "has_attested_computation": "Attested Computation" in counts,
        "total_concept_chars": sum(entry.char_len for entry in entries),
    }


def build_minimal_concept_doc(
    concept_type: str,
    title: str,
    body: str,
    *,
    extra_fields: Mapping[str, Any] | None = None,
) -> str:
    """Serialize a minimal valid OKF v0.3 concept document requiring only a non-empty `type`."""
    cleaned_type = concept_type.strip()
    if not cleaned_type:
        raise ValueError("OKF concept `type` must be a non-empty string.")
    fm: dict[str, Any] = {"type": cleaned_type}
    if title.strip():
        fm["title"] = title.strip()
    if extra_fields:
        for key, value in extra_fields.items():
            if key != "type":
                fm[str(key)] = value
    return dump_okf_document(fm, body.rstrip() + "\n")


def audit_open_type_compatibility(bundle_root: Path, custom_types: Sequence[str]) -> dict[str, Any]:
    """Verify that custom domain `type` strings parse as `concept` without validation errors."""
    tested: list[str] = []
    with tempfile.TemporaryDirectory(prefix="okf_l01_1_sol_") as tmp:
        temp_root = Path(tmp) / bundle_root.name
        temp_root.mkdir(parents=True)
        (temp_root / "index.md").write_text(
            dump_okf_document(
                {"okf_version": "0.3", "title": "Open Type Compatibility Check"},
                "# Open Type Compatibility Check\n",
            ),
            encoding="utf-8",
        )
        for idx, ctype in enumerate(custom_types, start=1):
            fname = f"custom_{idx}.md"
            fpath = temp_root / fname
            fpath.write_text(
                build_minimal_concept_doc(
                    ctype,
                    f"Custom Example {idx}",
                    f"# Custom Example {idx}\n\nValidates open concept type `{ctype}`.",
                    extra_fields={"x-workshop-check": "01.1"},
                ),
                encoding="utf-8",
            )
            parsed = parse_okf_file(temp_root, fpath)
            if parsed.kind != "concept":
                return {"tested": tested, "all_valid": False}
            tested.append(parsed.frontmatter["type"])
        report = validate_bundle(temp_root, strict=True)
        return {"tested": tested, "all_valid": report.ok and report.concept_count == len(custom_types)}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.1 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    bundle = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
    summary = summarize_corpus_taxonomy(bundle)
    assert summary["concept_count"] >= 9, summary
    assert summary["has_attested_computation"] is True, summary
    assert summary["types"]["Metric"] >= 2, summary

    minimal = build_minimal_concept_doc(
        "Playbook",
        "Incident Escalation",
        "# Incident Escalation\n\nPage the primary on-call engineer.",
        extra_fields={"x-ops-channel": "sre-triage"},
    )
    assert "type: Playbook" in minimal and "x-ops-channel: sre-triage" in minimal

    compat = audit_open_type_compatibility(bundle, ("API Endpoint", "Incident Playbook", "Compliance Control"))
    assert compat["all_valid"] is True and len(compat["tested"]) == 3, compat

    print(
        f"[01.1][solution] PASS | concepts={summary['concept_count']} "
        f"types={list(summary['types'].keys())} custom_compat={compat['tested']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
