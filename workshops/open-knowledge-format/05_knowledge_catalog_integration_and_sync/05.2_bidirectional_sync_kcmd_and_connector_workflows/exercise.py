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
"""Lesson 05.2 exercise: Sync diff & quota budgeting, safe kcmd previews, and Knowledge Studio gates."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import (  # noqa: E402, F401
    DATAPLEX_WRITE_QUOTA_RPM,
    command_builder,
    diff_bundle_vs_catalog,
)
from okf_lab.config import OkfConfig, load_config  # noqa: E402, F401

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def compute_sync_plan_and_quota(
    bundle_root: Path,
    remote_entries: Mapping[str, Mapping[str, Any]],
    cfg: OkfConfig,
    *,
    safety_factor: float = 0.70,
) -> dict[str, Any]:
    """Compute idempotent diff, orphan count, estimated write minutes, and bulk-import recommendation.

    Requirements:
    - Call `diff_bundle_vs_catalog(bundle_root, remote_entries, cfg)`.
    - Compute `write_ops = len(to_create) + len(to_update)`.
    - Compute `estimated_minutes = round(write_ops / (safety_factor * DATAPLEX_WRITE_QUOTA_RPM), 4)`.
    - Set `recommend_bulk_import = write_ops >= 500`.
    """
    raise NotImplementedError("TODO(05.2): Implement compute_sync_plan_and_quota.")


def build_safe_kcmd_previews(bundle_path: str) -> dict[str, dict[str, Any]]:
    """Build docs-only `@google-cloud/kcmd` previews (`executed=False`) for init/status/pull/push."""
    raise NotImplementedError("TODO(05.2): Implement build_safe_kcmd_previews.")


def evaluate_knowledge_studio_gate(
    *,
    target_count: int,
    agent_task_count: int,
    confidence: float,
    eval_drop_pp: float,
    invalid_proposals: int,
) -> dict[str, Any]:
    """Evaluate Knowledge Studio limits (`<= 500` targets, `<= 100` AgentTasks, `>= 0.85`, `<= 5 pp`, `0` invalid)."""
    raise NotImplementedError("TODO(05.2): Implement evaluate_knowledge_studio_gate.")


if __name__ == "__main__":
    build_safe_kcmd_previews("data/bundles/acme_retail_v02_context_set")
