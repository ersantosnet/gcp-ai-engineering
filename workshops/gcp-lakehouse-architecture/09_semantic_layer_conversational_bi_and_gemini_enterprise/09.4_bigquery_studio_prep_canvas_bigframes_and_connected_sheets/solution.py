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
"""Lesson 09.4 Solution [LIVE-CORE]: Last-mile BI governance & dual-location BigFrames planner."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import (  # noqa: E402
    DEFAULT_MAX_BYTES_BILLED,
    MIN_BYTES_BILLED,
    PUBLIC_LAKEHOUSE_LOCATION,
    LakehouseConfig,
)
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
_ALLOWED_SURFACES: frozenset[str] = frozenset(
    {
        "connected_sheets_bigquery",
        "connected_sheets_looker",
        "looker_studio_pro_looker_connector",
        "looker_native_explore",
    }
)


def validate_bi_surface_governance(
    *,
    surface: str,
    inside_vpc_sc: bool,
    uses_csv_export: bool,
    rls_enabled: bool,
    masking_enabled: bool,
) -> tuple[bool, list[str]]:
    """Enforce in-database governance (no CSV sprawl, RLS, masking, and Looker VPC-SC boundary)."""
    violations: list[str] = []
    if surface not in _ALLOWED_SURFACES:
        violations.append(f"Unknown BI surface: {surface!r}.")
    if uses_csv_export:
        violations.append("Ungoverned CSV exports bypass RLS, dynamic masking, and lineage.")
    if not rls_enabled:
        violations.append("Row-Level Security (FILTER USING) must remain enabled.")
    if not masking_enabled:
        violations.append("Cloud DLP / DataPolicy v2 dynamic masking must remain enabled.")
    if surface == "looker_studio_pro_looker_connector" and inside_vpc_sc:
        violations.append(
            "The Looker connector in Looker Studio Pro cannot connect to Looker instances "
            "inside a VPC Service Controls perimeter."
        )
    return (len(violations) == 0, violations)


def build_bigframes_session_plan(
    *,
    project_id: str,
    target_location: str,
    table_locations: Sequence[str],
    max_bytes_billed: int,
) -> dict[str, Any]:
    """Validate a single-location BigFrames plan obeying the 50 MiB billing floor."""
    if not project_id or not project_id.strip():
        raise ValueError("project_id must be non-empty.")
    if max_bytes_billed < MIN_BYTES_BILLED:
        raise ValueError(
            f"max_bytes_billed ({max_bytes_billed}) must be >= {MIN_BYTES_BILLED} (50 MiB)."
        )
    clean_target = target_location.strip()
    if not clean_target:
        raise ValueError("target_location must be non-empty.")
    if not table_locations:
        raise ValueError("table_locations must contain at least one location.")

    normalized = {loc.strip() for loc in table_locations if loc.strip()}
    if len(normalized) > 1 or normalized != {clean_target}:
        raise ValueError(
            f"Cross-location BigFrames session blocked: target={clean_target!r}, "
            f"tables={sorted(normalized)}."
        )

    return {
        "project_id": project_id.strip(),
        "location": clean_target,
        "max_bytes_billed": max_bytes_billed,
        "read_only": clean_target.upper() == PUBLIC_LAKEHOUSE_LOCATION,
        "lazy_import": True,
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[LIVE] Masked Connected Sheets pushdown returned {len(rows)} regional rows:")
    print(json.dumps(rows, indent=2, default=str))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    ok_cs, errs_cs = validate_bi_surface_governance(
        surface="connected_sheets_looker",
        inside_vpc_sc=True,
        uses_csv_export=False,
        rls_enabled=True,
        masking_enabled=True,
    )
    bad_lsp, errs_lsp = validate_bi_surface_governance(
        surface="looker_studio_pro_looker_connector",
        inside_vpc_sc=True,
        uses_csv_export=False,
        rls_enabled=True,
        masking_enabled=True,
    )
    assert ok_cs, errs_cs
    assert not bad_lsp and len(errs_lsp) == 1

    reg_plan = build_bigframes_session_plan(
        project_id="acme-lakehouse-prod",
        target_location="us-central1",
        table_locations=["us-central1", "us-central1"],
        max_bytes_billed=DEFAULT_MAX_BYTES_BILLED,
    )
    pub_plan = build_bigframes_session_plan(
        project_id="acme-lakehouse-prod",
        target_location="US",
        table_locations=["US"],
        max_bytes_billed=DEFAULT_MAX_BYTES_BILLED,
    )
    assert reg_plan["read_only"] is False and pub_plan["read_only"] is True
    assert "bigframes" not in sys.modules

    steps = (
        ("BI Surface Governance", "Connected Sheets Looker=PASS | Looker Studio Pro inside VPC-SC=BLOCKED"),
        ("Dual-Location BigFrames", "us-central1 (writable) & US (read_only) isolated; bigframes not eagerly imported"),
        ("Masked Pushdown SQL", "QUALIFY dedup + status=COMPLETED + domain-only email mask verified"),
    )
    return run_lesson_cli(
        lesson_id="09.4",
        title="BigQuery Studio & Governed Last-Mile BI Solution",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
