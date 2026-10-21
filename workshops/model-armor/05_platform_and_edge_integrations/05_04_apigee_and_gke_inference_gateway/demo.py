#!/usr/bin/env python3
"""Lesson 05.4 Demo — Apigee Shared Flow Policies & GKE Inference Gateway Integration."""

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


def build_apigee_sanitize_prompt_xml(template_path: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<SanitizeUserPrompt async="false" continueOnError="false" enabled="true" name="MA-Sanitize-Prompt">\n'
        "  <DisplayName>Model Armor Sanitize User Prompt</DisplayName>\n"
        f"  <TemplateName>{template_path}</TemplateName>\n"
        "  <UserPromptSource>{request.content}</UserPromptSource>\n"
        "</SanitizeUserPrompt>"
    )


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    tmpl = cfg.template_path(cfg.template_baseline)

    xml_policy = build_apigee_sanitize_prompt_xml(tmpl)
    print("=== 📄 Apigee SanitizeUserPrompt Policy XML ===")
    print(xml_policy)

    client = get_client(cfg.location)
    atk = get_attack_by_id("APIGEE-001")
    resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=atk.payload),
        )
    )
    explain_result(resp.sanitization_result, label="Lesson 05.4 — Apigee / GKE Edge Interception (APIGEE-001)")
    assert resp.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND
    print("\n[PASS] Lesson 05.4 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
