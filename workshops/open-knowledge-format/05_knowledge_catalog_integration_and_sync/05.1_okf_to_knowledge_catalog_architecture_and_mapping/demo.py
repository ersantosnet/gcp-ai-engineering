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
"""Lesson 05.1 demo: GA Path A vs. Preview Path B mapping, AIP-122 naming, caps, and compliance gate."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import (  # noqa: E402
    ASPECT_DATA_MAX_BYTES,
    DATA_PROFILE_MAX_BYTES,
    MAX_LABEL_LEN,
    OVERVIEW_ASPECT_KEY,
    OVERVIEW_MAX_BYTES,
    check_preview_compliance_gate,
    map_catalog_entry_to_okf_doc,
    map_okf_doc_to_catalog_entry,
)
from okf_lab.config import (  # noqa: E402
    AIP122_HYPHEN_RE,
    DATAPLEX_GROUP_ASPECT_ID_RE,
    OkfConfig,
    load_config,
)
from okf_lab.parser import OkfDocument, parse_okf_file  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def _build_demo_config() -> OkfConfig:
    """Return a clean Path A config anchored to `us-central1` even when `.env` is unset."""
    cfg = load_config(environ={"GOOGLE_CLOUD_PROJECT": "acme-retail-demo"})
    return cfg


def audit_aip122_naming() -> dict[str, dict[str, bool]]:
    """Contrast `[a-z0-9_-]` EntryGroup/AspectType rules against hyphens-only EntryLink/DataProduct rules."""
    samples = {
        "entryGroupId_hyphen": ("okf-retail-v03", DATAPLEX_GROUP_ASPECT_ID_RE),
        "entryGroupId_underscore": ("okf_retail_v03", DATAPLEX_GROUP_ASPECT_ID_RE),
        "aspectTypeId_hyphen": ("okf-concept-v03", DATAPLEX_GROUP_ASPECT_ID_RE),
        "entryLinkId_hyphen": ("okf-orders-join", AIP122_HYPHEN_RE),
        "entryLinkId_underscore_rejected": ("okf_orders_join", AIP122_HYPHEN_RE),
        "dataProductId_hyphen": ("retail-margin-dp", AIP122_HYPHEN_RE),
        "dataAssetId_underscore_rejected": ("orders_asset_01", AIP122_HYPHEN_RE),
    }
    return {
        label: {"value": value, "valid": bool(pattern.match(value))}
        for label, (value, pattern) in samples.items()
    }


def demonstrate_payload_cap_guards(cfg: OkfConfig) -> dict[str, Any]:
    """Trigger the `120 KB` `Aspect.data`, `100 KiB` `overview.content`, and `128`-char label guards."""
    results: dict[str, Any] = {
        "limits": {
            "aspect_data_max_bytes": ASPECT_DATA_MAX_BYTES,
            "data_profile_max_bytes": DATA_PROFILE_MAX_BYTES,
            "overview_max_bytes": OVERVIEW_MAX_BYTES,
            "max_label_len": MAX_LABEL_LEN,
        },
        "guards_triggered": {},
    }

    oversize_aspect_doc = OkfDocument(
        concept_id="metrics/oversize-aspect",
        path=BUNDLE_V03_DIR / "metrics" / "oversize-aspect.md",
        rel_path="metrics/oversize-aspect.md",
        frontmatter={"type": "Metric", "x-blob": "x" * (ASPECT_DATA_MAX_BYTES + 256)},
        body="# Oversize Aspect",
        raw_frontmatter="",
        has_frontmatter=True,
        kind="concept",
    )
    try:
        map_okf_doc_to_catalog_entry(oversize_aspect_doc, cfg)
        results["guards_triggered"]["aspect_120kb"] = False
    except ValueError as exc:
        results["guards_triggered"]["aspect_120kb"] = str(exc)

    oversize_body_doc = OkfDocument(
        concept_id="metrics/oversize-body",
        path=BUNDLE_V03_DIR / "metrics" / "oversize-body.md",
        rel_path="metrics/oversize-body.md",
        frontmatter={"type": "Metric"},
        body="B" * (OVERVIEW_MAX_BYTES + 128),
        raw_frontmatter="",
        has_frontmatter=True,
        kind="concept",
    )
    try:
        map_okf_doc_to_catalog_entry(oversize_body_doc, cfg)
        results["guards_triggered"]["overview_100kib"] = False
    except ValueError as exc:
        results["guards_triggered"]["overview_100kib"] = str(exc)

    long_tag_doc = OkfDocument(
        concept_id="metrics/long-tag",
        path=BUNDLE_V03_DIR / "metrics" / "long-tag.md",
        rel_path="metrics/long-tag.md",
        frontmatter={"type": "Metric", "tags": ["t" * (MAX_LABEL_LEN + 5)]},
        body="# Long Tag",
        raw_frontmatter="",
        has_frontmatter=True,
        kind="concept",
    )
    try:
        map_okf_doc_to_catalog_entry(long_tag_doc, cfg)
        results["guards_triggered"]["label_128_chars"] = False
    except ValueError as exc:
        results["guards_triggered"]["label_128_chars"] = str(exc)

    return results


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Run Lesson 05.1 architecture, compliance gate, AIP-122 naming, and Path A round-trip mapping."""
    cfg = _build_demo_config()

    regulated_allowed, regulated_blockers = check_preview_compliance_gate(
        requires_vpc_sc=True,
        requires_cmek=True,
        requires_drz=True,
        requires_access_transparency=True,
        requires_assured_workloads=True,
    )
    sandbox_allowed, sandbox_blockers = check_preview_compliance_gate()

    entries = scan_bundle(BUNDLE_V03_DIR)
    mapped_summaries: list[dict[str, Any]] = []
    aspect_key = f"{cfg.project_id}.{cfg.resource_region}.{cfg.aspect_type_id}"

    for item in entries:
        doc = parse_okf_file(BUNDLE_V03_DIR, BUNDLE_V03_DIR / item.rel_path)
        catalog_entry = map_okf_doc_to_catalog_entry(doc, cfg)
        restored = map_catalog_entry_to_okf_doc(catalog_entry, bundle_root=BUNDLE_V03_DIR)
        aspect_payload = catalog_entry["aspects"][aspect_key]["data"]
        overview_content = catalog_entry["aspects"][OVERVIEW_ASPECT_KEY]["data"]["content"]

        mapped_summaries.append(
            {
                "concept_id": doc.concept_id,
                "entry_name": catalog_entry["name"],
                "aspect_bytes": len(
                    json.dumps(aspect_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
                ),
                "overview_bytes": len(overview_content.encode("utf-8")),
                "label_count": len(catalog_entry["entry_source"]["labels"]),
                "round_trip_matches": (
                    restored.concept_id == doc.concept_id
                    and restored.frontmatter.get("type") == doc.frontmatter.get("type")
                    and restored.body == doc.body
                ),
            }
        )

    return {
        "lesson": "05.1_okf_to_knowledge_catalog_architecture_and_mapping",
        "dry_run": dry_run,
        "path_a_resources": {
            "entry_group": cfg.entry_group_name,
            "aspect_type": cfg.aspect_type_name,
            "resource_region": cfg.resource_region,
            "bq_location": cfg.bq_location,
            "llm_location": cfg.location,
        },
        "path_b_preview_context_set_id": cfg.context_set_id,
        "compliance_gate": {
            "regulated_preview_allowed": regulated_allowed,
            "regulated_blockers": regulated_blockers,
            "sandbox_preview_allowed": sandbox_allowed,
            "sandbox_blockers": sandbox_blockers,
        },
        "aip122_naming_audit": audit_aip122_naming(),
        "mapped_concepts_count": len(mapped_summaries),
        "all_round_trips_lossless": all(m["round_trip_matches"] for m in mapped_summaries),
        "mapped_concepts": mapped_summaries,
        "payload_cap_guards": demonstrate_payload_cap_guards(cfg),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.1: OKF to Knowledge Catalog Architecture & Mapping"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run offline compliance gate, AIP-122 audit, and lossless mapping check (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
