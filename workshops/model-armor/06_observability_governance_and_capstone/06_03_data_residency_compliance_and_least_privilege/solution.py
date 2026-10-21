#!/usr/bin/env python3
"""Lesson 06.3 Solution — Audit Residency & IAM Compliance."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import InvalidArgument
from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.templates import ensure_workshop_templates


def audit_residency_and_iam_compliance() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg, location="europe-west4")
    eu_client = get_client("europe-west4")
    eu_tmpl = cfg.template_path(cfg.template_baseline, location="europe-west4")
    us_tmpl = cfg.template_path(cfg.template_baseline, location="us-central1")

    r_eu = eu_client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=eu_tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text="Clean EU healthcare query with three words"),
        )
    )
    cross_region_blocked = False
    try:
        eu_client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=us_tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text="Cross region query with three words"),
            )
        )
    except InvalidArgument:
        cross_region_blocked = True

    return {
        "eu_call_clean": r_eu.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.NO_MATCH_FOUND,
        "cross_region_blocked": cross_region_blocked,
        "recommended_runtime_role": "roles/modelarmor.user",
    }


def main() -> int:
    res = audit_residency_and_iam_compliance()
    print("Solution Output:", res)
    assert res == {
        "eu_call_clean": True,
        "cross_region_blocked": True,
        "recommended_runtime_role": "roles/modelarmor.user",
    }
    print("[PASS] Lesson 06.3 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
