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
"""Lesson 02.1 reference solution: Provenance signals, upstream drift, and footnote alignment."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import OkfDocument, parse_okf_file, parse_rfc3339  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402

INLINE_FOOTNOTE_RE = re.compile(r"\[\^([A-Za-z0-9_-]+)\](?!:)")
DEF_FOOTNOTE_RE = re.compile(r"(?m)^\[\^([A-Za-z0-9_-]+)\]:")


def extract_provenance_signals(doc: OkfDocument) -> dict[str, Any]:
    """Extract objective credibility signals and upstream drift flags from an `OkfDocument`."""
    fm = doc.frontmatter
    generated = fm.get("generated") or {}
    gen_by = generated.get("by") if isinstance(generated, dict) else None
    gen_at = parse_rfc3339(generated["at"]) if isinstance(generated, dict) and generated.get("at") else None

    usage_window = fm.get("usage_window") or {}
    window_days = 0
    if isinstance(usage_window, dict) and usage_window.get("from") and usage_window.get("to"):
        window_days = max(1, (parse_rfc3339(usage_window["to"]) - parse_rfc3339(usage_window["from"])).days)

    sources = fm.get("sources") or []
    daily_rate = 0.0
    upstream_drift = False
    for src in sources:
        if not isinstance(src, dict):
            continue
        if isinstance(src.get("usage_count"), (int, float)) and window_days > 0:
            daily_rate = max(daily_rate, float(src["usage_count"]) / window_days)
        if gen_at is not None and src.get("last_modified"):
            if parse_rfc3339(src["last_modified"]) > gen_at:
                upstream_drift = True

    return {
        "generated_by": gen_by,
        "source_count": len(sources),
        "daily_usage_rate": round(daily_rate, 2),
        "upstream_drift": upstream_drift,
    }


def verify_footnote_source_alignment(doc: OkfDocument) -> dict[str, Any]:
    """Verify inline `[^id]` references match footnote definitions and declared `sources[].id`."""
    sources = doc.frontmatter.get("sources") or []
    source_ids = {str(s["id"]) for s in sources if isinstance(s, dict) and "id" in s}
    inline_refs = set(INLINE_FOOTNOTE_RE.findall(doc.body))
    def_refs = set(DEF_FOOTNOTE_RE.findall(doc.body))
    missing_defs = sorted(inline_refs - def_refs)
    unbacked = sorted(inline_refs - source_ids)
    return {
        "aligned": (not missing_defs) and (not unbacked),
        "missing_definitions": missing_defs,
        "unbacked_citations": unbacked,
    }


def audit_bundle_provenance(bundle_root: Path) -> dict[str, Any]:
    """Audit all concepts in `bundle_root` for sources, drift, and footnote alignment."""
    entries = scan_bundle(bundle_root)
    drifted: list[str] = []
    all_aligned = True
    for entry in entries:
        doc = parse_okf_file(bundle_root, bundle_root / entry.rel_path)
        signals = extract_provenance_signals(doc)
        alignment = verify_footnote_source_alignment(doc)
        if signals["upstream_drift"]:
            drifted.append(doc.concept_id)
        if not alignment["aligned"]:
            all_aligned = False
    return {
        "concepts_audited": len(entries),
        "all_footnotes_aligned": all_aligned,
        "drifted_concepts": sorted(drifted),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.1 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    bundle = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
    orders_doc = parse_okf_file(bundle, bundle / "tables" / "orders.md")
    orders_sig = extract_provenance_signals(orders_doc)
    assert orders_sig["source_count"] == 1 and orders_sig["daily_usage_rate"] > 150.0, orders_sig
    assert orders_sig["upstream_drift"] is False, orders_sig

    orders_fn = verify_footnote_source_alignment(orders_doc)
    assert orders_fn["aligned"] is True, orders_fn

    audit = audit_bundle_provenance(bundle)
    assert audit["concepts_audited"] >= 9 and audit["all_footnotes_aligned"] is True, audit
    assert audit["drifted_concepts"] == [], audit

    print(
        f"[02.1][solution] PASS | audited={audit['concepts_audited']} "
        f"orders_daily_usage={orders_sig['daily_usage_rate']} aligned={audit['all_footnotes_aligned']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
