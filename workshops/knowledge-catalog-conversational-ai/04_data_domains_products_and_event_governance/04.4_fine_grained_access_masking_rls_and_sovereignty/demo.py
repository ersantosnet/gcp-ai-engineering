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
"""Lesson 04.4 demo: BigQuery DataPolicy dynamic masking, policy-tag exemption, RLS & sovereignty."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import KcAiConfig, load_config, mask_identifier  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from kc_ai_lab.safety import check_metadata_gate  # noqa: E402
from kc_ai_lab.sanitizer import sanitize_text  # noqa: E402

DEMO_PLACEHOLDER_PROJECT = "your-gcp-project-id"
REQUIRED_APIS: tuple[str, ...] = ("bigquery.googleapis.com",)
DATAPOLICY_REST_BASE = "https://bigquerydatapolicy.googleapis.com/v1"
DATA_CATALOG_DEPRECATION_DATE = "2026-06-01"
POLICY_TAGS_EXEMPT_FROM_DEPRECATION = True

ALLOWED_MASKING_EXPRESSIONS: frozenset[str] = frozenset(
    {
        "SHA256",
        "ALWAYS_NULL",
        "DEFAULT_MASKING_VALUE",
        "LAST_FOUR_CHARACTERS",
        "FIRST_FOUR_CHARACTERS",
        "EMAIL_MASK",
        "DATE_YEAR_MASK",
    }
)


@dataclass(frozen=True, slots=True)
class CapabilityCompliance:
    """Verified CMEK and VPC-SC posture for a Knowledge Catalog or BigQuery capability."""

    capability: str
    stage: str
    cmek_supported: bool
    vpc_sc_supported: bool
    note: str


SOVEREIGNTY_MATRIX: tuple[CapabilityCompliance, ...] = (
    CapabilityCompliance(
        capability="universal_catalog_core",
        stage="GA",
        cmek_supported=True,
        vpc_sc_supported=True,
        note="Entries, aspects, search, and glossaries support CMEK and VPC-SC.",
    ),
    CapabilityCompliance(
        capability="bigquery_datapolicy_and_rls",
        stage="GA",
        cmek_supported=True,
        vpc_sc_supported=True,
        note="Policy tags and dynamic masking are exempt from the 2026-06-01 Data Catalog deprecation.",
    ),
    CapabilityCompliance(
        capability="data_lineage",
        stage="GA",
        cmek_supported=False,
        vpc_sc_supported=True,
        note="No CMEK; 30-day retention. Never store raw PII or secrets in lineage attributes.",
    ),
    CapabilityCompliance(
        capability="knowledge_studio",
        stage="Preview",
        cmek_supported=False,
        vpc_sc_supported=False,
        note="Preview compliance limit: no CMEK; keep inputs strictly non-PII metadata.",
    ),
    CapabilityCompliance(
        capability="context_sets",
        stage="Preview",
        cmek_supported=False,
        vpc_sc_supported=False,
        note="Preview compliance limit: no CMEK; store only curated KPI & schema definitions.",
    ),
    CapabilityCompliance(
        capability="enrichment_tasks",
        stage="Preview",
        cmek_supported=False,
        vpc_sc_supported=False,
        note="Preview compliance limit: no CMEK; attach only approved non-PII SOP files.",
    ),
    CapabilityCompliance(
        capability="governance_workflows",
        stage="Preview",
        cmek_supported=False,
        vpc_sc_supported=False,
        note="Preview compliance limit: no CMEK and no VPC-SC; 90-day ChangeRequest TTL.",
    ),
)


def build_data_policy_rest_request(
    *,
    project_id: str,
    bq_location: str,
    data_policy_id: str,
    policy_tag: str,
    predefined_expression: str,
) -> dict[str, Any]:
    """Build a validated `bigquerydatapolicy.googleapis.com/v1` dynamic masking REST payload."""
    expr = predefined_expression.strip().upper()
    if expr not in ALLOWED_MASKING_EXPRESSIONS:
        raise ValueError(
            f"Unsupported masking expression {predefined_expression!r}; "
            f"expected one of {sorted(ALLOWED_MASKING_EXPRESSIONS)}."
        )
    if "/taxonomies/" not in policy_tag or "/policyTags/" not in policy_tag:
        raise ValueError("`policy_tag` must follow projects/.../locations/.../taxonomies/.../policyTags/...")
    return {
        "method": "POST",
        "url": (
            f"{DATAPOLICY_REST_BASE}/projects/{project_id}"
            f"/locations/{bq_location.lower()}/dataPolicies"
        ),
        "json": {
            "dataPolicyId": data_policy_id,
            "dataPolicyType": "DATA_MASKING_POLICY",
            "policyTag": policy_tag,
            "dataMaskingPolicy": {"predefinedExpression": expr},
        },
    }


def audit_sovereignty_plan(
    enabled_capabilities: Sequence[str],
    *,
    requires_cmek: bool,
    requires_vpc_sc: bool,
) -> list[dict[str, str]]:
    """Return compliance gaps for enabled capabilities against CMEK / VPC-SC mandates."""
    by_name = {item.capability: item for item in SOVEREIGNTY_MATRIX}
    findings: list[dict[str, str]] = []
    for cap in enabled_capabilities:
        entry = by_name.get(cap)
        if entry is None:
            findings.append({"capability": cap, "gap": "UNKNOWN_CAPABILITY", "note": "Not in matrix."})
            continue
        if requires_cmek and not entry.cmek_supported:
            findings.append({"capability": cap, "gap": "NO_CMEK", "note": entry.note})
        if requires_vpc_sc and not entry.vpc_sc_supported:
            findings.append({"capability": cap, "gap": "NO_VPC_SC", "note": entry.note})
    return findings


def build_banking_masking_bundle(project_id: str, bq_location: str) -> list[dict[str, Any]]:
    """Build DataPolicy REST payloads covering PII columns of `kc_banking_customers_pii`."""
    base_tax = f"projects/{project_id}/locations/{bq_location.lower()}/taxonomies/kc-ai-pii"
    specs = [
        ("kc_ai_mask_email", f"{base_tax}/policyTags/email-address", "EMAIL_MASK"),
        ("kc_ai_mask_tax_id", f"{base_tax}/policyTags/tax-id", "LAST_FOUR_CHARACTERS"),
        ("kc_ai_mask_phone", f"{base_tax}/policyTags/phone-number", "FIRST_FOUR_CHARACTERS"),
        ("kc_ai_mask_full_name", f"{base_tax}/policyTags/full-name", "DEFAULT_MASKING_VALUE"),
    ]
    return [
        build_data_policy_rest_request(
            project_id=project_id,
            bq_location=bq_location,
            data_policy_id=dp_id,
            policy_tag=tag,
            predefined_expression=expr,
        )
        for dp_id, tag, expr in specs
    ]


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return deterministic Lesson 04.4 execution steps."""
    proj = cfg.masked_project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    return [
        f"1. Build 4 BigQuery `DataPolicy` dynamic masking payloads for `{proj}.{cfg.bq_dataset}.kc_banking_customers_pii`",
        f"2. Confirm policy-tag exemption beyond Data Catalog `{DATA_CATALOG_DEPRECATION_DATE}` deprecation",
        "3. Verify Layer 1 Metadata Gate blocks `kc_banking_customers_pii` at 0 B billed",
        "4. Audit CMEK & VPC-SC compliance across GA core, Data Lineage (no-CMEK), and 4 Preview features",
        "5. In live mode, dry-run `demo.sql` masking/RLS patterns safely against BigQuery (0 B billed)",
    ]


def run_dry_run(cfg: KcAiConfig) -> dict[str, Any]:
    """Validate DataPolicy payloads, deprecation exemption, gate, and sovereignty matrix offline."""
    project_id = cfg.project_id if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT
    policies = build_banking_masking_bundle(project_id, cfg.bq_location)
    verdict = check_metadata_gate(
        table=f"{project_id}.{cfg.bq_dataset}.kc_banking_customers_pii",
        sensitivity="RESTRICTED_PII",
        tier="GOLD",
        is_certified=False,
        dq_passed=True,
    )
    all_caps = [item.capability for item in SOVEREIGNTY_MATRIX]
    strict_gaps = audit_sovereignty_plan(all_caps, requires_cmek=True, requires_vpc_sc=True)
    return {
        "project": mask_identifier(project_id) if cfg.is_valid_project else DEMO_PLACEHOLDER_PROJECT,
        "data_catalog_deprecation_date": DATA_CATALOG_DEPRECATION_DATE,
        "policy_tags_exempt": POLICY_TAGS_EXEMPT_FROM_DEPRECATION,
        "data_policies_built": [
            {
                "id": p["json"]["dataPolicyId"],
                "expression": p["json"]["dataMaskingPolicy"]["predefinedExpression"],
            }
            for p in policies
        ],
        "pii_metadata_gate": {
            "allowed": verdict.allowed,
            "stage": verdict.stage,
            "bytes_billed": verdict.bytes_billed,
        },
        "no_cmek_capabilities": [c.capability for c in SOVEREIGNTY_MATRIX if not c.cmek_supported],
        "strict_cmek_vpcsc_gap_count": len(strict_gaps),
        "matrix_sample": [asdict(c) for c in SOVEREIGNTY_MATRIX[:2]],
    }


def run_live(cfg: KcAiConfig) -> int:
    """Run zero-cost BigQuery dry-run check of the masking/RLS SQL statements in `demo.sql`."""
    from google.api_core.exceptions import GoogleAPICallError
    from google.cloud import bigquery

    verdict = check_metadata_gate(
        table=f"{cfg.project_id}.{cfg.bq_dataset}.kc_banking_customers_pii",
        sensitivity="RESTRICTED_PII",
        tier="GOLD",
        is_certified=False,
        dq_passed=True,
    )
    print(
        f"[04.4][gate] kc_banking_customers_pii allowed={verdict.allowed} "
        f"stage={verdict.stage} bytes_billed={verdict.bytes_billed}"
    )

    bq_client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    sql_path = Path(__file__).resolve().parent / "demo.sql"
    sql_text = sql_path.read_text(encoding="utf-8")
    sql_text = sql_text.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
    job_cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    try:
        job = bq_client.query(sql_text, job_config=job_cfg)
        print(
            "[04.4][live] BigQuery dry-run succeeded "
            f"(estimated_bytes={job.total_bytes_processed or 0}, billed=0)."
        )
    except GoogleAPICallError as exc:
        print(
            "[04.4][live] BigQuery dry-run notice (example group emails require real Google Groups on apply): "
            f"{sanitize_text(str(exc), project_id=cfg.project_id)}"
        )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 04.4: Fine-Grained Access, Dynamic Masking, RLS & Sovereignty."
    )
    parser.add_argument("--print-plan", action="store_true", help="Print execution plan and exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate DataPolicy payloads and CMEK/VPC-SC sovereignty matrix offline.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        if args.print_plan:
            print("[04.4][plan]")
            for step in build_plan(cfg):
                print(f"  {step}")
        if args.dry_run:
            print(json.dumps(run_dry_run(cfg), indent=2))
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True, required_apis=REQUIRED_APIS)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
