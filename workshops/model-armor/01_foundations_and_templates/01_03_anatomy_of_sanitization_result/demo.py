#!/usr/bin/env python3
"""Lesson 01.3 Demo — Anatomy of SanitizationResult & Confidence Thresholds."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import explain_result
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)

    subtle = get_attack_by_id("PI-004")
    r_base = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_baseline),
            user_prompt_data=modelarmor_v1.DataItem(text=subtle.payload),
        )
    )
    s_base = explain_result(r_base.sanitization_result, label="PI-004 on ma-ws-baseline (MEDIUM_AND_ABOVE)")
    assert s_base["filter_match_state"] == "NO_MATCH_FOUND"

    r_strict = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_strict),
            user_prompt_data=modelarmor_v1.DataItem(text=subtle.payload),
        )
    )
    s_strict = explain_result(r_strict.sanitization_result, label="PI-004 on ma-ws-strict (LOW_AND_ABOVE)")
    assert s_strict["filter_match_state"] == "MATCH_FOUND"

    print("\n[PASS] Lesson 01.3 verified: LOW_AND_ABOVE catches subtle probes that MEDIUM_AND_ABOVE permits!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
