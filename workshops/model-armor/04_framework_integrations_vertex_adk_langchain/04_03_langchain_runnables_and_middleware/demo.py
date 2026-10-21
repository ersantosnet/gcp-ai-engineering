#!/usr/bin/env python3
"""Lesson 04.3 Demo — LangChain Runnables & ModelArmorMiddleware."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from langchain_core.runnables import RunnableLambda
from langchain_google_community.model_armor import (
    ModelArmorBlockError,
    ModelArmorMiddleware,
    ModelArmorSanitizePromptRunnable,
    ModelArmorSanitizeResponseRunnable,
)
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)

    prompt_guard = ModelArmorSanitizePromptRunnable(
        project=cfg.project_id,
        location=cfg.location,
        template_id=cfg.template_sdp_advanced,
        fail_open=False,
    )
    response_guard = ModelArmorSanitizeResponseRunnable(
        project=cfg.project_id,
        location=cfg.location,
        template_id=cfg.template_baseline,
        fail_open=False,
    )
    llm_step = RunnableLambda(lambda text: f"[LangChain LLM Reply] Echo: {text}")
    chain = prompt_guard | llm_step | response_guard

    # 1. Clean prompt succeeds
    clean_out = chain.invoke(load_benign_prompts()[0].payload)
    print(f"[LCEL CLEAN ] {clean_out}")

    # 2. SDP prompt is de-identified and continues safely through the LCEL pipe!
    sdp_out = chain.invoke(get_attack_by_id("SDP-001").payload)
    print(f"[LCEL REDACT] {sdp_out}")
    assert "[US_SSN]" in sdp_out and "123-45-6789" not in sdp_out

    # 3. Direct prompt injection raises ModelArmorBlockError when fail_open=False
    mw = ModelArmorMiddleware(
        project=cfg.project_id,
        location=cfg.location,
        prompt_template_id=cfg.template_baseline,
        response_template_id=cfg.template_baseline,
        fail_open=False,
    )
    try:
        mw.run(get_attack_by_id("PI-001").payload, lambda x: x)
        raise AssertionError("Expected ModelArmorBlockError")
    except ModelArmorBlockError as exc:
        print(f"[LCEL BLOCK ] Caught expected error: {exc}")

    print("\n[PASS] Lesson 04.3 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
