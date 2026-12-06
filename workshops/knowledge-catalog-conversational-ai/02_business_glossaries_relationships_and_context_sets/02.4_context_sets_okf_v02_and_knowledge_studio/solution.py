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
"""Lesson 02.4 reference solution: OKF v0.2 parity, staleness & Knowledge Studio compliance gate."""

from __future__ import annotations

import argparse
import datetime
import sys
from collections.abc import Sequence
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import get_catalog_client  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.okf import check_catalog_yaml_readonly, load_okf_bundle  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402


def check_manifest_parity_readonly(bundle_dir: Path) -> dict[str, list[str]]:
    """Compare entries listed in tool-managed `catalog.yaml` vs `.md` files on disk (read-only)."""
    root = Path(bundle_dir)
    manifest = check_catalog_yaml_readonly(root)
    listed = {str(e).strip() for e in manifest["data"].get("entries", []) if str(e).strip()}
    on_disk = {p.relative_to(root).as_posix() for p in root.rglob("*.md") if p.is_file()}
    return {
        "missing_on_disk": sorted(listed - on_disk),
        "unlisted_in_manifest": sorted(on_disk - listed),
    }


def find_expiring_okf_docs(
    bundle_dir: Path,
    *,
    as_of: datetime.date,
    warn_within_days: int = 30,
) -> list[tuple[str, str]]:
    """Return sorted `(relative_path, stale_after)` pairs expiring within `warn_within_days`."""
    if warn_within_days < 0:
        raise ValueError(f"`warn_within_days` must be >= 0, got {warn_within_days}.")
    cutoff = as_of + datetime.timedelta(days=warn_within_days)
    bundle = load_okf_bundle(bundle_dir)
    flagged: list[tuple[str, str]] = []
    for doc in bundle["documents"]:
        raw = doc["frontmatter"]["stale_after"]
        exp = (
            raw
            if isinstance(raw, datetime.date) and not isinstance(raw, datetime.datetime)
            else datetime.date.fromisoformat(str(raw).strip()[:10])
        )
        if exp <= cutoff:
            flagged.append((str(doc["relative_path"]), exp.isoformat()))
    return sorted(flagged)


def can_enable_knowledge_studio(
    *,
    requires_cmek: bool,
    requires_vpc_sc: bool,
    requires_drz: bool,
) -> tuple[bool, list[str]]:
    """Gate Preview Knowledge Studio usage (no CMEK, VPC-SC, or DRZ support yet)."""
    blockers: list[str] = []
    if requires_cmek:
        blockers.append("CMEK not yet supported by Preview Knowledge Studio")
    if requires_vpc_sc:
        blockers.append("VPC-SC not yet supported by Preview Knowledge Studio")
    if requires_drz:
        blockers.append("Data Residency (DRZ) not yet supported by Preview Knowledge Studio")
    return (len(blockers) == 0, blockers)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 02.4 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Verify OKF parity & compliance offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify `check_manifest_parity_readonly` confirms exact parity between `catalog.yaml` and `.md` files.",
        "2. Verify `find_expiring_okf_docs` flags `0` files on `2026-12-06` and all `7` files on `2027-06-15`.",
        "3. Verify `can_enable_knowledge_studio` blocks workloads requiring CMEK, VPC-SC, or DRZ.",
        "4. [Live only] Search read-only for `type=context-set` entries (Preview-guarded).",
    ]

    if args.print_plan or args.dry_run:
        load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        okf_dir = WORKSHOP_ROOT / "data" / "okf_context_set"
        parity = check_manifest_parity_readonly(okf_dir)
        assert parity == {"missing_on_disk": [], "unlisted_in_manifest": []}, parity
        assert find_expiring_okf_docs(okf_dir, as_of=datetime.date(2026, 12, 6), warn_within_days=30) == []
        soon = find_expiring_okf_docs(okf_dir, as_of=datetime.date(2027, 6, 15), warn_within_days=30)
        assert len(soon) == 7

        ok_dev, b_dev = can_enable_knowledge_studio(
            requires_cmek=False, requires_vpc_sc=False, requires_drz=False
        )
        ok_reg, b_reg = can_enable_knowledge_studio(
            requires_cmek=True, requires_vpc_sc=True, requires_drz=True
        )
        assert ok_dev is True and not b_dev
        assert ok_reg is False and len(b_reg) == 3
        print(f"[02.4][solution][dry-run] All checks passed | parity={parity}")
        return 0

    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import dataplex_v1

    cfg = verify_gcp_preflight(check_live_apis=True)
    client = get_catalog_client(cfg)
    try:
        resp = client.search_entries(
            request=dataplex_v1.SearchEntriesRequest(
                name=f"projects/{cfg.project_id}/locations/global",
                scope=f"projects/{cfg.project_id}",
                query="type=context-set",
                page_size=5,
            )
        )
        print(f"[02.4][solution][live] Context Sets found: {len(resp.results)}")
    except GoogleAPICallError as exc:
        print(f"[02.4][solution][live] Preview warning ({type(exc).__name__}): {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
