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
"""Lesson 01.2 reference solution: Bundle file classification and containment enforcement."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.paths import (  # noqa: E402
    PathSecurityError,
    classify_bundle_file,
    ensure_within_bundle,
    is_hidden_path,
)
from okf_lab.validator import validate_bundle  # noqa: E402


def inventory_bundle_classes(bundle_root: Path) -> dict[str, list[str]]:
    """Classify every file under `bundle_root` into OKF's 6 file classes."""
    root = bundle_root.resolve()
    grouped: dict[str, list[str]] = defaultdict(list)
    for dirpath, dirs, filenames in os.walk(root):
        dirs.sort()
        for fname in sorted(filenames):
            full = Path(dirpath) / fname
            rel_path = full.relative_to(root)
            has_type = False
            if (
                not is_hidden_path(rel_path)
                and full.suffix.lower() == ".md"
                and fname not in {"index.md", "log.md"}
            ):
                doc = parse_okf_file(root, full)
                has_type = bool(str(doc.frontmatter.get("type", "")).strip())
            cls_name = classify_bundle_file(root, full, has_type_frontmatter=has_type)
            grouped[cls_name].append(rel_path.as_posix())
    return {k: sorted(v) for k, v in sorted(grouped.items())}


def verify_containment_boundary(bundle_root: Path, candidates: Sequence[Path]) -> dict[str, list[str]]:
    """Partition `candidates` into `allowed` and `blocked` paths using `ensure_within_bundle`."""
    allowed: list[str] = []
    blocked: list[str] = []
    for candidate in candidates:
        try:
            ensure_within_bundle(bundle_root, candidate)
            allowed.append(str(candidate))
        except PathSecurityError:
            blocked.append(str(candidate))
    return {"allowed": allowed, "blocked": blocked}


def compare_default_vs_strict_validation(bundle_root: Path) -> dict[str, Any]:
    """Compare `validate_bundle(bundle_root, strict=False)` against `strict=True`."""
    default_rep = validate_bundle(bundle_root, strict=False)
    strict_rep = validate_bundle(bundle_root, strict=True)
    w120_paths = sorted(f.path for f in default_rep.findings if f.code == "W120")
    return {
        "default_ok": default_rep.ok,
        "strict_ok": strict_rep.ok,
        "w120_paths": w120_paths,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.2 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    bundle = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
    inv = inventory_bundle_classes(bundle)
    assert len(inv["concept"]) >= 9, inv
    assert inv["non_concept"] == ["README.md"], inv
    assert "attesters/sql_equality.py" in inv["asset"], inv
    assert "index.md" in inv["reserved_index"] and inv["reserved_log"] == ["log.md"], inv

    cmp_rep = compare_default_vs_strict_validation(bundle)
    assert cmp_rep["default_ok"] is True and cmp_rep["strict_ok"] is False, cmp_rep
    assert cmp_rep["w120_paths"] == ["README.md"], cmp_rep

    with tempfile.TemporaryDirectory(prefix="okf_l01_2_sol_") as tmp:
        base = Path(tmp)
        b_dir = base / "bundle"
        evil_dir = base / "bundle-evil"
        b_dir.mkdir()
        evil_dir.mkdir()
        good = b_dir / "ok.md"
        good.write_text("---\ntype: Metric\n---\n# OK\n", encoding="utf-8")
        evil = evil_dir / "secret.md"
        evil.write_text("secret", encoding="utf-8")
        dot_file = b_dir / ".env"
        dot_file.write_text("KEY=1", encoding="utf-8")
        sym = b_dir / "bad_link.md"
        os.symlink(evil, sym)

        verdict = verify_containment_boundary(b_dir, [good, evil, dot_file, sym])
        assert len(verdict["allowed"]) == 1 and len(verdict["blocked"]) == 3, verdict

    print(
        f"[01.2][solution] PASS | concepts={len(inv['concept'])} "
        f"non_concept={inv['non_concept']} blocked_probes=3/3"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
