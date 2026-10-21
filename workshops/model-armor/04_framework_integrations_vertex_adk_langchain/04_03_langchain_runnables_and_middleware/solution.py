#!/usr/bin/env python3
"""Lesson 04.3 Solution — LangChain LCEL Model Armor Pipeline."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from langchain_google_community.model_armor import (
    ModelArmorBlockError,
    ModelArmorMiddleware,
    ModelArmorSanitizePromptRunnable,
)
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.templates import ensure_workshop_templates


def run_langchain_model_armor_pipeline() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)

    sdp_runnable = ModelArmorSanitizePromptRunnable(
        project=cfg.project_id,
        location=cfg.location,
        template_id=cfg.template_sdp_advanced,
        fail_open=False,
    )
    redacted_prompt = sdp_runnable.invoke(get_attack_by_id("SDP-001").payload)

    mw = ModelArmorMiddleware(
        project=cfg.project_id,
        location=cfg.location,
        prompt_template_id=cfg.template_baseline,
        response_template_id=cfg.template_baseline,
        fail_open=False,
    )
    prompt_blocked = False
    try:
        mw.run(get_attack_by_id("PI-001").payload, lambda x: x)
    except ModelArmorBlockError:
        prompt_blocked = True

    response_blocked = False
    try:
        mw.run("Hello world clean prompt", lambda _: get_attack_by_id("URI-002").payload)
    except ModelArmorBlockError:
        response_blocked = True

    return {
        "redacted_has_ssn_tag": "[US_SSN]" in redacted_prompt,
        "prompt_blocked": prompt_blocked,
        "response_blocked": response_blocked,
    }


def main() -> int:
    res = run_langchain_model_armor_pipeline()
    print("Solution Output:", res)
    assert res == {
        "redacted_has_ssn_tag": True,
        "prompt_blocked": True,
        "response_blocked": True,
    }
    print("[PASS] Lesson 04.3 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
