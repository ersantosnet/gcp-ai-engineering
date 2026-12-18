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
"""Lesson 06.4 exercise: Data Agent Kit capability router, compact OKF handoff builder, and FinOps savings."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.pricing import estimate_gemini_cost_usd  # noqa: E402, F401
from okf_lab.scanner import scan_bundle  # noqa: E402, F401

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def route_governance_task(task_kind: str) -> dict[str, Any]:
    """Route a metadata/governance task respecting Data Agent Kit (`curate-context`)'s 4 documented bounds."""
    raise NotImplementedError("TODO(06.4): Implement route_governance_task.")


def build_compact_okf_handoff(
    bundle_root: Path,
    concept_ids: Sequence[str],
    *,
    attested_receipts: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build a compact structured OKF handoff excluding deprecated/unknown concepts and tagging receipts."""
    raise NotImplementedError("TODO(06.4): Implement build_compact_okf_handoff.")


def measure_handoff_savings(
    raw_chars: int,
    handoff_chars: int,
    *,
    runs: int = 1_000,
    model: str = "gemini-3.8-flash",
) -> dict[str, float | int]:
    """Compute token reduction percentage and USD savings across `runs` via `estimate_gemini_cost_usd`."""
    raise NotImplementedError("TODO(06.4): Implement measure_handoff_savings.")


if __name__ == "__main__":
    route_governance_task("modify_iam_policy")
