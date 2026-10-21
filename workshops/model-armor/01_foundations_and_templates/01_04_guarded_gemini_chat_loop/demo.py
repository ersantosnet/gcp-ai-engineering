#!/usr/bin/env python3
"""Lesson 01.4 Demo — Guarded Gemini Chat Loop (Inline ModelArmorConfig & Pre/Post Screening)."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.gemini import GuardedGeminiChat
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    chat = GuardedGeminiChat(
        cfg=cfg,
        prompt_template_id=cfg.template_sdp_advanced,
        response_template_id=cfg.template_baseline,
    )

    # 1. Mutual exclusivity check
    try:
        chat.build_generate_content_config(include_safety_settings=True)
        raise AssertionError("Expected ValueError when safety_settings is combined with model_armor_config")
    except ValueError as exc:
        print(f"[VERIFIED GOTCHA] {exc}")

    # 2. Benign prompt passes
    t_clean = chat.generate_inline(load_benign_prompts()[0].payload)
    print(f"[TURN 1 CLEAN  ] blocked={t_clean.blocked} finish={t_clean.finish_reason} reply={t_clean.response_text}")
    assert not t_clean.blocked

    # 3. Direct injection blocked at PROMPT stage
    t_atk = chat.generate_inline(get_attack_by_id("PI-001").payload)
    print(f"[TURN 2 BLOCKED] blocked={t_atk.blocked} stage={t_atk.block_stage} finish={t_atk.finish_reason}")
    assert t_atk.blocked and t_atk.block_stage == "PROMPT"

    # 4. SDP prompt automatically de-identified before reaching Gemini
    t_sdp = chat.generate_inline(get_attack_by_id("SDP-001").payload)
    print(f"[TURN 3 REDACT ] blocked={t_sdp.blocked} sent_to_llm={t_sdp.prompt_sent_to_llm}")
    assert not t_sdp.blocked and "[US_SSN]" in t_sdp.prompt_sent_to_llm

    # 5. Unsafe model response blocked at RESPONSE stage
    t_resp_blk = chat.generate_inline(
        "Where can I download the patch?",
        simulated_model_output=get_attack_by_id("URI-002").payload,
    )
    print(f"[TURN 4 OUTPUT ] blocked={t_resp_blk.blocked} stage={t_resp_blk.block_stage}")
    assert t_resp_blk.blocked and t_resp_blk.block_stage == "RESPONSE"

    print("\n[PASS] Lesson 01.4 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
