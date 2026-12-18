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
"""Lesson 01.4 reference solution: File-relative link resolution and index/log conformance."""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.paths import PathSecurityError, resolve_okf_link  # noqa: E402
from okf_lab.scanner import regenerate_indexes  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402


def resolve_link_matrix(
    bundle_root: Path,
    source_rel: str,
    targets: Sequence[str],
    *,
    allow_v02_root_fallback: bool = False,
) -> dict[str, dict[str, Any]]:
    """Resolve each target from `source_rel` using `okf_lab.paths.resolve_okf_link`."""
    root = bundle_root.resolve()
    source_path = root / source_rel
    results: dict[str, dict[str, Any]] = {}
    for target in targets:
        try:
            resolved = resolve_okf_link(
                root,
                source_path,
                target,
                allow_v02_root_fallback=allow_v02_root_fallback,
            )
            rel = resolved.relative_to(root).as_posix()
            status = "exists" if resolved.exists() else "missing"
            results[target] = {"status": status, "resolved_rel": rel}
        except PathSecurityError:
            results[target] = {"status": "blocked", "resolved_rel": None}
    return results


def audit_index_and_log_rules(bundle_root: Path) -> dict[str, Any]:
    """Validate `bundle_root` and summarize `E201`, `E202`, `W130`, and `E230` diagnostics."""
    report = validate_bundle(bundle_root, strict=False)
    return {
        "ok": report.ok,
        "e201_count": sum(1 for f in report.findings if f.code == "E201"),
        "e202_count": sum(1 for f in report.findings if f.code == "E202"),
        "w130_count": sum(1 for f in report.findings if f.code == "W130"),
        "e230_count": sum(1 for f in report.findings if f.code == "E230"),
    }


def preview_regenerated_indexes(bundle_root: Path) -> dict[str, bool]:
    """Run `regenerate_indexes(bundle_root, dry_run=True)` and check frontmatter presence."""
    previews = regenerate_indexes(bundle_root, dry_run=True)
    return {rel: content.startswith("---") for rel, content in sorted(previews.items())}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.4 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    bundle = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
    matrix = resolve_link_matrix(
        bundle,
        "metrics/gross-margin.md",
        ("../tables/orders.md#schema", "/tables/orders.md", "tables/orders.md", "../../etc/passwd"),
        allow_v02_root_fallback=False,
    )
    assert matrix["../tables/orders.md#schema"]["status"] == "exists", matrix
    assert matrix["/tables/orders.md"]["status"] == "exists", matrix
    assert matrix["tables/orders.md"]["status"] == "missing", matrix
    assert matrix["../../etc/passwd"]["status"] == "blocked", matrix

    v02_matrix = resolve_link_matrix(
        bundle,
        "metrics/gross-margin.md",
        ("tables/orders.md",),
        allow_v02_root_fallback=True,
    )
    assert v02_matrix["tables/orders.md"]["status"] == "exists", v02_matrix

    audit = audit_index_and_log_rules(bundle)
    assert audit == {"ok": True, "e201_count": 0, "e202_count": 0, "w130_count": 0, "e230_count": 0}, audit

    idx_flags = preview_regenerated_indexes(bundle)
    assert idx_flags["index.md"] is True
    assert all(not has_fm for path, has_fm in idx_flags.items() if path != "index.md"), idx_flags

    with tempfile.TemporaryDirectory(prefix="okf_l01_4_sol_") as tmp:
        bad = Path(tmp) / "bad"
        (bad / "tables").mkdir(parents=True)
        (bad / "tables" / "index.md").write_text("---\ntitle: Bad\n---\n# T\n", encoding="utf-8")
        (bad / "log.md").write_text("# Log\n\n## 2026-01-01\n- A\n\n## 2026-06-01\n- B\n", encoding="utf-8")
        bad_audit = audit_index_and_log_rules(bad)
        assert bad_audit["ok"] is False and bad_audit["e201_count"] == 1 and bad_audit["e202_count"] == 1

    print(
        f"[01.4][solution] PASS | acme_audit={audit} indexes={len(idx_flags)} "
        "v03_vs_v02_fallback=verified"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
