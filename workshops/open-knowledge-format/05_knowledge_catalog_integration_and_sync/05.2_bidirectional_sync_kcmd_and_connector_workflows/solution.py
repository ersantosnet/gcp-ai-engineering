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
"""Lesson 05.2 reference solution: Sync diff & quota budgeting, safe kcmd previews, and Knowledge Studio gates."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import (  # noqa: E402
    DATAPLEX_WRITE_QUOTA_RPM,
    command_builder,
    diff_bundle_vs_catalog,
)
from okf_lab.config import OkfConfig, load_config  # noqa: E402

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def compute_sync_plan_and_quota(
    bundle_root: Path,
    remote_entries: Mapping[str, Mapping[str, Any]],
    cfg: OkfConfig,
    *,
    safety_factor: float = 0.70,
) -> dict[str, Any]:
    """Compute idempotent diff, orphan count, estimated write minutes, and bulk-import recommendation."""
    if not (0.0 < safety_factor <= 1.0):
        raise ValueError("`safety_factor` must lie in (0, 1].")
    diff = diff_bundle_vs_catalog(bundle_root, remote_entries, cfg)
    write_ops = len(diff["to_create"]) + len(diff["to_update"])
    safe_rpm = safety_factor * DATAPLEX_WRITE_QUOTA_RPM
    estimated_minutes = round(write_ops / safe_rpm, 4)
    return {
        "diff": diff,
        "write_ops": write_ops,
        "orphan_count": len(diff["orphaned_remote"]),
        "safe_writes_per_min": int(safe_rpm),
        "estimated_minutes": estimated_minutes,
        "recommend_bulk_import": write_ops >= 500,
    }


def build_safe_kcmd_previews(bundle_path: str) -> dict[str, dict[str, Any]]:
    """Build docs-only `@google-cloud/kcmd` previews (`executed=False`) for init/status/pull/push."""
    previews: dict[str, dict[str, Any]] = {}
    for action in ("init", "status", "pull", "push"):
        preview = command_builder(action, bundle_path=bundle_path, dry_run=True)
        if preview["executed"] is not False:
            raise RuntimeError("Preview command_builder must never execute subprocesses.")
        if preview["package"] != "@google-cloud/kcmd":
            raise RuntimeError("Expected scoped @google-cloud/kcmd package.")
        if "cengler/kcmd" not in preview["warning"]:
            raise RuntimeError("Expected unscoped kcmd collision warning.")
        previews[action] = preview
    return previews


def evaluate_knowledge_studio_gate(
    *,
    target_count: int,
    agent_task_count: int,
    confidence: float,
    eval_drop_pp: float,
    invalid_proposals: int,
) -> dict[str, Any]:
    """Evaluate Knowledge Studio limits (`<= 500` targets, `<= 100` AgentTasks, `>= 0.85`, `<= 5 pp`, `0` invalid)."""
    reasons: list[str] = []
    if target_count > 500:
        reasons.append(f"target_count={target_count} exceeds 500-resource cap.")
    if agent_task_count > 100:
        reasons.append(f"agent_task_count={agent_task_count} exceeds 100 AgentTask cap.")
    if confidence < 0.85:
        reasons.append(f"confidence={confidence:.2f} is below 0.85 auto-publish threshold.")
    if eval_drop_pp > 5.0:
        reasons.append(f"eval_drop_pp={eval_drop_pp:.2f} exceeds 5.0 pp regression limit.")
    if invalid_proposals > 0:
        reasons.append(f"invalid_proposals={invalid_proposals} must be 0 for auto-publish.")
    return {"auto_publish_allowed": len(reasons) == 0, "reasons": reasons}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.2 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    cfg = load_config(environ={"GOOGLE_CLOUD_PROJECT": "acme-retail-demo"})
    orphan_remote = {
        f"{cfg.entry_group_name}/entries/legacy--dropped": {
            "name": f"{cfg.entry_group_name}/entries/legacy--dropped",
            "entry_source": {"display_name": "Dropped", "description": "", "labels": {}},
            "aspects": {},
        }
    }
    plan = compute_sync_plan_and_quota(BUNDLE_V03_DIR, orphan_remote, cfg)
    previews = build_safe_kcmd_previews("data/bundles/acme_retail_v02_context_set")
    ks_pass = evaluate_knowledge_studio_gate(
        target_count=120,
        agent_task_count=4,
        confidence=0.91,
        eval_drop_pp=1.5,
        invalid_proposals=0,
    )
    ks_fail = evaluate_knowledge_studio_gate(
        target_count=650,
        agent_task_count=10,
        confidence=0.79,
        eval_drop_pp=7.2,
        invalid_proposals=2,
    )

    assert plan["orphan_count"] == 1
    assert plan["recommend_bulk_import"] is False
    assert all(p["executed"] is False for p in previews.values())
    assert ks_pass["auto_publish_allowed"] is True
    assert ks_fail["auto_publish_allowed"] is False and len(ks_fail["reasons"]) == 4

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "sync_plan": {
                    "write_ops": plan["write_ops"],
                    "orphan_count": plan["orphan_count"],
                    "estimated_minutes": plan["estimated_minutes"],
                    "recommend_bulk_import": plan["recommend_bulk_import"],
                },
                "kcmd_actions": sorted(previews.keys()),
                "knowledge_studio_pass": ks_pass,
                "knowledge_studio_fail": ks_fail,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
