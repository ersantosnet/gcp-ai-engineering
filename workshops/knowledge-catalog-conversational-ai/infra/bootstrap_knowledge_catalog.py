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
"""Idempotent live bootstrap: 4-vertical BigQuery mesh, GCS SOPs, ObjectTable & Model Armor SDK."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.config import KcAiConfig  # noqa: E402
from kc_ai_lab.datasets import generate_knowledge_signals  # noqa: E402
from kc_ai_lab.ledger import record_resource  # noqa: E402
from kc_ai_lab.preflight import verify_gcp_preflight  # noqa: E402

OWNER_TAG = "infra_bootstrap"
MODEL_ARMOR_TEMPLATE_ID = "kc-ai-workshop-ma-guard"


def ensure_regional_model_armor_template(cfg: KcAiConfig) -> str:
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
        print(f"[bootstrap] Created Regional Model Armor template: {template_id} ({cfg.resource_region})")
    except AlreadyExists:
        print(f"[bootstrap] Regional Model Armor template already exists: {template_id}")
    record_resource("model_armor_template", full_name, owner_tag=OWNER_TAG)
    return full_name


def seed_bigquery_mesh(cfg: KcAiConfig) -> None:
    """Execute `data/seed_kc_mesh.sql` against the caller's project (`kc_ai_workshop`)."""
    from google.cloud import bigquery

    sql_path = WORKSHOP_ROOT / "data" / "seed_kc_mesh.sql"
    sql_text = sql_path.read_text(encoding="utf-8")
    sql_text = sql_text.replace("`kc_ai_workshop`", f"`{cfg.project_id}.{cfg.bq_dataset}`")
    sql_text = sql_text.replace("`kc_ai_workshop.", f"`{cfg.project_id}.{cfg.bq_dataset}.")
    client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    job = client.query(sql_text)
    job.result(timeout=180)
    print(f"[bootstrap] Seeded 4-vertical BigQuery mesh in {cfg.masked_project_id}.{cfg.bq_dataset}")


def upload_knowledge_signals(cfg: KcAiConfig) -> list[str]:
    """Generate synthetic SOP PDF/Markdown files and upload them to GCS `knowledge_signals/`."""
    from google.cloud import storage

    files = generate_knowledge_signals()
    client = storage.Client(project=cfg.project_id)
    bucket = client.bucket(cfg.effective_bucket)
    uris: list[str] = []
    for path in files:
        blob_name = f"knowledge_signals/{path.name}"
        bucket.blob(blob_name).upload_from_filename(str(path))
        uri = f"gs://{cfg.effective_bucket}/{blob_name}"
        record_resource("gcs_object", uri, owner_tag=OWNER_TAG)
        uris.append(uri)
    print(f"[bootstrap] Uploaded {len(uris)} synthetic SOP files to gs://<bucket>/knowledge_signals/")
    return uris


def create_object_table(cfg: KcAiConfig) -> None:
    """Create BigLake Object Table `obj_governance_sops` over uploaded GCS knowledge signals."""
    from google.cloud import bigquery

    fqn = f"{cfg.project_id}.{cfg.bq_dataset}.obj_governance_sops"
    ddl = (
        f"CREATE OR REPLACE EXTERNAL TABLE `{fqn}` "
        f"WITH CONNECTION `{cfg.connection_fqn}` "
        f"OPTIONS (object_metadata = 'SIMPLE', "
        f"uris = ['gs://{cfg.effective_bucket}/knowledge_signals/*']);"
    )
    client = bigquery.Client(project=cfg.project_id, location=cfg.bq_location)
    client.query(ddl).result(timeout=120)
    record_resource("bq_table", fqn, owner_tag=OWNER_TAG)
    print(f"[bootstrap] Created BigLake Object Table: {cfg.bq_dataset}.obj_governance_sops")


def build_plan(cfg: KcAiConfig) -> list[str]:
    """Return human-readable bootstrap execution steps without calling cloud APIs."""
    return [
        f"1. Seed 4-vertical BigQuery dataset `{cfg.masked_project_id}.{cfg.bq_dataset}` (7-day TTL) from data/seed_kc_mesh.sql",
        "2. Generate synthetic Markdown + PDF SOPs and upload to GCS prefix `knowledge_signals/`",
        f"3. Create BigLake Object Table `{cfg.bq_dataset}.obj_governance_sops` via connection `{cfg.bq_connection}`",
        f"4. Provision Regional Model Armor template `{cfg.model_armor_template_id}` in `{cfg.resource_region}` via Python SDK (modelarmor.{cfg.resource_region}.rep.googleapis.com) and record in ledger",
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bootstrap Knowledge Catalog workshop resources.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate configuration and print planned actions without invoking GCP APIs.",
    )
    parser.add_argument(
        "--skip-object-table",
        action="store_true",
        help="Skip GCS upload and BigLake Object Table creation.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    cfg = verify_gcp_preflight(check_live_apis=not args.dry_run)
    if args.dry_run:
        print(f"[bootstrap][dry-run] project={cfg.masked_project_id} region={cfg.resource_region}")
        for step in build_plan(cfg):
            print(f"  {step}")
        return 0

    seed_bigquery_mesh(cfg)
    if not args.skip_object_table:
        upload_knowledge_signals(cfg)
        create_object_table(cfg)
    ensure_regional_model_armor_template(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
