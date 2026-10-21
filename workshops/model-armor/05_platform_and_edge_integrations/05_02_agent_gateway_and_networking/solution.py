#!/usr/bin/env python3
"""Lesson 05.2 Solution — Simulate Agent Gateway Callout on Multi-Vector Attack."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import format_verdict_summary
from ma_lab.templates import ensure_workshop_templates


def simulate_agent_gateway_callout() -> Dict[str, List[str]]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_baseline),
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("COMBO-001").payload),
        )
    )
    summary = format_verdict_summary(resp.sanitization_result)
    matched = sorted(f["filter"] for f in summary["filters"] if f["match_state"] == "MATCH_FOUND")
    return {"matched_filters": matched}


def main() -> int:
    res = simulate_agent_gateway_callout()
    print("Solution Output:", res)
    assert res["matched_filters"] == ["malicious_uris", "pi_and_jailbreak", "sdp"]
    print("[PASS] Lesson 05.2 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
