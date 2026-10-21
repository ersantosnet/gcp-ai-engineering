#!/usr/bin/env python3
"""Lesson 05.1 Solution — Validate Gemini Enterprise Binding & Connector Screening."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo import validate_app_template_region
from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.templates import ensure_workshop_templates


def validate_gemini_enterprise_binding() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg, location="us")
    us_tmpl = cfg.template_path(cfg.template_baseline, location="us")
    check_bad = validate_app_template_region("eu", us_tmpl)
    check_ok = validate_app_template_region("us", us_tmpl)

    us_client = get_client("us")
    resp = us_client.sanitize_model_response(
        modelarmor_v1.SanitizeModelResponseRequest(
            name=us_tmpl,
            model_response_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-005").payload),
        )
    )
    return {
        "mismatched_rejected": not check_bad["aligned"],
        "matching_accepted": check_ok["aligned"],
        "poisoned_connector_blocked": resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND,
    }


def main() -> int:
    res = validate_gemini_enterprise_binding()
    print("Solution Output:", res)
    assert res == {
        "mismatched_rejected": True,
        "matching_accepted": True,
        "poisoned_connector_blocked": True,
    }
    print("[PASS] Lesson 05.1 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
