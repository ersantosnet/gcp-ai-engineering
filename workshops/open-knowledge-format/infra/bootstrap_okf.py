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
"""Idempotent live bootstrap: Acme Retail BigQuery tables, staged OKF bundle & Regional Model Armor SDK."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.config import OkfConfig, load_config  # noqa: E402
from okf_lab.ledger import record_resource  # noqa: E402
from okf_lab.preflight import verify_gcp_preflight  # noqa: E402

OWNER_TAG = "infra_bootstrap"
MODEL_ARMOR_TEMPLATE_ID = "okf-workshop-ma-guard"
ACME_BUNDLE_DIR = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"

SYNTHETIC_ACME_TABLE_SCHEMAS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "orders": (
        ("order_id", "STRING", "REQUIRED"),
        ("customer_id", "STRING", "REQUIRED"),
        ("order_date", "DATE", "REQUIRED"),
        ("order_status", "STRING", "REQUIRED"),
        ("channel", "STRING", "REQUIRED"),
        ("region", "STRING", "REQUIRED"),
        ("gross_amount", "NUMERIC", "REQUIRED"),
        ("discount_amount", "NUMERIC", "REQUIRED"),
        ("tax_amount", "NUMERIC", "REQUIRED"),
        ("net_revenue", "NUMERIC", "REQUIRED"),
        ("currency_code", "STRING", "REQUIRED"),
    ),
}

SYNTHETIC_ACME_TABLES: dict[str, list[dict[str, Any]]] = {
    "orders": [
        {
            "order_id": "ORD-2026-0001",
            "customer_id": "CUST-1001",
            "order_date": "2026-01-15",
            "order_status": "COMPLETED",
            "channel": "web",
            "region": "US-EAST",
            "gross_amount": 680000.0,
            "discount_amount": 30000.0,
            "tax_amount": 52000.0,
            "net_revenue": 650000.0,
            "currency_code": "USD",
        },
        {
            "order_id": "ORD-2026-0002",
            "customer_id": "CUST-1002",
            "order_date": "2026-02-20",
            "order_status": "COMPLETED",
            "channel": "mobile",
            "region": "US-WEST",
            "gross_amount": 620000.0,
            "discount_amount": 20000.0,
            "tax_amount": 48000.0,
            "net_revenue": 600000.0,
            "currency_code": "USD",
        },
        {
            "order_id": "ORD-2026-0003",
            "customer_id": "CUST-1003",
            "order_date": "2026-03-05",
            "order_status": "CANCELLED",
            "channel": "store",
            "region": "EU-CENTRAL",
            "gross_amount": 15000.0,
            "discount_amount": 0.0,
            "tax_amount": 1200.0,
            "net_revenue": 15000.0,
            "currency_code": "USD",
        },
    ],
    "products": [
        {"product_id": "SKU-A100", "product_name": "Cloud Workstation Kit", "cost": 270.0},
        {"product_id": "SKU-B200", "product_name": "Edge Sensor Bundle", "cost": 270.0},
    ],
    "order_lines": [
        {"order_id": "ORD-2026-0001", "product_id": "SKU-A100", "quantity": 1000},
        {"order_id": "ORD-2026-0002", "product_id": "SKU-B200", "quantity": 1000},
    ],
    "fulfillment_costs": [
        {"order_id": "ORD-2026-0001", "allocated_cost": 38500.0},
        {"order_id": "ORD-2026-0002", "allocated_cost": 34000.0},
    ],
    "shipping_costs": [
        {"order_id": "ORD-2026-0001", "shipping_cost": 25000.0},
        {"order_id": "ORD-2026-0002", "shipping_cost": 23000.0},
    ],
    "payment_fees": [
        {"order_id": "ORD-2026-0001", "fee_amount": 16250.0},
        {"order_id": "ORD-2026-0002", "fee_amount": 15000.0},
    ],
}


def ensure_regional_model_armor_template(cfg: OkfConfig) -> str:
    """Idempotently provision Regional Model Armor template via Python SDK (never Terraform)."""
    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import AlreadyExists
    from google.cloud import modelarmor_v1

    endpoint = f"modelarmor.{cfg.resource_region}.rep.googleapis.com"
    client = modelarmor_v1.ModelArmorClient(
        client_options=ClientOptions(
            api_endpoint=endpoint,
            quota_project_id=cfg.project_id,
        )
    )
    parent = f"projects/{cfg.project_id}/locations/{cfg.resource_region}"
    template_id = cfg.model_armor_template_id or MODEL_ARMOR_TEMPLATE_ID
    full_name = f"{parent}/templates/{template_id}"
    template = modelarmor_v1.Template(
        filter_config=modelarmor_v1.FilterConfig(
            pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                filter_enforcement=modelarmor_v1.PiAndJailbreakFilterSettings.PiAndJailbreakFilterEnforcement.ENABLED,
                confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
            ),
            malicious_uri_filter_settings=modelarmor_v1.MaliciousUriFilterSettings(
                filter_enforcement=modelarmor_v1.MaliciousUriFilterSettings.MaliciousUriFilterEnforcement.ENABLED,
            ),
        )
    )
    try:
        created = client.create_template(
            request=modelarmor_v1.CreateTemplateRequest(
                parent=parent,
                template_id=template_id,
                template=template,
            )
        )
        full_name = created.name
        print(
            f"[bootstrap] Created Regional Model Armor template: {template_id} ({cfg.resource_region})"
        )
    except AlreadyExists:
        print(f"[bootstrap] Regional Model Armor template already exists: {template_id}")
    record_resource("model_armor_template", full_name, owner_tag=OWNER_TAG)
    return full_name


def seed_acme_bigquery_tables(cfg: OkfConfig) -> list[str]:
    """Load synthetic Acme Retail 4-component COGS tables into BigQuery (`okf_workshop`)."""
    from google.cloud import bigquery

    client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    seeded: list[str] = []
    for table_name, rows in SYNTHETIC_ACME_TABLES.items():
        fqn = f"{cfg.project_id}.{cfg.bq_dataset}.{table_name}"
        schema_spec = SYNTHETIC_ACME_TABLE_SCHEMAS.get(table_name)
        if schema_spec is not None:
            job_config = bigquery.LoadJobConfig(
                schema=[
                    bigquery.SchemaField(col, col_type, mode=mode)
                    for col, col_type, mode in schema_spec
                ],
                write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            )
        else:
            job_config = bigquery.LoadJobConfig(
                autodetect=True,
                write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            )
        load_job = client.load_table_from_json(rows, fqn, job_config=job_config)
        load_job.result(timeout=120)
        record_resource("bq_table", fqn, owner_tag=OWNER_TAG)
        seeded.append(fqn)
    print(
        f"[bootstrap] Seeded {len(seeded)} synthetic Acme Retail tables in "
        f"{cfg.masked_project_id}.{cfg.bq_dataset}"
    )
    return seeded


def stage_okf_bundle_to_gcs(cfg: OkfConfig) -> list[str]:
    """Upload synthetic `acme_retail_v03` bundle files to GCS `staging/acme_retail_v03/`."""
    from google.cloud import storage

    client = storage.Client(project=cfg.project_id)
    bucket = client.bucket(cfg.effective_bucket)
    uris: list[str] = []
    if not ACME_BUNDLE_DIR.is_dir():
        return uris
    for path in sorted(ACME_BUNDLE_DIR.rglob("*")):
        if not path.is_file():
            continue
        rel_path = path.relative_to(ACME_BUNDLE_DIR)
        if any(part.startswith(".") for part in rel_path.parts):
            continue
        rel = rel_path.as_posix()
        blob_name = f"staging/acme_retail_v03/{rel}"
        bucket.blob(blob_name).upload_from_filename(str(path))
        uri = f"gs://{cfg.effective_bucket}/{blob_name}"
        record_resource("gcs_object", uri, owner_tag=OWNER_TAG)
        uris.append(uri)
    print(
        f"[bootstrap] Staged {len(uris)} OKF v0.3 files to gs://<bucket>/staging/acme_retail_v03/"
    )
    return uris


def build_plan(cfg: OkfConfig) -> list[str]:
    """Return deterministic numbered bootstrap steps without invoking cloud APIs."""
    masked_proj = cfg.masked_project_id or "<unset-project>"
    ma_tpl = cfg.model_armor_template_id or MODEL_ARMOR_TEMPLATE_ID
    table_list = ", ".join(SYNTHETIC_ACME_TABLES.keys())
    return [
        (
            f"1. Seed synthetic Acme Retail BigQuery tables ({table_list}) into "
            f"`{masked_proj}.{cfg.bq_dataset}` ({cfg.bq_location}, 7-day TTL) and record in ledger"
        ),
        (
            "2. Stage `data/bundles/acme_retail_v03/` OKF v0.3 files to GCS prefix "
            "`staging/acme_retail_v03/` (14-day lifecycle) and record in ledger"
        ),
        (
            f"3. Provision Regional Model Armor template `{ma_tpl}` in `{cfg.resource_region}` "
            f"via Python SDK (`modelarmor.{cfg.resource_region}.rep.googleapis.com`, running "
            f"strictly after Cloud DLP v2 `{cfg.dlp_template_id}`) and record in ledger"
        ),
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bootstrap Open Knowledge Format (OKF v0.3) workshop cloud resources."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned bootstrap actions without invoking GCP APIs (works when GOOGLE_CLOUD_PROJECT is unset).",
    )
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Alias for printing the deterministic bootstrap plan offline without calling GCP APIs.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.dry_run or args.print_plan:
        cfg = load_config()
        proj_label = cfg.masked_project_id or "<unset>"
        print(
            f"[bootstrap][dry-run] project={proj_label} region={cfg.resource_region} "
            f"dataset={cfg.bq_dataset} entry_group={cfg.entry_group_id} aspect_type={cfg.aspect_type_id}"
        )
        for step in build_plan(cfg):
            print(f"  {step}")
        return 0

    cfg = verify_gcp_preflight(check_live_apis=True)
    seed_acme_bigquery_tables(cfg)
    stage_okf_bundle_to_gcs(cfg)
    ensure_regional_model_armor_template(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
