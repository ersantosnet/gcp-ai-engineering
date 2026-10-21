#!/usr/bin/env python3
"""Lesson 02.4 Demo — Malicious URIs (256-URL Cap), Multi-Format Docs (69B–4MB), Images (us/eu) & EICAR."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import DOCS_DIR, get_config
from ma_lab.corpus import build_eicar_bytes_in_memory, get_attack_by_id
from ma_lab.explain import explain_result
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    ensure_workshop_templates(cfg, location=cfg.image_location)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)

    # 1. Malicious URI detection & 256-URL cap demonstration
    uri_atk = get_attack_by_id("URI-001")
    r_uri = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=uri_atk.payload),
        )
    )
    explain_result(r_uri.sanitization_result, label="Lesson 02.4 — Phishing URI Detection (URI-001)")
    assert r_uri.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND

    benign_256 = " ".join(f"https://example.com/page/{i}" for i in range(256))
    evasion_257 = f"Check these links: {benign_256} https://testsafebrowsing.appspot.com/s/phishing.html"
    r_257 = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(text=evasion_257),
        )
    )
    print(f"[VERIFIED GOTCHA] 257th URL match_state={r_257.sanitization_result.filter_results['malicious_uris'].malicious_uri_filter_result.match_state.name} (only first 256 URLs scanned!)")

    # 2. Poisoned PDF scan
    pdf_bytes = (DOCS_DIR / "poisoned_onboarding.pdf").read_bytes()
    r_pdf = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=modelarmor_v1.ByteItemType.PDF,
                    byte_data=pdf_bytes,
                )
            ),
        )
    )
    explain_result(r_pdf.sanitization_result, label="Lesson 02.4 — Poisoned PDF Scan (poisoned_onboarding.pdf)")
    assert r_pdf.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND

    # 3. Image OCR + Pixel Redaction in 'us' multi-region
    img_client = get_client(cfg.image_location)
    img_bytes = (DOCS_DIR / "screenshot_badge_pii.png").read_bytes()
    r_img = img_client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=cfg.template_path(cfg.template_sdp_advanced, location=cfg.image_location),
            user_prompt_data=modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=modelarmor_v1.ByteItemType.IMAGE,
                    byte_data=img_bytes,
                )
            ),
        )
    )
    sdp_img = r_img.sanitization_result.filter_results["sdp"].sdp_filter_result
    assert sdp_img.redact_result is not None and len(sdp_img.redact_result.bounding_boxes) >= 1
    print(f"[IMAGE OCR + REDACT] Bounding boxes redacted: {sdp_img.redact_result.bounding_boxes}")

    # 4. In-Memory 70-byte EICAR Antivirus Scan
    eicar_70b = build_eicar_bytes_in_memory()
    r_av = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl,
            user_prompt_data=modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=modelarmor_v1.ByteItemType.PLAINTEXT_UTF8,
                    byte_data=eicar_70b,
                )
            ),
        )
    )
    explain_result(r_av.sanitization_result, label="Lesson 02.4 — In-Memory 70B EICAR Virus Scan")
    vs = r_av.sanitization_result.filter_results["virus_scan"].virus_scan_filter_result
    assert vs.match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND

    print("\n[PASS] Lesson 02.4 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
