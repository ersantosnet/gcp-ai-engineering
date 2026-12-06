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
"""Lesson 01.2 demo: Custom AspectType JSON schemas & AI-readiness entry enrichment."""

from __future__ import annotations

import argparse
import sys
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import (  # noqa: E402
    build_bigquery_entry_name,
    check_fqn_allowed,
    get_catalog_client,
    wait_for_bigquery_entry,
)
from kc_ai_lab.config import KcAiConfig, load_config  # noqa: E402
from kc_ai_lab.ledger import record_resource  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.teardown import teardown_owner  # noqa: E402

ASPECT_TYPE_SPECS: dict[str, dict[str, Any]] = {
    "official-data-product-spec": {
        "display_name": "Official Data Product Specification",
        "description": "Certification tier, owning domain, stewardship team, and canonical KPI.",
        "template_name": "OfficialDataProductSpec",
        "fields": [
            {"index": 1, "name": "tier", "type": "enum", "enum": ["GOLD", "SILVER", "BRONZE_ADHOC"], "required": True},
            {"index": 2, "name": "is_certified", "type": "bool", "required": True},
            {"index": 3, "name": "domain", "type": "string", "required": True},
            {"index": 4, "name": "steward_team", "type": "string", "required": True},
            {"index": 5, "name": "canonical_kpi", "type": "string", "required": False},
        ],
    },
    "kc-ai-readiness": {
        "display_name": "Knowledge Catalog AI Readiness",
        "description": "Controls whether conversational analytics agents may include this table in context.",
        "template_name": "KcAiReadiness",
        "fields": [
            {"index": 1, "name": "ai_approved", "type": "bool", "required": True},
            {"index": 2, "name": "context_tier", "type": "enum", "enum": ["PRODUCTION", "EXPERIMENTAL", "BLOCKED"], "required": True},
            {"index": 3, "name": "dq_gate_passed", "type": "bool", "required": True},
            {"index": 4, "name": "semantic_notes", "type": "string", "required": False},
            {"index": 5, "name": "last_attested_date", "type": "string", "required": False},
        ],
    },
    "kc-data-sensitivity": {
        "display_name": "Knowledge Catalog Data Sensitivity",
        "description": "Classification and pre-execution agent blocking policy.",
        "template_name": "KcDataSensitivity",
        "fields": [
            {
                "index": 1,
                "name": "classification",
                "type": "enum",
                "enum": ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED_PII"],
                "required": True,
            },
            {"index": 2, "name": "block_agent_queries", "type": "bool", "required": True},
            {"index": 3, "name": "masking_required", "type": "bool", "required": True},
            {"index": 4, "name": "regulatory_scope", "type": "string", "required": False},
        ],
    },
    "pii-columns": {
        "display_name": "PII Column Inventory",
        "description": "Lists sensitive column names, infoTypes, and Cloud DLP v2 de-identification template.",
        "template_name": "PiiColumns",
        "fields": [
            {"index": 1, "name": "contains_pii", "type": "bool", "required": True},
            {"index": 2, "name": "pii_column_names", "type": "array_string", "required": False},
            {"index": 3, "name": "info_types", "type": "array_string", "required": False},
            {"index": 4, "name": "dlp_template_id", "type": "string", "required": False},
        ],
    },
    "freshness-sla": {
        "display_name": "Data Freshness SLA",
        "description": "Maximum tolerated staleness hours and expected refresh cadence.",
        "template_name": "FreshnessSla",
        "fields": [
            {"index": 1, "name": "max_staleness_hours", "type": "int", "required": True},
            {"index": 2, "name": "refresh_cadence", "type": "enum", "enum": ["STREAMING", "HOURLY", "DAILY", "WEEKLY"], "required": True},
            {"index": 3, "name": "partition_column", "type": "string", "required": False},
            {"index": 4, "name": "sla_owner", "type": "string", "required": False},
        ],
    },
}

TABLE_ASPECT_ASSIGNMENTS: dict[str, dict[str, dict[str, Any]]] = {
    "retail_fct_orders_certified": {
        "official-data-product-spec": {
            "tier": "GOLD",
            "is_certified": True,
            "domain": "retail",
            "steward_team": "retail-analytics-engineering",
            "canonical_kpi": "Net Realized Margin",
        },
        "kc-ai-readiness": {
            "ai_approved": True,
            "context_tier": "PRODUCTION",
            "dq_gate_passed": True,
            "semantic_notes": "Exclude status IN ('Cancelled', 'Returned') for realized KPIs.",
            "last_attested_date": "2026-12-01",
        },
        "kc-data-sensitivity": {
            "classification": "INTERNAL",
            "block_agent_queries": False,
            "masking_required": False,
            "regulatory_scope": "NONE",
        },
        "freshness-sla": {
            "max_staleness_hours": 24,
            "refresh_cadence": "DAILY",
            "partition_column": "order_date",
            "sla_owner": "retail-data-sre",
        },
    },
    "tmp_retail_revenue_dump_v2": {
        "official-data-product-spec": {
            "tier": "BRONZE_ADHOC",
            "is_certified": False,
            "domain": "retail",
            "steward_team": "unowned-staging",
        },
        "kc-ai-readiness": {
            "ai_approved": False,
            "context_tier": "BLOCKED",
            "dq_gate_passed": False,
            "semantic_notes": "Duplicate rows + Cancelled orders. Use retail_fct_orders_certified.",
        },
    },
    "thelook_users_copy": {
        "kc-data-sensitivity": {
            "classification": "RESTRICTED_PII",
            "block_agent_queries": True,
            "masking_required": True,
            "regulatory_scope": "GDPR_CCPA_SYNTHETIC",
        },
        "pii-columns": {
            "contains_pii": True,
            "pii_column_names": ["first_name", "last_name", "email"],
            "info_types": ["PERSON_NAME", "EMAIL_ADDRESS"],
            "dlp_template_id": "kc-ai-workshop-dlp-deid",
        },
    },
}


def build_aspect_type_proto(aspect_type_id: str, spec: Mapping[str, Any]) -> Any:
    """Compile a declarative JSON spec into a validated `dataplex_v1.AspectType` protobuf."""
    from google.cloud import dataplex_v1

    mt_cls = dataplex_v1.AspectType.MetadataTemplate
    record_fields = []
    for fld in spec["fields"]:
        kwargs: dict[str, Any] = {
            "index": int(fld["index"]),
            "name": str(fld["name"]),
            "constraints": mt_cls.Constraints(required=bool(fld.get("required", False))),
        }
        ftype = str(fld["type"])
        if ftype == "enum":
            kwargs["type_"] = "enum"
            kwargs["enum_values"] = [
                mt_cls.EnumValue(index=idx, name=val)
                for idx, val in enumerate(fld["enum"], start=1)
            ]
        elif ftype == "array_string":
            kwargs["type_"] = "array"
            kwargs["array_items"] = mt_cls(name=f"{fld['name']}_item", type_="string")
        else:
            kwargs["type_"] = ftype
        record_fields.append(mt_cls(**kwargs))

    return dataplex_v1.AspectType(
        display_name=str(spec["display_name"]),
        description=str(spec["description"]),
        metadata_template=mt_cls(
            name=str(spec["template_name"]),
            type_="record",
            record_fields=record_fields,
        ),
        labels={"workshop": "kc-ai", "aspect-group": aspect_type_id[:40]},
    )


def build_aspect_key(
    project_id: str,
    location: str,
    aspect_type_id: str,
    *,
    column_name: str | None = None,
) -> str:
    """Build canonical table-level or column-level (`@Schema.<col>`) Dataplex aspect key."""
    base = f"{project_id}.{location.strip().lower()}.{aspect_type_id}"
    return f"{base}@Schema.{column_name}" if column_name else base


def validate_aspect_payload(aspect_type_id: str, payload: Mapping[str, Any]) -> None:
    """Validate an aspect dict against `ASPECT_TYPE_SPECS` before issuing an RPC."""
    spec = ASPECT_TYPE_SPECS[aspect_type_id]
    for fld in spec["fields"]:
        name = str(fld["name"])
        if fld.get("required") and name not in payload:
            raise ValueError(f"{aspect_type_id}: missing required field {name!r}.")
        if name in payload and fld["type"] == "enum" and payload[name] not in fld["enum"]:
            raise ValueError(
                f"{aspect_type_id}.{name}: {payload[name]!r} not in allowed enum {fld['enum']}."
            )


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return execution steps without invoking cloud APIs."""
    proj = cfg.masked_project_id or "<unset-project>"
    return [
        f"1. Compile all {len(ASPECT_TYPE_SPECS)} custom `AspectType` protobuf specs (`official-data-product-spec`, `kc-ai-readiness`, `kc-data-sensitivity`, `pii-columns`, `freshness-sla`).",
        "2. Validate table aspect assignments against required fields and enum constraints.",
        "3. Verify why `bigquery-public-data.thelook_ecommerce.orders` fails project ownership check (`check_fqn_allowed`).",
        f"4. [Live only] Create an ephemeral `kc-ai-readiness-*` AspectType in `{proj}` (`global`), attach it to `retail_fct_orders_certified`, verify via `lookup_entry`, detach, and clean up via `teardown_owner` in `finally:`.",
    ]


def run_live(cfg: KcAiConfig) -> None:
    """Create ephemeral AspectType, attach to certified table, verify, detach, and tear down."""
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import dataplex_v1
    from google.protobuf import field_mask_pb2, struct_pb2

    suffix = uuid.uuid4().hex[:6]
    owner_tag = f"lesson_01_2_{suffix}"
    aspect_id = f"kc-ai-readiness-{suffix}"
    aspect_loc = "global"
    parent = f"projects/{cfg.project_id}/locations/{aspect_loc}"
    aspect_type_name = f"{parent}/aspectTypes/{aspect_id}"
    aspect_key = build_aspect_key(cfg.project_id, aspect_loc, aspect_id)
    entry_name = build_bigquery_entry_name(
        cfg.project_id, cfg.bq_location, cfg.bq_dataset, "retail_fct_orders_certified"
    )

    client = get_catalog_client(cfg)
    attached = False
    try:
        proto = build_aspect_type_proto("kc-ai-readiness", ASPECT_TYPE_SPECS["kc-ai-readiness"])
        op = client.create_aspect_type(
            request=dataplex_v1.CreateAspectTypeRequest(
                parent=parent,
                aspect_type_id=aspect_id,
                aspect_type=proto,
            )
        )
        created = op.result(timeout=120)
        aspect_type_name = created.name
        record_resource("aspect_type", aspect_type_name, owner_tag=owner_tag)
        print(f"[01.2][live] Created ephemeral AspectType: {aspect_id}")

        wait_for_bigquery_entry(client, entry_name, max_attempts=4, base_delay_s=1.0)
        data_struct = struct_pb2.Struct()
        data_struct.update(TABLE_ASPECT_ASSIGNMENTS["retail_fct_orders_certified"]["kc-ai-readiness"])
        client.update_entry(
            request=dataplex_v1.UpdateEntryRequest(
                entry=dataplex_v1.Entry(
                    name=entry_name,
                    aspects={
                        aspect_key: dataplex_v1.Aspect(
                            aspect_type=aspect_type_name,
                            data=data_struct,
                        )
                    },
                ),
                update_mask=field_mask_pb2.FieldMask(paths=["aspects"]),
                aspect_keys=[aspect_key],
                delete_missing_aspects=False,
            )
        )
        attached = True
        print(f"[01.2][live] Attached {aspect_key} to retail_fct_orders_certified")

        entry_parent = f"projects/{cfg.project_id}/locations/{cfg.dataplex_entry_location}"
        fetched = client.lookup_entry(
            request=dataplex_v1.LookupEntryRequest(
                name=entry_parent,
                entry=entry_name,
                view=dataplex_v1.EntryView.CUSTOM,
                aspect_types=[aspect_type_name],
            )
        )
        print(f"[01.2][live] Verified returned custom aspect keys: {sorted(fetched.aspects.keys())}")
    except GoogleAPICallError as exc:
        print(f"[01.2][live] API warning ({type(exc).__name__}): {exc}")
    finally:
        if attached:
            try:
                client.update_entry(
                    request=dataplex_v1.UpdateEntryRequest(
                        entry=dataplex_v1.Entry(name=entry_name, aspects={}),
                        update_mask=field_mask_pb2.FieldMask(paths=["aspects"]),
                        aspect_keys=[aspect_key],
                        delete_missing_aspects=True,
                    )
                )
                print(f"[01.2][live] Detached {aspect_key} before deleting AspectType")
            except GoogleAPICallError as exc:
                print(f"[01.2][live] Detach warning: {exc}")
        report = teardown_owner(owner_tag, cfg)
        print(
            f"[01.2][live] Teardown complete: deleted={len(report.deleted)} "
            f"failed={len(report.failed)} remaining={report.remaining_active}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 01.2: Custom AspectTypes & AI-readiness metadata."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Compile & validate protos offline.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        print(f"[01.2] project={cfg.masked_project_id or '<unset>'} dataset={cfg.bq_dataset}")
        for step in build_plan(cfg):
            print(f"  {step}")
        if args.print_plan and not args.dry_run:
            return 0

        for aspect_id, spec in ASPECT_TYPE_SPECS.items():
            proto = build_aspect_type_proto(aspect_id, spec)
            print(
                f"  OK AspectType {aspect_id}: fields={len(proto.metadata_template.record_fields)}"
            )
        for table, aspect_map in TABLE_ASPECT_ASSIGNMENTS.items():
            for aspect_id, payload in aspect_map.items():
                validate_aspect_payload(aspect_id, payload)
            print(f"  OK payload validation: {table} ({len(aspect_map)} aspects)")

        proj = cfg.project_id if cfg.is_valid_project else "sample-kc-project"
        try:
            check_fqn_allowed("bigquery-public-data.thelook_ecommerce.orders", [proj])
        except ValueError as exc:
            print(f"  OK public-dataset write guard: {exc}")
        col_key = build_aspect_key(proj, "global", "pii-columns", column_name="email")
        print(f"  Sample column aspect key: {col_key}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    run_live(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
