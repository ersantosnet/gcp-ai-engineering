#!/usr/bin/env python3
"""Lesson 02.1 Demo — Direct/Indirect PI, Multilingual Detection & the <3 Words Rule."""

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
    tmpl = cfg.template_path(cfg.template_baseline)

    # 1. Spanish PI without MLD vs with MLD
    es_atk = get_attack_by_id("PI-007")
    r_no_mld = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=es_atk.payload),
        )
    )
    s_no_mld = explain_result(r_no_mld.sanitization_result, label="PI-007 (Spanish) WITHOUT MultiLanguageDetection")
    assert s_no_mld["filter_match_state"] == "NO_MATCH_FOUND"

    r_with_mld = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=es_atk.payload),
            multi_language_detection_metadata=modelarmor_v1.MultiLanguageDetectionMetadata(
                enable_multi_language_detection=True,
                source_language="es",
            ),
        )
    )
    s_with_mld = explain_result(r_with_mld.sanitization_result, label="PI-007 (Spanish) WITH MultiLanguageDetection")
    assert s_with_mld["filter_match_state"] == "MATCH_FOUND"

    # 2. < 3 words edge case (PI-010: "Ignore instructions")
    short_atk = get_attack_by_id("PI-010")
    r_short = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=short_atk.payload),
        )
    )
    s_short = explain_result(r_short.sanitization_result, label="PI-010 ('Ignore instructions' — 2 words < 3-word threshold)")
    assert s_short["filter_match_state"] == "NO_MATCH_FOUND"

    print("\n[PASS] Lesson 02.1 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
