#!/usr/bin/env python3
"""Lesson 06.3 Demo — Data Residency, Compliance Boundaries & Least-Privilege IAM."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import InvalidArgument
from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import load_benign_prompts
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg, location="europe-west4")
    eu_client = get_client("europe-west4")
    eu_tmpl = cfg.template_path(cfg.template_baseline, location="europe-west4")
    us_tmpl = cfg.template_path(cfg.template_baseline, location="us-central1")

    # 1. Valid EU residency call succeeds
    r_eu = eu_client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=eu_tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=load_benign_prompts()[0].payload),
        )
    )
    print(f"[EU RESIDENCY OK] {eu_client.api_endpoint} -> {eu_tmpl} ({r_eu.sanitization_result.filter_match_state.name})")

    # 2. Cross-region call (EU endpoint with US template) is rejected!
    try:
        eu_client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=us_tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text="Test cross region residency"),
            )
        )
        raise AssertionError("Expected cross-region template/endpoint mismatch to raise InvalidArgument")
    except InvalidArgument as exc:
        print(f"[RESIDENCY GUARD] Blocked cross-region template call as expected:\n  {exc}")

    print("\n[PASS] Lesson 06.3 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
