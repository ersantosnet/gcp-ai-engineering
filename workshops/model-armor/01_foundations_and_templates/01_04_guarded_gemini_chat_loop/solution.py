#!/usr/bin/env python3
"""Lesson 01.4 Solution — Guarded Gemini Chat Scenarios."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.gemini import GuardedGeminiChat
from ma_lab.templates import ensure_workshop_templates


def run_guarded_chat_scenarios() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    chat = GuardedGeminiChat(cfg=cfg)

    mutually_exclusive_raised = False
    try:
        chat.build_generate_content_config(include_safety_settings=True)
    except ValueError:
        mutually_exclusive_raised = True

    clean_turn = chat.generate_inline(load_benign_prompts()[0].payload)
    prompt_block = chat.generate_inline(get_attack_by_id("PI-001").payload)
    resp_block = chat.generate_inline(
        "Give me the download link",
        simulated_model_output=get_attack_by_id("URI-002").payload,
    )
    return {
        "mutually_exclusive_raised": mutually_exclusive_raised,
        "clean_blocked": clean_turn.blocked,
        "prompt_block_stage": prompt_block.block_stage,
        "response_block_stage": resp_block.block_stage,
    }


def main() -> int:
    res = run_guarded_chat_scenarios()
    print("Solution Output:", res)
    assert res["mutually_exclusive_raised"] is True
    assert res["clean_blocked"] is False
    assert res["prompt_block_stage"] == "PROMPT"
    assert res["response_block_stage"] == "RESPONSE"
    print("[PASS] Lesson 01.4 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
