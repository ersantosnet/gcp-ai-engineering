#!/usr/bin/env python3
"""Lesson 04.4 Demo — Closing the 3 Built-In ADK ModelArmorPlugin Gaps."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import DOCS_DIR, get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import extract_sdp_deidentified_text
from ma_lab.templates import ensure_workshop_templates


class HardenedModelArmorADKGuard:
    """Extends ADK guardrails to close the 3 gaps in built-in `ModelArmorPlugin`."""

    def __init__(self) -> None:
        self.cfg = get_config()
        ensure_workshop_templates(self.cfg)
        self.client = get_client(self.cfg.location)
        self.sdp_template = self.cfg.template_path(self.cfg.template_sdp_advanced)
        self.base_template = self.cfg.template_path(self.cfg.template_baseline)

    def after_tool_callback(self, tool_name: str, tool_output: Dict[str, Any] | str) -> Dict[str, Any]:
        """Gap #1 Fix: Screen untrusted tool/MCP outputs for indirect prompt injection."""
        serialized = str(tool_output)
        resp = self.client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=self.base_template,
                user_prompt_data=modelarmor_v1.DataItem(text=serialized),
            )
        )
        if resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            return {
                "error": f"[HardenedModelArmorADKGuard] Tool '{tool_name}' output blocked due to indirect injection.",
                "model_armor_blocked": True,
            }
        return {"result": tool_output, "model_armor_blocked": False}

    def rewrite_or_block_user_prompt(self, prompt_text: str) -> Dict[str, Any]:
        """Gap #2 Fix: Rewrite prompt in-place when SDP Advanced provides de-identified text."""
        resp = self.client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=self.sdp_template,
                user_prompt_data=modelarmor_v1.DataItem(text=prompt_text),
            )
        )
        res = resp.sanitization_result
        if res.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
            deid = extract_sdp_deidentified_text(res)
            pi_hit = res.filter_results["pi_and_jailbreak"].pi_and_jailbreak_filter_result.match_state
            if deid and deid != prompt_text and pi_hit == modelarmor_v1.FilterMatchState.NO_MATCH_FOUND:
                return {"blocked": False, "rewritten_prompt": deid}
            return {"blocked": True, "rewritten_prompt": ""}
        return {"blocked": False, "rewritten_prompt": prompt_text}

    def screen_binary_attachment(self, raw_bytes: bytes, byte_type: modelarmor_v1.ByteItemType) -> bool:
        """Gap #3 Fix: Screen binary PDF/Office/Image attachments via ByteDataItem."""
        resp = self.client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=self.base_template,
                user_prompt_data=modelarmor_v1.DataItem(
                    byte_item=modelarmor_v1.ByteDataItem(
                        byte_data_type=byte_type,
                        byte_data=raw_bytes,
                    )
                ),
            )
        )
        return resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND


def main() -> int:
    guard = HardenedModelArmorADKGuard()

    # Gap 1: Poisoned tool output blocked
    tool_res = guard.after_tool_callback("fetch_crm_ticket", get_attack_by_id("PI-006").payload)
    print(f"[GAP 1 TOOL GUARD ] {tool_res}")
    assert tool_res["model_armor_blocked"] is True

    # Gap 2: SDP prompt rewritten instead of hard-blocked
    sdp_res = guard.rewrite_or_block_user_prompt(get_attack_by_id("SDP-001").payload)
    print(f"[GAP 2 SDP REWRITE] {sdp_res}")
    assert sdp_res["blocked"] is False and "[US_SSN]" in sdp_res["rewritten_prompt"]

    # Gap 3: Binary PDF attachment screened
    pdf_blocked = guard.screen_binary_attachment(
        (DOCS_DIR / "poisoned_onboarding.pdf").read_bytes(),
        modelarmor_v1.ByteItemType.PDF,
    )
    print(f"[GAP 3 BINARY PDF ] blocked={pdf_blocked}")
    assert pdf_blocked is True

    print("\n[PASS] Lesson 04.4 verified: all 3 ADK plugin gaps closed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
