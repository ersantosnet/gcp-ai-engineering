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
"""Lesson 03.4 exercise: Build bundle impact analysis and audit zero-CDN offline SVG viewer security."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.viewer import (  # noqa: E402, F401
    STRICT_VIEWER_CSP,
    build_bundle_graph,
    compute_blast_radius,
    escape_json_for_html_script,
    is_safe_viewer_href,
    render_viz_html,
)

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def analyze_concept_impact(
    bundle_root: Path = ACME_BUNDLE,
    target_concept_id: str = "tables/orders",
) -> dict[str, Any]:
    """Extract the static bundle graph and compute bidirectional BFS blast radius for `target_concept_id`."""
    raise NotImplementedError("TODO(03.4): Implement analyze_concept_impact using okf_lab.viewer.")


def audit_uri_allowlist(candidate_hrefs: Sequence[str]) -> dict[str, list[str]]:
    """Partition `candidate_hrefs` into `allowed` and `blocked` lists via `is_safe_viewer_href`."""
    raise NotImplementedError("TODO(03.4): Implement audit_uri_allowlist.")


def verify_offline_viz_security(bundle_root: Path = ACME_BUNDLE) -> dict[str, bool]:
    """Render `viz.html` inside `tempfile.TemporaryDirectory()` and verify Control F-05 guarantees.

    Requirements:
    - Never leave a `viz.html` file inside the repository directory.
    - Verify `STRICT_VIEWER_CSP`, zero external `<script src=`/`<link href=`, zero `.innerHTML`/`alert(`,
      and `</script>` neutralization via `escape_json_for_html_script()`.
    """
    raise NotImplementedError("TODO(03.4): Implement verify_offline_viz_security.")


if __name__ == "__main__":
    analyze_concept_impact(ACME_BUNDLE, "tables/orders")
