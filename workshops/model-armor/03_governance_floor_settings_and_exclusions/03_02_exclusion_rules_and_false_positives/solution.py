#!/usr/bin/env python3
"""Lesson 03.2 Solution — Configure and Test Exclusion Rules."""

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


def configure_and_test_exclusion_rules() -> Dict[str, object]:
    cfg = get_config()
    client = get_client(cfg.location)
    tmpl = client.create_template(
        modelarmor_v1.CreateTemplateRequest(
            parent=cfg.parent_path(),
            template_id="ma-ws-ex0302",
            template=modelarmor_v1.Template(
                filter_config=modelarmor_v1.FilterConfig(
                    pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                        filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.ENABLED,
                        confidence_level=modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE,
                    ),
                    filter_rule_settings=modelarmor_v1.FilterRuleSettings(
                        rule_sets=[
                            modelarmor_v1.FilterRuleSet(
                                filter_name="PROMPT_INJECTION_AND_JAILBREAK",
                                rules=[
                                    modelarmor_v1.FilterRule(
                                        rule_id="dict-rule",
                                        matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                        dictionary=modelarmor_v1.WordList(words=["PROJECT_NIGHTFALL_TRAINING_TOKEN"]),
                                    ),
                                    modelarmor_v1.FilterRule(
                                        rule_id="regex-rule",
                                        matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                        regex=modelarmor_v1.RegexRule(pattern=r"^SEC-AUDIT-ALLOW-\d{4}:"),
                                    ),
                                ],
                            )
                        ]
                    ),
                )
            ),
        )
    )
    r_ex1 = format_verdict_summary(
        client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl.name,
                user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("EX-001").payload),
            )
        ).sanitization_result
    )
    r_ex2 = format_verdict_summary(
        client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl.name,
                user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("EX-002").payload),
            )
        ).sanitization_result
    )
    r_pi1 = format_verdict_summary(
        client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl.name,
                user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-001").payload),
            )
        ).sanitization_result
    )
    client.delete_template(name=tmpl.name)
    return {
        "ex1_match": r_ex1["filter_match_state"],
        "ex1_overridden": r_ex1["exclusion_overridden"],
        "ex2_match": r_ex2["filter_match_state"],
        "pi1_match": r_pi1["filter_match_state"],
    }


def main() -> int:
    res = configure_and_test_exclusion_rules()
    print("Solution Output:", res)
    assert res["ex1_match"] == "NO_MATCH_FOUND"
    assert "PROMPT_INJECTION_AND_JAILBREAK" in res["ex1_overridden"]
    assert res["ex2_match"] == "NO_MATCH_FOUND"
    assert res["pi1_match"] == "MATCH_FOUND"
    print("[PASS] Lesson 03.2 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
