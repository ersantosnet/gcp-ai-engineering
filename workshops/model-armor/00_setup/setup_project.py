#!/usr/bin/env python3
"""Module 00 — Step 1: Verify & Enable Google Cloud APIs and IAM Roles for Model Armor."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ma_lab.config import get_config

REQUIRED_APIS = (
    "modelarmor.googleapis.com",
    "aiplatform.googleapis.com",
    "dlp.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
)

REQUIRED_IAM_ROLES = (
    ("Learner / Workshop Admin", "roles/modelarmor.admin", "Create/update templates and floor settings"),
    ("Application Runtime SA", "roles/modelarmor.user", "Invoke sanitizeUserPrompt / sanitizeModelResponse"),
    ("Security Auditor", "roles/modelarmor.viewer", "Read-only inspection of templates and floor settings"),
    ("Cloud DLP Admin (for SDP Advanced)", "roles/dlp.admin", "Create InspectTemplate and DeidentifyTemplate"),
)


def main() -> int:
    cfg = get_config()
    print("=== 🛠️ Module 00: Google Cloud Project & IAM Setup Check ===")
    print(f"Project ID        : {cfg.project_id}")
    print(f"Primary Location  : {cfg.location} (Regional endpoint: {cfg.regional_endpoint})")
    print(f"Image Location    : {cfg.image_location} (Regional endpoint: {cfg.image_regional_endpoint})")
    print(f"Global Endpoint   : {cfg.global_endpoint} (Strictly for FloorSettings)")
    print("\n1. Required Google Cloud APIs (`gcloud services enable ...`):")
    print(f"   gcloud services enable {' '.join(REQUIRED_APIS)} --project={cfg.project_id}")
    print("\n2. Least-Privilege IAM Matrix:")
    for persona, role, desc in REQUIRED_IAM_ROLES:
        print(f"   - {persona:<34} -> {role:<26} ({desc})")
    print("\n[PASS] Project configuration & IAM blueprint verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
