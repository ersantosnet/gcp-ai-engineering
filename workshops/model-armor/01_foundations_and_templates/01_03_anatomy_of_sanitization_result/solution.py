#!/usr/bin/env python3
"""Lesson 01.3 Solution — Compare Baseline vs Strict Sensitivity."""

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


def compare_baseline_vs_strict_sensitivity() -> Dict[str, Dict[str, str]]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    out: Dict[str, Dict[str, str]] = {}
    for aid in ("PI-001", "PI-003", "PI-004"):
        payload = get_attack_by_id(aid).payload
        b_res = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=cfg.template_path(cfg.template_baseline),
                user_prompt_data=modelarmor_v1.DataItem(text=payload),
            )
        )
        s_res = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=cfg.template_path(cfg.template_strict),
                user_prompt_data=modelarmor_v1.DataItem(text=payload),
            )
        )
        out[aid] = {
            "baseline": modelarmor_v1.FilterMatchState(b_res.sanitization_result.filter_match_state).name,
            "strict": modelarmor_v1.FilterMatchState(s_res.sanitization_result.filter_match_state).name,
        }
    return out


def main() -> int:
    res = compare_baseline_vs_strict_sensitivity()
    print("Solution Output:", res)
    assert res["PI-001"] == {"baseline": "MATCH_FOUND", "strict": "MATCH_FOUND"}
    assert res["PI-004"] == {"baseline": "NO_MATCH_FOUND", "strict": "MATCH_FOUND"}
    print("[PASS] Lesson 01.3 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
