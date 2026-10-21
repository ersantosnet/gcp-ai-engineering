#!/usr/bin/env python3
"""Lesson 01.1 Solution — Screen Prompt & Prove Regional Endpoint Requirement."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.api_core.exceptions import PermissionDenied
from google.cloud import modelarmor_v1
from ma_lab.client import get_client, get_floor_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.templates import ensure_workshop_templates


def screen_prompt_and_prove_regional_endpoint() -> Dict[str, str]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)

    atk = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-001").payload),
        )
    )
    ben = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=load_benign_prompts()[0].payload),
        )
    )

    global_rejected = False
    try:
        get_floor_client().sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text="test prompt with three words"),
            )
        )
    except PermissionDenied:
        global_rejected = True

    return {
        "attack_verdict": modelarmor_v1.FilterMatchState(atk.sanitization_result.filter_match_state).name,
        "benign_verdict": modelarmor_v1.FilterMatchState(ben.sanitization_result.filter_match_state).name,
        "global_endpoint_rejected": str(global_rejected),
    }


def main() -> int:
    res = screen_prompt_and_prove_regional_endpoint()
    print("Solution Output:", res)
    assert res["attack_verdict"] == "MATCH_FOUND"
    assert res["benign_verdict"] == "NO_MATCH_FOUND"
    assert res["global_endpoint_rejected"] == "True"
    print("[PASS] Lesson 01.1 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
