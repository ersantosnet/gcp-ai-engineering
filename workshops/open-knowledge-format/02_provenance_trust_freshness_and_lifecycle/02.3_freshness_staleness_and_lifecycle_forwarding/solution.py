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
"""Lesson 02.3 reference solution: Freshness, lifecycle statuses, and cycle-safe forwarding."""

from __future__ import annotations

import argparse
import datetime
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

from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402
from okf_lab.paths import (  # noqa: E402
    PathSecurityError,
    SupersededCycleError,
    resolve_superseded_chain,
)
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.trust import effective_status, is_stale  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402


def audit_freshness_and_lifecycle(
    bundle_root: Path,
    *,
    as_of: datetime.datetime,
) -> dict[str, Any]:
    """Audit all concepts in `bundle_root` for staleness and lifecycle statuses."""
    docs: dict[str, OkfDocument] = {
        e.concept_id: parse_okf_file(bundle_root, bundle_root / e.rel_path)
        for e in scan_bundle(bundle_root)
    }
    stale_concepts: list[str] = []
    deprecated_redirects: dict[str, str] = {}
    counts: Counter[str] = Counter()

    for cid, doc in sorted(docs.items()):
        status = effective_status(doc.frontmatter)
        counts[status] += 1
        stale_flag, _ = is_stale(doc.frontmatter, as_of=as_of)
        if stale_flag:
            stale_concepts.append(cid)
        if status == "deprecated" and doc.frontmatter.get("superseded_by"):
            final_id, _ = resolve_superseded_chain(docs, cid)
            deprecated_redirects[cid] = final_id

    return {
        "stale_concepts": sorted(stale_concepts),
        "deprecated_redirects": deprecated_redirects,
        "status_counts": dict(sorted(counts.items())),
    }


def follow_replacement_safely(
    concepts_by_id: Mapping[str, Any],
    start_id: str,
    *,
    max_hops: int = 16,
) -> dict[str, Any]:
    """Follow `superseded_by` links without crashing on cycles or escaping paths."""
    try:
        final_id, chain = resolve_superseded_chain(concepts_by_id, start_id, max_hops=max_hops)
        return {"ok": True, "final_id": final_id, "chain": chain}
    except SupersededCycleError as exc:
        return {"ok": False, "error_type": "cycle", "message": str(exc)}
    except PathSecurityError as exc:
        return {"ok": False, "error_type": "security", "message": str(exc)}


def inspect_nonstandard_keys(bundle_root: Path) -> dict[str, Any]:
    """Validate `bundle_root` and report `W140` / `W150` advisory findings vs. default conformance."""
    default_rep = validate_bundle(bundle_root, strict=False)
    strict_rep = validate_bundle(bundle_root, strict=True)
    return {
        "default_ok": default_rep.ok,
        "strict_ok": strict_rep.ok,
        "w140_paths": sorted({f.path for f in default_rep.findings if f.code == "W140"}),
        "w150_paths": sorted({f.path for f in default_rep.findings if f.code == "W150"}),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.3 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    bundle = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
    as_of = datetime.datetime(2026, 12, 11, tzinfo=datetime.UTC)
    audit = audit_freshness_and_lifecycle(bundle, as_of=as_of)
    assert audit["stale_concepts"] == ["metrics/gross-margin-legacy"], audit
    assert audit["deprecated_redirects"] == {"metrics/gross-margin-legacy": "metrics/gross-margin"}, audit
    assert audit["status_counts"]["stable"] >= 7 and audit["status_counts"]["draft"] == 1, audit

    cycle_res = follow_replacement_safely(
        {
            "m/a": {"status": "deprecated", "superseded_by": "b.md"},
            "m/b": {"status": "deprecated", "superseded_by": "a.md"},
        },
        "m/a",
    )
    assert cycle_res["ok"] is False and cycle_res["error_type"] == "cycle", cycle_res

    sec_res = follow_replacement_safely(
        {"m/a": {"status": "deprecated", "superseded_by": "../../.env"}},
        "m/a",
    )
    assert sec_res["ok"] is False and sec_res["error_type"] == "security", sec_res

    with tempfile.TemporaryDirectory(prefix="okf_l02_3_sol_") as tmp:
        root = Path(tmp)
        (root / "hint.md").write_text(
            "---\ntype: Metric\nstatus: archived\nttl: 30d\nreplaced_by: target.md\n---\n# Hint\n",
            encoding="utf-8",
        )
        (root / "target.md").write_text(
            "---\ntype: Metric\nstatus: stable\nsuperseded_by: hint.md\n---\n# Target\n",
            encoding="utf-8",
        )
        hints = inspect_nonstandard_keys(root)
        assert hints["default_ok"] is True and hints["strict_ok"] is False, hints
        assert hints["w140_paths"] == ["target.md"] and hints["w150_paths"] == ["hint.md"], hints

    print(
        f"[02.3][solution] PASS | stale={audit['stale_concepts']} "
        f"redirects={audit['deprecated_redirects']} cycle_and_escape=blocked"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
