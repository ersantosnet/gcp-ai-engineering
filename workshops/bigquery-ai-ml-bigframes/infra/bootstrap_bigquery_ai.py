#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Idempotent workshop data, multimodal GCS, and Regional Model Armor bootstrap CLI.

Workflow:
1. Validate configuration & ADC preflight (skipped for cloud mutations in ``--dry-run``).
2. Deterministically generate compact multi-industry multimodal fixtures via
   ``data.multimodal_samples.generate_samples.generate_all_samples``.
3. Upload fixtures to ``gs://<bucket>/multimodal_samples/`` and record entries
   in ``bq_ai_lab.ledger``.
4. Render and execute ``data/seed_bigquery_tables.sql`` in BigQuery and record
   seeded tables/views in ``bq_ai_lab.ledger``.
5. Idempotently ensure the Regional Model Armor template (``bq-ai-workshop-ma-guard``)
   via ``modelarmor_v1.ModelArmorClient`` targeting the regional REP endpoint
   (``modelarmor.<region>.rep.googleapis.com``) without ever mutating project
   floor settings, and record it in ``bq_ai_lab.ledger``.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from data.multimodal_samples.generate_samples import (  # noqa: E402
    DEFAULT_OUTPUT_DIR,
    generate_all_samples,
)

DEFAULT_PLACEHOLDER_PROJECT = "my-project-id"
SEED_SQL_PATH = WORKSHOP_DIR / "data" / "seed_bigquery_tables.sql"

_CONTENT_TYPE_OVERRIDES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".wav": "audio/wav",
    ".csv": "text/csv",
    ".json": "application/json",
}

_DDL_OBJECT_RE = re.compile(
    r"^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?P<kind>TABLE|VIEW)\s+(?:IF\s+NOT\s+EXISTS\s+)?`?(?P<name>[A-Za-z0-9_.\-${}]+)`?",
    re.IGNORECASE,
)


def _disable_broken_cloudtop_mtls() -> None:
    if (
        not Path("/opt/google/endpoint-verification/bin/apihelper").exists()
        and os.environ.get("GOOGLE_API_USE_CLIENT_CERTIFICATE", "").lower() == "true"
    ):
        os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"


def _split_sql_statements(sql: str) -> list[str]:
    """Split a GoogleSQL script into executable statements outside quotes and comments."""
    stmts: list[str] = []
    buf: list[str] = []
    quote_mode: str | None = None
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if quote_mode is not None:
            if ch == "\\" and i + 1 < n:
                buf.append(sql[i : i + 2])
                i += 2
                continue
            if len(quote_mode) == 3:
                if sql.startswith(quote_mode, i):
                    buf.append(quote_mode)
                    quote_mode = None
                    i += 3
                    continue
            elif ch == quote_mode:
                buf.append(ch)
                quote_mode = None
                i += 1
                continue
            buf.append(ch)
            i += 1
            continue

        if ch == "-" and nxt == "-":
            while i < n and sql[i] not in ("\n", "\r"):
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i = i + 2 if i + 1 < n else n
            buf.append(" ")
            continue
        if sql.startswith("'''", i) or sql.startswith('"""', i):
            quote_mode = sql[i : i + 3]
            buf.append(quote_mode)
            i += 3
            continue
        if ch in ("'", '"', "`"):
            quote_mode = ch
            buf.append(ch)
            i += 1
            continue
        if ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                stmts.append(stmt)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


def _resolve_config(
    *,
    project: str | None,
    region: str | None,
    bq_location: str | None,
    dataset: str | None,
    bucket: str | None,
    owner_tag: str,
    dry_run: bool,
) -> Any:
    from bq_ai_lab.config import BqAiConfig, is_placeholder_project, load_dotenv_file
    from bq_ai_lab.preflight import verify_gcp_preflight

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    env_path = Path(dotenv_override) if dotenv_override else None
    dotenv_vals = load_dotenv_file(env_path=env_path)

    merged_env = dict(os.environ)
    if isinstance(dotenv_vals, dict):
        for k, v in dotenv_vals.items():
            if k not in merged_env or not merged_env[k].strip():
                merged_env[k] = str(v)

    if project:
        merged_env["GOOGLE_CLOUD_PROJECT"] = project.strip()
        merged_env["GCP_PROJECT_ID"] = project.strip()
    if region:
        merged_env["GOOGLE_CLOUD_REGION"] = region.strip()
    if bq_location:
        merged_env["BQ_LOCATION"] = bq_location.strip()
    if dataset:
        merged_env["BQ_DATASET"] = dataset.strip()
    if bucket:
        merged_env["GCS_BUCKET"] = bucket.strip()

    if not dry_run:
        cfg = verify_gcp_preflight(
            env_path=env_path,
            environ=merged_env,
            check_live_apis=False,
        )
    else:
        raw_proj = (
            project
            or merged_env.get("GOOGLE_CLOUD_PROJECT")
            or merged_env.get("GCP_PROJECT_ID")
            or DEFAULT_PLACEHOLDER_PROJECT
        ).strip()
        if not raw_proj:
            raw_proj = DEFAULT_PLACEHOLDER_PROJECT
        resolved_bucket = (
            bucket
            or merged_env.get("GCS_BUCKET")
            or (
                f"{DEFAULT_PLACEHOLDER_PROJECT}-bq-ai-workshop"
                if is_placeholder_project(raw_proj)
                else f"{raw_proj}-bq-ai-workshop"
            )
        ).strip()
        cfg = BqAiConfig(
            project_id=raw_proj,
            resource_region=(region or merged_env.get("GOOGLE_CLOUD_REGION") or "us-central1").strip(),
            bq_location=(bq_location or merged_env.get("BQ_LOCATION") or "US").strip(),
            bq_dataset=(dataset or merged_env.get("BQ_DATASET") or "bq_ai_workshop").strip(),
            bq_connection=(merged_env.get("BQ_CONNECTION") or "bq_ai_conn").strip(),
            gcs_bucket=resolved_bucket,
            dlp_template_id=(merged_env.get("DLP_TEMPLATE_ID") or "bq-ai-workshop-dlp-deid").strip(),
            model_armor_template_id=(
                merged_env.get("MODEL_ARMOR_TEMPLATE_ID") or "bq-ai-workshop-ma-guard"
            ).strip(),
            owner_tag=owner_tag,
        )

    resolved_bucket = cfg.gcs_bucket or f"{cfg.project_id}-bq-ai-workshop"
    return replace(
        cfg,
        resource_region=region.strip() if region else cfg.resource_region,
        bq_location=bq_location.strip() if bq_location else cfg.bq_location,
        bq_dataset=dataset.strip() if dataset else cfg.bq_dataset,
        gcs_bucket=bucket.strip() if bucket else resolved_bucket,
        owner_tag=owner_tag,
    )


def _upload_multimodal_fixtures(
    cfg: Any,
    output_dir: Path,
    manifest: dict[str, list[str]],
    *,
    dry_run: bool,
    ledger_path: Path | None,
) -> list[str]:
    from bq_ai_lab.ledger import record_resource

    bucket_name = cfg.gcs_bucket or f"{cfg.project_id}-bq-ai-workshop"
    planned_uris: list[str] = []
    rel_paths = [rel for group in ("pdfs", "images", "audio", "tabular") for rel in manifest.get(group, [])]
    for rel in rel_paths:
        blob_path = f"multimodal_samples/{rel}"
        planned_uris.append(f"gs://{bucket_name}/{blob_path}")

    if dry_run:
        return planned_uris

    from google.cloud import storage

    client = storage.Client(project=cfg.project_id)
    bucket_obj = client.bucket(bucket_name)
    for rel in rel_paths:
        local_path = output_dir / rel
        blob_path = f"multimodal_samples/{rel}"
        content_type = _CONTENT_TYPE_OVERRIDES.get(
            local_path.suffix.lower(),
            mimetypes.guess_type(local_path.name)[0] or "application/octet-stream",
        )
        blob = bucket_obj.blob(blob_path)
        blob.upload_from_filename(str(local_path), content_type=content_type)

    prefix_uri = f"gs://{bucket_name}/multimodal_samples/"
    record_resource(
        "gcs_prefix",
        prefix_uri,
        owner_tag=cfg.owner_tag,
        metadata={
            "project_id": cfg.project_id,
            "bucket": bucket_name,
            "object_count": len(rel_paths),
        },
        ledger_path=ledger_path,
    )
    return planned_uris


def _seed_bigquery_tables(
    cfg: Any,
    *,
    dry_run: bool,
    ledger_path: Path | None,
) -> dict[str, Any]:
    from bq_ai_lab.config import DEFAULT_MAX_BYTES_BILLED
    from bq_ai_lab.ledger import record_resource
    from bq_ai_lab.sql_runner import render_sql_template

    raw_sql = SEED_SQL_PATH.read_text(encoding="utf-8")
    rendered_sql = render_sql_template(raw_sql, cfg)
    statements = _split_sql_statements(rendered_sql)

    planned_objects: list[dict[str, str]] = []
    for stmt in statements:
        m = _DDL_OBJECT_RE.match(stmt)
        if m:
            kind = "bq_view" if m.group("kind").upper() == "VIEW" else "bq_table"
            planned_objects.append({"kind": kind, "resource_id": m.group("name").strip("`")})

    if dry_run:
        return {
            "statement_count": len(statements),
            "planned_objects": planned_objects,
            "executed": False,
        }

    from google.cloud import bigquery

    client = bigquery.Client(project=cfg.project_id)
    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=max(cfg.max_bytes_billed, DEFAULT_MAX_BYTES_BILLED),
        use_query_cache=False,
    )
    for stmt in statements:
        job = client.query(stmt, job_config=job_config, location=cfg.bq_location)
        job.result()

    for item in planned_objects:
        record_resource(
            item["kind"],
            item["resource_id"],
            owner_tag=cfg.owner_tag,
            metadata={
                "project_id": cfg.project_id,
                "dataset": cfg.bq_dataset,
                "location": cfg.bq_location,
            },
            ledger_path=ledger_path,
        )

    return {
        "statement_count": len(statements),
        "created_objects": planned_objects,
        "executed": True,
    }


def _ensure_regional_model_armor_template(
    cfg: Any,
    *,
    dry_run: bool,
    ledger_path: Path | None,
) -> dict[str, Any]:
    """Idempotently ensure the Regional Model Armor template without touching project floor settings."""
    from bq_ai_lab.ledger import record_resource

    region = cfg.resource_region
    template_id = cfg.model_armor_template_id
    endpoint = f"modelarmor.{region}.rep.googleapis.com"
    parent = f"projects/{cfg.project_id}/locations/{region}"
    template_name = f"{parent}/templates/{template_id}"

    if dry_run:
        return {
            "endpoint": endpoint,
            "template_name": template_name,
            "status": "planned",
            "floor_settings_mutated": False,
        }

    from bq_ai_lab.config import is_placeholder_project
    from google.api_core.client_options import ClientOptions
    from google.api_core.exceptions import AlreadyExists, NotFound
    from google.cloud import modelarmor_v1

    quota_project = None if is_placeholder_project(cfg.project_id) else cfg.project_id
    client = modelarmor_v1.ModelArmorClient(
        client_options=ClientOptions(
            api_endpoint=endpoint,
            quota_project_id=quota_project,
        )
    )
    created = False
    try:
        client.get_template(request={"name": template_name})
    except NotFound:
        template = modelarmor_v1.Template(
            filter_config=modelarmor_v1.FilterConfig(
                pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                    filter_enforcement=(
                        modelarmor_v1.PiAndJailbreakFilterSettings.PiAndJailbreakFilterEnforcement.ENABLED
                    ),
                    confidence_level=modelarmor_v1.DetectionConfidenceLevel.LOW_AND_ABOVE,
                ),
                malicious_uri_filter_settings=modelarmor_v1.MaliciousUriFilterSettings(
                    filter_enforcement=(
                        modelarmor_v1.MaliciousUriFilterSettings.MaliciousUriFilterEnforcement.ENABLED
                    ),
                ),
                rai_settings=modelarmor_v1.RaiFilterSettings(
                    rai_filters=[
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.HATE_SPEECH,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.DANGEROUS,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.HARASSMENT,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                        modelarmor_v1.RaiFilterSettings.RaiFilter(
                            filter_type=modelarmor_v1.RaiFilterType.SEXUALLY_EXPLICIT,
                            confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                        ),
                    ]
                ),
            ),
        )
        try:
            client.create_template(
                parent=parent,
                template_id=template_id,
                template=template,
            )
            created = True
        except AlreadyExists:
            created = False

    record_resource(
        "model_armor_template",
        template_name,
        owner_tag=cfg.owner_tag,
        metadata={
            "project_id": cfg.project_id,
            "region": region,
            "template_id": template_id,
            "endpoint": endpoint,
        },
        ledger_path=ledger_path,
    )
    return {
        "endpoint": endpoint,
        "template_name": template_name,
        "status": "created" if created else "existing",
        "floor_settings_mutated": False,
    }


def run_bootstrap(
    *,
    project: str | None = None,
    region: str | None = None,
    bq_location: str | None = None,
    dataset: str | None = None,
    bucket: str | None = None,
    owner_tag: str = "bootstrap",
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    dry_run: bool = False,
    skip_gcs: bool = False,
    skip_sql: bool = False,
    skip_model_armor: bool = False,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Execute the complete workshop bootstrap pipeline (or dry-run plan)."""
    _disable_broken_cloudtop_mtls()
    from bq_ai_lab.config import mask_identifier
    from bq_ai_lab.ledger import resolve_ledger_path

    cfg = _resolve_config(
        project=project,
        region=region,
        bq_location=bq_location,
        dataset=dataset,
        bucket=bucket,
        owner_tag=owner_tag,
        dry_run=dry_run,
    )
    resolved_ledger = resolve_ledger_path(ledger_path)

    fixtures = generate_all_samples(output_dir, dry_run=dry_run)
    gcs_uris: list[str] = []
    if not skip_gcs:
        gcs_uris = _upload_multimodal_fixtures(
            cfg,
            output_dir,
            fixtures,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
        )

    sql_summary: dict[str, Any] = {"skipped": True}
    if not skip_sql:
        sql_summary = _seed_bigquery_tables(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
        )

    ma_summary: dict[str, Any] = {"skipped": True, "floor_settings_mutated": False}
    if not skip_model_armor:
        ma_summary = _ensure_regional_model_armor_template(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
        )

    return {
        "dry_run": dry_run,
        "project_masked": mask_identifier(cfg.project_id),
        "owner_tag": cfg.owner_tag,
        "bq_location": cfg.bq_location,
        "bq_dataset": cfg.bq_dataset,
        "resource_region": cfg.resource_region,
        "fixtures_count": sum(len(v) for v in fixtures.values()),
        "fixtures": fixtures,
        "gcs_uris_count": len(gcs_uris),
        "sql_seed": sql_summary,
        "model_armor": ma_summary,
        "ledger_path": resolved_ledger.name,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bootstrap multimodal fixtures, BigQuery tables, and Regional Model Armor template."
    )
    parser.add_argument(
        "--project",
        "--project-id",
        dest="project",
        type=str,
        default=None,
        help="Target Google Cloud project ID (overrides GOOGLE_CLOUD_PROJECT).",
    )
    parser.add_argument(
        "--owner-tag",
        type=str,
        default="bootstrap",
        help="Ledger owner tag assigned to created resources (default: bootstrap).",
    )
    parser.add_argument(
        "--region",
        type=str,
        default=None,
        help="Regional endpoint for GCS, DLP v2, and Regional Model Armor (default: us-central1).",
    )
    parser.add_argument(
        "--bq-location",
        type=str,
        default=None,
        help="BigQuery dataset location (default: US).",
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default=None,
        help="BigQuery dataset ID (default: bq_ai_workshop).",
    )
    parser.add_argument(
        "--bucket",
        type=str,
        default=None,
        help="GCS bucket name for multimodal samples (default: <project>-bq-ai-workshop).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Local staging directory for generated multimodal fixtures.",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=None,
        help="Optional override path for the bq_ai_lab JSON resource ledger.",
    )
    parser.add_argument(
        "--skip-gcs",
        action="store_true",
        help="Skip uploading generated multimodal fixtures to Cloud Storage.",
    )
    parser.add_argument(
        "--skip-sql",
        action="store_true",
        help="Skip executing data/seed_bigquery_tables.sql.",
    )
    parser.add_argument(
        "--skip-model-armor",
        action="store_true",
        help="Skip ensuring the Regional Model Armor template.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview planned fixtures, GCS uploads, SQL seed objects, and Model Armor template without mutating cloud state.",
    )
    args = parser.parse_args(argv)

    from bq_ai_lab.config import load_dotenv_file
    from bq_ai_lab.preflight import BqAiPreflightError
    from bq_ai_lab.sanitizer import sanitize_text

    dotenv_override = os.environ.get("DOTENV_PATH", "").strip()
    dotenv_vals = load_dotenv_file(env_path=Path(dotenv_override) if dotenv_override else None)
    dotenv_proj = dotenv_vals.get("GOOGLE_CLOUD_PROJECT") if isinstance(dotenv_vals, dict) else None
    effective_project_id = (
        args.project
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("GCP_PROJECT_ID")
        or dotenv_proj
        or None
    )

    try:
        summary = run_bootstrap(
            project=args.project,
            region=args.region,
            bq_location=args.bq_location,
            dataset=args.dataset,
            bucket=args.bucket,
            owner_tag=args.owner_tag,
            output_dir=args.output_dir,
            dry_run=args.dry_run,
            skip_gcs=args.skip_gcs,
            skip_sql=args.skip_sql,
            skip_model_armor=args.skip_model_armor,
            ledger_path=args.ledger_path,
        )
    except BqAiPreflightError as exc:
        print(
            sanitize_text(f"PREFLIGHT ERROR: {exc}", project_id=effective_project_id),
            file=sys.stderr,
        )
        if getattr(exc, "hint", ""):
            print(f"Hint: {exc.hint}", file=sys.stderr)
        return int(getattr(exc, "exit_code", 2))

    raw_json = json.dumps(summary, indent=2)
    print(sanitize_text(raw_json, project_id=effective_project_id))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
