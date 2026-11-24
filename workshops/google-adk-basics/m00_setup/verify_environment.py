#!/usr/bin/env python3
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
"""Step-0 environment and Google Cloud verification for workshops/google-adk-basics/."""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from adk_lab.config import AdkLabConfig
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from adk_lab.sanitizer import sanitize_text
from adk_lab.usage import check_pricing_staleness, load_pricing

SETUP_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = SETUP_DIR.parent
DATA_DIR = WORKSHOP_DIR / "data"
MANIFEST_PATH = DATA_DIR / "adk_docs_urls.json"
POLICIES_DIR = DATA_DIR / "thelook_policies"
BOOTSTRAP_SCRIPT = WORKSHOP_DIR / "infra" / "bootstrap.py"
THELOOK_ORDERS_TABLE = "bigquery-public-data.thelook_ecommerce.orders"

REQUIRED_LIVE_APIS: tuple[str, ...] = (
    "aiplatform.googleapis.com",
    "bigquery.googleapis.com",
    "storage.googleapis.com",
    "serviceusage.googleapis.com",
    "firestore.googleapis.com",
)


def _check_local_runtime(prefix: str) -> list[str]:
    """Verify Python >= 3.12, pinned ADK 2.15.x, required SDKs, and workshop data assets."""
    errors: list[str] = []

    if sys.version_info < (3, 12):
        errors.append(
            f"Python 3.12+ is required, found {sys.version_info.major}.{sys.version_info.minor}."
        )
    else:
        print(f"{prefix} Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} OK")

    for module_name, dist_name in (
        ("google.adk", "google-adk"),
        ("adk_lab", "adk-lab"),
        ("google.cloud.bigquery", "google-cloud-bigquery"),
        ("google.cloud.firestore", "google-cloud-firestore"),
    ):
        try:
            importlib.import_module(module_name)
            version = importlib.metadata.version(dist_name)
        except (ImportError, importlib.metadata.PackageNotFoundError) as exc:
            errors.append(f"Missing required package `{dist_name}` ({module_name}): {exc}")
            continue

        if dist_name == "google-adk" and not version.startswith("2.15."):
            errors.append(f"Expected google-adk 2.15.x, found {version}.")
        else:
            print(f"{prefix} {dist_name}=={version} OK")

    if not MANIFEST_PATH.is_file():
        errors.append(f"Missing documentation manifest: {MANIFEST_PATH}")
    else:
        payload = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        urls = payload.get("urls", [])
        if not isinstance(urls, list) or not urls:
            errors.append(f"Invalid or empty URL list in {MANIFEST_PATH}")
        else:
            print(f"{prefix} Documentation manifest OK ({len(urls)} entries)")

    policy_files = sorted(POLICIES_DIR.glob("*.md")) if POLICIES_DIR.is_dir() else []
    if len(policy_files) < 4:
        errors.append(
            f"Expected >= 4 TheLook policy Markdown files in {POLICIES_DIR}, found {len(policy_files)}."
        )
    else:
        print(f"{prefix} Synthetic TheLook policy corpus OK ({len(policy_files)} docs)")

    pricing = load_pricing()
    models_cfg = pricing.get("models", {})
    for model_id in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
        if model_id not in models_cfg:
            errors.append(f"Pricing metadata missing expected model `{model_id}`.")
        else:
            stale = check_pricing_staleness(models_cfg[model_id], entry_name=model_id)
            if stale:
                print(f"{prefix} [WARN] {stale}")
    print(f"{prefix} adk_lab pricing metadata loaded OK")

    return errors


def _preview_bootstrap_dry_run(prefix: str) -> list[str]:
    """Invoke `infra/bootstrap.py --dry-run` (zero cloud calls) to validate IaC wiring."""
    if not BOOTSTRAP_SCRIPT.is_file():
        return [f"Missing bootstrap script: {BOOTSTRAP_SCRIPT}"]

    proc = subprocess.run(
        [sys.executable, "-B", str(BOOTSTRAP_SCRIPT), "--dry-run"],
        cwd=WORKSHOP_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        return [f"infra/bootstrap.py --dry-run failed (exit={proc.returncode}): {detail}"]

    print(f"{prefix} infra/bootstrap.py --dry-run OK (zero cloud calls)")
    print(
        f"{prefix} Optional budget alert reminder: set `enable_budget_alert = true` "
        "in `workshops/google-adk-basics/infra/terraform.tfvars` if you want Billing alerts."
    )
    return []


def _check_live_thelook_metadata(cfg: AdkLabConfig) -> None:
    """Perform a zero-cost BigQuery table metadata lookup on TheLook orders."""
    from google.cloud import bigquery

    client = bigquery.Client(project=cfg.project_id, location="US")
    table = client.get_table(THELOOK_ORDERS_TABLE)
    safe_line = sanitize_text(
        f"[live] BigQuery public dataset OK | table={THELOOK_ORDERS_TABLE} "
        f"| rows={table.num_rows:,} | bytes={table.num_bytes:,}",
        project_id=cfg.project_id,
        mode="mask",
    )
    print(safe_line)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify local runtime, Google Cloud ADC, APIs, and TheLook dataset access."
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Verify local Python/ADK packages, policy corpus, pricing, and bootstrap dry-run (zero cloud calls).",
    )
    parser.add_argument(
        "--skip-bq-check",
        action="store_true",
        help="Skip the live zero-cost BigQuery TheLook table metadata check.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    prefix = "[offline]" if args.offline else "[live]"

    print(f"=== Step 0 — Environment Verification (google-adk-basics, mode={prefix.strip('[]')}) ===")
    local_errors = _check_local_runtime(prefix)
    local_errors.extend(_preview_bootstrap_dry_run(prefix))
    if local_errors:
        for err in local_errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        return 1

    if args.offline:
        print("[offline] All local runtime, policy corpus, pricing, and bootstrap dry-run checks passed.")
        return 0

    cfg_preview = AdkLabConfig.from_env(workshop_root=WORKSHOP_DIR)
    try:
        cfg = verify_gcp_preflight(
            required_apis=REQUIRED_LIVE_APIS,
            check_live_apis=True,
            check_models=(cfg_preview.gemini_model, cfg_preview.gemini_lite_model),
            workshop_root=WORKSHOP_DIR,
        )
    except AdkPreflightError as exc:
        safe_msg = sanitize_text(str(exc), project_id=cfg_preview.project_id, mode="mask")
        print(f"[ERROR] Preflight failed: {safe_msg}", file=sys.stderr)
        if exc.hint:
            print(sanitize_text(exc.hint, project_id=cfg_preview.project_id, mode="mask"), file=sys.stderr)
        return exc.exit_code

    print(
        sanitize_text(
            f"[live] GCP Preflight OK | project={cfg.masked_project_id} "
            f"| location={cfg.location} | models=({cfg.gemini_model}, {cfg.gemini_lite_model})",
            project_id=cfg.project_id,
            mode="mask",
        )
    )

    if not args.skip_bq_check:
        try:
            _check_live_thelook_metadata(cfg)
        except Exception as exc:
            safe_err = sanitize_text(f"{type(exc).__name__}: {exc}", project_id=cfg.project_id, mode="mask")
            print(f"[ERROR] BigQuery TheLook metadata check failed: {safe_err}", file=sys.stderr)
            return 2

    print("[live] Environment verification complete. You are ready for Module 01.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
