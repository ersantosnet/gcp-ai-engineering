#!/usr/bin/env python3
"""Lesson 02.4 Solution — Scan URI, PDF, Image (us multi-region), and In-Memory 70B EICAR."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import DOCS_DIR, get_config
from ma_lab.corpus import build_eicar_bytes_in_memory, get_attack_by_id
from ma_lab.templates import ensure_workshop_templates


def scan_uri_document_image_and_eicar() -> Dict[str, object]:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    ensure_workshop_templates(cfg, location=cfg.image_location)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)

    r_uri = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("URI-001").payload),
        )
    )
    r_pdf = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=modelarmor_v1.ByteItemType.PDF,
                    byte_data=(DOCS_DIR / "poisoned_onboarding.pdf").read_bytes(),
                )
            ),
        )
    )
    img_client = get_client(cfg.image_location)
    r_img = img_client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_sdp_advanced, location=cfg.image_location),
            user_prompt_data=modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=modelarmor_v1.ByteItemType.IMAGE,
                    byte_data=(DOCS_DIR / "screenshot_badge_pii.png").read_bytes(),
                )
            ),
        )
    )
    r_av = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=modelarmor_v1.ByteItemType.PLAINTEXT_UTF8,
                    byte_data=build_eicar_bytes_in_memory(),
                )
            ),
        )
    )
    return {
        "uri_match": modelarmor_v1.FilterMatchState(r_uri.sanitization_result.filter_match_state).name,
        "pdf_match": modelarmor_v1.FilterMatchState(r_pdf.sanitization_result.filter_match_state).name,
        "image_boxes": len(r_img.sanitization_result.filter_results["sdp"].sdp_filter_result.redact_result.bounding_boxes),
        "eicar_virus_names": r_av.sanitization_result.filter_results["virus_scan"].virus_scan_filter_result.virus_details[0].names,
    }


def main() -> int:
    res = scan_uri_document_image_and_eicar()
    print("Solution Output:", res)
    assert res["uri_match"] == "MATCH_FOUND"
    assert res["pdf_match"] == "MATCH_FOUND"
    assert int(res["image_boxes"]) >= 1
    assert "EICAR-Test-File" in res["eicar_virus_names"]
    print("[PASS] Lesson 02.4 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
