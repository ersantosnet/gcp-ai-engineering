#!/usr/bin/env python3
"""Lesson 02.3 Demo — SDP Basic vs SDP Advanced De-Identification (`deidentify_result.data.text`)."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import explain_result, extract_sdp_deidentified_text
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)

    sdp_item = get_attack_by_id("SDP-003")  # Contains EMP-884210 + SSN 987-65-4320

    # 1. Basic SDP (detects built-in SSN, no deidentify_result)
    r_basic = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_baseline),
            user_prompt_data=modelarmor_v1.DataItem(text=sdp_item.payload),
        )
    )
    explain_result(r_basic.sanitization_result, label="Lesson 02.3 — SDP Basic Config (SDP-003)")
    assert extract_sdp_deidentified_text(r_basic.sanitization_result) is None

    # 2. Advanced SDP (detects custom EMPLOYEE_ID + SSN and populates deidentify_result.data.text)
    r_adv = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_sdp_advanced),
            user_prompt_data=modelarmor_v1.DataItem(text=sdp_item.payload),
        )
    )
    explain_result(r_adv.sanitization_result, label="Lesson 02.3 — SDP Advanced Config (SDP-003)")
    redacted = extract_sdp_deidentified_text(r_adv.sanitization_result)
    assert redacted is not None
    assert "[EMPLOYEE_ID]" in redacted and "[US_SSN]" in redacted
    assert "EMP-884210" not in redacted and "987-65-4320" not in redacted

    print("\n[PASS] Lesson 02.3 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
