# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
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
"""Runtime environment detection and fast-fail GCP ADC pre-flight verification."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from pathlib import Path

from kc_ai_lab.config import (
    KcAiConfig,
    is_placeholder_project,
    load_config,
    mask_identifier,
)

RAPT_ERROR_MARKERS: tuple[str, ...] = (
    "invalid_rapt",
    "reauthentication is needed",
    "reauth related error",
    "refresherror",
)


class KcAiPreflightError(RuntimeError):
    """Raised when required GCP project, ADC, or RAPT session checks fail."""


def detect_runtime_environment(environ: Mapping[str, str] | None = None) -> str:
    """Identify execution runtime: `colab_enterprise`, `colab`, `workbench`, `bq_studio`, or `local`."""
    env = os.environ if environ is None else environ
    if env.get("COLAB_ENTERPRISE") or env.get("VERTEX_PRODUCT") == "COLAB_ENTERPRISE":
        return "colab_enterprise"
    if env.get("BIGQUERY_STUDIO"):
        return "bq_studio"
    if env.get("COLAB_RELEASE_TAG") or env.get("COLAB_GPU"):
        return "colab"
    if env.get("DL_ANACONDA_HOME") or env.get("VERTEX_PRODUCT") == "WORKBENCH_INSTANCE":
        return "workbench"
    return "local"


def is_rapt_error(message: str) -> bool:
    """Return True when an exception message indicates expired Argolis/Workspace RAPT credentials."""
    lowered = message.lower()
    return any(marker in lowered for marker in RAPT_ERROR_MARKERS)


def verify_gcp_preflight(
    *,
    environ: Mapping[str, str] | None = None,
    env_path: Path | None = None,
    check_live_apis: bool = True,
    required_apis: Sequence[str] = (),
) -> KcAiConfig:
    """Validate `GOOGLE_CLOUD_PROJECT`, config invariants, and optional live ADC token refresh."""
    try:
        cfg = load_config(environ=environ, env_path=env_path)
    except ValueError as exc:
        raise KcAiPreflightError(f"Invalid workshop configuration: {exc}") from exc

    if is_placeholder_project(cfg.project_id):
        raise KcAiPreflightError(
            "GOOGLE_CLOUD_PROJECT is unset or set to a placeholder value. "
            "Copy .env.example to .env or export GOOGLE_CLOUD_PROJECT=<your-project-id>."
        )
    if not cfg.is_valid_project:
        raise KcAiPreflightError(
            f"GOOGLE_CLOUD_PROJECT ({mask_identifier(cfg.project_id)}) does not match valid "
            "GCP project ID format (6-30 lowercase letters, digits, or hyphens)."
        )

    if not check_live_apis:
        return cfg

    runtime = detect_runtime_environment(environ)
    try:
        import google.auth
        from google.auth.transport.requests import Request

        creds, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
            quota_project_id=cfg.project_id,
        )
        if not creds.valid:
            creds.refresh(Request())
    except Exception as exc:
        msg = str(exc)
        if is_rapt_error(msg):
            raise KcAiPreflightError(
                "ADC session expired (invalid_rapt / reauthentication required). "
                "Run `gcloud auth application-default login` before retrying live labs."
            ) from exc
        hint = (
            "In Colab Enterprise, verify the runtime service account IAM roles."
            if runtime == "colab_enterprise"
            else "Run `gcloud auth application-default login` and set quota project."
        )
        raise KcAiPreflightError(f"Failed to verify GCP ADC credentials: {msg}. {hint}") from exc

    if required_apis:
        from google.auth.transport.requests import AuthorizedSession

        session = AuthorizedSession(creds)
        missing: list[str] = []
        for api in required_apis:
            url = (
                f"https://serviceusage.googleapis.com/v1/projects/{cfg.project_id}"
                f"/services/{api}"
            )
            resp = session.get(url, timeout=15)
            if resp.status_code != 200 or resp.json().get("state") != "ENABLED":
                missing.append(api)
        if missing:
            raise KcAiPreflightError(
                f"Required GCP APIs not enabled on {cfg.masked_project_id}: {', '.join(missing)}. "
                "Run `terraform apply` inside infra/ to enable workshop APIs."
            )

    return cfg
