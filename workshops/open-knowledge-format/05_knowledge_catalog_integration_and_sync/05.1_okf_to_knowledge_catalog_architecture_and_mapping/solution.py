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
"""Lesson 05.1 reference solution: Compliance gate routing, AIP-122 naming validation, and Path A round-trip audit."""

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
    ASPECT_DATA_MAX_BYTES,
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
from okf_lab.parser import parse_okf_file  # noqa: E402
from okf_lab.scanner import scan_bundle  # noqa: E402
from okf_lab.trust import effective_status  # noqa: E402

BUNDLE_V03_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def select_catalog_integration_path(
    *,
    requires_vpc_sc: bool = False,
    requires_cmek: bool = False,
    requires_drz: bool = False,
    requires_access_transparency: bool = False,
    requires_assured_workloads: bool = False,
    needs_native_v03: bool = False,
) -> dict[str, Any]:
    """Choose `"path_a_ga"` or `"path_b_preview"` using `check_preview_compliance_gate()`."""
    preview_allowed, blockers = check_preview_compliance_gate(
        requires_vpc_sc=requires_vpc_sc,
        requires_cmek=requires_cmek,
        requires_drz=requires_drz,
        requires_access_transparency=requires_access_transparency,
        requires_assured_workloads=requires_assured_workloads,
    )
    selected_path = "path_b_preview" if (preview_allowed and not needs_native_v03) else "path_a_ga"
    return {
        "selected_path": selected_path,
        "preview_allowed": preview_allowed,
        "blockers": blockers,
    }


def validate_resource_naming(resource_ids: Mapping[str, str]) -> dict[str, bool]:
    """Validate Knowledge Catalog resource IDs against exact AIP-122 rules."""
    group_or_aspect = {"entry_group_id", "aspect_type_id", "glossary_id"}
    results: dict[str, bool] = {}
    for key, value in sorted(resource_ids.items()):
        pattern = DATAPLEX_GROUP_ASPECT_ID_RE if key in group_or_aspect else AIP122_HYPHEN_RE
        results[key] = bool(pattern.match(str(value)))
    return results


def audit_bundle_catalog_mapping(
    bundle_root: Path = BUNDLE_V03_DIR,
    cfg: OkfConfig | None = None,
) -> dict[str, Any]:
    """Map every concept in `bundle_root` to Path A and verify lossless round-trip & byte caps."""
    active_cfg = cfg if cfg is not None else load_config(environ={"GOOGLE_CLOUD_PROJECT": "acme-retail-demo"})
    aspect_key = f"{active_cfg.project_id}.{active_cfg.resource_region}.{active_cfg.aspect_type_id}"
    entries = scan_bundle(bundle_root)

    max_aspect_bytes = 0
    max_overview_bytes = 0
    lossless_count = 0

    for item in entries:
        doc = parse_okf_file(bundle_root, bundle_root / item.rel_path)
        mapped = map_okf_doc_to_catalog_entry(doc, active_cfg)
        restored = map_catalog_entry_to_okf_doc(mapped, bundle_root=bundle_root)

        aspect_bytes = len(
            json.dumps(mapped["aspects"][aspect_key]["data"], ensure_ascii=False, sort_keys=True).encode("utf-8")
        )
        overview_bytes = len(
            mapped["aspects"][OVERVIEW_ASPECT_KEY]["data"]["content"].encode("utf-8")
        )
        max_aspect_bytes = max(max_aspect_bytes, aspect_bytes)
        max_overview_bytes = max(max_overview_bytes, overview_bytes)

        if (
            restored.concept_id == doc.concept_id
            and restored.frontmatter.get("type") == doc.frontmatter.get("type")
            and effective_status(restored.frontmatter) == effective_status(doc.frontmatter)
            and restored.body == doc.body
            and aspect_bytes <= ASPECT_DATA_MAX_BYTES
            and overview_bytes <= OVERVIEW_MAX_BYTES
        ):
            lossless_count += 1

    return {
        "concept_count": len(entries),
        "lossless_count": lossless_count,
        "all_lossless": lossless_count == len(entries) and len(entries) > 0,
        "max_aspect_bytes": max_aspect_bytes,
        "aspect_cap_bytes": ASPECT_DATA_MAX_BYTES,
        "max_overview_bytes": max_overview_bytes,
        "overview_cap_bytes": OVERVIEW_MAX_BYTES,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.1 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    regulated = select_catalog_integration_path(
        requires_cmek=True,
        requires_assured_workloads=True,
    )
    exploratory = select_catalog_integration_path()
    naming = validate_resource_naming(
        {
            "entry_group_id": "okf-retail-v03",
            "aspect_type_id": "okf-concept-v03",
            "entry_link_id": "okf-orders-join",
            "data_product_id": "retail-margin-dp",
            "data_asset_id": "orders_bad_underscore",
        }
    )
    audit = audit_bundle_catalog_mapping(BUNDLE_V03_DIR)

    assert regulated["selected_path"] == "path_a_ga"
    assert regulated["blockers"] == ["assured_workloads", "cmek"]
    assert exploratory["selected_path"] == "path_b_preview"
    assert naming["entry_group_id"] is True
    assert naming["entry_link_id"] is True
    assert naming["data_asset_id"] is False
    assert audit["all_lossless"] is True

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "regulated_decision": regulated,
                "exploratory_decision": exploratory,
                "naming_checks": naming,
                "mapping_audit": audit,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
