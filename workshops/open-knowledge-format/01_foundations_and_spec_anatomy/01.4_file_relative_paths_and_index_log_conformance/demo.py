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
"""Lesson 01.4 demo: File-relative link resolution, index.md rules, and log.md conformance."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.paths import PathSecurityError, resolve_okf_link  # noqa: E402
from okf_lab.scanner import regenerate_indexes  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def demonstrate_link_resolution(bundle_root: Path) -> list[tuple[str, str]]:
    """Test valid, fallback, percent-encoded, and malicious link targets from `metrics/gross-margin.md`."""
    source = bundle_root / "metrics" / "gross-margin.md"
    cases: tuple[tuple[str, bool], ...] = (
        ("revenue.md#calculation", False),
        ("../tables/orders.md#schema", False),
        ("/tables/orders.md", False),
        ("gross%2Dmargin.md", False),
        ("tables/orders.md", False),
        ("tables/orders.md", True),
        ("%2e%2e/%2e%2e/outside.md", False),
        ("javascript:alert(1)", False),
        ("file:///etc/hosts", False),
    )
    results: list[tuple[str, str]] = []
    for raw_target, v02_fallback in cases:
        label = f"{raw_target} (v02_fallback={v02_fallback})"
        try:
            resolved = resolve_okf_link(
                bundle_root,
                source,
                raw_target,
                allow_v02_root_fallback=v02_fallback,
            )
            rel = resolved.relative_to(bundle_root.resolve()).as_posix()
            state = "EXISTS" if resolved.exists() else "MISSING (W130)"
            results.append((label, f"RESOLVED -> {rel} [{state}]"))
        except PathSecurityError as exc:
            results.append((label, f"BLOCKED ({type(exc).__name__})"))
    return results


def run_index_and_log_break_it() -> dict[str, list[str]]:
    """Verify `E201` (subdir index frontmatter), `E202` (bad log.md), `E230`, and `W130`."""
    with tempfile.TemporaryDirectory(prefix="okf_l01_4_") as tmp:
        root = Path(tmp) / "broken_bundle"
        (root / "tables").mkdir(parents=True)
        (root / "index.md").write_text(
            "---\nokf_version: \"0.3\"\ntitle: Broken Demo\n---\n# Broken Demo\n",
            encoding="utf-8",
        )
        # E201: Subdirectory index.md with forbidden frontmatter
        (root / "tables" / "index.md").write_text(
            "---\ntitle: Illegal Subdir Frontmatter\n---\n# Tables\n",
            encoding="utf-8",
        )
        # E202: log.md with frontmatter AND reversed date ordering (oldest before newest)
        (root / "log.md").write_text(
            "---\ntitle: Bad Log\n---\n# Log\n\n## 2026-09-01\n- **Creation** Init\n\n## 2026-10-15\n- **Update** Out of order\n",
            encoding="utf-8",
        )
        # W130 + E230: concept linking to missing sibling and escaping path
        (root / "tables" / "orders.md").write_text(
            "---\ntype: BigQuery Table\n---\n# Orders\n\n"
            "See [Missing](missing.md) and [Escape](../../../outside.md).\n",
            encoding="utf-8",
        )

        report = validate_bundle(root, strict=False)
        codes_by_path: dict[str, list[str]] = {}
        for finding in report.findings:
            codes_by_path.setdefault(finding.path, []).append(f"{finding.severity}:{finding.code}")
        return codes_by_path


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 01.4: File-Relative Paths & Index/Log Conformance."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline (default).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    print("[01.4] File-Relative Paths, index.md & log.md Conformance (offline)")
    if args.print_plan and not args.dry_run:
        print("  1. Resolve file-relative, leading-/, fragment, percent-encoded, and v0.2-fallback links.")
        print("  2. Preview `regenerate_indexes(dry_run=True)` verifying root vs. subdirectory frontmatter.")
        print("  3. Trigger `E201`, `E202`, `E230`, and `W130` in an isolated temporary bundle.")
        return 0

    print("\n--- Link Resolution Matrix (from metrics/gross-margin.md) ---")
    for label, outcome in demonstrate_link_resolution(DEFAULT_BUNDLE_DIR):
        print(f"  {label:46s} -> {outcome}")

    previews = regenerate_indexes(DEFAULT_BUNDLE_DIR, dry_run=True)
    subdir_fm = [p for p, txt in previews.items() if p != "index.md" and txt.startswith("---")]
    print("\n--- Regenerated Index Preview (`dry_run=True`) ---")
    print(
        f"  index_files={len(previews)} root_has_frontmatter={previews['index.md'].startswith('---')} "
        f"subdir_frontmatter_violations={len(subdir_fm)}"
    )

    print("\n--- Break-It Conformance Diagnostics (`E201`, `E202`, `E230`, `W130`) ---")
    for rel_path, codes in sorted(run_index_and_log_break_it().items()):
        print(f"  {rel_path:20s}: {', '.join(codes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
