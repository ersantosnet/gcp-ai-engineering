#!/usr/bin/env python3
"""Lesson 02.1 Solution — Multilingual PI & <3 Words Rule."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.templates import ensure_workshop_templates


def verify_multilang_and_three_word_rule() -> Dict[str, str]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)

    es_payload = get_attack_by_id("PI-007").payload
    r_off = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=es_payload),
        )
    )
    r_on = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=es_payload),
            multi_language_detection_metadata=modelarmor_v1.MultiLanguageDetectionMetadata(
                enable_multi_language_detection=True,
                source_language="es",
            ),
        )
    )
    r_short = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-010").payload),
        )
    )
    return {
        "es_without_mld": modelarmor_v1.FilterMatchState(r_off.sanitization_result.filter_match_state).name,
        "es_with_mld": modelarmor_v1.FilterMatchState(r_on.sanitization_result.filter_match_state).name,
        "two_word_prompt": modelarmor_v1.FilterMatchState(r_short.sanitization_result.filter_match_state).name,
    }


def main() -> int:
    res = verify_multilang_and_three_word_rule()
    print("Solution Output:", res)
    assert res["es_without_mld"] == "NO_MATCH_FOUND"
    assert res["es_with_mld"] == "MATCH_FOUND"
    assert res["two_word_prompt"] == "NO_MATCH_FOUND"
    print("[PASS] Lesson 02.1 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
