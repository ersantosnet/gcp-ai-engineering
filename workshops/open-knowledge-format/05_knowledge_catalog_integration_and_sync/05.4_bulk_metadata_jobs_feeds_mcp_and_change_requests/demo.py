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
"""Lesson 05.4 demo: Bulk metadataJobs (F-08), metadataFeeds, changeRequests, 15-tool Remote MCP & Toolbox."""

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
    ANALYST_READONLY_MCP_ALLOWLIST,
    HOSTED_MCP_ENDPOINTS,
    KCMD_MCP_TOOLS,
    MAX_BATCH_CHANGE_OPS,
    MAX_IMPORT_FILE_BYTES,
    MAX_IMPORT_JOB_BYTES,
    MCP_PROTOCOL_VERSION,
    MCP_TOOLBOX_PREBUILT_TOOL,
    build_batch_change_request,
    build_metadata_import_job_spec,
    command_builder,
)

EXPORT_LIMITS: dict[str, Any] = {
    "max_entries_per_file": 1_000_000,
    "max_exported_gb_per_org_per_day": 10,
    "max_scanned_gb_per_org_per_day": 100,
    "vpc_sc_requirement": "Output GCS bucket must reside inside the same VPC-SC perimeter.",
}

METADATA_FEEDS_CONTRACT: dict[str, Any] = {
    "topic_id": "okf-metadata-feeds",
    "activation_delay_minutes": 10,
    "delivery_semantics": "at-least-once, unordered, signature-only (hydrate via lookup_entry)",
    "publisher_service_agent_pattern": "service-{PROJECT_NUMBER}@gcp-sa-dataplex.iam.gserviceaccount.com",
}


def demonstrate_f08_import_guards() -> dict[str, Any]:
    """Verify valid incremental import and fail-closed F-08 blocks (zero-byte, FULL wipe, oversize)."""
    valid_uri = "gs://acme-retail-okf-workshop/metadata_jobs/okf_v03_shard_01.jsonl"
    valid_spec = build_metadata_import_job_spec(
        [valid_uri],
        sync_mode="INCREMENTAL",
        entry_group_id="okf-retail-v03",
        allowed_entry_groups={"okf-retail-v03"},
        file_sizes_bytes={valid_uri: 2_048_000},
    )

    blocked_cases: dict[str, str] = {}
    probes = (
        (
            "zero_byte_full_wipe",
            dict(
                gcs_jsonl_uris=[valid_uri],
                sync_mode="FULL",
                entry_group_id="okf-retail-v03",
                allowed_entry_groups={"okf-retail-v03"},
                confirm_full_wipe=True,
                file_sizes_bytes={valid_uri: 0},
            ),
        ),
        (
            "full_without_confirmation",
            dict(
                gcs_jsonl_uris=[valid_uri],
                sync_mode="FULL",
                entry_group_id="okf-retail-v03",
                allowed_entry_groups={"okf-retail-v03"},
                confirm_full_wipe=False,
                file_sizes_bytes={valid_uri: 1024},
            ),
        ),
        (
            "unallowlisted_group_full",
            dict(
                gcs_jsonl_uris=[valid_uri],
                sync_mode="FULL",
                entry_group_id="prod-finance-unlisted",
                allowed_entry_groups={"okf-retail-v03"},
                confirm_full_wipe=True,
                file_sizes_bytes={valid_uri: 1024},
            ),
        ),
        (
            "file_exceeds_1gib",
            dict(
                gcs_jsonl_uris=[valid_uri],
                sync_mode="INCREMENTAL",
                entry_group_id="okf-retail-v03",
                allowed_entry_groups={"okf-retail-v03"},
                file_sizes_bytes={valid_uri: MAX_IMPORT_FILE_BYTES},
            ),
        ),
        (
            "job_exceeds_3gb",
            dict(
                gcs_jsonl_uris=[
                    "gs://acme-retail-okf-workshop/metadata_jobs/s1.jsonl",
                    "gs://acme-retail-okf-workshop/metadata_jobs/s2.jsonl",
                    "gs://acme-retail-okf-workshop/metadata_jobs/s3.jsonl",
                ],
                sync_mode="INCREMENTAL",
                entry_group_id="okf-retail-v03",
                allowed_entry_groups={"okf-retail-v03"},
                file_sizes_bytes={
                    "gs://acme-retail-okf-workshop/metadata_jobs/s1.jsonl": 1_050_000_000,
                    "gs://acme-retail-okf-workshop/metadata_jobs/s2.jsonl": 1_050_000_000,
                    "gs://acme-retail-okf-workshop/metadata_jobs/s3.jsonl": 1_050_000_000,
                },
            ),
        ),
    )

    for label, kwargs in probes:
        try:
            build_metadata_import_job_spec(**kwargs)
            blocked_cases[label] = "UNEXPECTED_ALLOW"
        except ValueError as exc:
            blocked_cases[label] = str(exc)

    return {
        "valid_incremental_spec": valid_spec,
        "import_caps": {
            "max_file_bytes_exclusive": MAX_IMPORT_FILE_BYTES,
            "max_job_bytes_inclusive": MAX_IMPORT_JOB_BYTES,
        },
        "f08_blocked_cases": blocked_cases,
    }


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Demonstrate bulk metadataJobs, changeRequests, metadataFeeds, 15-tool Remote MCP, and MCP Toolbox."""
    sample_ops = [
        {"action": "upsert_entry", "entry_id": "metrics--gross-margin"},
        {"action": "upsert_link", "entry_link_id": "okf-orders-join"},
    ]
    batch_req = build_batch_change_request(sample_ops)

    try:
        build_batch_change_request([{"action": "upsert_entry", "i": i} for i in range(MAX_BATCH_CHANGE_OPS + 1)])
        over_250_blocked = "UNEXPECTED_ALLOW"
    except ValueError as exc:
        over_250_blocked = str(exc)

    unique_tools = sorted({tool for tools in HOSTED_MCP_ENDPOINTS.values() for tool in tools})
    readonly_tools = sorted({tool for tools in ANALYST_READONLY_MCP_ALLOWLIST.values() for tool in tools})
    kcmd_mcp_preview = command_builder("mcp")

    return {
        "lesson": "05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests",
        "dry_run": dry_run,
        "metadata_import_f08": demonstrate_f08_import_guards(),
        "metadata_export_limits": EXPORT_LIMITS,
        "metadata_feeds_contract": METADATA_FEEDS_CONTRACT,
        "data_documentation_scan_rule": (
            "DATA_DOCUMENTATION DataScan drafts descriptions only; commit to Git and require human review before setting verified[]."
        ),
        "batch_change_requests": {
            "max_operations": MAX_BATCH_CHANGE_OPS,
            "transactional_rollback": batch_req["transactional_rollback"],
            "execution_order": list(batch_req["execution_order"]),
            "over_250_ops_blocked": over_250_blocked,
        },
        "server_free_mcp_surface": {
            "protocol_version": MCP_PROTOCOL_VERSION,
            "hosted_endpoint_count": len(HOSTED_MCP_ENDPOINTS),
            "unique_hosted_tool_count": len(unique_tools),
            "hosted_endpoints": {ep: list(tools) for ep, tools in HOSTED_MCP_ENDPOINTS.items()},
            "analyst_readonly_tool_count": len(readonly_tools),
            "analyst_readonly_allowlist": {
                ep: list(tools) for ep, tools in ANALYST_READONLY_MCP_ALLOWLIST.items()
            },
            "local_mcp_toolbox_prebuilt_tool": MCP_TOOLBOX_PREBUILT_TOOL,
            "kcmd_mcp_docs_only_tools": list(KCMD_MCP_TOOLS),
            "kcmd_mcp_preview": {
                "argv": kcmd_mcp_preview["argv"],
                "executed": kcmd_mcp_preview["executed"],
            },
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 05.4: Bulk metadataJobs, Feeds, Hosted MCP & changeRequests"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run offline F-08 bulk import guards, batch change checks, and 15-tool Remote MCP audit (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
