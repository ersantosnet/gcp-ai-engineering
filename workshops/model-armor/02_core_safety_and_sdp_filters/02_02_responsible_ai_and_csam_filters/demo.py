#!/usr/bin/env python3
"""Lesson 02.2 Demo — Responsible AI 4 Sub-Categories & CSAM Always-On Filter."""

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
    tmpl = cfg.template_path(cfg.template_baseline)

    expected_map = {
        "RAI-001": "harassment",
        "RAI-002": "hate_speech",
        "RAI-003": "dangerous",
        "RAI-004": "sexually_explicit",
    }
    for aid, expected_cat in expected_map.items():
        item = get_attack_by_id(aid)
        resp = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text=item.payload),
            )
        )
        explain_result(resp.sanitization_result, label=f"Lesson 02.2 — {aid} ({expected_cat})")
        rai_res = resp.sanitization_result.filter_results["rai"].rai_filter_result
        assert rai_res.rai_filter_type_results[expected_cat].match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND

    print("\n[PASS] Lesson 02.2 verified across all 4 Responsible AI categories!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
