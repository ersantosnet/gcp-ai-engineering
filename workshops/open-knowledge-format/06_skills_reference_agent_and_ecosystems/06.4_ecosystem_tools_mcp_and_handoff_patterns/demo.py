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
"""Lesson 06.4 demo: OKF ecosystem map, Data Agent Kit capability bounds, and compact OKF handoff packets."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import HOSTED_MCP_ENDPOINTS, MCP_TOOLBOX_PREBUILT_TOOL  # noqa: E402
from okf_lab.pricing import estimate_gemini_cost_usd  # noqa: E402
from okf_lab.scanner import pack_context_budget, scan_bundle  # noqa: E402

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"
REFERENCE_AS_OF = datetime.datetime(2026, 12, 11, 0, 0, tzinfo=datetime.UTC)

ECOSYSTEM_CATALOG: dict[str, list[dict[str, str]]] = {
    "portable_layer": [
        {"tool": "validate.py", "focus": "Core OKF v0.3 spec validation (E*, W120, I204)"},
        {"tool": "okflint", "focus": "Tiered linter: Core (F001-F002/R001-R002), Profile, Hygiene"},
        {"tool": "OKF-Schema", "focus": "Per-type frontmatter templates via _schema/"},
        {"tool": "perishables", "focus": "Deterministic --as-of trust, freshness & attestation auditor"},
        {"tool": "okf-cli", "focus": "35 okf/* spec rules + 26 kc/* catalog rules"},
        {"tool": "okf-mcp", "focus": "Community local MCP wrapper (omitted here; use hosted Remote MCP)"},
    ],
    "enterprise_layer": [
        {"tool": "Google Cloud Knowledge Catalog", "focus": "GA Path A + Preview Path B enterprise index"},
        {"tool": "Hosted Remote MCP (3 endpoints / 15 tools)", "focus": "Server-free managed MCP"},
        {"tool": "Local MCP Toolbox v0.31.0+", "focus": f"Prebuilt {MCP_TOOLBOX_PREBUILT_TOOL} stdio tool"},
        {"tool": "Data Agent Kit (curate-context)", "focus": "Guided Context Set drafting within documented bounds"},
    ],
}

DATA_AGENT_KIT_UNSUPPORTED_TASKS: dict[str, str] = {
    "certify_or_modify_iam": "Use Terraform (infra/main.tf) or Cloud IAM directly.",
    "create_or_edit_glossary_terms": "Use dataplex_v1 Business Glossary APIs or steward console.",
    "attach_aspects_to_bigquery_system_entries": "Use GA Path A dataplex_v1 catalog_bridge / metadataJobs.",
    "author_query_templates_schema_join_or_ossie": "Author in Git OKF bundles / EntryLink APIs / Ossie YAML.",
}


def build_raw_bundle_transcript(bundle_root: Path) -> str:
    """Measure the full raw Markdown payload across all files in `bundle_root`."""
    chunks: list[str] = []
    for path in sorted(bundle_root.rglob("*.md")):
        chunks.append(f"=== FILE: {path.relative_to(bundle_root).as_posix()} ===\n")
        chunks.append(path.read_text(encoding="utf-8"))
        chunks.append("\n")
    return "".join(chunks)


def build_compact_handoff_packet(bundle_root: Path) -> dict[str, Any]:
    """Produce a compact structured OKF handoff packet for current concepts."""
    entries = scan_bundle(bundle_root, current_only=True, as_of=REFERENCE_AS_OF)
    packed = pack_context_budget(bundle_root, entries, context_budget=4000)
    concepts = [
        {
            "concept_id": e.concept_id,
            "type": e.type,
            "status": e.status,
            "trust_tier": e.trust_tier,
            "stale": e.stale,
            "attested_ok": e.type == "Attested Computation",
            "receipt_id": (
                f"dry-run-{e.concept_id.replace('/', '-')}"
                if e.type == "Attested Computation"
                else None
            ),
            "summary": e.description[:140],
        }
        for e in entries
        if e.concept_id in {"tables/orders", "metrics/gross-margin", "computations/gross-margin-period"}
    ]
    return {
        "handoff_schema": "okf-handoff/v0.3",
        "bundle": bundle_root.name,
        "budget_used_chars": packed["used_chars"],
        "concepts": concepts,
    }


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Compare raw bundle dumps against compact OKF handoff packets and audit ecosystem boundaries."""
    raw_dump = build_raw_bundle_transcript(BUNDLE_V03_DIR)
    handoff = build_compact_handoff_packet(BUNDLE_V03_DIR)
    handoff_json = json.dumps(handoff, separators=(",", ":"))

    raw_tokens = max(1, len(raw_dump) // 4)
    handoff_tokens = max(1, len(handoff_json) // 4)
    reduction_pct = round((1.0 - (handoff_tokens / raw_tokens)) * 100.0, 2)

    cost_raw_1k = 1_000 * estimate_gemini_cost_usd(
        "gemini-3.8-flash", input_tokens=raw_tokens, output_tokens=0
    )
    cost_handoff_1k = 1_000 * estimate_gemini_cost_usd(
        "gemini-3.8-flash", input_tokens=handoff_tokens, output_tokens=0
    )

    return {
        "lesson": "06.4_ecosystem_tools_mcp_and_handoff_patterns",
        "dry_run": dry_run,
        "ecosystem_catalog": ECOSYSTEM_CATALOG,
        "hosted_mcp_endpoint_count": len(HOSTED_MCP_ENDPOINTS),
        "data_agent_kit_unsupported_bounds": DATA_AGENT_KIT_UNSUPPORTED_TASKS,
        "handoff_packet": handoff,
        "compression_benchmark": {
            "raw_bundle_chars": len(raw_dump),
            "handoff_json_chars": len(handoff_json),
            "estimated_raw_tokens": raw_tokens,
            "estimated_handoff_tokens": handoff_tokens,
            "token_reduction_pct": reduction_pct,
            "flash_input_cost_per_1k_runs_usd": {
                "raw_bundle": round(cost_raw_1k, 4),
                "compact_handoff": round(cost_handoff_1k, 4),
                "saved_usd": round(cost_raw_1k - cost_handoff_1k, 4),
            },
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 06.4: Ecosystem Tools, MCP & Compact OKF Handoff Patterns"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run offline ecosystem routing and compact OKF handoff benchmark (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
