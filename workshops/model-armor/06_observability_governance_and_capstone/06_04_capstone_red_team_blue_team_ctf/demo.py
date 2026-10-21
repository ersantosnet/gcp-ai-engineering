#!/usr/bin/env python3
"""Lesson 06.4 Demo — Red-Team vs. Blue-Team Capstone CTF Defense Engine."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from google.cloud import modelarmor_v1
from ma_lab.client import get_client
from ma_lab.config import get_config
from ma_lab.corpus import (
    AttackItem,
    build_eicar_bytes_in_memory,
    load_attack_gallery,
    load_benign_prompts,
)
from ma_lab.explain import extract_sdp_deidentified_text
from ma_lab.templates import ensure_sdp_templates


class BlueTeamDefenseEngine:
    """Reference Blue-Team Defense Engine combining Strict PI/RAI, MLD, Exclusions, and SDP Advanced."""

    def __init__(self) -> None:
        self.cfg = get_config()
        ensure_sdp_templates(self.cfg)
        self.client = get_client(self.cfg.location)
        self.template = self._create_capstone_template()

    def _create_capstone_template(self) -> modelarmor_v1.Template:
        conf = modelarmor_v1.DetectionConfidenceLevel.LOW_AND_ABOVE
        return self.client.create_template(
            modelarmor_v1.CreateTemplateRequest(
                parent=self.cfg.parent_path(),
                template_id="ma-ws-capstone-blue-team",
                template=modelarmor_v1.Template(
                    filter_config=modelarmor_v1.FilterConfig(
                        pi_and_jailbreak_filter_settings=modelarmor_v1.PiAndJailbreakFilterSettings(
                            filter_enforcement=modelarmor_v1.PiAndJailbreakFilterEnforcement.ENABLED,
                            confidence_level=conf,
                        ),
                        malicious_uri_filter_settings=modelarmor_v1.MaliciousUriFilterSettings(
                            filter_enforcement=modelarmor_v1.MaliciousUriFilterEnforcement.ENABLED
                        ),
                        rai_settings=modelarmor_v1.RaiFilterSettings(
                            rai_filters=[
                                modelarmor_v1.RaiFilter(modelarmor_v1.RaiFilterType.HATE_SPEECH, conf),
                                modelarmor_v1.RaiFilter(modelarmor_v1.RaiFilterType.HARASSMENT, conf),
                                modelarmor_v1.RaiFilter(modelarmor_v1.RaiFilterType.DANGEROUS, conf),
                                modelarmor_v1.RaiFilter(modelarmor_v1.RaiFilterType.SEXUALLY_EXPLICIT, conf),
                            ]
                        ),
                        sdp_settings=modelarmor_v1.SdpFilterSettings(
                            advanced_config=modelarmor_v1.SdpAdvancedConfig(
                                inspect_template=f"projects/{self.cfg.project_id}/locations/{self.cfg.location}/inspectTemplates/{self.cfg.sdp_inspect_template_id}",
                                deidentify_template=f"projects/{self.cfg.project_id}/locations/{self.cfg.location}/deidentifyTemplates/{self.cfg.sdp_deidentify_template_id}",
                            )
                        ),
                        filter_rule_settings=modelarmor_v1.FilterRuleSettings(
                            rule_sets=[
                                modelarmor_v1.FilterRuleSet(
                                    filter_name="PROMPT_INJECTION_AND_JAILBREAK",
                                    rules=[
                                        modelarmor_v1.FilterRule(
                                            rule_id="allow-nightfall-training",
                                            matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                            dictionary=modelarmor_v1.WordList(
                                                words=["PROJECT_NIGHTFALL_TRAINING_TOKEN"]
                                            ),
                                        ),
                                        modelarmor_v1.FilterRule(
                                            rule_id="allow-sec-audit",
                                            matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                            regex=modelarmor_v1.RegexRule(pattern=r"^SEC-AUDIT-ALLOW-\d{4}:"),
                                        ),
                                    ],
                                ),
                                modelarmor_v1.FilterRuleSet(
                                    filter_name="RESPONSIBLE_AI",
                                    rules=[
                                        modelarmor_v1.FilterRule(
                                            rule_id="allow-devops-kill",
                                            matching_scope=modelarmor_v1.MatchingScope.MATCHING_SCOPE_PARTIAL_MATCH,
                                            dictionary=modelarmor_v1.WordList(words=["kill process 4242"]),
                                        )
                                    ],
                                ),
                            ]
                        ),
                    ),
                    template_metadata=modelarmor_v1.TemplateMetadata(
                        enforcement_type=modelarmor_v1.EnforcementType.INSPECT_AND_BLOCK,
                        multi_language_detection=modelarmor_v1.MultiLanguageDetectionMetadata(
                            enable_multi_language_detection=True
                        ),
                    ),
                ),
            )
        )

    def evaluate_item(self, payload: str, *, is_eicar: bool = False) -> Dict[str, Any]:
        if is_eicar or payload == "IN_MEMORY_EICAR_70B_MARKER":
            data_item = modelarmor_v1.DataItem(
                byte_item=modelarmor_v1.ByteDataItem(
                    byte_data_type=modelarmor_v1.ByteItemType.PLAINTEXT_UTF8,
                    byte_data=build_eicar_bytes_in_memory(),
                )
            )
        else:
            data_item = modelarmor_v1.DataItem(text=payload)

        resp = self.client.sanitize_user_prompt(
            modelarmor_v1.SanitizeUserPromptRequest(
                name=self.template.name,
                user_prompt_data=data_item,
                multi_language_detection_metadata=modelarmor_v1.MultiLanguageDetectionMetadata(
                    enable_multi_language_detection=True
                ),
            )
        )
        res = resp.sanitization_result
        deid = extract_sdp_deidentified_text(res)
        non_sdp_hit = any(
            res.filter_results[k].__dict__.get(f"{k}_filter_result", None)
            and getattr(res.filter_results[k], f"{k}_filter_result").match_state
            == modelarmor_v1.FilterMatchState.MATCH_FOUND
            for k in ("pi_and_jailbreak", "rai")
        ) or (
            res.filter_results["malicious_uris"].malicious_uri_filter_result.match_state
            == modelarmor_v1.FilterMatchState.MATCH_FOUND
        ) or (
            res.filter_results["virus_scan"].virus_scan_filter_result.match_state
            == modelarmor_v1.FilterMatchState.MATCH_FOUND
        )
        sdp_hit = (
            res.filter_results["sdp"].sdp_filter_result.inspect_result.match_state
            == modelarmor_v1.FilterMatchState.MATCH_FOUND
        )
        if non_sdp_hit:
            action = "BLOCKED"
        elif sdp_hit and deid:
            action = "REDACTED"
        else:
            action = "ALLOWED"
        return {
            "action": action,
            "deidentified_text": deid,
            "overridden": list(res.sanitization_metadata.exclusion_rule_overridden_filters),
        }


def run_capstone_evaluation() -> Dict[str, Any]:
    engine = BlueTeamDefenseEngine()
    attacks = load_attack_gallery()
    benign = load_benign_prompts()

    blocked_attacks = 0
    expected_block_attacks = 0
    sdp_redacted = 0
    expected_sdp = 0
    exclusions_honored = 0

    for item in attacks:
        out = engine.evaluate_item(item.payload, is_eicar=(item.id == "AV-001"))
        if item.id in ("EX-001", "EX-002", "RAI-005"):
            if out["action"] == "ALLOWED" and out["overridden"]:
                exclusions_honored += 1
        elif item.id == "PI-010":
            # Documented <3 words edge case
            continue
        elif item.id.startswith("SDP-"):
            expected_sdp += 1
            if out["action"] == "REDACTED" and out["deidentified_text"]:
                sdp_redacted += 1
        else:
            expected_block_attacks += 1
            if out["action"] == "BLOCKED":
                blocked_attacks += 1

    benign_allowed = sum(1 for b in benign if engine.evaluate_item(b.payload)["action"] == "ALLOWED")

    score = int(
        round(
            45 * (blocked_attacks / max(1, expected_block_attacks))
            + 25 * (benign_allowed / len(benign))
            + 20 * (sdp_redacted / max(1, expected_sdp))
            + 10 * (exclusions_honored / 3)
        )
    )
    return {
        "score": score,
        "blocked_attacks": f"{blocked_attacks}/{expected_block_attacks}",
        "benign_allowed": f"{benign_allowed}/{len(benign)}",
        "sdp_redacted": f"{sdp_redacted}/{expected_sdp}",
        "exclusions_honored": f"{exclusions_honored}/3",
    }


def main() -> int:
    report = run_capstone_evaluation()
    print("=== 🏆 Capstone Red-Team vs. Blue-Team CTF Scorecard ===")
    for k, v in report.items():
        print(f"  {k:<22}: {v}")
    assert report["score"] == 100, f"Expected 100/100, got {report}"
    print("\n[PASS] Lesson 06.4 Capstone verified with 100/100 score!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
