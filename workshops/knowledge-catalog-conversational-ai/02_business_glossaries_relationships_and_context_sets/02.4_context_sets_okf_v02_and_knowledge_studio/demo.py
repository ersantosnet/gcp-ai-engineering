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
"""Lesson 02.4 demo: Context Sets (`type="context-set"`), OKF v0.2 & Knowledge Studio."""

from __future__ import annotations

import argparse
import datetime
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import get_catalog_client  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.okf import (  # noqa: E402
    OKF_SPEC_VERSION,
    TOOL_MANAGED_MANIFEST,
    check_catalog_yaml_readonly,
    load_okf_bundle,
    validate_okf_frontmatter,
)
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

DEFAULT_BUNDLE_DIR: Path = WORKSHOP_ROOT / "data" / "okf_context_set"
KCMD_WORKFLOW: tuple[str, ...] = (
    "npx @google-cloud/kcmd init",
    "npx @google-cloud/kcmd pull",
    "npx @google-cloud/kcmd status",
    "npx @google-cloud/kcmd push --dry-run",
)
KNOWLEDGE_STUDIO_PREVIEW_COMPLIANCE: dict[str, bool] = {
    "cmek_supported": False,
    "vpc_sc_supported": False,
    "drz_supported": False,
}


def audit_bundle_staleness(
    bundle: dict[str, Any],
    *,
    as_of: datetime.date | None = None,
) -> dict[str, list[str]]:
    """Classify loaded OKF v0.2 documents into `fresh` vs `stale` using `stale_after`."""
    today = as_of if as_of is not None else datetime.datetime.now(datetime.timezone.utc).date()  # noqa: UP017
    fresh: list[str] = []
    stale: list[str] = []
    for doc in bundle.get("documents", []):
        raw_date = doc["frontmatter"]["stale_after"]
        exp = (
            raw_date
            if isinstance(raw_date, datetime.date) and not isinstance(raw_date, datetime.datetime)
            else datetime.date.fromisoformat(str(raw_date).strip()[:10])
        )
        rel = str(doc.get("relative_path", doc.get("path")))
        if exp < today:
            stale.append(f"{rel} (expired {exp.isoformat()})")
        else:
            fresh.append(rel)
    return {"fresh": fresh, "stale": stale}


def run_budget_sweep(
    bundle_dir: Path,
    budgets: Sequence[int] = (600, 1500, 5000),
) -> list[dict[str, Any]]:
    """Demonstrate progressive-disclosure hop loading across soft character budgets."""
    summary: list[dict[str, Any]] = []
    for budget in budgets:
        loaded = load_okf_bundle(bundle_dir, context_budget=budget)
        summary.append(
            {
                "budget_chars": budget,
                "included_count": len(loaded["documents"]),
                "included_paths": [d["relative_path"] for d in loaded["documents"]],
                "skipped_count": len(loaded["skipped_by_budget"]),
                "used_chars": loaded["total_chars"],
            }
        )
    return summary


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return execution steps without invoking cloud APIs."""
    proj = cfg.masked_project_id or "<unset-project>"
    return [
        f"1. Read tool-managed `{TOOL_MANAGED_MANIFEST}` strictly read-only (owned by `@google-cloud/kcmd`; never hand-edit).",
        f"2. Load & validate `data/okf_context_set/` against OKF v{OKF_SPEC_VERSION} trust frontmatter (`provenance`, `stale_after`, `attestation`|`verified`).",
        "3. Sweep progressive-disclosure character budgets (`600`, `1500`, `5000`) and audit `stale_after` freshness.",
        "4. Display `@google-cloud/kcmd` (`init`, `pull`, `status`, `push --dry-run`), `curate-context`, and Knowledge Studio Preview compliance limits (no CMEK/VPC-SC/DRZ yet).",
        f"5. [Live only] Search `{proj}` read-only for `type=context-set` entries (Preview-guarded).",
    ]


def run_live(cfg: KcAiConfig) -> None:
    """Search for existing `type=context-set` entries read-only (Preview-guarded)."""
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import dataplex_v1

    client = get_catalog_client(cfg)
    try:
        resp = client.search_entries(
            request=dataplex_v1.SearchEntriesRequest(
                name=f"projects/{cfg.project_id}/locations/global",
                scope=f"projects/{cfg.project_id}",
                query="type=context-set",
                page_size=10,
            )
        )
        print(
            f"[02.4][live] Found {len(resp.results)} Context Set entries in {cfg.masked_project_id}"
        )
        for item in resp.results:
            print(f"  - {item.dataplex_entry.name}")
    except GoogleAPICallError as exc:
        print(f"[02.4][live] Preview warning ({type(exc).__name__}): {exc}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.4: Context Sets, OKF v0.2 & Knowledge Studio."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Validate OKF v0.2 bundle offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[02.4] project={cfg.masked_project_id or '<unset>'} bundle={DEFAULT_BUNDLE_DIR.name}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        manifest = check_catalog_yaml_readonly(DEFAULT_BUNDLE_DIR)
        print(
            f"  OK {TOOL_MANAGED_MANIFEST}: present={manifest['present']} "
            f"tool_managed={manifest['tool_managed']} type={manifest['data'].get('type')!r}"
        )
        full = load_okf_bundle(DEFAULT_BUNDLE_DIR)
        print(
            f"  OK OKF v{full['okf_version']} bundle: docs={len(full['documents'])} "
            f"total_chars={full['total_chars']}"
        )
        staleness = audit_bundle_staleness(full, as_of=datetime.date(2026, 12, 6))
        print(
            f"  OK freshness audit: fresh={len(staleness['fresh'])} stale={len(staleness['stale'])}"
        )
        for row in run_budget_sweep(DEFAULT_BUNDLE_DIR):
            print(
                f"  budget={row['budget_chars']:4d} -> included={row['included_count']} "
                f"skipped={row['skipped_count']} used_chars={row['used_chars']}"
            )

        for bad_fm in (
            {"stale_after": "2027-06-30", "verified": True},
            {"provenance": "team", "stale_after": "2027-06-30"},
            {"provenance": "team", "stale_after": "invalid-date", "verified": True},
        ):
            try:
                validate_okf_frontmatter(bad_fm)
                return 1
            except ValueError as exc:
                print(f"  OK rejected invalid frontmatter: {exc}")

        print("  @google-cloud/kcmd CLI commands:", " | ".join(KCMD_WORKFLOW))
        print(f"  Knowledge Studio Preview compliance: {KNOWLEDGE_STUDIO_PREVIEW_COMPLIANCE}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
