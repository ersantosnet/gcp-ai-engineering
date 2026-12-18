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
"""Lesson 05.4 exercise: F-08 JSONL import planning, <= 250 batch chunking, and 15-tool Remote MCP audit."""

from __future__ import annotations

import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import (  # noqa: E402, F401
    ANALYST_READONLY_MCP_ALLOWLIST,
    HOSTED_MCP_ENDPOINTS,
    MAX_BATCH_CHANGE_OPS,
    MCP_PROTOCOL_VERSION,
    MCP_TOOLBOX_PREBUILT_TOOL,
    build_batch_change_request,
    build_metadata_import_job_spec,
)


def plan_safe_jsonl_import(
    gcs_sizes: Mapping[str, int],
    *,
    sync_mode: Literal["INCREMENTAL", "FULL", "NONE"],
    entry_group_id: str,
    allowed_entry_groups: Collection[str],
    confirm_full_wipe: bool = False,
) -> dict[str, Any]:
    """Build a guarded `metadataJobs` JSONL IMPORT spec enforcing all F-08 safeguards."""
    raise NotImplementedError("TODO(05.4): Implement plan_safe_jsonl_import.")


def chunk_batch_change_requests(
    operations: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Split `operations` into `<= 250`-op non-transactional `requestBatchMetadataChange` chunks."""
    raise NotImplementedError("TODO(05.4): Implement chunk_batch_change_requests.")


def audit_readonly_mcp_surface() -> dict[str, Any]:
    """Verify 3 hosted MCP endpoints (15 unique tools), zero mutating tools in allowlist, and `search_aspect_types`."""
    raise NotImplementedError("TODO(05.4): Implement audit_readonly_mcp_surface.")


if __name__ == "__main__":
    audit_readonly_mcp_surface()
