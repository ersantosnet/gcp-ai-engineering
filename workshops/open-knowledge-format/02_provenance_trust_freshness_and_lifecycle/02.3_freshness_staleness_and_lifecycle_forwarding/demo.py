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
"""Lesson 02.3 demo: Freshness (`stale_after`), lifecycle (`status`), cycle-safe `superseded_by`, and non-standard keys."""

from __future__ import annotations

import argparse
import datetime
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402
from okf_lab.paths import (  # noqa: E402
    PathSecurityError,
    SupersededCycleError,
    resolve_superseded_chain,
)
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.trust import effective_status, is_stale  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_NOW = datetime.datetime(2026, 12, 11, tzinfo=datetime.UTC)


def audit_acme_freshness_and_lifecycle(
    bundle_root: Path,
    *,
    as_of: datetime.datetime = REFERENCE_NOW,
) -> list[dict[str, Any]]:
    """Evaluate `effective_status`, `is_stale`, and `resolve_superseded_chain` on all concepts."""
    docs: dict[str, OkfDocument] = {
        e.concept_id: parse_okf_file(bundle_root, bundle_root / e.rel_path)
        for e in scan_bundle(bundle_root)
    }
    rows: list[dict[str, Any]] = []
    for cid, doc in sorted(docs.items()):
        status = effective_status(doc.frontmatter)
        stale_flag, reason = is_stale(doc.frontmatter, as_of=as_of)
        final_id, chain = resolve_superseded_chain(docs, cid)
        rows.append(
            {
                "concept_id": cid,
                "status": status,
                "stale": stale_flag,
                "reason": reason,
                "resolved_target": final_id,
                "hops": len(chain) - 1,
            }
        )
    return rows


def run_lifecycle_break_it() -> dict[str, Any]:
    """Verify cycle blocking, escape blocking, malformed fail-non-fresh, `W140`, and `W150`."""
    outcomes: dict[str, Any] = {}

    # 1. Malformed stale_after fails non-fresh; unrecognized status becomes `unknown`.
    outcomes["malformed_stale_after"] = is_stale({"stale_after": "next-quarter"}, as_of=REFERENCE_NOW)
    outcomes["archived_status"] = effective_status({"status": "archived"})

    # 2. Circular `superseded_by` chain -> SupersededCycleError
    cyclic_map = {
        "metrics/a": {"status": "deprecated", "superseded_by": "b.md"},
        "metrics/b": {"status": "deprecated", "superseded_by": "a.md"},
    }
    try:
        resolve_superseded_chain(cyclic_map, "metrics/a")
        outcomes["cycle_probe"] = "UNEXPECTED_ALLOW"
    except SupersededCycleError as exc:
        outcomes["cycle_probe"] = f"BLOCKED ({exc})"

    # 3. Escaping `superseded_by` -> PathSecurityError
    escape_map = {"metrics/a": {"status": "deprecated", "superseded_by": "../../.env"}}
    try:
        resolve_superseded_chain(escape_map, "metrics/a")
        outcomes["escape_probe"] = "UNEXPECTED_ALLOW"
    except PathSecurityError as exc:
        outcomes["escape_probe"] = f"BLOCKED ({type(exc).__name__})"

    # 4. W140 (superseded_by on stable) + W150 (undefined non-standard keys allowed in default mode!)
    with tempfile.TemporaryDirectory(prefix="okf_l02_3_") as tmp:
        root = Path(tmp)
        (root / "nonstandard.md").write_text(
            "---\n"
            "type: Metric\n"
            "status: active\n"
            "ttl: 90d\n"
            "verified_at: \"2026-10-01\"\n"
            "review_by: \"2027-01-01\"\n"
            "replaced_by: other.md\n"
            "---\n# Nonstandard Keys\n",
            encoding="utf-8",
        )
        (root / "stable_with_superseded.md").write_text(
            "---\ntype: Metric\nstatus: stable\nsuperseded_by: nonstandard.md\n---\n# W140 Sample\n",
            encoding="utf-8",
        )
        default_rep = validate_bundle(root, strict=False)
        strict_rep = validate_bundle(root, strict=True)
        outcomes["nonstandard_default_ok"] = default_rep.ok
        outcomes["nonstandard_strict_ok"] = strict_rep.ok
        outcomes["warning_codes"] = sorted({f.code for f in default_rep.findings if f.severity == "warning"})
    return outcomes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.3: Freshness, Staleness & Lifecycle Forwarding."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline (default).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    print(f"[02.3] Freshness, Staleness & Lifecycle Forwarding (as_of={REFERENCE_NOW.date().isoformat()})")
    if args.print_plan and not args.dry_run:
        print("  1. Audit `stale_after`, `effective_status`, and `superseded_by` chains across `acme_retail_v03`.")
        print("  2. Confirm malformed `stale_after` fails non-fresh and `status: archived` maps to `unknown`.")
        print("  3. Trigger `SupersededCycleError`, `PathSecurityError`, `W140`, and `W150` (SPEC §4.1).")
        return 0

    print("\n--- Acme Retail Freshness & Lifecycle Audit ---")
    for row in audit_acme_freshness_and_lifecycle(DEFAULT_BUNDLE_DIR):
        fwd = f" -> {row['resolved_target']}" if row["hops"] else ""
        print(
            f"  {row['concept_id']:34s} | status={row['status']:10s} "
            f"| stale={str(row['stale']):5s} ({row['reason']}){fwd}"
        )

    print("\n--- Break-It Lifecycle & Non-Standard Keys Probes ---")
    for key, val in run_lifecycle_break_it().items():
        print(f"  {key:24s}: {val}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
