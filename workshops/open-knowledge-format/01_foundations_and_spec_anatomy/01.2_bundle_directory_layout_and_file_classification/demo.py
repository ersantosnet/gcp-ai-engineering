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
"""Lesson 01.2 demo: Bundle directory layout, 6 file classes, and commonpath containment."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.paths import (  # noqa: E402
    PathSecurityError,
    classify_bundle_file,
    concept_id_to_path,
    ensure_within_bundle,
    path_to_concept_id,
)
from okf_lab.validator import validate_bundle  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def classify_all_bundle_files(bundle_root: Path) -> dict[str, list[str]]:
    """Walk `bundle_root` and group every file into its OKF v0.3 file class."""
    grouped: dict[str, list[str]] = defaultdict(list)
    root = bundle_root.resolve()
    for dirpath, dirs, filenames in os.walk(root):
        dirs.sort()
        for fname in sorted(filenames):
            full = Path(dirpath) / fname
            rel = full.relative_to(root).as_posix()
            has_type = False
            if full.suffix.lower() == ".md" and fname not in {"index.md", "log.md"} and not fname.startswith("."):
                doc = parse_okf_file(root, full)
                has_type = bool(str(doc.frontmatter.get("type", "")).strip())
            file_class = classify_bundle_file(root, full, has_type_frontmatter=has_type)
            grouped[file_class].append(rel)
    return {k: sorted(v) for k, v in sorted(grouped.items())}


def run_containment_break_it() -> dict[str, str]:
    """Demonstrate blocking sibling-prefix, escaping-symlink, dotfile, and NUL-byte probes."""
    outcomes: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="okf_l01_2_") as tmp:
        base = Path(tmp)
        bundle = base / "bundle"
        sibling_evil = base / "bundle-evil"
        (bundle / "tables").mkdir(parents=True)
        sibling_evil.mkdir(parents=True)

        legit = bundle / "tables" / "orders.md"
        legit.write_text("---\ntype: BigQuery Table\n---\n# Orders\n", encoding="utf-8")
        evil_secret = sibling_evil / "secret.md"
        evil_secret.write_text("TOP SECRET SIBLING DATA\n", encoding="utf-8")
        dot_env = bundle / ".env"
        dot_env.write_text("GOOGLE_CLOUD_PROJECT=secret\n", encoding="utf-8")

        escape_link = bundle / "tables" / "escape_symlink.md"
        os.symlink(evil_secret, escape_link)

        # Confirm naive prefix check would have been fooled by sibling_evil.
        naive_bypassed = str(evil_secret.resolve()).startswith(str(bundle.resolve()))
        outcomes["naive_startswith_fooled"] = str(naive_bypassed)

        probes: list[tuple[str, Path]] = [
            ("sibling_prefix_escape", evil_secret),
            ("parent_traversal_escape", bundle / ".." / "bundle-evil" / "secret.md"),
            ("escaping_symlink", escape_link),
            ("hidden_dotfile", dot_env),
            ("nul_byte_path", Path("tables/orders.md\x00.txt")),
        ]
        for label, target in probes:
            try:
                ensure_within_bundle(bundle, target)
                outcomes[label] = "UNEXPECTED_ALLOW"
            except PathSecurityError as exc:
                outcomes[label] = f"BLOCKED ({type(exc).__name__})"

        # Verify legitimate concept ID round-trip succeeds.
        cid = path_to_concept_id(bundle, legit)
        roundtrip = concept_id_to_path(bundle, cid)
        outcomes["valid_roundtrip"] = f"{cid} -> {roundtrip.name}"
        outcomes["dotfile_class"] = classify_bundle_file(bundle, dot_env)
    return outcomes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 01.2: Bundle Directory Layout & File Classification."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline (default).")
    args = parser.parse_args(list(argv) if argv is not None else None)

    print("[01.2] Bundle Directory Layout, File Classification & Containment (offline)")
    if args.print_plan and not args.dry_run:
        print("  1. Classify every file in `acme_retail_v03` into OKF's 6 file classes.")
        print("  2. Compare default (`strict=False`) vs. strict (`strict=True`) validation on `W120`.")
        print("  3. Run Break-It probes for `/bundle-evil`, escaping symlinks, dotfiles, and NUL bytes.")
        return 0

    classes = classify_all_bundle_files(DEFAULT_BUNDLE_DIR)
    print("\n--- Acme Retail File Classification ---")
    for cls_name, paths in classes.items():
        print(f"  {cls_name:15s} ({len(paths):2d}): {', '.join(paths)}")

    default_rep = validate_bundle(DEFAULT_BUNDLE_DIR, strict=False)
    strict_rep = validate_bundle(DEFAULT_BUNDLE_DIR, strict=True)
    w120_paths = [f.path for f in default_rep.findings if f.code == "W120"]
    print("\n--- Validation Default vs. Strict (`W120`) ---")
    print(f"  strict=False -> ok={default_rep.ok} | strict=True -> ok={strict_rep.ok} | W120={w120_paths}")

    print("\n--- Containment Break-It (`os.path.commonpath` + `realpath`) ---")
    for name, result in run_containment_break_it().items():
        print(f"  {name:26s}: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
