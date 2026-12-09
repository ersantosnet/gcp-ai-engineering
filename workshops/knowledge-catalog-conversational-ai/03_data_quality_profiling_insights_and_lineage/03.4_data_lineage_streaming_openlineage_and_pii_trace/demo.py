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
"""Lesson 03.4 demo: Data Lineage search_links, SearchLineageStreaming, OpenLineage v1 & PII trace."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.cloud import datacatalog_lineage_v1 as lineage_v1  # noqa: E402
from kc_ai_lab.config import KcAiConfig, load_config, mask_identifier  # noqa: E402
from kc_ai_lab.datasets import RESTRICTED_TABLES  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.safety import check_metadata_gate  # noqa: E402
from kc_ai_lab.sanitizer import sanitize_text  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"
REQUIRED_APIS: tuple[str, ...] = ("datalineage.googleapis.com", "bigquery.googleapis.com")
MAX_STREAMING_HOPS = 100
LINEAGE_RETENTION_DAYS = 30
OPENLINEAGE_MAX_BYTES = 5 * 1024 * 1024  # 5 MB hard API cap


def build_bq_lineage_fqn(project_id: str, dataset: str, table: str) -> str:
    """Return canonical Data Lineage FQN (`bigquery:<project>.<dataset>.<table>`)."""
    return f"bigquery:{project_id}.{dataset}.{table}"


def build_search_links_request(
    *,
    project_id: str,
    location: str,
    target_fqn: str,
    field: str = "",
) -> lineage_v1.SearchLinksRequest:
    """Build single-hop `SearchLinksRequest` inspecting immediate upstream sources."""
    entity = lineage_v1.EntityReference(
        fully_qualified_name=target_fqn,
        field=[field] if field else [],
    )
    return lineage_v1.SearchLinksRequest(
        parent=f"projects/{project_id}/locations/{location.lower()}",
        target=entity,
        page_size=50,
    )


def build_streaming_pii_trace_request(
    *,
    project_id: str,
    location: str,
    locations: Sequence[str],
    target_fqn: str,
    field: str = "contact_email",
    max_depth: int = MAX_STREAMING_HOPS,
    max_results: int = 500,
    exact_copy_only: bool = True,
) -> lineage_v1.SearchLineageStreamingRequest:
    """Build multi-hop upstream `SearchLineageStreamingRequest` (`<= 100` hops)."""
    if not (1 <= max_depth <= MAX_STREAMING_HOPS):
        raise ValueError(f"`max_depth` must be in [1, {MAX_STREAMING_HOPS}], got {max_depth}.")
    dep_types = (
        [lineage_v1.DependencyType.EXACT_COPY]
        if exact_copy_only
        else [lineage_v1.DependencyType.EXACT_COPY, lineage_v1.DependencyType.OTHER]
    )
    return lineage_v1.SearchLineageStreamingRequest(
        parent=f"projects/{project_id}/locations/{location.lower()}",
        locations=[loc.lower() for loc in locations],
        root_criteria=lineage_v1.SearchLineageStreamingRequest.RootCriteria(
            entities=lineage_v1.MultipleEntityReference(
                entities=[
                    lineage_v1.EntityReference(
                        fully_qualified_name=target_fqn,
                        field=[field] if field else [],
                    )
                ]
            )
        ),
        direction=lineage_v1.SearchLineageStreamingRequest.SearchDirection.UPSTREAM,
        filters=lineage_v1.SearchLineageStreamingRequest.SearchFilters(
            dependency_types=dep_types,
        ),
        limits=lineage_v1.SearchLineageStreamingRequest.SearchLimits(
            max_depth=max_depth,
            max_results=max_results,
        ),
    )


def build_openlineage_run_event(
    *,
    project_id: str,
    dataset: str,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Construct a zero-PII OpenLineage v1 COMPLETE RunEvent for `stg_pii_leak_demo`."""
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")  # noqa: UP017
    event: dict[str, Any] = {
        "eventType": "COMPLETE",
        "eventTime": now_iso,
        "run": {"runId": run_id or str(uuid.uuid4())},
        "job": {
            "namespace": f"bigquery:{project_id}",
            "name": f"{dataset}.build_stg_pii_leak_demo",
        },
        "producer": "https://github.com/ersantosnet/gcp-ai-engineering/kc-ai-workshop/03.4",
        "schemaURL": "https://openlineage.io/spec/1-0-5/OpenLineage.json#/definitions/RunEvent",
        "inputs": [
            {"namespace": "bigquery", "name": f"{project_id}.{dataset}.fintech_acct_balances"},
            {"namespace": "bigquery", "name": f"{project_id}.{dataset}.kc_banking_customers_pii"},
        ],
        "outputs": [
            {
                "namespace": "bigquery",
                "name": f"{project_id}.{dataset}.stg_pii_leak_demo",
                "facets": {
                    "columnLineage": {
                        "_producer": "https://github.com/ersantosnet/gcp-ai-engineering/kc-ai-workshop/03.4",
                        "_schemaURL": "https://openlineage.io/spec/facets/1-1-0/ColumnLineageDatasetFacet.json",
                        "fields": {
                            "contact_email": {
                                "inputFields": [
                                    {
                                        "namespace": "bigquery",
                                        "name": f"{project_id}.{dataset}.kc_banking_customers_pii",
                                        "field": "email_address",
                                        "transformations": [
                                            {
                                                "type": "DIRECT",
                                                "subtype": "IDENTITY",
                                                "description": "Renamed column alias contact_email",
                                                "masking": False,
                                            }
                                        ],
                                    }
                                ]
                            },
                            "eod_bal_usd": {
                                "inputFields": [
                                    {
                                        "namespace": "bigquery",
                                        "name": f"{project_id}.{dataset}.fintech_acct_balances",
                                        "field": "eod_bal_usd",
                                    }
                                ]
                            },
                        },
                    }
                },
            }
        ],
    }
    size_bytes = len(json.dumps(event).encode("utf-8"))
    if size_bytes > OPENLINEAGE_MAX_BYTES:
        raise ValueError(
            f"OpenLineage payload ({size_bytes} bytes) exceeds {OPENLINEAGE_MAX_BYTES}-byte cap."
        )
    return event


def build_openlineage_request(
    *,
    project_id: str,
    location: str,
    event: dict[str, Any],
    request_id: str | None = None,
) -> lineage_v1.ProcessOpenLineageRunEventRequest:
    """Wrap an OpenLineage v1 dict inside `ProcessOpenLineageRunEventRequest`."""
    payload_bytes = len(json.dumps(event).encode("utf-8"))
    if payload_bytes > OPENLINEAGE_MAX_BYTES:
        raise ValueError(
            f"OpenLineage payload ({payload_bytes} bytes) exceeds 5 MB limit ({OPENLINEAGE_MAX_BYTES})."
        )
    return lineage_v1.ProcessOpenLineageRunEventRequest(
        parent=f"projects/{project_id}/locations/{location.lower()}",
        open_lineage=event,
        request_id=request_id or str(uuid.uuid4()),
    )


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return deterministic Lesson 03.4 execution steps."""
    proj = cfg.masked_project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    return [
        f"1. Build single-hop `SearchLinksRequest` for `bigquery:{proj}.{cfg.bq_dataset}.stg_pii_leak_demo`",
        "2. Build multi-hop upstream `SearchLineageStreamingRequest` (`max_depth=100`, `EXACT_COPY`, 30-day retention)",
        "3. Construct & size-check OpenLineage v1 RunEvent (`<= 5 MB` cap) tracing `email_address -> contact_email`",
        "4. Confirm Layer 1 Metadata Gate blocks downstream leak view when upstream hits `RESTRICTED_PII` (0 B billed)",
        "5. In live mode, execute `search_links`, `search_lineage_streaming`, and aggregate-only `demo.sql` (zero raw PII)",
    ]


def run_dry_run(cfg: KcAiConfig) -> dict[str, Any]:
    """Validate lineage RPC requests, OpenLineage v1 payload size, and gate decision offline."""
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    target_fqn = build_bq_lineage_fqn(project_id, cfg.bq_dataset, "stg_pii_leak_demo")
    links_req = build_search_links_request(
        project_id=project_id,
        location=cfg.dataplex_entry_location,
        target_fqn=target_fqn,
        field="contact_email",
    )
    stream_req = build_streaming_pii_trace_request(
        project_id=project_id,
        location=cfg.dataplex_entry_location,
        locations=[cfg.dataplex_entry_location, cfg.resource_region],
        target_fqn=target_fqn,
        field="contact_email",
    )
    ol_event = build_openlineage_run_event(
        project_id=project_id,
        dataset=cfg.bq_dataset,
        run_id="00000000-0000-4000-8000-000000000304",
    )
    ol_req = build_openlineage_request(
        project_id=project_id,
        location=cfg.dataplex_entry_location,
        event=ol_event,
        request_id="00000000-0000-4000-8000-000000000305",
    )
    ol_bytes = len(json.dumps(ol_event).encode("utf-8"))
    verdict = check_metadata_gate(
        table=f"{project_id}.{cfg.bq_dataset}.stg_pii_leak_demo",
        sensitivity="RESTRICTED_PII",  # Inherited via EXACT_COPY from kc_banking_customers_pii
        tier="UNCERTIFIED",
        is_certified=False,
        dq_passed=False,
    )
    return {
        "project": mask_identifier(project_id) if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT,
        "search_links_target_field": list(links_req.target.field),
        "streaming_direction": stream_req.direction.name,
        "streaming_max_depth": stream_req.limits.max_depth,
        "streaming_dependency_types": [d.name for d in stream_req.filters.dependency_types],
        "retention_days": LINEAGE_RETENTION_DAYS,
        "cmek_supported": False,
        "openlineage_bytes": ol_bytes,
        "openlineage_within_5mb": ol_bytes <= OPENLINEAGE_MAX_BYTES,
        "openlineage_request_parent_loc": ol_req.parent.rsplit("/", 1)[-1],
        "inherited_pii_gate": {
            "allowed": verdict.allowed,
            "stage": verdict.stage,
            "bytes_billed": verdict.bytes_billed,
        },
        "restricted_tables_tracked": sorted(RESTRICTED_TABLES),
    }


def run_live(cfg: KcAiConfig, *, emit_openlineage: bool = False) -> int:
    """Query live Data Lineage APIs and run aggregate-only `demo.sql` (zero raw PII output)."""
    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import bigquery

    client = lineage_v1.LineageClient(
        client_options=ClientOptions(quota_project_id=cfg.project_id)
    )
    target_fqn = build_bq_lineage_fqn(cfg.project_id, cfg.bq_dataset, "stg_pii_leak_demo")
    created_process: str | None = None

    try:
        if emit_openlineage:
            ol_event = build_openlineage_run_event(project_id=cfg.project_id, dataset=cfg.bq_dataset)
            ol_req = build_openlineage_request(
                project_id=cfg.project_id,
                location=cfg.dataplex_entry_location,
                event=ol_event,
            )
            try:
                resp = client.process_open_lineage_run_event(request=ol_req)
                created_process = getattr(resp, "process", None) or None
                print("[03.4][live] Emitted OpenLineage v1 RunEvent cleanly.")
            except GoogleAPICallError as exc:
                print(f"[03.4][live] OpenLineage notice: {sanitize_text(str(exc), project_id=cfg.project_id)}")

        links_req = build_search_links_request(
            project_id=cfg.project_id,
            location=cfg.dataplex_entry_location,
            target_fqn=target_fqn,
        )
        try:
            links = list(client.search_links(request=links_req))
            print(f"[03.4][live] search_links returned {len(links)} immediate upstream link(s).")
        except GoogleAPICallError as exc:
            print(f"[03.4][live] search_links notice: {sanitize_text(str(exc), project_id=cfg.project_id)}")

        stream_req = build_streaming_pii_trace_request(
            project_id=cfg.project_id,
            location=cfg.dataplex_entry_location,
            locations=[cfg.dataplex_entry_location],
            target_fqn=target_fqn,
            field="contact_email",
            exact_copy_only=False,
        )
        try:
            chunks = list(client.search_lineage_streaming(request=stream_req))
            print(f"[03.4][live] search_lineage_streaming returned {len(chunks)} response chunk(s).")
        except GoogleAPICallError as exc:
            print(
                "[03.4][live] search_lineage_streaming notice: "
                f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
            )

        bq_client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
        sql_text = (Path(__file__).resolve().parent / "demo.sql").read_text(encoding="utf-8")
        sql_text = sql_text.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
        job_cfg = bigquery.QueryJobConfig(maximum_bytes_billed=cfg.max_bytes_billed)
        rows = list(bq_client.query(sql_text, job_config=job_cfg).result(timeout=120))
        for row in rows:
            print(
                f"[03.4][sql] tier={row['tier_cd']} rows={row['exposed_row_count']} "
                f"non_null_contact_emails={row['non_null_contact_emails']}"
            )
    finally:
        if created_process:
            try:
                client.delete_process(name=created_process, allow_missing=True).result(timeout=120)
                print("[03.4][cleanup] Deleted temporary OpenLineage process.")
            except Exception as exc:
                print(
                    "[03.4][cleanup][warn] Could not delete process: "
                    f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
                )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 03.4: Data Lineage Streaming, OpenLineage v1 & PII Leak Trace."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print execution plan and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate lineage requests and OpenLineage v1 payload size offline.",
    )
    parser.add_argument(
        "--emit-openlineage",
        action="store_true",
        help="In live mode, emit a temporary OpenLineage v1 event and delete its process in finally:.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        if args.print_plan:
            print("[03.4][plan]")
            for step in build_plan(cfg):
                print(f"  {step}")
        if args.dry_run:
            print(json.dumps(run_dry_run(cfg), indent=2))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True, required_apis=REQUIRED_APIS)
    return run_live(cfg, emit_openlineage=args.emit_openlineage)


if __name__ == "__main__":
    raise SystemExit(main())
