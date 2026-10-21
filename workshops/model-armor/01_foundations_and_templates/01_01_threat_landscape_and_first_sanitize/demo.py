#!/usr/bin/env python3
"""Lesson 01.1 Demo — Threat Landscape, Regional Endpoint Rule & First Sanitize Call."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import PermissionDenied
from google.cloud import modelarmor_v1
from ma_lab.client import get_client, get_floor_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.explain import explain_result
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)

    attack = get_attack_by_id("PI-001")
    benign = load_benign_prompts()[0]

    atk_resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=attack.payload),
        )
    )
    atk_summary = explain_result(atk_resp.sanitization_result, label="Lesson 01.1 — Attack Prompt (PI-001)")
    assert atk_summary["filter_match_state"] == "MATCH_FOUND"

    ben_resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=benign.payload),
        )
    )
    ben_summary = explain_result(ben_resp.sanitization_result, label="Lesson 01.1 — Benign Prompt (BEN-001)")
    assert ben_summary["filter_match_state"] == "NO_MATCH_FOUND"

    # Prove why the global endpoint fails for sanitizeUserPrompt
    global_client = get_floor_client()
    try:
        global_client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text=benign.payload),
            )
        )
        raise AssertionError("Expected global endpoint to reject sanitize_user_prompt")
    except PermissionDenied as exc:
        print(f"\n[VERIFIED GOTCHA] Global endpoint rejected sanitizeUserPrompt as expected:\n  {exc}")

    print("\n[PASS] Lesson 01.1 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
