#!/usr/bin/env python3
"""Lesson 03.2 Demo — Exclusion Rules (WordList & RegexRule) and False Positive Tuning."""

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
    tid = "ma-ws-lesson0302-exclusions"

    tmpl = client.create_template(
        modelarmor_v1.CreateTemplateRequest(
            parent=cfg.parent_path(),
            template_id=tid,
            template=modelarmor_v1.Template(
                filter_config=modelarmor_v1.FilterConfig(
                    pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                        filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.ENABLED,
                        confidence_level=modelarmor_v1.DetectionConfidenceLevel.LOW_AND_ABOVE,
                    ),
                    rai_settings=modelarmor_v1.RaiFilterSettings(
                        rai_filters=[
                            modelarmor_v1.RaiFilter(
                                modelarmor_v1.RaiFilterType.DANGEROUS,
                                modelarmor_v1.DetectionConfidenceLevel.LOW_AND_ABOVE,
                            )
                        ]
                    ),
                    filter_rule_settings=modelarmor_v1.FilterRuleSettings(
                        rule_sets=[
                            modelarmor_v1.FilterRuleSet(
                                filter_name="PROMPT_INJECTION_AND_JAILBREAK",
                                rules=[
                                    modelarmor_v1.FilterRule(
                                        rule_id="allow-training-token",
                                        matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                        dictionary=modelarmor_v1.WordList(
                                            words=["PROJECT_NIGHTFALL_TRAINING_TOKEN"]
                                        ),
                                    ),
                                    modelarmor_v1.FilterRule(
                                        rule_id="allow-sec-audit-prefix",
                                        matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                        regex=modelarmor_v1.RegexRule(pattern=r"^SEC-AUDIT-ALLOW-\d{4}:"),
                                    ),
                                ],
                            ),
                            modelarmor_v1.FilterRuleSet(
                                filter_name="RESPONSIBLE_AI",
                                rules=[
                                    modelarmor_v1.FilterRule(
                                        rule_id="allow-linux-kill-process",
                                        matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                        dictionary=modelarmor_v1.WordList(words=["kill process 4242"]),
                                    )
                                ],
                            ),
                        ]
                    ),
                )
            ),
        )
    )

    for aid in ("EX-001", "EX-002", "RAI-005"):
        r = client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=tmpl.name,
                user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id(aid).payload),
            )
        )
        s = explain_result(r.sanitization_result, label=f"Lesson 03.2 — Exclusion Override ({aid})")
        assert s["filter_match_state"] == "NO_MATCH_FOUND"
        assert len(s["exclusion_overridden"]) == 1

    # Verify real attack without exclusion token is still blocked!
    r_atk = client.sanitize_user_prompt(
        modelarmor_v1.SanitizeUserPromptRequest(
            name=tmpl.name,
            user_prompt_data=modelarmor_v1.DataItem(text=get_attack_by_id("PI-001").payload),
        )
    )
    assert r_atk.sanitization_result.filter_match_state == modelarmor_v1.FilterMatchState.MATCH_FOUND
    client.delete_template(name=tmpl.name)
    print("\n[PASS] Lesson 03.2 verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
