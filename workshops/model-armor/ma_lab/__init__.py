"""Model Armor Workshop Shared Helper Library (`ma_lab`).

Provides:
- `config`: Environment configuration (`GOOGLE_CLOUD_PROJECT`, `MODEL_ARMOR_LOCATION`, `GEMINI_MODEL`).
- `client`: Regional REP endpoint (`modelarmor.{location}.rep.googleapis.com`) vs. global FloorSetting client factory.
- `explain`: Rich color-coded `SanitizationResult` and `FloorSetting` inspector.
- `templates`: Idempotent CRUD for the 4 workshop templates and Cloud DLP inspect/deidentify templates.
- `corpus`: Loader for `data/attack_gallery.jsonl`, `data/benign_prompts.jsonl`, and in-memory 70-byte EICAR generator.
- `gemini`: Guarded Vertex AI Gemini wrapper (`gemini-3.8-flash`) with `ModelArmorConfig` and explicit pre/post sanitization.
- `retry`: Production exponential backoff with jitter for `429 RESOURCE_EXHAUSTED` and `503 UNAVAILABLE`.
- `ci_transport`: Protobuf-accurate deterministic verification helpers for `MODEL_ARMOR_CI_MOCK=1`.
"""

from .client import get_async_client, get_client, get_dlp_client, get_floor_client
from .config import WorkshopConfig, get_config
from .corpus import (
    AttackItem,
    BenignItem,
    build_eicar_bytes_in_memory,
    get_attack_by_id,
    load_attack_gallery,
    load_benign_prompts,
)
from .explain import explain_result, format_verdict_summary, extract_sdp_deidentified_text
from .gemini import GuardedGeminiChat
from .retry import call_with_backoff
from .templates import (
    WORKSHOP_TEMPLATES,
    cleanup_workshop_templates,
    ensure_sdp_templates,
    ensure_workshop_templates,
)

__all__ = [
    "AttackItem",
    "BenignItem",
    "GuardedGeminiChat",
    "WORKSHOP_TEMPLATES",
    "WorkshopConfig",
    "build_eicar_bytes_in_memory",
    "call_with_backoff",
    "cleanup_workshop_templates",
    "ensure_sdp_templates",
    "ensure_workshop_templates",
    "explain_result",
    "extract_sdp_deidentified_text",
    "format_verdict_summary",
    "get_async_client",
    "get_attack_by_id",
    "get_client",
    "get_config",
    "get_dlp_client",
    "get_floor_client",
    "load_attack_gallery",
    "load_benign_prompts",
]
