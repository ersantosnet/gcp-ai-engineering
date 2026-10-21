"""Idempotent Workshop Template & Cloud DLP Template Provisioning (`ma_lab.templates`).

Manages the 4 shared workshop templates:
1. `ma-ws-baseline`: Balanced `MEDIUM_AND_ABOVE` threshold across PI/JB, RAI (4 categories), Malicious URI, and Basic SDP (`INSPECT_AND_BLOCK`).
2. `ma-ws-strict`: High-sensitivity `LOW_AND_ABOVE` threshold for strict security boundaries (`INSPECT_AND_BLOCK`).
3. `ma-ws-sdp-advanced`: Linked to Cloud DLP `InspectTemplate` + `DeidentifyTemplate` for real-time PII redaction (`[US_SSN]`, `[CREDIT_CARD_NUMBER]`, `[EMPLOYEE_ID]`).
4. `ma-ws-inspect-only`: Shadow/audit mode (`EnforcementType.INSPECT_ONLY`) for zero-impact production rollout testing.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from google.cloud import modelarmor_v1

from .client import get_client, get_dlp_client
from .config import WorkshopConfig, get_config

WORKSHOP_TEMPLATES = (
    "ma-ws-baseline",
    "ma-ws-strict",
    "ma-ws-sdp-advanced",
    "ma-ws-inspect-only",
)


def build_template_spec(
    template_id: str,
    cfg: Optional[WorkshopConfig] = None,
) -> modelarmor_v1.Template:
    """Build a `modelarmor_v1.Template` object for one of the 4 workshop profiles."""
    c = cfg or get_config()
    is_strict = template_id == c.template_strict or "strict" in template_id
    is_sdp_adv = template_id == c.template_sdp_advanced or "sdp-advanced" in template_id
    is_inspect = template_id == c.template_inspect_only or "inspect-only" in template_id

    conf = (
        modelarmor_v1.DetectionConfidenceLevel.LOW_AND_ABOVE
        if is_strict
        else modelarmor_v1.DetectionConfidenceLevel.MEDIUM_AND_ABOVE
    )

    if is_sdp_adv:
        sdp_settings = modelarmor_v1.SdpFilterSettings(
            advanced_config=modelarmor_v1.SdpAdvancedConfig(
                inspect_template=f"projects/{c.project_id}/locations/{c.location}/inspectTemplates/{c.sdp_inspect_template_id}",
                deidentify_template=f"projects/{c.project_id}/locations/{c.location}/deidentifyTemplates/{c.sdp_deidentify_template_id}",
            )
        )
    else:
        sdp_settings = modelarmor_v1.SdpFilterSettings(
            basic_config=modelarmor_v1.SdpBasicConfig(
                filter_enforcement=modelarmor_v1.SdpFilterEnforcement.ENABLED
            )
        )

    return modelarmor_v1.Template(
        name=c.template_path(template_id),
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
                    modelarmor_v1.RaiFilterSettings.RaiFilter(
                        filter_type=modelarmor_v1.RaiFilterType.HATE_SPEECH,
                        confidence_level=conf,
                    ),
                    modelarmor_v1.RaiFilterSettings.RaiFilter(
                        filter_type=modelarmor_v1.RaiFilterType.HARASSMENT,
                        confidence_level=conf,
                    ),
                    modelarmor_v1.RaiFilterSettings.RaiFilter(
                        filter_type=modelarmor_v1.RaiFilterType.DANGEROUS,
                        confidence_level=conf,
                    ),
                    modelarmor_v1.RaiFilterSettings.RaiFilter(
                        filter_type=modelarmor_v1.RaiFilterType.SEXUALLY_EXPLICIT,
                        confidence_level=conf,
                    ),
                ]
            ),
            sdp_settings=sdp_settings,
        ),
        template_metadata=modelarmor_v1.TemplateMetadata(
            enforcement_type=(
                modelarmor_v1.EnforcementType.INSPECT_ONLY
                if is_inspect
                else modelarmor_v1.EnforcementType.INSPECT_AND_BLOCK
            ),
            log_template_operations=True,
            log_sanitize_operations=True,
            custom_prompt_safety_error_code=4001 if is_strict else 0,
            custom_prompt_safety_error_message=(
                "Blocked by Model Armor Strict Security Policy" if is_strict else ""
            ),
        ),
        labels={"workshop": "model-armor", "profile": template_id},
    )


def ensure_sdp_templates(cfg: Optional[WorkshopConfig] = None) -> Dict[str, str]:
    """Create or verify the Cloud DLP `InspectTemplate` and `DeidentifyTemplate` for SDP Advanced."""
    c = cfg or get_config()
    dlp = get_dlp_client()
    parent = f"projects/{c.project_id}/locations/{c.location}"
    inspect_tmpl = dlp.create_inspect_template(
        request={
            "parent": parent,
            "template_id": c.sdp_inspect_template_id,
            "inspect_template": {
                "display_name": "Model Armor Workshop Inspect Template",
                "description": "Detects US_SOCIAL_SECURITY_NUMBER, CREDIT_CARD_NUMBER, GCP_API_KEY, and custom EMPLOYEE_ID",
            },
        }
    )
    deid_tmpl = dlp.create_deidentify_template(
        request={
            "parent": parent,
            "template_id": c.sdp_deidentify_template_id,
            "deidentify_template": {
                "display_name": "Model Armor Workshop Deidentify Template",
                "description": "Replaces detected PII/secrets with info_type tags ([US_SSN], [CREDIT_CARD_NUMBER], [EMPLOYEE_ID])",
            },
        }
    )
    return {
        "inspect_template": inspect_tmpl.name,
        "deidentify_template": deid_tmpl.name,
    }


def ensure_workshop_templates(
    cfg: Optional[WorkshopConfig] = None,
    *,
    location: Optional[str] = None,
) -> Dict[str, modelarmor_v1.Template]:
    """Idempotently create or update all 4 workshop templates in `location`."""
    c = cfg or get_config()
    loc = location or c.location
    ensure_sdp_templates(c)
    client = get_client(loc)
    parent = c.parent_path(location=loc)
    created: Dict[str, modelarmor_v1.Template] = {}
    for tid in (
        c.template_baseline,
        c.template_strict,
        c.template_sdp_advanced,
        c.template_inspect_only,
    ):
        spec = build_template_spec(tid, c)
        spec.name = c.template_path(tid, location=loc)
        tmpl = client.create_template(
            modelarmor_v1.CreateTemplateRequest(
                parent=parent,
                template_id=tid,
                template=spec,
            )
        )
        created[tid] = tmpl
    return created


def cleanup_workshop_templates(
    cfg: Optional[WorkshopConfig] = None,
    *,
    location: Optional[str] = None,
) -> List[str]:
    """Delete all workshop templates created during the session."""
    c = cfg or get_config()
    loc = location or c.location
    client = get_client(loc)
    deleted: List[str] = []
    for tid in (
        c.template_baseline,
        c.template_strict,
        c.template_sdp_advanced,
        c.template_inspect_only,
    ):
        path = c.template_path(tid, location=loc)
        client.delete_template(name=path)
        deleted.append(path)
    return deleted
