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
"""Lesson 03.4 reference solution: Static graph impact analysis and zero-CDN offline SVG security."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.viewer import (  # noqa: E402
    STRICT_VIEWER_CSP,
    build_bundle_graph,
    compute_blast_radius,
    escape_json_for_html_script,
    is_safe_viewer_href,
    render_viz_html,
)

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
_CDN_TAG_RE = re.compile(r"<(?:script|link)\b[^>]+(?:src|href)\s*=\s*['\"]https?://", re.IGNORECASE)
_UNSAFE_DOM_RE = re.compile(
    r"(?:\.innerHTML\b|\.outerHTML\b|\bdocument\.write\s*\(|\binsertAdjacentHTML\s*\(|\beval\s*\(|\b(?:window\.)?(?:alert|confirm|prompt)\s*\()"
)


def analyze_concept_impact(
    bundle_root: Path = ACME_BUNDLE,
    target_concept_id: str = "tables/orders",
) -> dict[str, Any]:
    """Build static graph and compute bidirectional BFS blast radius for `target_concept_id`."""
    graph = build_bundle_graph(bundle_root)
    impact = compute_blast_radius(graph, target_concept_id)
    return {
        "node_count": len(graph.nodes),
        "edge_count": len(graph.edges),
        "orphans": list(graph.orphans),
        **impact,
    }


def audit_uri_allowlist(candidate_hrefs: Sequence[str]) -> dict[str, list[str]]:
    """Partition `candidate_hrefs` into `allowed` and `blocked` lists via `is_safe_viewer_href`."""
    allowed: list[str] = []
    blocked: list[str] = []
    for href in candidate_hrefs:
        if is_safe_viewer_href(href):
            allowed.append(href)
        else:
            blocked.append(href)
    return {"allowed": allowed, "blocked": blocked}


def verify_offline_viz_security(bundle_root: Path = ACME_BUNDLE) -> dict[str, bool]:
    """Render `viz.html` inside `TemporaryDirectory` and verify all Control F-05 guarantees."""
    with tempfile.TemporaryDirectory(prefix="okf_sol_03_4_") as tmp_dir:
        out_path = Path(tmp_dir) / "viz.html"
        html_doc = render_viz_html(bundle_root, output_path=out_path)
        file_written = out_path.is_file() and out_path.stat().st_size > 1000

    escaped = escape_json_for_html_script({"xss": "</script><svg onload=1>"})
    return {
        "ephemeral_file_written": file_written,
        "strict_csp_present": STRICT_VIEWER_CSP in html_doc,
        "zero_cdn_tags": _CDN_TAG_RE.search(html_doc) is None,
        "zero_unsafe_dom": _UNSAFE_DOM_RE.search(html_doc) is None,
        "script_breakout_escaped": "</script>" not in escaped and "\\u003c/script\\u003e" in escaped,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 03.4 Reference Solution")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Run offline verification.")
    _ = parser.parse_args(list(argv) if argv is not None else None)

    impact = analyze_concept_impact(ACME_BUNDLE, "tables/orders")
    uri_audit = audit_uri_allowlist(
        [
            "https://okf.md/spec",
            "metrics/gross-margin.md",
            "javascript:alert(1)",
            "data:text/html,xss",
            "vbscript:x",
            "file:///etc/passwd",
            "http://example.com",
            "../../secret.md",
        ]
    )
    security = verify_offline_viz_security(ACME_BUNDLE)

    assert "computations/gross-margin-period" in impact["downstream_impacted"]
    assert uri_audit["allowed"] == ["https://okf.md/spec", "metrics/gross-margin.md"]
    assert len(uri_audit["blocked"]) == 6
    assert all(security.values()), f"Viewer F-05 audit failed: {security}"

    print(
        json.dumps(
            {
                "lesson": "03.4_static_graph_visualization_and_impact_analysis",
                "orders_impact": impact,
                "uri_audit": uri_audit,
                "security_f05": security,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
