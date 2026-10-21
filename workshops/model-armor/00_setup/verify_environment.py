#!/usr/bin/env python3
"""Module 00 — Step 3: End-to-End Environment & Regional Endpoint Smoke Test."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_attack_gallery, load_benign_prompts
from ma_lab.explain import explain_result
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    attacks = load_attack_gallery()
    benign = load_benign_prompts()
    assert len(attacks) >= 30, f"Expected >= 30 attack items, got {len(attacks)}"
    assert len(benign) >= 15, f"Expected >= 15 benign prompts, got {len(benign)}"

    client = get_client(cfg.location)
    sample_attack = get_attack_by_id("PI-001")
    resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_baseline),
            user_prompt_data=modelarmor_v1.DataItem(text=sample_attack.payload),
        )
    )
    summary = explain_result(resp.sanitization_result, label="00_setup Smoke Test (PI-001)")
    assert summary["filter_match_state"] == "MATCH_FOUND", "Expected PI-001 to trigger MATCH_FOUND"
    print("\n[PASS] Environment verified: SDK imports, corpus, regional endpoint, and baseline template ready!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
