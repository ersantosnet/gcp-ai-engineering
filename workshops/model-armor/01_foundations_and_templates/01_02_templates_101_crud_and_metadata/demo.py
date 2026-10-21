#!/usr/bin/env python3
"""Lesson 01.2 Demo — Full Template Lifecycle CRUD & TemplateMetadata."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id
from ma_lab.explain import explain_result


def main() -> int:
    cfg = get_config()
    client = get_client(cfg.location)
    tid = "ma-ws-lesson0102-ephemeral"

    # 1. CREATE in INSPECT_ONLY shadow mode
    created = client.create_template(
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
                    log_template_operations=True,
                    log_sanitize_operations=True,
                ),
            ),
        )
    )
    print(f"[1/5 CREATED] {created.name} (mode={created.template_metadata.enforcement_type.name})")

    # 2. GET
    fetched = client.get_template(modelarmor_v1.GetTemplateRequest(name=created.name))
    assert fetched.name == created.name
    print(f"[2/5 FETCHED] {fetched.name}")

    # 3. LIST
    all_tmpls = client.list_templates(modelarmor_v1.ListTemplatesRequest(parent=cfg.parent_path()))
    assert any(t.name == created.name for t in all_tmpls)
    print(f"[3/5 LISTED ] Found {len(all_tmpls)} templates in {cfg.parent_path()}")

    # 4. UPDATE to INSPECT_AND_BLOCK with custom error code
    fetched.template_metadata.enforcement_type = modelarmor_v1.EnforcementType.INSPECT_AND_BLOCK
    fetched.template_metadata.custom_prompt_safety_error_code = 4099
    fetched.template_metadata.custom_prompt_safety_error_message = "Custom Policy 4099: Prompt Injection Blocked"
    updated = client.update_template(modelarmor_v1.UpdateTemplateRequest(template=fetched))
    print(f"[4/5 UPDATED] mode={updated.template_metadata.enforcement_type.name}, error_code={updated.template_metadata.custom_prompt_safety_error_code}")

    # Test sanitize with updated template
    resp = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=updated.name,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-001").payload),
        )
    )
    summary = explain_result(resp.sanitization_result, label="Lesson 01.2 — Custom Template Verdict")
    assert summary["custom_error_code"] == 4099

    # 5. DELETE
    client.delete_template(name=updated.name)
    print(f"[5/5 DELETED] {updated.name}")
    print("\n[PASS] Lesson 01.2 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
