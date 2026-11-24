# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Step-0 Google Cloud authentication, API enablement, and Vertex AI model preflight."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import (
    PROJECT_ID_RE,
    AdkLabConfig,
    is_placeholder_project,
    resolve_model_location,
)
from adk_lab.sanitizer import sanitize_text

CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"
DEFAULT_REQUIRED_APIS: tuple[str, ...] = (
    "aiplatform.googleapis.com",
    "bigquery.googleapis.com",
    "storage.googleapis.com",
    "serviceusage.googleapis.com",
)
_COUNT_TOKENS_PAYLOAD: dict[str, Any] = {
    "contents": [{"role": "user", "parts": [{"text": "ping"}]}],
}


_GOOGLE_PUBLISHER_PREFIX = "publishers/google/models/"


def _aiplatform_host(location: str) -> str:
    norm_loc = (location or "").strip().lower()
    return (
        "aiplatform.googleapis.com"
        if norm_loc == "global"
        else f"{norm_loc}-aiplatform.googleapis.com"
    )


def _publisher_model_id(model: str) -> str:
    cleaned = (model or "").strip().lstrip("/")
    lowered = cleaned.lower()
    if lowered.startswith(_GOOGLE_PUBLISHER_PREFIX):
        return cleaned[len(_GOOGLE_PUBLISHER_PREFIX) :].strip()
    if lowered.startswith("models/"):
        return cleaned[len("models/") :].strip()
    return cleaned


def _extract_session_secrets(session: Any) -> tuple[str, ...]:
    creds = getattr(session, "credentials", None)
    token = getattr(creds, "token", None)
    if isinstance(token, str) and token.strip():
        return (token.strip(),)
    return ()


def _merge_session_secrets(before: tuple[str, ...], session: Any) -> tuple[str, ...]:
    return tuple(dict.fromkeys((*before, *_extract_session_secrets(session))))


def _is_embedding_count_tokens_rejection(model_id: str, response_text: str) -> bool:
    """Return True when HTTP 400 from `:countTokens` indicates an embedding model."""
    lowered_text = (response_text or "").lower()
    lowered_model = model_id.lower()
    if "embedding model" in lowered_text:
        return True
    if "embedding" in lowered_model and "counttokens" in lowered_text:
        return True
    return "counttokens" in lowered_text and "embedding" in lowered_text


class AdkPreflightError(RuntimeError):
    """Raised when GCP project configuration, ADC, API enablement, or model lookup fails."""

    def __init__(self, message: str, *, exit_code: int = 2, hint: str = "") -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.hint = hint


def _setup_guidance() -> str:
    return (
        "Setup live Google Cloud credentials in your workshop `.env` (or shell):\n"
        "  export GOOGLE_CLOUD_PROJECT=<your-gcp-project-id>\n"
        "  export GOOGLE_CLOUD_LOCATION=us-central1\n"
        "  export GOOGLE_GENAI_USE_ENTERPRISE=TRUE\n"
        "  export GOOGLE_GENAI_USE_VERTEXAI=TRUE\n"
        "  gcloud auth application-default login\n"
        "Or run deterministically without cloud credentials using `--offline` (or `ADK_OFFLINE=1`)."
    )


def _safe_session_request(
    session: Any,
    method: str,
    url: str,
    *,
    headers: Mapping[str, str],
    timeout: int,
    cfg: AdkLabConfig,
    context: str,
    json_body: Mapping[str, Any] | None = None,
) -> Any:
    """Invoke `session.get`/`session.post`, converting auth/transport errors into masked exit-code 2 errors."""
    try:
        from google.auth.exceptions import RefreshError, TransportError
    except ImportError:  # pragma: no cover
        RefreshError = TransportError = ()  # type: ignore[assignment]
    try:
        from requests import RequestException
    except ImportError:  # pragma: no cover
        RequestException = ()  # type: ignore[assignment]

    before_secrets = _extract_session_secrets(session)
    try:
        if method == "POST":
            return session.post(url, headers=headers, json=json_body, timeout=timeout)
        return session.get(url, headers=headers, timeout=timeout)
    except RefreshError as exc:
        extra_secrets = _merge_session_secrets(before_secrets, session)
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
            extra_secrets=extra_secrets,
        )
        raise AdkPreflightError(
            f"ADC credential refresh failed while {context}: {safe_err}",
            exit_code=2,
            hint="Run `gcloud auth application-default login` to refresh credentials.",
        ) from exc
    except (TransportError, RequestException) as exc:
        extra_secrets = _merge_session_secrets(before_secrets, session)
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
            extra_secrets=extra_secrets,
        )
        raise AdkPreflightError(
            f"Transport/network error while {context}: {safe_err}",
            exit_code=2,
            hint="Run `gcloud auth application-default login` to refresh credentials.",
        ) from exc
    except Exception as exc:
        extra_secrets = _merge_session_secrets(before_secrets, session)
        safe_err = sanitize_text(
            f"{type(exc).__name__}: {exc}",
            project_id=cfg.project_id,
            mode="mask",
            extra_secrets=extra_secrets,
        )
        raise AdkPreflightError(
            f"Unexpected preflight error while {context}: {safe_err}",
            exit_code=2,
            hint="Run `gcloud auth application-default login` to refresh credentials.",
        ) from exc


def _safe_session_get(
    session: Any,
    url: str,
    *,
    headers: Mapping[str, str],
    timeout: int,
    cfg: AdkLabConfig,
    context: str,
) -> Any:
    """Invoke `session.get`, converting auth/transport errors into masked exit-code 2 errors."""
    return _safe_session_request(
        session,
        "GET",
        url,
        headers=headers,
        timeout=timeout,
        cfg=cfg,
        context=context,
    )


def _safe_session_post(
    session: Any,
    url: str,
    *,
    headers: Mapping[str, str],
    json_body: Mapping[str, Any],
    timeout: int,
    cfg: AdkLabConfig,
    context: str,
) -> Any:
    """Invoke `session.post`, converting auth/transport errors into masked exit-code 2 errors."""
    return _safe_session_request(
        session,
        "POST",
        url,
        headers=headers,
        timeout=timeout,
        cfg=cfg,
        context=context,
        json_body=json_body,
    )


def _probe_required_apis(
    cfg: AdkLabConfig,
    session: Any,
    required_apis: Sequence[str],
) -> list[str]:
    enabled: list[str] = []
    disabled: list[str] = []
    headers = {"x-goog-user-project": cfg.project_id}

    for api in required_apis:
        url = (
            f"https://serviceusage.googleapis.com/v1/projects/{cfg.project_id}"
            f"/services/{api}"
        )
        before_secrets = _extract_session_secrets(session)
        resp = _safe_session_get(
            session,
            url,
            headers=headers,
            timeout=20,
            cfg=cfg,
            context=f"checking `{api}`",
        )
        if resp.status_code == 401:
            raise AdkPreflightError(
                f"ADC credentials were rejected with HTTP 401 while checking `{api}`.",
                exit_code=2,
                hint="Run `gcloud auth application-default login` to refresh credentials.",
            )
        if resp.status_code == 403:
            raise AdkPreflightError(
                f"Authenticated principal received HTTP 403 checking `{api}` on project "
                f"`{cfg.masked_project_id}`.",
                exit_code=2,
                hint=(
                    "Enable `serviceusage.googleapis.com` and grant "
                    "`roles/serviceusage.serviceUsageConsumer` (or `serviceUsageViewer`)."
                ),
            )
        if resp.status_code >= 400:
            extra_secrets = _merge_session_secrets(before_secrets, session)
            snippet = sanitize_text(
                (getattr(resp, "text", "") or "")[:4096],
                project_id=cfg.project_id,
                mode="mask",
                extra_secrets=extra_secrets,
            )[:200]
            raise AdkPreflightError(
                f"Service Usage check for `{api}` returned HTTP {resp.status_code}: {snippet}",
                exit_code=2,
            )
        try:
            payload = resp.json()
            if not isinstance(payload, Mapping):
                raise TypeError(f"Expected JSON object, got {type(payload).__name__}")
        except (ValueError, TypeError, AttributeError) as exc:
            extra_secrets = _merge_session_secrets(before_secrets, session)
            safe_err = sanitize_text(
                f"{type(exc).__name__}: {exc}"[:4096],
                project_id=cfg.project_id,
                mode="mask",
                extra_secrets=extra_secrets,
            )[:200]
            raise AdkPreflightError(
                f"Service Usage check for `{api}` returned invalid JSON: {safe_err}",
                exit_code=2,
            ) from exc
        state = str(payload.get("state", "")).upper()
        if state == "ENABLED":
            enabled.append(api)
        else:
            disabled.append(api)

    if disabled:
        joined = " ".join(disabled)
        raise AdkPreflightError(
            f"Required Google Cloud APIs are disabled in project `{cfg.masked_project_id}`: "
            f"{', '.join(disabled)}.",
            exit_code=2,
            hint=f"Enable them with: gcloud services enable {joined} --project=$GOOGLE_CLOUD_PROJECT",
        )
    return enabled


def _probe_models(
    cfg: AdkLabConfig,
    session: Any,
    models: Sequence[str],
) -> list[str]:
    resolved: list[str] = []
    get_headers = {"x-goog-user-project": cfg.project_id}
    post_headers = {
        "x-goog-user-project": cfg.project_id,
        "Content-Type": "application/json",
    }

    for model_id in models:
        clean_model = model_id.strip()
        if not clean_model:
            continue
        publisher_model = _publisher_model_id(clean_model)
        if not publisher_model:
            continue
        loc = resolve_model_location(
            clean_model,
            configured_location=cfg.location,
            resource_region=cfg.resource_region,
        )
        host = _aiplatform_host(loc)
        count_tokens_url = (
            f"https://{host}/v1/projects/{cfg.project_id}/locations/{loc}"
            f"/publishers/google/models/{publisher_model}:countTokens"
        )
        before_secrets = _extract_session_secrets(session)
        resp = _safe_session_post(
            session,
            count_tokens_url,
            headers=post_headers,
            json_body=_COUNT_TOKENS_PAYLOAD,
            timeout=20,
            cfg=cfg,
            context=f"verifying model `{clean_model}` in `{loc}`",
        )
        before_secrets = _merge_session_secrets(before_secrets, session)
        if resp.status_code == 200:
            resolved.append(clean_model)
            continue

        if resp.status_code == 400 and _is_embedding_count_tokens_rejection(
            publisher_model,
            getattr(resp, "text", "") or "",
        ):
            pub_url = f"https://{host}/v1beta1/publishers/google/models/{publisher_model}"
            pub_resp = _safe_session_get(
                session,
                pub_url,
                headers=get_headers,
                timeout=20,
                cfg=cfg,
                context=f"verifying embedding model `{clean_model}` in `{loc}`",
            )
            if pub_resp.status_code == 200:
                resolved.append(clean_model)
                continue
            resp = pub_resp

        if resp.status_code == 401:
            raise AdkPreflightError(
                f"ADC token rejected with HTTP 401 while verifying model `{clean_model}`.",
                exit_code=2,
                hint="Run `gcloud auth application-default login` to refresh credentials.",
            )
        if resp.status_code == 403:
            raise AdkPreflightError(
                f"HTTP 403 verifying model `{clean_model}` in `{loc}` on project "
                f"`{cfg.masked_project_id}`.",
                exit_code=2,
                hint="Enable `aiplatform.googleapis.com` and grant `roles/aiplatform.user`.",
            )
        if resp.status_code == 404:
            raise AdkPreflightError(
                f"Model `{clean_model}` was not found in location `{loc}` for project "
                f"`{cfg.masked_project_id}`.",
                exit_code=2,
                hint="Try `GOOGLE_CLOUD_LOCATION=global` or `us-central1` with a GA Gemini model.",
            )
        extra_secrets = _merge_session_secrets(before_secrets, session)
        snippet = sanitize_text(
            (getattr(resp, "text", "") or "")[:4096],
            project_id=cfg.project_id,
            mode="mask",
            extra_secrets=extra_secrets,
        )[:200]
        raise AdkPreflightError(
            f"Model lookup for `{clean_model}` in `{loc}` returned HTTP {resp.status_code}: {snippet}",
            exit_code=2,
        )
    return resolved


def verify_gcp_preflight(
    *,
    required_apis: Sequence[str] = DEFAULT_REQUIRED_APIS,
    check_live_apis: bool = True,
    check_models: Sequence[str] = (),
    env_path: Path | None = None,
    workshop_root: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> AdkLabConfig:
    """Validate GCP project ID, ADC, required APIs, and optional Vertex AI model resolution."""
    cfg = AdkLabConfig.from_env(
        env_path=env_path,
        workshop_root=workshop_root,
        environ=environ,
    )

    if not cfg.project_id or is_placeholder_project(cfg.project_id):
        raise AdkPreflightError(
            "GOOGLE_CLOUD_PROJECT is missing or set to a placeholder "
            f"({cfg.project_id!r}). Live execution requires a real GCP project ID.",
            exit_code=2,
            hint=_setup_guidance(),
        )

    if not PROJECT_ID_RE.match(cfg.project_id):
        raise AdkPreflightError(
            f"Invalid GOOGLE_CLOUD_PROJECT format ({cfg.masked_project_id!r}). "
            "GCP project IDs must be 6-30 lowercase letters, digits, or hyphens.",
            exit_code=2,
            hint=_setup_guidance(),
        )

    try:
        import google.auth
        from google.auth.exceptions import DefaultCredentialsError
    except ImportError as exc:
        raise AdkPreflightError(
            "The `google-auth` package is not installed in the active virtual environment.",
            exit_code=2,
            hint="Run `uv sync` inside your workshop directory first.",
        ) from exc

    try:
        creds, _ = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
    except DefaultCredentialsError as exc:
        raise AdkPreflightError(
            "No active Google Cloud Application Default Credentials (ADC) detected.",
            exit_code=2,
            hint=_setup_guidance(),
        ) from exc
    except Exception as exc:
        safe_err = sanitize_text(f"{type(exc).__name__}: {exc}", project_id=cfg.project_id, mode="mask")
        raise AdkPreflightError(
            f"Failed to load Application Default Credentials: {safe_err}",
            exit_code=2,
            hint=_setup_guidance(),
        ) from exc

    if creds is None:
        raise AdkPreflightError(
            "google.auth.default() returned None credentials.",
            exit_code=2,
            hint=_setup_guidance(),
        )

    if environ is None:
        cfg.apply_warning_free_env()

    if check_live_apis or check_models:
        from google.auth.transport.requests import AuthorizedSession

        session = AuthorizedSession(creds)
        if check_live_apis and required_apis:
            _probe_required_apis(cfg, session, required_apis)
        if check_models:
            _probe_models(cfg, session, check_models)

    return cfg


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m adk_lab.preflight",
        description="Verify Google Cloud ADC, enabled APIs, and Vertex AI Gemini model availability.",
    )
    parser.add_argument(
        "--apis",
        default=",".join(DEFAULT_REQUIRED_APIS),
        help="Comma-separated Google Cloud service APIs to verify.",
    )
    parser.add_argument(
        "--models",
        default="",
        help="Comma-separated Vertex AI publisher model IDs to verify (defaults to GEMINI_MODEL).",
    )
    parser.add_argument(
        "--skip-live-apis",
        action="store_true",
        help="Skip live Service Usage API enablement probes.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip live GCP preflight checks and exit 0 with an [offline] notice.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    env_offline = os.environ.get("ADK_OFFLINE", "").strip().lower() in {"1", "true", "yes"}
    if args.offline or env_offline:
        print("[offline] Preflight skipped in offline mode (ADK_OFFLINE=1 / --offline).")
        return 0

    apis = tuple(a.strip() for a in args.apis.split(",") if a.strip())
    cfg_preview = AdkLabConfig.from_env()
    models = (
        tuple(m.strip() for m in args.models.split(",") if m.strip())
        if args.models.strip()
        else (cfg_preview.gemini_model,)
    )

    try:
        cfg = verify_gcp_preflight(
            required_apis=apis,
            check_live_apis=not args.skip_live_apis,
            check_models=models,
        )
    except AdkPreflightError as exc:
        msg = sanitize_text(str(exc), project_id=cfg_preview.project_id, mode="mask")
        print(f"[ERROR] ADK Preflight Failed: {msg}", file=sys.stderr)
        if exc.hint:
            print(exc.hint, file=sys.stderr)
        return exc.exit_code

    print(
        f"[OK] ADK preflight passed | project={cfg.masked_project_id} "
        f"| location={cfg.location} | region={cfg.resource_region} "
        f"| enterprise={cfg.use_enterprise}"
    )
    if not args.skip_live_apis:
        print(f"[OK] Enabled APIs ({len(apis)}): {', '.join(apis)}")
    if models:
        resolved_summary = ", ".join(f"{m} ({cfg.model_location(m)})" for m in models)
        print(f"[OK] Resolvable models ({len(models)}): {resolved_summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
