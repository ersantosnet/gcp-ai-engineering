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
"""Lesson 03.4 demo: Zero-CDN offline SVG viz.html generation, XSS hardening, and blast-radius BFS."""

from __future__ import annotations

import argparse
import json
import re
import shutil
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


def run_security_f05_audit(bundle_root: Path = ACME_BUNDLE) -> dict[str, Any]:
    """Render `viz.html` inside an ephemeral temp directory and audit Control F-05 invariants."""
    with tempfile.TemporaryDirectory(prefix="okf_03_4_viz_") as tmp_dir:
        out_html = Path(tmp_dir) / "viz.html"
        html_text = render_viz_html(bundle_root, output_path=out_html)
        written_bytes = out_html.stat().st_size

    # Verify script-breakout JSON escaping
    adversarial_payload = {"title": "</script><img src=x onerror=alert(1)> & \u2028\u2029"}
    escaped = escape_json_for_html_script(adversarial_payload)
    breakout_neutralized = "</script>" not in escaped and "\\u003c/script\\u003e" in escaped

    # Verify strict URI allowlist
    blocked_samples = (
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "file:///etc/passwd",
        "http://example.com/insecure",
        "//cdn.example.com/evil.js",
        "../../etc/passwd",
        ".git/config",
    )
    allowed_samples = (
        "https://okf.md/spec",
        "metrics/gross-margin.md",
        "tables/orders.md#schema",
    )
    malicious_all_blocked = all(not is_safe_viewer_href(uri) for uri in blocked_samples)
    valid_all_allowed = all(is_safe_viewer_href(uri) for uri in allowed_samples)

    strict_csp_present = STRICT_VIEWER_CSP in html_text
    zero_cdn_tags = _CDN_TAG_RE.search(html_text) is None
    zero_unsafe_dom = _UNSAFE_DOM_RE.search(html_text) is None

    if not all(
        (
            strict_csp_present,
            zero_cdn_tags,
            zero_unsafe_dom,
            breakout_neutralized,
            malicious_all_blocked,
            valid_all_allowed,
        )
    ):
        raise RuntimeError("One or more Control F-05 viz.html security checks failed.")

    return {
        "ephemeral_viz_bytes": written_bytes,
        "strict_csp_present": strict_csp_present,
        "zero_cdn_tags": zero_cdn_tags,
        "zero_unsafe_dom_sinks": zero_unsafe_dom,
        "script_breakout_neutralized": breakout_neutralized,
        "malicious_uris_blocked": malicious_all_blocked,
        "valid_uris_allowed": valid_all_allowed,
    }


def detect_orphan_in_temp_copy(bundle_root: Path = ACME_BUNDLE) -> list[str]:
    """Verify orphan detection by adding an unreferenced concept inside a temporary bundle copy."""
    with tempfile.TemporaryDirectory(prefix="okf_03_4_orphan_") as tmp_dir:
        copy_root = Path(tmp_dir) / "bundle"
        shutil.copytree(bundle_root, copy_root)
        orphan_doc = copy_root / "metrics" / "unlinked-draft.md"
        orphan_doc.write_text(
            "---\ntype: Metric\ntitle: Unlinked Draft KPI\nstatus: draft\n---\n\n# Unlinked Draft KPI\n",
            encoding="utf-8",
        )
        graph = build_bundle_graph(copy_root)
        return list(graph.orphans)


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Run Lesson 03.4 static graph extraction, BFS blast radius, orphan check, and F-05 audit."""
    graph = build_bundle_graph(ACME_BUNDLE)
    orders_impact = compute_blast_radius(graph, "tables/orders")
    margin_impact = compute_blast_radius(graph, "metrics/gross-margin")
    f05_audit = run_security_f05_audit(ACME_BUNDLE)
    temp_orphans = detect_orphan_in_temp_copy(ACME_BUNDLE)

    return {
        "lesson": "03.4_static_graph_visualization_and_impact_analysis",
        "dry_run": dry_run,
        "graph_summary": {
            "bundle_name": graph.bundle_name,
            "node_count": len(graph.nodes),
            "edge_count": len(graph.edges),
            "baseline_orphans": list(graph.orphans),
        },
        "orders_blast_radius": orders_impact,
        "gross_margin_blast_radius": margin_impact,
        "temp_copy_detected_orphans": temp_orphans,
        "security_f05_checks": f05_audit,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 03.4: Static Graph Visualization & Blast-Radius Analysis"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Render viz.html inside TemporaryDirectory and run offline impact/security checks (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
