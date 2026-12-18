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
"""Lesson 02.4 reference solution: 4-level conflict resolution and lossless v0.2 <-> v0.3 migration."""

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

from okf_lab.migration import (  # noqa: E402
    detect_bundle_layout,
    export_v03_to_v02_context_set,
    migrate_v02_to_v03,
)
from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402
from okf_lab.trust import resolve_conflict  # noqa: E402
from okf_lab.validator import validate_bundle  # noqa: E402


def rank_competing_concepts(
    docs: Sequence[OkfDocument],
    *,
    as_of: datetime.datetime,
) -> list[str]:
    """Return concept IDs sorted by OKF v0.3 4-level conflict precedence (winner first)."""
    return [doc.concept_id for doc in resolve_conflict(docs, as_of=as_of)]


def migrate_and_verify_bundle(
    source_dir: Path,
    target_dir: Path,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Detect layout, migrate `source_dir` to OKF v0.3, and validate the migrated bundle."""
    layout = detect_bundle_layout(source_dir)
    report = migrate_v02_to_v03(source_dir, target_dir, dry_run=dry_run)
    validated_ok: bool | None = None
    if not dry_run:
        validated_ok = validate_bundle(target_dir, strict=True).ok
    return {
        "source_layout": layout,
        "files_processed": report.files_processed,
        "links_rewritten": report.links_rewritten,
        "preserved_keys": list(report.preserved_extension_keys),
        "validated_ok": validated_ok,
    }


def verify_context_set_roundtrip(source_v03_dir: Path, work_dir: Path) -> dict[str, Any]:
    """Export `source_v03_dir` to a v0.2 Context Set, confirm `catalog.yaml` is NOT forged, then re-migrate to v0.3."""
    exported_dir = work_dir / "v02_context_set"
    remigrated_dir = work_dir / "v03_roundtrip"
    exp_rep = export_v03_to_v02_context_set(source_v03_dir, exported_dir, dry_run=False)
    forged_catalog = (exported_dir / "catalog.yaml").exists()
    migrate_v02_to_v03(exported_dir, remigrated_dir, dry_run=False)
    # Note: v0.2 Context Sets project Markdown concepts/assets rather than executable `.py` attesters,
    # so default validation (`strict=False`) checks zero errors while surfacing any `W130` asset warnings.
    remigrated_ok = validate_bundle(remigrated_dir, strict=False).ok
    return {
        "exported_files": len(exp_rep.written_files),
        "forged_catalog_yaml": forged_catalog,
        "remigrated_ok": remigrated_ok,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.4 reference solution.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification (default).")
    parser.parse_args(list(argv) if argv is not None else None)

    bundles = WORKSHOP_ROOT / "data" / "bundles"
    v03_dir = bundles / "acme_retail_v03"
    as_of = datetime.datetime(2026, 12, 11, tzinfo=datetime.UTC)

    candidates = [
        parse_okf_file(v03_dir, v03_dir / rel)
        for rel in (
            "metrics/gross-margin-legacy.md",
            "policies/revenue-recognition.md",
            "policies/margin-standard.md",
            "metrics/gross-margin.md",
        )
    ]
    ranking = rank_competing_concepts(candidates, as_of=as_of)
    assert ranking == [
        "metrics/gross-margin",
        "policies/margin-standard",
        "policies/revenue-recognition",
        "metrics/gross-margin-legacy",
    ], ranking

    with tempfile.TemporaryDirectory(prefix="okf_l02_4_sol_") as tmp:
        tmp_path = Path(tmp)
        leg_res = migrate_and_verify_bundle(
            bundles / "legacy_v02_bundle", tmp_path / "legacy_v03", dry_run=False
        )
        assert leg_res["source_layout"] == "legacy_v02" and leg_res["validated_ok"] is True, leg_res
        assert "x-legacy-owner" in leg_res["preserved_keys"], leg_res

        cs_res = migrate_and_verify_bundle(
            bundles / "acme_retail_v02_context_set", tmp_path / "cs_v03", dry_run=False
        )
        assert cs_res["source_layout"] == "context_set_v02" and cs_res["validated_ok"] is True, cs_res
        assert "x-kc-links" in cs_res["preserved_keys"], cs_res

        rt_res = verify_context_set_roundtrip(v03_dir, tmp_path / "rt")
        assert rt_res["forged_catalog_yaml"] is False and rt_res["remigrated_ok"] is True, rt_res

    print(
        f"[02.4][solution] PASS | ranking_winner={ranking[0]} "
        f"legacy_ok={leg_res['validated_ok']} context_set_ok={cs_res['validated_ok']} "
        f"roundtrip_ok={rt_res['remigrated_ok']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
