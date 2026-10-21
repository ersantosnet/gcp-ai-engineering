#!/usr/bin/env python3
"""Lesson 01.2 Solution — Template Lifecycle CRUD & Custom Error Metadata."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import format_verdict_summary


def lifecycle_crud_template_demo() -> Dict[str, object]:
    cfg = get_config()
    client = get_client(cfg.location)
    tid = "ma-ws-ex0102"
    tmpl = client.create_template(
        modelarmor_v1.CreateTemplateRequest(
            parent=cfg.parent_path(),
            template_id=tid,
            template=modelarmor_v1.Template(
                filter_config=modelarmor_v1.FilterConfig(
                    pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                        filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.ENABLED,
                        confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                    )
                ),
                template_metadata=modelarmor_v1.TemplateMetadata(
                    enforcement_type=modelarmor_v1.EnforcementType.INSPECT_ONLY,
                ),
            ),
        )
    )
    initial_mode = tmpl.template_metadata.enforcement_type.name
    tmpl.template_metadata.enforcement_type = modelarmor_v1.EnforcementType.INSPECT_AND_BLOCK
    tmpl.template_metadata.custom_prompt_safety_error_code = 4099
    tmpl.template_metadata.custom_prompt_safety_error_message = "Blocked by Ex 01.2"
    updated = client.update_template(modelarmor_v1.UpdateTemplateRequest(template=tmpl))

    resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=updated.name,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-001").payload),
        )
    )
    summary = format_verdict_summary(resp.sanitization_result)
    client.delete_template(name=updated.name)
    return {
        "initial_mode": initial_mode,
        "updated_mode": updated.template_metadata.enforcement_type.name,
        "custom_error_code": summary["custom_error_code"],
        "match_state": summary["filter_match_state"],
    }


def main() -> int:
    res = lifecycle_crud_template_demo()
    print("Solution Output:", res)
    assert res["initial_mode"] == "INSPECT_ONLY"
    assert res["updated_mode"] == "INSPECT_AND_BLOCK"
    assert res["custom_error_code"] == 4099
    assert res["match_state"] == "MATCH_FOUND"
    print("[PASS] Lesson 01.2 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
