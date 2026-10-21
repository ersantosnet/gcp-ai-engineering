#!/usr/bin/env python3
"""Lesson 06.1 Demo — Cloud Logging (`log_sanitize_operations`) & Cloud Audit Logs."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import get_attack_by_id, load_benign_prompts
from ma_lab.explain import format_verdict_summary
from ma_lab.templates import ensure_workshop_templates


def build_structured_log_entry(template_name: str, method: str, result: modelarmor_v1.SanitizationResult) -> Dict[str, Any]:
    summary = format_verdict_summary(result)
    return {
        "logName": "projects/my-gcp-project-id/logs/modelarmor.googleapis.com%2Fsanitize",
        "resource": {"type": "modelarmor.googleapis.com/Template", "labels": {"template_id": template_name.split("/")[-1]}},
        "protoPayload": {"serviceName": "modelarmor.googleapis.com", "methodName": method},
        "jsonPayload": {"sanitizationResult": summary},
    }


def main() -> int:
    cfg = get_config()
    ensure_workshop_templates(cfg)
    client = get_client(cfg.location)
    tmpl = cfg.template_path(cfg.template_baseline)

    entries: List[Dict[str, Any]] = []
    for text in (load_benign_prompts()[0].payload, get_attack_by_id("PI-001").payload, get_attack_by_id("URI-001").payload):
        r = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl,
                user_prompt_data=modelarmor_v1.DataItem(text=text),
            )
        )
        entries.append(
            build_structured_log_entry(tmpl, "google.cloud.modelarmor.v1.ModelArmor.SanitizeUserPrompt", r.sanitization_result)
        )

    matched_logs = [
        e for e in entries if e["jsonPayload"]["sanitizationResult"]["filter_match_state"] == "MATCH_FOUND"
    ]
    print(f"[CLOUD LOGGING] Total events={len(entries)} | MATCH_FOUND alerts={len(matched_logs)}")
    assert len(matched_logs) == 2
    print("\n[PASS] Lesson 06.1 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
