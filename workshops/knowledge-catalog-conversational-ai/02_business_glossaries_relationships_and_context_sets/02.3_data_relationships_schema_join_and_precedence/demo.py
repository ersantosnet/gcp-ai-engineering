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
"""Lesson 02.3 demo: Data Relationships (`schema-join`), aspect rule & override precedence."""

from __future__ import annotations

import argparse
import hashlib
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    SCHEMA_JOIN_ASPECT_RESOURCE,
    SCHEMA_JOIN_ASPECT_TYPE,
    build_bigquery_entry_name,
    get_catalog_client,
    validate_schema_join_aspects,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.datasets import RESTRICTED_TABLES, TRAP_TABLES  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

SCHEMA_JOIN_LINK_TYPE: str = "projects/dataplex-types/locations/global/entryLinkTypes/schema-join"
PRECEDENCE_ORDER: tuple[str, ...] = ("USER", "TABLE_CONSTRAINTS", "QUERY_HISTORY", "AGENT")
INFERENCE_MAX_LAG_HOURS: int = 72

VERIFIED_JOINS: tuple[dict[str, Any], ...] = (
    {
        "left_table": "thelook_orders_copy",
        "right_table": "thelook_products_copy",
        "joins": [{"sourceColumn": "product_id", "targetColumn": "product_id"}],
        "cardinality": "N:1",
    },
    {
        "left_table": "fintech_loan_ledger",
        "right_table": "fintech_acct_balances",
        "joins": [{"sourceColumn": "acct_id", "targetColumn": "acct_id"}],
        "cardinality": "N:1",
    },
    {
        "left_table": "ins_claims_txn",
        "right_table": "ins_policy_master",
        "joins": [{"sourceColumn": "policy_id", "targetColumn": "policy_id"}],
        "cardinality": "N:1",
    },
    {
        "left_table": "hc_encounters",
        "right_table": "hc_readmission_flags",
        "joins": [{"sourceColumn": "encounter_id", "targetColumn": "encounter_id"}],
        "cardinality": "1:1",
    },
    {
        "left_table": "hc_encounters",
        "right_table": "hc_provider_dim",
        "joins": [{"sourceColumn": "provider_id", "targetColumn": "provider_id"}],
        "cardinality": "N:1",
    },
)


def build_schema_join_entry_link(
    project_id: str,
    bq_location: str,
    dataset: str,
    left_table: str,
    right_table: str,
    joins: Sequence[Mapping[str, str]],
    *,
    user_managed: bool = True,
) -> tuple[str, Any, dict[str, Any]]:
    """Build a symmetric `schema-join` `EntryLink` enforcing the exact single-aspect contract."""
    from google.cloud import dataplex_v1
    from google.protobuf import struct_pb2

    for tbl in (left_table, right_table):
        if tbl in RESTRICTED_TABLES or tbl in TRAP_TABLES:
            raise ValueError(f"Refusing schema-join link touching disallowed table {tbl!r}.")

    aspects_dict: dict[str, Any] = {
        SCHEMA_JOIN_ASPECT_TYPE: {
            "aspectType": SCHEMA_JOIN_ASPECT_RESOURCE,
            "data": {
                "joins": [dict(j) for j in joins],
                "userManaged": bool(user_managed),
            },
        }
    }
    validate_schema_join_aspects(aspects_dict)

    pair = sorted((left_table, right_table))
    digest = hashlib.sha256(f"{dataset}:{pair[0]}:{pair[1]}".encode()).hexdigest()[:10]
    link_id = f"sj-{digest}"

    data_struct = struct_pb2.Struct()
    data_struct.update(aspects_dict[SCHEMA_JOIN_ASPECT_TYPE]["data"])
    ref_cls = dataplex_v1.EntryLink.EntryReference
    proto = dataplex_v1.EntryLink(
        entry_link_type=SCHEMA_JOIN_LINK_TYPE,
        entry_references=[
            ref_cls(
                name=build_bigquery_entry_name(project_id, bq_location, dataset, left_table),
                type_=ref_cls.Type.UNSPECIFIED,
            ),
            ref_cls(
                name=build_bigquery_entry_name(project_id, bq_location, dataset, right_table),
                type_=ref_cls.Type.UNSPECIFIED,
            ),
        ],
        aspects={
            SCHEMA_JOIN_ASPECT_TYPE: dataplex_v1.Aspect(
                aspect_type=SCHEMA_JOIN_ASPECT_RESOURCE,
                data=data_struct,
            )
        },
    )
    return link_id, proto, aspects_dict


def resolve_winning_relationship(candidates: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Select the highest-precedence join candidate (`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`)."""
    if not candidates:
        raise ValueError("`candidates` must be non-empty.")

    def _rank(item: Mapping[str, Any]) -> int:
        origin = str(item.get("origin", "")).strip().upper()
        if origin not in PRECEDENCE_ORDER:
            raise ValueError(f"Unknown relationship origin {origin!r}; expected {PRECEDENCE_ORDER}.")
        return PRECEDENCE_ORDER.index(origin)

    return dict(min(candidates, key=_rank))


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return execution steps without invoking cloud APIs."""
    proj = cfg.masked_project_id or "<unset-project>"
    return [
        f"1. Build & validate {len(VERIFIED_JOINS)} symmetric `entryLinkTypes/schema-join` protos for `{proj}.{cfg.bq_dataset}` enforcing exact single aspect `{SCHEMA_JOIN_ASPECT_TYPE}`.",
        "2. Verify negative guards: empty aspects, extra custom aspects, empty `joins`, and PII endpoint joins all raise `ValueError`.",
        f"3. Verify override precedence (`{' > '.join(PRECEDENCE_ORDER)}`) and document `<= {INFERENCE_MAX_LAG_HOURS}h` query-history inference lag.",
        "4. [Live only] Execute `demo.sql` join-grain checks on BigQuery and run read-only `lookup_entry_links` for `schema-join` (Preview-guarded).",
    ]


def run_live(cfg: KcAiConfig) -> None:
    """Run live BigQuery join-grain verification and Preview-guarded `lookup_entry_links`."""
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import bigquery, dataplex_v1

    bq_client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    job_cfg = bigquery.QueryJobConfig(
        maximum_bytes_billed=cfg.max_bytes_billed,
        labels={"workshop": "kc-ai", "lesson": "02-3"},
    )
    sql_text = (LESSON_DIR / "demo.sql").read_text(encoding="utf-8")
    rendered = sql_text.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
    for idx, stmt in enumerate([s.strip() for s in rendered.split(";") if s.strip()], start=1):
        job = bq_client.query(stmt, job_config=job_cfg)
        rows = list(job.result(timeout=90))
        print(f"[02.3][live][bq] stmt #{idx}: rows={len(rows)} bytes_billed={job.total_bytes_billed or 0}")
        for r in rows:
            print(f"  {dict(r.items())}")

    cat_client = get_catalog_client(cfg)
    entry_name = build_bigquery_entry_name(
        cfg.project_id, cfg.bq_location, cfg.bq_dataset, "fintech_loan_ledger"
    )
    try:
        resp = cat_client.lookup_entry_links(
            request=dataplex_v1.LookupEntryLinksRequest(
                name=f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}",
                entry=entry_name,
                entry_link_types=[SCHEMA_JOIN_LINK_TYPE],
            )
        )
        print(f"[02.3][live][catalog] schema-join links on fintech_loan_ledger: {len(resp.entry_links)}")
    except GoogleAPICallError as exc:
        print(f"[02.3][live][catalog] Preview warning ({type(exc).__name__}): {exc}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 02.3: Data Relationships (schema-join) & precedence."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Validate schema-join protos & precedence offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[02.3] project={cfg.masked_project_id or '<unset>'} dataset={cfg.bq_dataset}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        for spec in VERIFIED_JOINS:
            link_id, proto, _ = build_schema_join_entry_link(
                proj,
                cfg.bq_location,
                cfg.bq_dataset,
                spec["left_table"],
                spec["right_table"],
                spec["joins"],
            )
            print(
                f"  OK {link_id}: {spec['left_table']} <-> {spec['right_table']} "
                f"({spec['cardinality']}, aspects={list(proto.aspects.keys())})"
            )

        bad_cases: list[tuple[str, dict[str, Any]]] = [
            ("empty_aspects", {}),
            (
                "extra_custom_aspect",
                {
                    SCHEMA_JOIN_ASPECT_TYPE: {"data": {"joins": [{"sourceColumn": "a", "targetColumn": "a"}]}},
                    f"{proj}.global.extra-owner": {"data": {"owner": "team"}},
                },
            ),
            ("empty_joins", {SCHEMA_JOIN_ASPECT_TYPE: {"data": {"joins": [], "userManaged": True}}}),
        ]
        for label, bad_aspects in bad_cases:
            try:
                validate_schema_join_aspects(bad_aspects)
                return 1
            except ValueError as exc:
                print(f"  OK rejected {label}: {exc}")

        try:
            build_schema_join_entry_link(
                proj,
                cfg.bq_location,
                cfg.bq_dataset,
                "fintech_acct_balances",
                "kc_banking_customers_pii",
                [{"sourceColumn": "acct_id", "targetColumn": "acct_id"}],
            )
            return 1
        except ValueError as exc:
            print(f"  OK rejected PII join: {exc}")

        winner = resolve_winning_relationship(
            [
                {"origin": "AGENT", "key": "tier_cd"},
                {"origin": "QUERY_HISTORY", "key": "acct_id"},
                {"origin": "USER", "key": "acct_id", "userManaged": True},
                {"origin": "TABLE_CONSTRAINTS", "key": "acct_id"},
            ]
        )
        print(f"  OK precedence winner: {winner}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
