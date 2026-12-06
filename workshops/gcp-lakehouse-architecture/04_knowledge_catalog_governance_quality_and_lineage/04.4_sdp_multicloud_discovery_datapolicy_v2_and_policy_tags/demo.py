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
"""Lesson 04.4 [LIVE-CORE, Break-It #8]: SDP Multi-Cloud, DataPolicy v2 & Policy Tags."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402
from lakehouse_lab.medallion_model import bigquery_join_billing_floor  # noqa: E402
from lakehouse_lab.safety import (  # noqa: E402
    MODEL_ARMOR_REP_ENDPOINT_TEMPLATE,
    screen_text_dlp_then_model_armor,
)

EXEC_TAG = "LIVE-CORE"
LESSON_DIR = Path(__file__).resolve().parent
SDP_S3_MAX_SAMPLE_GB: float = 30.0
MAX_DATA_POLICIES_PER_POLICY_TAG: int = 9


def build_sdp_multicloud_discovery_targets(cfg: LakehouseConfig) -> list[dict[str, Any]]:
    """Return SDP continuous discovery target blueprints (BQ/BigLake, GCS, Vertex AI, S3)."""
    return [
        {
            "target": "bigquery_and_biglake",
            "location": cfg.bq_location,
            "actions": [
                "publish_to_dataplex_catalog",
                "publish_to_scc",
                "tag_resources_for_conditional_iam",
                "export_profiles_to_bigquery",
            ],
        },
        {
            "target": "cloud_storage",
            "bucket": f"gs://{cfg.gcs_bucket}",
            "sccFindings": ["SENSITIVE_DATA_CMEK_DISABLED", "PUBLIC_BUCKET_EXPOSURE"],
        },
        {
            "target": "vertex_ai_datasets_and_tuning",
            "location": cfg.region,
            "backingStores": ["cloud_storage", "bigquery"],
        },
        {
            "target": "amazon_s3",
            "requiresTier": "Security Command Center Enterprise",
            "maxHeuristicSampleGbPerBucket": SDP_S3_MAX_SAMPLE_GB,
        },
    ]


def build_data_policy_v2_spec(
    cfg: LakehouseConfig,
    *,
    policy_id: str = "mask_customer_email_v2",
    policy_tag_id: str = "pii_email",
    taxonomy_id: str = "lakehouse_pii_taxonomy",
) -> dict[str, Any]:
    """Build a BigQuery Data Policy API v2 dynamic masking specification with inline grantees."""
    return {
        "name": f"projects/{cfg.project_id}/locations/{cfg.bq_location}/dataPolicies/{policy_id}",
        "dataPolicyType": "DATA_MASKING_POLICY",
        "policyTag": (
            f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
            f"/taxonomies/{taxonomy_id}/policyTags/{policy_tag_id}"
        ),
        "dataMaskingPolicy": {"predefinedExpression": "EMAIL_MASK"},
        "grantees": ["group:support-analysts@example.com"],
        "supportedPredefinedRules": [
            "SHA256",
            "ALWAYS_NULL",
            "DEFAULT_MASKING_VALUE",
            "FIRST_FOUR_CHARACTERS",
            "LAST_FOUR_CHARACTERS",
            "EMAIL_MASK",
            "DATE_YEAR_MASK",
            "RANDOM_HASH",
        ],
        "maxPoliciesPerTag": MAX_DATA_POLICIES_PER_POLICY_TAG,
        "computeDelegation": {
            "engine": "Managed Service for Apache Spark",
            "connector": ".format('bigquery') via BigQuery Storage Read API",
            "directGcsObjectViewerGranted": False,
        },
    }


def build_taxonomy_import_rest_request(
    cfg: LakehouseConfig,
    *,
    target_location: str = "us-east4",
    source_taxonomy_name: str = "lakehouse_pii_taxonomy",
) -> dict[str, Any]:
    """Build Data Catalog `taxonomies:import` REST request replicating definitions across regions."""
    parent = f"projects/{cfg.project_id}/locations/{target_location}"
    return {
        "method": "POST",
        "url": f"https://datacatalog.googleapis.com/v1/{parent}/taxonomies:import",
        "headers": {
            "x-goog-user-project": cfg.project_id,
            "Content-Type": "application/json",
        },
        "requiredRole": "roles/datacatalog.categoryAdmin",
        "body": {
            "crossRegionalSource": {
                "taxonomy": (
                    f"projects/{cfg.project_id}/locations/{cfg.bq_location}"
                    f"/taxonomies/{source_taxonomy_name}"
                )
            }
        },
        "preservesTagIds": True,
        "syncsIamBindings": False,
        "syncsColumnAttachments": False,
    }


def detect_policy_tag_iam_gap(
    source_bindings: Mapping[str, Sequence[str]],
    target_bindings: Mapping[str, Sequence[str]],
) -> dict[str, list[str]]:
    """Detect Break-It #8: tag IDs copied via `taxonomies:import` lacking target IAM bindings."""
    missing: dict[str, list[str]] = {}
    for tag_id, src_members in source_bindings.items():
        tgt_set = set(target_bindings.get(tag_id, ()))
        diff = sorted(set(src_members) - tgt_set)
        if diff:
            missing[tag_id] = diff
    return missing


def s3_sampling_coverage_and_detection(
    bucket_gb: float,
    *,
    pii_object_fraction: float,
    sampled_objects: int,
) -> dict[str, float]:
    """Compute S3 30 GB heuristic sampling coverage and `1 - (1 - p)^n` detection probability."""
    if bucket_gb <= 0 or not (0.0 <= pii_object_fraction <= 1.0) or sampled_objects < 0:
        raise ValueError("Invalid S3 sampling inputs.")
    coverage = min(1.0, SDP_S3_MAX_SAMPLE_GB / bucket_gb)
    p_detect = 1.0 - (1.0 - pii_object_fraction) ** sampled_objects
    return {
        "coverage_fraction": round(coverage, 4),
        "detection_probability": round(p_detect, 4),
    }


def _run_live(cfg: LakehouseConfig) -> int:
    """Run live Cloud DLP v2 strictly before Regional Model Armor on synthetic sample text."""
    synthetic_sample = (
        "SYNTHETIC_DEMO_ONLY: Notify customer.00001@acme.example.com regarding order ORD-000001."
    )
    verdict = screen_text_dlp_then_model_armor(synthetic_sample, cfg, direction="prompt")
    print(
        f"[SAFETY GATE OK] allowed={verdict.allowed} · stage={verdict.stage} · "
        f"dlp_findings={verdict.dlp_findings_count} · "
        f"model_armor={verdict.model_armor_verdict} · "
        f"endpoint={MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.region)} "
        "(project floor settings untouched)"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    cfg = LakehouseConfig.from_env()
    targets = build_sdp_multicloud_discovery_targets(cfg)
    dp_spec = build_data_policy_v2_spec(cfg)
    import_req = build_taxonomy_import_rest_request(cfg, target_location="us-east4")
    s3_stats = s3_sampling_coverage_and_detection(
        500.0,
        pii_object_fraction=0.01,
        sampled_objects=300,
    )
    iam_gap = detect_policy_tag_iam_gap(
        {"pii_email": ["group:finance-readers@example.com", "group:support-analysts@example.com"]},
        {"pii_email": []},
    )
    floor = bigquery_join_billing_floor(table_actual_bytes=[2_048])
    ma_endpoint = MODEL_ARMOR_REP_ENDPOINT_TEMPLATE.format(region=cfg.region)

    steps = [
        (
            "SDP Multi-Cloud & AI Discovery",
            f"{len(targets)} targets (BQ/BigLake, GCS, Vertex AI, S3 <=30 GB); "
            f"500 GB S3 coverage={s3_stats['coverage_fraction']}, "
            f"P(detect)={s3_stats['detection_probability']}",
        ),
        (
            "DataPolicy v2 & Deterministic Crypto",
            f"{dp_spec['dataMaskingPolicy']['predefinedExpression']} + DLP_DETERMINISTIC_ENCRYPT "
            f"(max {dp_spec['maxPoliciesPerTag']} policies/tag)",
        ),
        (
            "Spark Compute Delegation",
            f"{dp_spec['computeDelegation']['connector']} (direct GCS Viewer=False)",
        ),
        (
            "Break-It #8 (Cross-Region Policy Tag Replication)",
            f"POST {import_req['url']} -> preservesTagIds=True, syncsIamBindings=False; "
            f"detected missing IAM principals={len(iam_gap['pii_email'])}",
        ),
        (
            "DLP-Before-Model-Armor Preview",
            f"Cloud DLP v2 -> {ma_endpoint} (template={cfg.model_armor_template_id}; "
            f"zero floor-setting edits; 1-table floor={floor['billed_bytes']:,}B)",
        ),
    ]
    return run_lesson_cli(
        lesson_id="04.4",
        title="SDP Multi-Cloud Discovery, DataPolicy v2, Policy Tags & Break-It #8",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        live_runner=_run_live,
        sql_path=LESSON_DIR / "demo.sql",
    )


if __name__ == "__main__":
    raise SystemExit(main())
