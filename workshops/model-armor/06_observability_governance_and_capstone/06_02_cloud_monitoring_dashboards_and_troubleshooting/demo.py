#!/usr/bin/env python3
"""Lesson 06.2 Demo — Cloud Monitoring Dashboard & Automated Troubleshooting Playbook."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def diagnose_exception_message(error_msg: str) -> str:
    msg = error_msg.lower()
    if "modelarmor.googleapis.com" in msg and "403" in msg:
        return "USE_REGIONAL_ENDPOINT: Set ClientOptions(api_endpoint='modelarmor.{location}.rep.googleapis.com')"
    if "69-byte" in msg or "invaliddocumentinputexception" in msg:
        return "ENSURE_MIN_69_BYTES: ByteDataItem payloads must be between 69 bytes and 4 MB"
    if "safety_settings" in msg:
        return "REMOVE_SAFETY_SETTINGS: Do not pass safety_settings when model_armor_config is supplied"
    if "429" in msg or "quota" in msg:
        return "APPLY_EXPONENTIAL_BACKOFF: Use call_with_backoff() with full jitter"
    return "CHECK_IAM_ROLES: Verify roles/modelarmor.user and DLP service agent permissions"


def build_monitoring_dashboard_spec(project_id: str) -> Dict[str, Any]:
    return {
        "displayName": f"Model Armor Security & Latency Dashboard ({project_id})",
        "gridLayout": {
            "widgets": [
                {"title": "Sanitization Requests by Filter Match State (MATCH_FOUND vs NO_MATCH_FOUND)"},
                {"title": "P95 Sanitization Latency by Region (ms)"},
                {"title": "Error Rate by RPC Status Code (400 / 403 / 429 / 503)"},
            ]
        },
    }


def main() -> int:
    samples = [
        "403 PERMISSION_DENIED: Global endpoint 'modelarmor.googleapis.com' does not support template operations.",
        "400 InvalidDocumentInputException: File payload size (24 bytes) is smaller than the 69-byte minimum limit.",
        "400 INVALID_ARGUMENT: When model_armor_config is supplied, safety_settings must NOT be supplied.",
        "429 Quota exceeded; retry with backoff",
    ]
    print("=== 🛠️ Model Armor Automated Troubleshooting Playbook ===")
    for err in samples:
        fix = diagnose_exception_message(err)
        print(f"  Error : {err[:72]}...\n  Action: {fix}\n")

    dash = build_monitoring_dashboard_spec("my-gcp-project-id")
    assert len(dash["gridLayout"]["widgets"]) == 3
    print("[PASS] Lesson 06.2 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
