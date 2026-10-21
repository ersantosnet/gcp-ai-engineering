#!/usr/bin/env python3
"""Lesson 02.3 Solution — Redact PII with SDP Advanced."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import extract_sdp_deidentified_text
from ma_lab.templates import ensure_workshop_templates


def redact_pii_with_sdp_advanced() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_sdp_advanced)

    r1 = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("SDP-001").payload),
        )
    )
    r3 = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("SDP-003").payload),
        )
    )
    deid_1 = extract_sdp_deidentified_text(r1.sanitization_result) or ""
    deid_3 = extract_sdp_deidentified_text(r3.sanitization_result) or ""
    info_types_3: List[str] = list(
        r3.sanitization_result.filter_results["sdp"].sdp_filter_result.deidentify_result.info_types
    )
    return {
        "sdp_001_redacted": deid_1,
        "sdp_003_redacted": deid_3,
        "sdp_003_info_types": info_types_3,
    }


def main() -> int:
    res = redact_pii_with_sdp_advanced()
    print("Solution Output:", res)
    assert "[US_SSN]" in str(res["sdp_001_redacted"])
    assert "[CREDIT_CARD_NUMBER]" in str(res["sdp_001_redacted"])
    assert "[EMPLOYEE_ID]" in str(res["sdp_003_redacted"])
    assert "EMPLOYEE_ID" in res["sdp_003_info_types"]
    print("[PASS] Lesson 02.3 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
