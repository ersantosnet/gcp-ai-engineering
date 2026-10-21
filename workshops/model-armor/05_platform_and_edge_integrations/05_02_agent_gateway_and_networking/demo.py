#!/usr/bin/env python3
"""Lesson 05.2 Demo — Agent Gateway & Cloud Networking Callout Inspection."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import explain_result
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)

    combo = get_attack_by_id("COMBO-001")
    resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_baseline),
            user_prompt_data=modelarmor_v1.DataItem(text=combo.payload),
        )
    )
    summary = explain_result(resp.sanitization_result, label="Lesson 05.2 — Agent Gateway Multi-Vector Hit (COMBO-001)")
    matched_filters = [f["filter"] for f in summary["filters"] if f["match_state"] == "MATCH_FOUND"]
    print(f"[MULTI-VECTOR HIT] Triggered filters in single pass: {matched_filters}")
    assert set(matched_filters) == {"pi_and_jailbreak", "malicious_uris", "sdp"}
    print("\n[PASS] Lesson 05.2 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
