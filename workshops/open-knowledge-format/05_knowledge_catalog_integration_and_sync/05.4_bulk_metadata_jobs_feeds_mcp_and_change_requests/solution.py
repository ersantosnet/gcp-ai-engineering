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
"""Lesson 05.4 reference solution: F-08 JSONL import planning, <= 250 batch chunking, and 15-tool Remote MCP audit."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.catalog_bridge import (  # noqa: E402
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
    uris = sorted(gcs_sizes.keys())
    return build_metadata_import_job_spec(
        uris,
        sync_mode=sync_mode,
        entry_group_id=entry_group_id,
        allowed_entry_groups=allowed_entry_groups,
        confirm_full_wipe=confirm_full_wipe,
        file_sizes_bytes=gcs_sizes,
    )


def chunk_batch_change_requests(
    operations: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Split `operations` into `<= 250`-op non-transactional `requestBatchMetadataChange` chunks."""
    if not operations:
        raise ValueError("`operations` must be non-empty.")
    chunks: list[dict[str, Any]] = []
    for start in range(0, len(operations), MAX_BATCH_CHANGE_OPS):
        batch = operations[start : start + MAX_BATCH_CHANGE_OPS]
        chunks.append(build_batch_change_request(batch))
    return chunks


def audit_readonly_mcp_surface() -> dict[str, Any]:
    """Verify 3 hosted MCP endpoints (15 unique tools), zero mutating tools in allowlist, and `search_aspect_types`."""
    all_hosted = {tool for tools in HOSTED_MCP_ENDPOINTS.values() for tool in tools}
    all_readonly = {tool for tools in ANALYST_READONLY_MCP_ALLOWLIST.values() for tool in tools}
    mutating_prefixes = ("create_", "update_", "delete_")
    mutating_in_allowlist = sorted(
        tool for tool in all_readonly if tool.startswith(mutating_prefixes)
    )
    ok = (
        len(HOSTED_MCP_ENDPOINTS) == 3
        and len(all_hosted) == 15
        and len(mutating_in_allowlist) == 0
        and MCP_PROTOCOL_VERSION == "2026-07-28"
        and MCP_TOOLBOX_PREBUILT_TOOL == "search_aspect_types"
    )
    return {
        "audit_passed": ok,
        "protocol_version": MCP_PROTOCOL_VERSION,
        "endpoint_count": len(HOSTED_MCP_ENDPOINTS),
        "unique_hosted_tools": len(all_hosted),
        "readonly_tools": len(all_readonly),
        "mutating_in_allowlist": mutating_in_allowlist,
        "toolbox_prebuilt_tool": MCP_TOOLBOX_PREBUILT_TOOL,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 05.4 reference solution")
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args(list(argv) if argv is not None else None)

    spec = plan_safe_jsonl_import(
        {"gs://acme-retail-okf-workshop/metadata_jobs/batch_01.jsonl": 512_000},
        sync_mode="INCREMENTAL",
        entry_group_id="okf-retail-v03",
        allowed_entry_groups={"okf-retail-v03"},
    )
    chunks = chunk_batch_change_requests([{"op": "upsert", "i": i} for i in range(310)])
    mcp_audit = audit_readonly_mcp_surface()

    assert spec["type"] == "IMPORT"
    assert len(chunks) == 2 and chunks[0]["operation_count"] == 250 and chunks[1]["operation_count"] == 60
    assert all(c["transactional_rollback"] is False for c in chunks)
    assert mcp_audit["audit_passed"] is True

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "import_verified_bytes": spec["verified_total_bytes"],
                "chunk_counts": [c["operation_count"] for c in chunks],
                "mcp_audit": mcp_audit,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
