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
"""Lesson 01.2 reference solution: AI-readiness aspect gating & column-level aspect keys."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import check_fqn_allowed, get_catalog_client  # noqa: E402
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402


def evaluate_table_ai_gate(aspects: Mapping[str, Mapping[str, Any]]) -> tuple[bool, list[str]]:
    """Fail-closed Layer 1 metadata gate returning `(allowed, reasons)`."""
    reasons: list[str] = []
    prod = aspects.get("official-data-product-spec") or {}
    if prod.get("tier") != "GOLD":
        reasons.append(f"tier must be GOLD (got {prod.get('tier')!r})")
    if prod.get("is_certified") is not True:
        reasons.append("is_certified must be True")

    ai = aspects.get("kc-ai-readiness") or {}
    if ai.get("ai_approved") is not True:
        reasons.append("ai_approved must be True")
    if ai.get("dq_gate_passed") is not True:
        reasons.append("dq_gate_passed must be True")

    sens = aspects.get("kc-data-sensitivity") or {}
    if not sens:
        reasons.append("missing kc-data-sensitivity classification")
    if sens.get("classification") == "RESTRICTED_PII":
        reasons.append("classification is RESTRICTED_PII")
    if sens.get("block_agent_queries") is True:
        reasons.append("block_agent_queries is True")

    return (len(reasons) == 0, reasons)


def format_column_aspect_key(
    project_id: str,
    location: str,
    aspect_type_id: str,
    column_name: str,
) -> str:
    """Return `{project}.{loc}.{aspect_type_id}@Schema.{column_name}` with validation."""
    parts = [project_id.strip(), location.strip().lower(), aspect_type_id.strip(), column_name.strip()]
    if any(not p for p in parts):
        raise ValueError("All column aspect key components must be non-empty.")
    return f"{parts[0]}.{parts[1]}.{parts[2]}@Schema.{parts[3]}"


def can_attach_custom_aspect(table_fqn: str, owned_projects: set[str]) -> bool:
    """Return True only when `table_fqn` belongs to one of `owned_projects`."""
    try:
        normalized = check_fqn_allowed(table_fqn, owned_projects)
    except ValueError:
        return False
    return len(normalized.split(".")) == 3


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 01.2 reference solution.")
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline gate & key assertions.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    plan = [
        "1. Verify GOLD certified non-PII table passes `evaluate_table_ai_gate`.",
        "2. Verify RESTRICTED_PII and BRONZE_ADHOC tables fail closed with concrete reasons.",
        "3. Verify `format_column_aspect_key` appends `@Schema.<col>` with lowercase location.",
        "4. Verify `can_attach_custom_aspect` rejects `bigquery-public-data` tables.",
        "5. [Live only] List existing custom `AspectType` resources in `projects/<proj>/locations/global`.",
    ]

    if args.print_plan or args.dry_run:
        cfg = load_config()
        for step in plan:
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        ok_gold, r_gold = evaluate_table_ai_gate(
            {
                "official-data-product-spec": {"tier": "GOLD", "is_certified": True},
                "kc-ai-readiness": {"ai_approved": True, "dq_gate_passed": True},
                "kc-data-sensitivity": {"classification": "INTERNAL", "block_agent_queries": False},
            }
        )
        assert ok_gold is True and not r_gold

        ok_pii, r_pii = evaluate_table_ai_gate(
            {
                "official-data-product-spec": {"tier": "GOLD", "is_certified": True},
                "kc-ai-readiness": {"ai_approved": True, "dq_gate_passed": True},
                "kc-data-sensitivity": {"classification": "RESTRICTED_PII", "block_agent_queries": True},
            }
        )
        assert ok_pii is False and len(r_pii) == 2

        ok_empty, _ = evaluate_table_ai_gate({})
        assert ok_empty is False

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        key = format_column_aspect_key(proj, "US", "pii-columns", "email_address")
        assert key == f"{proj}.us.pii-columns@Schema.email_address"
        assert can_attach_custom_aspect(f"{proj}.kc_ai_workshop.retail_fct_orders_certified", {proj}) is True
        assert can_attach_custom_aspect("bigquery-public-data.thelook_ecommerce.orders", {proj}) is False
        print(f"[01.2][solution][dry-run] All checks passed | key={key}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    client = get_catalog_client(cfg)
    parent = f"projects/{cfg.project_id}/locations/global"
    existing = [at.name.rsplit("/", 1)[-1] for at in client.list_aspect_types(parent=parent)]
    print(f"[01.2][solution][live] Found {len(existing)} custom AspectTypes in global: {existing[:10]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
