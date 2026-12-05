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
"""Deterministic reverse-order resource teardown CLI for the BigQuery AI workshop.

Tears down ledger-tracked resources (Regional Model Armor templates, Cloud DLP v2
templates, BigQuery tables/views/models/indexes, and GCS objects/prefixes) via
``bq_ai_lab.teardown`` and emits both a sanitized JSON summary and an explicit
plain-text final line ``remaining_active: <N>``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

DEFAULT_PLACEHOLDER_PROJECT = "my-project-id"


def _disable_broken_cloudtop_mtls() -> None:
    if (
        not Path("/opt/google/endpoint-verification/bin/apihelper").exists()
        and os.environ.get("GOOGLE_API_USE_CLIENT_CERTIFICATE", "").lower() == "true"
    ):
        os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"


def _build_teardown_config(
    *,
    project: str | None,
    region: str | None,
    bq_location: str | None,
    owner_tag: str | None,
    dry_run: bool,
) -> Any:
    from bq_ai_lab.config import BqAiConfig, load_dotenv_file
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
        cfg = BqAiConfig(
            project_id=raw_proj,
            resource_region=(region or merged_env.get("GOOGLE_CLOUD_REGION") or "us-central1").strip(),
            bq_location=(bq_location or merged_env.get("BQ_LOCATION") or "US").strip(),
            bq_dataset=(merged_env.get("BQ_DATASET") or "bq_ai_workshop").strip(),
            bq_connection=(merged_env.get("BQ_CONNECTION") or "bq_ai_conn").strip(),
            gcs_bucket=(merged_env.get("GCS_BUCKET") or f"{raw_proj}-bq-ai-workshop").strip(),
            dlp_template_id=(merged_env.get("DLP_TEMPLATE_ID") or "bq-ai-workshop-dlp-deid").strip(),
            model_armor_template_id=(
                merged_env.get("MODEL_ARMOR_TEMPLATE_ID") or "bq-ai-workshop-ma-guard"
            ).strip(),
            owner_tag=owner_tag or "default",
        )

    return replace(
        cfg,
        resource_region=region.strip() if region else cfg.resource_region,
        bq_location=bq_location.strip() if bq_location else cfg.bq_location,
        owner_tag=owner_tag or cfg.owner_tag,
    )


def run_teardown(
    *,
    project: str | None = None,
    region: str | None = None,
    bq_location: str | None = None,
    owner_tag: str | None = None,
    teardown_all_owners: bool = False,
    dry_run: bool = False,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Run owner-scoped or full reverse-order ledger teardown."""
    _disable_broken_cloudtop_mtls()
    from bq_ai_lab.config import mask_identifier
    from bq_ai_lab.ledger import resolve_ledger_path
    from bq_ai_lab.teardown import teardown_all, teardown_owner

    cfg = _build_teardown_config(
        project=project,
        region=region,
        bq_location=bq_location,
        owner_tag=owner_tag,
        dry_run=dry_run,
    )
    resolved_ledger = resolve_ledger_path(ledger_path)

    if owner_tag and not teardown_all_owners:
        scope = "owner"
        report = teardown_owner(
            owner_tag,
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
        )
    else:
        scope = "all"
        report = teardown_all(
            cfg,
            dry_run=dry_run,
            ledger_path=resolved_ledger,
        )

    report_dict = asdict(report)
    return {
        "dry_run": dry_run,
        "scope": scope,
        "project_masked": mask_identifier(cfg.project_id),
        "owner_tag": report_dict.get("owner_tag", owner_tag or "all"),
        "deleted": report_dict.get("deleted", []),
        "failed": report_dict.get("failed", []),
        "remaining_active": int(report_dict.get("remaining_active", 0)),
        "ledger_path": resolved_ledger.name,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Teardown ledger-tracked BigQuery AI workshop resources in reverse order."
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
        "--owner",
        dest="owner_tag",
        type=str,
        default=None,
        help="Scope teardown to resources recorded under a specific ledger owner_tag.",
    )
    parser.add_argument(
        "--all",
        dest="teardown_all_owners",
        action="store_true",
        help="Teardown active ledger-tracked resources across all owners.",
    )
    parser.add_argument(
        "--region",
        type=str,
        default=None,
        help="Regional endpoint for DLP v2 and Regional Model Armor cleanup (default: us-central1).",
    )
    parser.add_argument(
        "--bq-location",
        type=str,
        default=None,
        help="BigQuery location (default: US).",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=None,
        help="Optional override path for the bq_ai_lab JSON resource ledger.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview ledger resources slated for teardown without mutating cloud state.",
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
        summary = run_teardown(
            project=args.project,
            region=args.region,
            bq_location=args.bq_location,
            owner_tag=args.owner_tag,
            teardown_all_owners=args.teardown_all_owners,
            dry_run=args.dry_run,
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
    print(f"remaining_active: {summary['remaining_active']}")
    return 1 if summary.get("failed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
