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
"""Lesson 04.4 Solution [LIVE-CORE, Break-It #8]: Cross-region Policy Tag IAM parity auditor."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.sql_runner import execute_query_guarded  # noqa: E402

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent


def audit_cross_region_policy_tag_parity(
    source_state: Mapping[str, Any],
    target_state: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare source (`us-central1`) and target (`us-east4`) policy tag definitions, IAM & columns."""
    src_tags = set(source_state.get("tag_ids") or ())
    tgt_tags = set(target_state.get("tag_ids") or ())
    missing_tags = sorted(src_tags - tgt_tags)

    src_iam: Mapping[str, Sequence[str]] = source_state.get("iam_bindings") or {}
    tgt_iam: Mapping[str, Sequence[str]] = target_state.get("iam_bindings") or {}
    missing_iam: dict[str, list[str]] = {}
    for tag_id, members in src_iam.items():
        diff = sorted(set(members) - set(tgt_iam.get(tag_id, ())))
        if diff:
            missing_iam[tag_id] = diff

    src_cols: Mapping[str, str] = source_state.get("column_attachments") or {}
    tgt_cols: Mapping[str, str] = target_state.get("column_attachments") or {}
    missing_cols: dict[str, str] = {
        col: tag for col, tag in sorted(src_cols.items()) if tgt_cols.get(col) != tag
    }

    dr_ready = not (missing_tags or missing_iam or missing_cols)
    return {
        "dr_ready": dr_ready,
        "missing_tag_ids": missing_tags,
        "missing_iam_bindings": missing_iam,
        "missing_column_attachments": missing_cols,
    }


def reconcile_target_policy_tag_state(
    source_state: Mapping[str, Any],
    target_state: Mapping[str, Any],
) -> dict[str, Any]:
    """Generate the remediated target-region state combining definitions, IAM & column tags."""
    src_iam: Mapping[str, Sequence[str]] = source_state.get("iam_bindings") or {}
    tgt_iam: Mapping[str, Sequence[str]] = target_state.get("iam_bindings") or {}
    reconciled_iam = {
        tag_id: sorted(set(src_iam.get(tag_id, ())) | set(tgt_iam.get(tag_id, ())))
        for tag_id in sorted(set(src_iam) | set(tgt_iam))
    }
    reconciled_cols = {
        **(target_state.get("column_attachments") or {}),
        **(source_state.get("column_attachments") or {}),
    }
    return {
        "tag_ids": sorted(set(source_state.get("tag_ids") or ()) | set(target_state.get("tag_ids") or ())),
        "iam_bindings": reconciled_iam,
        "column_attachments": reconciled_cols,
    }


def _run_live(cfg: LakehouseConfig) -> int:
    sql_text = (LESSON_DIR / "solution.sql").read_text(encoding="utf-8")
    rows = execute_query_guarded(sql_text, cfg, readonly=True)
    print(f"[SOLUTION MASKING OK] Returned {len(rows)} masked synthetic customer rows.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    src = {
        "tag_ids": ["pii_email", "pii_display_name"],
        "iam_bindings": {
            "pii_email": ["group:finance-readers@example.com", "group:support-analysts@example.com"],
            "pii_display_name": ["group:support-analysts@example.com"],
        },
        "column_attachments": {
            "customers.synthetic_email": "pii_email",
            "customers.display_name": "pii_display_name",
        },
    }
    post_import_tgt = {
        "tag_ids": ["pii_email", "pii_display_name"],  # copied by taxonomies:import
        "iam_bindings": {},  # NOT synced!
        "column_attachments": {},  # NOT synced!
    }
    before = audit_cross_region_policy_tag_parity(src, post_import_tgt)
    fixed_tgt = reconcile_target_policy_tag_state(src, post_import_tgt)
    after = audit_cross_region_policy_tag_parity(src, fixed_tgt)

    steps = [
        (
            "Audit Post-taxonomies:import State",
            f"dr_ready={before['dr_ready']} (missing_iam_tags={len(before['missing_iam_bindings'])}, "
            f"missing_cols={len(before['missing_column_attachments'])})",
        ),
        (
            "Reconcile IAM & Column Bindings",
            f"dr_ready={after['dr_ready']} across us-central1 and us-east4",
        ),
        (
            "Masked Synthetic Projection SQL",
            "Run solution.sql (EMAIL_MASK + FIRST_FOUR + SHA256 surrogate join token)",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.4-solution",
        title="SDP Multi-Cloud, DataPolicy v2 & Break-It #8 (Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "solution.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
