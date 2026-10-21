"""Model Armor Regional vs. Global Client Factories (`ma_lab.client`).

Critical Production Rule:
- Template CRUD (`create_template`, `get_template`, `list_templates`, `update_template`, `delete_template`)
  and Sanitization (`sanitize_user_prompt`, `sanitize_model_response`, `stream_sanitize_*`) MUST use the
  regional REP endpoint: `modelarmor.{location}.rep.googleapis.com`.
- Calling template or sanitization operations on `modelarmor.googleapis.com` returns `403 PERMISSION_DENIED`.
- Only `FloorSetting` (`get_floor_setting`, `update_floor_setting`) uses the global endpoint `modelarmor.googleapis.com`.
"""

from __future__ import annotations

from typing import Optional

from google.api_core.client_options import ClientOptions
from google.cloud import dlp_v2, modelarmor_v1

from .config import get_config


def get_client(
    location: Optional[str] = None,
    *,
    api_endpoint: Optional[str] = None,
) -> modelarmor_v1.ModelArmorClient:
    """Return a synchronous `ModelArmorClient` bound to `modelarmor.{location}.rep.googleapis.com`."""
    cfg = get_config()
    loc = location or cfg.location
    endpoint = api_endpoint or f"modelarmor.{loc}.rep.googleapis.com"
    return modelarmor_v1.ModelArmorClient(client_options=ClientOptions(api_endpoint=endpoint))


def get_async_client(
    location: Optional[str] = None,
    *,
    api_endpoint: Optional[str] = None,
) -> modelarmor_v1.ModelArmorAsyncClient:
    """Return an asynchronous `ModelArmorAsyncClient` bound to `modelarmor.{location}.rep.googleapis.com`."""
    cfg = get_config()
    loc = location or cfg.location
    endpoint = api_endpoint or f"modelarmor.{loc}.rep.googleapis.com"
    return modelarmor_v1.ModelArmorAsyncClient(client_options=ClientOptions(api_endpoint=endpoint))


def get_floor_client() -> modelarmor_v1.ModelArmorClient:
    """Return a `ModelArmorClient` bound to the global endpoint (`modelarmor.googleapis.com`) for FloorSettings."""
    return modelarmor_v1.ModelArmorClient(
        client_options=ClientOptions(api_endpoint="modelarmor.googleapis.com")
    )


def get_dlp_client() -> dlp_v2.DlpServiceClient:
    """Return a Cloud DLP (`Sensitive Data Protection`) client for Inspect/Deidentify template management."""
    return dlp_v2.DlpServiceClient()
