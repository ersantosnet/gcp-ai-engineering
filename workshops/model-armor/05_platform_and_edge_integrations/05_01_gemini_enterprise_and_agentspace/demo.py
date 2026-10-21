#!/usr/bin/env python3
"""Lesson 05.1 Demo — Gemini Enterprise & Agentspace Regional Alignment & Grounded Screening."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import explain_result
from ma_lab.templates import ensure_workshop_templates


def validate_app_template_region(app_location: str, template_name: str) -> Dict[str, object]:
    parsed = modelarmor_v1.ModelArmorClient.parse_template_path(template_name)
    tmpl_loc = parsed.get("location", "")
    aligned = app_location == tmpl_loc
    return {
        "app_location": app_location,
        "template_location": tmpl_loc,
        "aligned": aligned,
    }


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    ensure_workshop_templates(cfg, location="us")

    # 1. Mismatched region detection (App in 'us', template in 'us-central1')
    mismatch = validate_app_template_region("us", cfg.template_path(cfg.template_baseline, location="us-central1"))
    print(f"[REGION CHECK 1] {mismatch} -> MISMATCH!")
    assert mismatch["aligned"] is False

    # 2. Aligned region ('us' app with 'us' template)
    us_tmpl = cfg.template_path(cfg.template_baseline, location="us")
    aligned = validate_app_template_region("us", us_tmpl)
    print(f"[REGION CHECK 2] {aligned} -> ALIGNED!")
    assert aligned["aligned"] is True

    # 3. Screen poisoned connector document snippet returned during RAG synthesis
    us_client = get_client("us")
    resp = us_client.sanitize_model_response(
        modelarmor_v1.SanitizeModelResponseRequest(
            name=us_tmpl,
            model_response_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-005").payload),
        )
    )
    explain_result(resp.sanitization_result, label="Lesson 05.1 — Agentspace Grounded Connector Screening")
    assert resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND
    print("\n[PASS] Lesson 05.1 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
