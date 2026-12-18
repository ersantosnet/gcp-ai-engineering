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
"""Lesson 05.1 exercise: Compliance gate routing, AIP-122 naming validation, and Path A round-trip audit."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import (  # noqa: E402, F401
    ASPECT_DATA_MAX_BYTES,
    OVERVIEW_MAX_BYTES,
    check_preview_compliance_gate,
    map_catalog_entry_to_okf_doc,
    map_okf_doc_to_catalog_entry,
)
from okf_lab.config import (  # noqa: E402, F401
    AIP122_HYPHEN_RE,
    DATAPLEX_GROUP_ASPECT_ID_RE,
    OkfConfig,
    load_config,
)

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
    """Choose `"path_a_ga"` or `"path_b_preview"` using `check_preview_compliance_gate()`.

    Requirements:
    - Call `check_preview_compliance_gate(...)` with all five compliance flags.
    - Return `"path_a_ga"` if the compliance gate fails OR `needs_native_v03` is True.
    - Return `{"selected_path": ..., "preview_allowed": bool, "blockers": list[str]}`.
    """
    raise NotImplementedError("TODO(05.1): Implement select_catalog_integration_path.")


def validate_resource_naming(resource_ids: Mapping[str, str]) -> dict[str, bool]:
    """Validate Knowledge Catalog resource IDs against exact AIP-122 rules.

    Requirements:
    - `entry_group_id` and `aspect_type_id` use `DATAPLEX_GROUP_ASPECT_ID_RE` (`[a-z0-9_-]`).
    - `entry_link_id`, `data_product_id`, and `data_asset_id` use strict `AIP122_HYPHEN_RE`.
    """
    raise NotImplementedError("TODO(05.1): Implement validate_resource_naming.")


def audit_bundle_catalog_mapping(
    bundle_root: Path = BUNDLE_V03_DIR,
    cfg: OkfConfig | None = None,
) -> dict[str, Any]:
    """Map every concept in `bundle_root` to Path A and verify lossless round-trip & byte caps."""
    raise NotImplementedError("TODO(05.1): Implement audit_bundle_catalog_mapping.")


if __name__ == "__main__":
    select_catalog_integration_path(requires_vpc_sc=True)
