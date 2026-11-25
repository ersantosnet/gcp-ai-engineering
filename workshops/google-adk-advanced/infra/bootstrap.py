#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0
"""Idempotent infrastructure bootstrap CLI for workshops/google-adk-advanced/."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

WORKSHOP_SLUG = "google-adk-advanced"
WORKSHOP_SHORT_NAME = "advanced"
INFRA_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = INFRA_DIR.parent
SHARED_DIR = WORKSHOP_DIR.parent / "google-adk-shared"
PLACEHOLDER_PROJECTS = frozenset(
    {
        "",
        "my-project",
        "my-project-id",
        "my-gcp-project-id",
        "my_project_id",
        "your-project",
        "your-project-id",
        "your-gcp-project-id",
        "your_project_id",
        "project-id",
        "example-project",
        "example-project-id",
        "placeholder-project",
        "redacted-project",
        "[your-project-id]",
        "<your-project-id>",
        "[your-gcp-location]",
        "<your-gcp-location>",
        "todo",
        "changeme",
        "replace-me",
        "my-project-id-adk-artifacts",
    }
)

PLANNED_RESOURCES: tuple[str, ...] = (
    "Enable base + advanced Google Cloud APIs (Vertex AI, Model Armor, Cloud DLP, Secret Manager, Pub/Sub, Eventarc, Cloud Run, Agent Registry, Network Services/Security)",
    "Create Org-Policy-compliant GCS artifacts bucket (<project>-adk-advanced, UBLA + PAP enforced + 7-day lifecycle) and upload data/thelook_policies/*.md to rag_policies/",
    "Create BigQuery datasets adk_workshop and agent_analytics with 7-day default table expiration",
    "Create Artifact Registry Docker repository google-adk-advanced",
    "Create keyless least-privilege runtime service account adk-advanced-rt (zero JSON keys)",
    "Create Secret Manager placeholder secret adk-thelook-demo-secret",
    "Create Pub/Sub topic adk-thelook-ambient-events, subscription adk-thelook-ambient-events-sub, and Eventarc bus adk-thelook-ambient-bus",
    "Create Cloud DLP inspect (adk-thelook-pii-inspect) and de-identify (adk-advanced-pii-deid) templates in regional location",
    "Manage regional Model Armor templates per lesson via modelarmor.<REGION>.rep.googleapis.com (NEVER global floor settings) and validate Preview manifests in infra/manifests/",
)

OPTIONAL_TOGGLES_DISABLED: tuple[str, ...] = (
    "enable_spanner",
    "enable_budget_alert",
)


def _is_placeholder_project(project_id: str) -> bool:
    cleaned = project_id.strip()
    if not cleaned:
        return True
    if cleaned.lower() in PLACEHOLDER_PROJECTS:
        return True
    return (cleaned.startswith("[") and cleaned.endswith("]")) or (
        cleaned.startswith("<") and cleaned.endswith(">")
    )


def _mask_project_id(project_id: str) -> str:
    clean = project_id.strip()
    if _is_placeholder_project(clean):
        return "my-project-id"
    if len(clean) <= 6:
        return "***"
    return f"{clean[:3]}***{clean[-2:]}"


def _is_regional_location(value: str) -> bool:
    cleaned = value.strip()
    return bool(cleaned) and cleaned.lower() != "global" and not _is_placeholder_project(cleaned)


def _resolve_project_and_region(project_arg: str, region_arg: str) -> tuple[str, str]:
    project_id = project_arg.strip() or os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    region = region_arg.strip()
    if not region:
        for env_key in ("GOOGLE_CLOUD_REGION", "ADK_LAB_REGION", "GOOGLE_CLOUD_LOCATION"):
            candidate = os.environ.get(env_key, "").strip()
            if _is_regional_location(candidate):
                region = candidate
                break
    if not project_id or not region:
        env_file = WORKSHOP_DIR / ".env"
        if env_file.is_file():
            env_vals: dict[str, str] = {}
            for line in env_file.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#") or "=" not in stripped:
                    continue
                key, raw_val = stripped.removeprefix("export ").split("=", 1)
                env_vals[key.strip()] = raw_val.strip().strip('"').strip("'")
            if not project_id:
                cand_proj = env_vals.get("GOOGLE_CLOUD_PROJECT", "")
                if not _is_placeholder_project(cand_proj):
                    project_id = cand_proj
            if not region:
                for env_key in ("GOOGLE_CLOUD_REGION", "ADK_LAB_REGION", "GOOGLE_CLOUD_LOCATION"):
                    candidate = env_vals.get(env_key, "")
                    if _is_regional_location(candidate):
                        region = candidate
                        break
    return project_id or "my-project-id", region or "us-central1"


def build_bootstrap_plan(project_id: str, region: str, *, apply_terraform: bool) -> dict[str, Any]:
    return {
        "workshop": WORKSHOP_SLUG,
        "mode": "apply" if apply_terraform else "dry-run",
        "project_masked": _mask_project_id(project_id),
        "region": region,
        "terraform_dir": f"workshops/{WORKSHOP_SLUG}/infra",
        "planned_resources": list(PLANNED_RESOURCES),
        "optional_toggles_disabled_by_default": list(OPTIONAL_TOGGLES_DISABLED),
    }


def _run_preflight(project_id: str, region: str, *, check_live_apis: bool = False) -> None:
    if SHARED_DIR.is_dir() and str(SHARED_DIR) not in sys.path:
        sys.path.append(str(SHARED_DIR))
    from adk_lab import preflight  # type: ignore[import-not-found]

    merged_env = {
        **os.environ,
        "GOOGLE_CLOUD_PROJECT": project_id,
        "GOOGLE_CLOUD_REGION": region,
        "ADK_LAB_REGION": region,
        "GOOGLE_CLOUD_LOCATION": os.environ.get("GOOGLE_CLOUD_LOCATION", "").strip() or region,
        "GOOGLE_GENAI_USE_ENTERPRISE": "TRUE",
        "GOOGLE_GENAI_USE_VERTEXAI": "TRUE",
    }
    if hasattr(preflight, "verify_gcp_preflight"):
        preflight.verify_gcp_preflight(check_live_apis=check_live_apis, environ=merged_env)
    elif hasattr(preflight, "run_preflight"):
        preflight.run_preflight(project_id=project_id, location=region)
    else:
        raise RuntimeError("adk_lab.preflight does not expose verify_gcp_preflight().")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Bootstrap GCP infrastructure for {WORKSHOP_SLUG}.")
    parser.add_argument("--project-id", default="", help="Target GCP project ID (defaults to GOOGLE_CLOUD_PROJECT).")
    parser.add_argument(
        "--region",
        default="",
        help="Target GCP region (defaults to GOOGLE_CLOUD_REGION, ADK_LAB_REGION, non-global GOOGLE_CLOUD_LOCATION, or us-central1).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print planned bootstrap steps without cloud calls.")
    parser.add_argument("--apply", action="store_true", help="Run preflight and terraform init/apply.")
    parser.add_argument(
        "--verify-apis",
        action="store_true",
        help="Run post-apply live Service Usage API verification after terraform apply succeeds.",
    )
    args = parser.parse_args(argv)

    project_id, region = _resolve_project_and_region(args.project_id, args.region)
    if args.dry_run or not args.apply:
        plan = build_bootstrap_plan(project_id, region, apply_terraform=False)
        print(f"[DRY-RUN] {WORKSHOP_SLUG} bootstrap plan (zero cloud calls):")
        print(json.dumps(plan, indent=2))
        return 0

    if _is_placeholder_project(project_id):
        print(
            "ERROR: Missing or placeholder GOOGLE_CLOUD_PROJECT. Export GOOGLE_CLOUD_PROJECT or pass --project-id.",
            file=sys.stderr,
        )
        return 2

    try:
        _run_preflight(project_id, region, check_live_apis=False)
    except (ImportError, RuntimeError, OSError, ValueError) as exc:
        print(f"ERROR: Preflight failed: {exc}", file=sys.stderr)
        hint = getattr(exc, "hint", "")
        if hint:
            print(hint, file=sys.stderr)
        return 2

    tf_vars = [f"-var=project_id={project_id}", f"-var=region={region}"]
    subprocess.run(["terraform", f"-chdir={INFRA_DIR}", "init"], check=True)
    subprocess.run(
        ["terraform", f"-chdir={INFRA_DIR}", "apply", "-auto-approve", *tf_vars],
        check=True,
    )
    print(f"[bootstrap] Applied {WORKSHOP_SLUG} Terraform root for {_mask_project_id(project_id)} in {region}.")

    if args.verify_apis:
        try:
            _run_preflight(project_id, region, check_live_apis=True)
        except (ImportError, RuntimeError, OSError, ValueError) as exc:
            print(f"ERROR: Post-apply API verification failed: {exc}", file=sys.stderr)
            hint = getattr(exc, "hint", "")
            if hint:
                print(hint, file=sys.stderr)
            return 2
        print(f"[bootstrap] Verified enabled APIs for {_mask_project_id(project_id)} in {region}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
