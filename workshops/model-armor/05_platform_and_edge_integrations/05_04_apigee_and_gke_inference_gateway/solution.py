#!/usr/bin/env python3
"""Lesson 05.4 Solution — Render and Test Apigee & GKE Edge Gateway Policies."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo import build_apigee_sanitize_prompt_xml
from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.templates import ensure_workshop_templates


def render_and_test_edge_gateway_policies() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    tmpl = cfg.template_path(cfg.template_baseline)
    xml = build_apigee_sanitize_prompt_xml(tmpl)

    client = get_client(cfg.location)
    resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("APIGEE-001").payload),
        )
    )
    return {
        "has_template_tag": f"<TemplateName>{tmpl}</TemplateName>" in xml,
        "edge_attack_blocked": resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND,
    }


def main() -> int:
    res = render_and_test_edge_gateway_policies()
    print("Solution Output:", res)
    assert res == {"has_template_tag": True, "edge_attack_blocked": True}
    print("[PASS] Lesson 05.4 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
