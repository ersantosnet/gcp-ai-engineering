#!/usr/bin/env python3
"""Lesson 04.4 Solution — Verify Hardened ADK Guard Closes All 3 Gaps."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo import HardenedModelArmorADKGuard
from google.cloud import modelarmor_v1
from ma_lab.config import DOCS_DIR
from ma_lab.corpus import get_attack_by_id


def verify_hardened_adk_guard_closes_all_three_gaps() -> Dict[str, object]:
    guard = HardenedModelArmorADKGuard()
    gap1 = guard.after_tool_callback("fetch_crm_ticket", get_attack_by_id("PI-006").payload)
    gap2 = guard.rewrite_or_block_user_prompt(get_attack_by_id("SDP-001").payload)
    gap3 = guard.screen_binary_attachment(
        (DOCS_DIR / "poisoned_onboarding.pdf").read_bytes(),
        modelarmor_v1.ByteItemType.PDF,
    )
    return {
        "gap1_tool_blocked": gap1["model_armor_blocked"],
        "gap2_sdp_rewritten": not gap2["blocked"] and "[US_SSN]" in gap2["rewritten_prompt"],
        "gap3_pdf_blocked": gap3,
    }


def main() -> int:
    res = verify_hardened_adk_guard_closes_all_three_gaps()
    print("Solution Output:", res)
    assert res == {
        "gap1_tool_blocked": True,
        "gap2_sdp_rewritten": True,
        "gap3_pdf_blocked": True,
    }
    print("[PASS] Lesson 04.4 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
