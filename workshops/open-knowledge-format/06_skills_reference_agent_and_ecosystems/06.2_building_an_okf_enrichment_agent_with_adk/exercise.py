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
"""Lesson 06.2 exercise: BigQuery shard collapsing, okf_enricher non-shrinkage/anti-fabrication checks, and index preview."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from adk_agents.okf_enricher.agent import (  # noqa: E402, F401
    plan_enrichment_write,
    preview_index_regeneration,
)

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
_SHARD_SUFFIX_RE = re.compile(r"^(?P<prefix>.+?)(?P<suffix>\d{6,8})$")


def plan_sharded_concept_targets(table_names: Sequence[str]) -> list[str]:
    """Collapse `YYYYMM`/`YYYYMMDD` tables with `_SHARD_SUFFIX_RE` into sorted unique `tables/<target>` IDs."""
    raise NotImplementedError("TODO(06.2): Implement plan_sharded_concept_targets.")


def verify_enrichment_guardrails(bundle_root: Path = BUNDLE_V03_DIR) -> dict[str, bool]:
    """Verify safe additive writes pass (`dry_run=True`) while schema/source drops and fabricated `verified` fail."""
    raise NotImplementedError("TODO(06.2): Implement verify_enrichment_guardrails.")


def audit_index_regeneration_preview(bundle_root: Path = BUNDLE_V03_DIR) -> dict[str, Any]:
    """Run `preview_index_regeneration(..., dry_run=True)` and verify root vs. subdirectory frontmatter rules."""
    raise NotImplementedError("TODO(06.2): Implement audit_index_regeneration_preview.")


if __name__ == "__main__":
    plan_sharded_concept_targets(["events_20261101", "events_20261102", "orders"])
