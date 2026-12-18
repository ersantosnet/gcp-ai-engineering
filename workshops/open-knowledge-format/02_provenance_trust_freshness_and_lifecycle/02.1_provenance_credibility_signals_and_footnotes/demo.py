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
"""Lesson 02.1 demo: Provenance (`generated`, `sources[]`), credibility signals, and footnotes."""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import OkfDocument, parse_okf_file, parse_rfc3339  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
INLINE_FOOTNOTE_RE = re.compile(r"\[\^([A-Za-z0-9_-]+)\](?!:)")
DEF_FOOTNOTE_RE = re.compile(r"(?m)^\[\^([A-Za-z0-9_-]+)\]:")


def summarize_document_provenance(doc: OkfDocument) -> dict[str, Any]:
    """Compute credibility signals, usage rate, upstream drift, and footnote alignment for one concept."""
    fm = doc.frontmatter
    generated = fm.get("generated") or {}
    gen_at = parse_rfc3339(generated["at"]) if generated.get("at") else None
    usage_win = fm.get("usage_window") or {}
    window_days: int | None = None
    if usage_win.get("from") and usage_win.get("to"):
        delta = parse_rfc3339(usage_win["to"]) - parse_rfc3339(usage_win["from"])
        window_days = max(1, delta.days)

    sources = fm.get("sources") or []
    source_ids: set[str] = set()
    drifted_sources: list[str] = []
    max_daily_rate = 0.0

    for src in sources:
        if "id" in src:
            source_ids.add(str(src["id"]))
        if src.get("last_modified") and gen_at is not None:
            if parse_rfc3339(src["last_modified"]) > gen_at:
                drifted_sources.append(str(src.get("id") or src.get("resource")))
        if isinstance(src.get("usage_count"), (int, float)) and window_days:
            max_daily_rate = max(max_daily_rate, float(src["usage_count"]) / window_days)

    inline_refs = set(INLINE_FOOTNOTE_RE.findall(doc.body))
    def_refs = set(DEF_FOOTNOTE_RE.findall(doc.body))

    return {
        "concept_id": doc.concept_id,
        "generated_by": generated.get("by"),
        "source_count": len(sources),
        "window_days": window_days,
        "max_daily_usage": round(max_daily_rate, 1),
        "drifted_sources": drifted_sources,
        "inline_footnotes": sorted(inline_refs),
        "footnotes_aligned": (inline_refs == def_refs) and inline_refs.issubset(source_ids),
    }


def run_provenance_break_it() -> dict[str, list[str]]:
    """Verify `E210` (missing generated.by), `E212` (bad last_modified), and `E213` (missing resource)."""
    with tempfile.TemporaryDirectory(prefix="okf_l02_1_") as tmp:
        root = Path(tmp) / "prov_break_it"
        root.mkdir()
        (root / "bad_provenance.md").write_text(
            "---\n"
            "type: Metric\n"
            "title: Broken Provenance Sample\n"
            "generated:\n"
            "  at: \"2026-10-15T12:00:00Z\"\n"
            "sources:\n"
            "  - title: Source Missing Resource\n"
            "  - resource: https://example.com/wiki\n"
            "    last_modified: \"2026-10-10T18:00:00\"\n"
            "---\n"
            "# Broken Provenance Sample\n",
            encoding="utf-8",
        )
        report = validate_bundle(root, strict=False)
        return {
            "ok": [str(report.ok)],
            "error_codes": [f.code for f in report.findings if f.severity == "error"],
        }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.1: Provenance, Credibility Signals & Footnotes."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline (default).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    print("[02.1] Provenance, Objective Credibility Signals & Footnotes (offline)")
    if args.print_plan and not args.dry_run:
        print("  1. Inspect `generated`, `sources[]`, `usage_window`, and `[^id]` footnotes across `acme_retail_v03`.")
        print("  2. Compute daily usage rates and check for upstream drift (`last_modified > generated.at`).")
        print("  3. Trigger `E210`, `E212`, and `E213` provenance validation errors offline.")
        return 0

    print("\n--- Acme Retail Provenance & Footnote Audit ---")
    for entry in scan_bundle(DEFAULT_BUNDLE_DIR):
        doc = parse_okf_file(DEFAULT_BUNDLE_DIR, DEFAULT_BUNDLE_DIR / entry.rel_path)
        info = summarize_document_provenance(doc)
        print(
            f"  {info['concept_id']:34s} | sources={info['source_count']} "
            f"| daily_usage={info['max_daily_usage']:5.1f} "
            f"| footnotes={info['inline_footnotes']} aligned={info['footnotes_aligned']} "
            f"| drift={len(info['drifted_sources'])}"
        )

    print("\n--- Break-It Provenance Defects (`E210`, `E212`, `E213`) ---")
    break_it = run_provenance_break_it()
    print(f"  ok={break_it['ok'][0]} error_codes={break_it['error_codes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
