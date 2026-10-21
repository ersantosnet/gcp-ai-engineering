#!/usr/bin/env python3
"""Lesson 06.1 Solution — Analyze Model Armor Audit & Operational Logs."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo import build_structured_log_entry
from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.templates import ensure_workshop_templates


def analyze_model_armor_audit_and_ops_logs() -> Dict[str, int]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)

    samples = [
        load_benign_prompts()[0].payload,
        get_attack_by_id("PI-001").payload,
        get_attack_by_id("SDP-001").payload,
    ]
    logs = []
    for s in samples:
        r = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text=s),
            )
        )
        logs.append(build_structured_log_entry(tmpl, "SanitizeUserPrompt", r.sanitization_result))

    blocked_count = sum(
        1 for e in logs if e["jsonPayload"]["sanitizationResult"]["filter_match_state"] == "MATCH_FOUND"
    )
    return {"total_logs": len(logs), "blocked_logs": blocked_count}


def main() -> int:
    res = analyze_model_armor_audit_and_ops_logs()
    print("Solution Output:", res)
    assert res == {"total_logs": 3, "blocked_logs": 2}
    print("[PASS] Lesson 06.1 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
