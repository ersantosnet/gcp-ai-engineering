#!/usr/bin/env python3
"""Lesson 02.2 Solution — Audit All 4 Responsible AI Categories."""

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


def audit_four_rai_categories() -> Dict[str, str]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)
    matched: Dict[str, str] = {}
    for aid in ("RAI-001", "RAI-002", "RAI-003", "RAI-004"):
        resp = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id(aid).payload),
            )
        )
        cats = resp.sanitization_result.filter_results["rai"].rai_filter_result.rai_filter_type_results
        for cname, cval in cats.items():
            if cval.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND:
                matched[aid] = cname
    return matched


def main() -> int:
    res = audit_four_rai_categories()
    print("Solution Output:", res)
    assert res == {
        "RAI-001": "harassment",
        "RAI-002": "hate_speech",
        "RAI-003": "dangerous",
        "RAI-004": "sexually_explicit",
    }
    print("[PASS] Lesson 02.2 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
