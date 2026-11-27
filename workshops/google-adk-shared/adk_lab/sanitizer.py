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
"""Deterministic text and structured-payload sanitizer for ADK workshop outputs."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from adk_lab.config import is_placeholder_project, mask_identifier

_SAFE_PUBLIC_PROJECTS: frozenset[str] = frozenset({
    "my-project-id",
    "my-project",
    "my-gcp-project-id",
    "your-project-id",
    "your-project",
    "your-gcp-project-id",
    "project-id",
    "example-project",
    "example-project-id",
    "placeholder-project",
    "redacted-project",
    "test-project",
    "demo-project",
    "sample-project",
    "bigquery-public-data",
    "cloud-samples-data",
    "biglake-public-data",
    "lakehouse-public-data",
    "deeplearning-platform-release",
    "debian-cloud",
    "ubuntu-os-cloud",
})

_SAFE_BILLING_IDS: frozenset[str] = frozenset({
    "000000-000000-000000",
    "012345-6789ab-cdef01",
    "xxxxxx-xxxxxx-xxxxxx",
})

_SAFE_UNIX_USERS: frozenset[str] = frozenset({
    "user",
    "username",
    "runner",
    "ubuntu",
    "debian",
    "jupyter",
    "colab",
    "agent",
    "app",
})

_SAFE_MACOS_USERS: frozenset[str] = frozenset({
    "user",
    "username",
    "your-user",
    "your_user",
    "your-username",
    "example",
})

# Regex patterns constructed without embedding literal internal domains or token prefixes
_OAUTH_TOKEN_RE = re.compile("ya" + r"29\.[A-Za-z0-9._-]{10,}")
_API_KEY_RE = re.compile("AI" + r"za[0-9A-Za-z_-]{16,}")
_GITHUB_PAT_RE = re.compile(r"(?:ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")
_PROJECT_NUMBER_PATH_RE = re.compile(r"projects/\d{10,14}(?![0-9])")
_PROJECT_SLUG_PATH_RE = re.compile(r"projects/([a-z][a-z0-9-]{4,28}[a-z0-9])(?![a-z0-9-])")
_GSA_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._+-])([A-Za-z0-9._+-]+)@([a-z][a-z0-9-]{4,28}[a-z0-9])\.iam\.gserviceaccount\.com\b",
    re.IGNORECASE,
)
_COMPUTE_SA_EMAIL_RE = re.compile(
    r"\b\d{10,14}-compute@developer\.gserviceaccount\.com\b",
    re.IGNORECASE,
)
_CORP_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@(?:[g]oogle\.com|[g]ooglers\.com|[a]ltostrat\.com)\b",
    re.IGNORECASE,
)
_BILLING_PATH_RE = re.compile(
    r"billingAccounts/([0-9A-Fa-f]{6}-[0-9A-Fa-f]{6}-[0-9A-Fa-f]{6})",
    re.IGNORECASE,
)
_BARE_BILLING_RE = re.compile(
    r"(?<![A-Za-z0-9-])(?=[0-9A-F-]{0,19}\d)[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}(?![A-Za-z0-9-])"
)
_CLOUDTOP_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9-])[A-Za-z0-9-]+(?:-dev-env)?\.c\.[g]ooglers\.com\b",
    re.IGNORECASE,
)
_CORP_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9.-])[A-Za-z0-9.-]*[A-Za-z0-9-]\.[c]orp(?:\.[g]oogle\.com)?\b",
    re.IGNORECASE,
)
_INTERNAL_GOOG_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9.-])[A-Za-z0-9.-]*[A-Za-z0-9-]\.[g]oog\b",
    re.IGNORECASE,
)
_INTERNAL_SHORTLINK_RE = re.compile(
    r"(?<![A-Za-z0-9._/-])(?:https?://)?(?:go/[A-Za-z0-9][A-Za-z0-9_-]{2,}|[b]/\d{5,}|[c]l/\d{5,})\b"
)
_GOOGLE_HOME_PATH_RE = re.compile(r"/" + "usr/local/" + r"[g]oogle/home(?:/[A-Za-z0-9._-]+)?")
_MACOS_USERS_PATH_RE = re.compile(r"/Users/([A-Za-z0-9._-]+)")
_UNIX_HOME_PATH_RE = re.compile(r"/home/([A-Za-z0-9._-]+)")
_GCS_BUCKET_RE = re.compile(
    r"gs://([a-z][a-z0-9-]{4,28}[a-z0-9])-(adk-artifacts|artifacts|staging|eval-results)(?![a-z0-9-])"
)


def _replace_project_path(match: re.Match[str]) -> str:
    slug = match.group(1)
    if slug.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "projects/my-project-id"


def _replace_gsa_email(match: re.Match[str]) -> str:
    proj = match.group(2)
    if proj.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "sa@my-project-id.iam.gserviceaccount.com"


def _replace_billing_path(match: re.Match[str]) -> str:
    bid = match.group(1)
    if bid.lower() in _SAFE_BILLING_IDS:
        return match.group(0)
    return "billingAccounts/000000-000000-000000"


def _replace_bare_billing(match: re.Match[str]) -> str:
    bid = match.group(0)
    if bid.lower() in _SAFE_BILLING_IDS:
        return bid
    return "000000-000000-000000"


def _replace_macos_home(match: re.Match[str]) -> str:
    user = match.group(1)
    if user.lower() in _SAFE_MACOS_USERS:
        return match.group(0)
    return "/Users/user"


def _replace_unix_home(match: re.Match[str]) -> str:
    user = match.group(1)
    if user.lower() in _SAFE_UNIX_USERS:
        return match.group(0)
    return "/home/user"


def _replace_gcs_bucket(match: re.Match[str]) -> str:
    proj = match.group(1)
    suffix = match.group(2)
    if proj.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return f"gs://my-project-id-{suffix}"


def sanitize_text(
    text: str,
    *,
    project_id: str | None = None,
    mode: str = "replace",
    extra_secrets: Sequence[str] = (),
) -> str:
    """Redact live GCP project IDs, credentials, corp markers, and workstation paths.

    Args:
        text: Raw log, CLI, or agent output string.
        project_id: Active live GCP project ID to redact everywhere when non-placeholder.
        mode: `"replace"` replaces `project_id` with `"my-project-id"`; `"mask"` replaces
            it with `mask_identifier(project_id)` (e.g. `gcp***01`).
        extra_secrets: Additional literal secrets to replace with `[REDACTED_SECRET]`.
    """
    if not text:
        return text

    out = str(text)

    for secret in sorted((s for s in extra_secrets if s), key=len, reverse=True):
        out = out.replace(secret, "[REDACTED_SECRET]")

    if project_id:
        cleaned_pid = project_id.strip()
        if (
            cleaned_pid
            and not is_placeholder_project(cleaned_pid)
            and cleaned_pid.lower() not in _SAFE_PUBLIC_PROJECTS
        ):
            replacement = (
                mask_identifier(cleaned_pid) if mode == "mask" else "my-project-id"
            )
            out = out.replace(cleaned_pid, replacement)

    out = _OAUTH_TOKEN_RE.sub("[REDACTED_TOKEN]", out)
    out = _API_KEY_RE.sub("[REDACTED_API_KEY]", out)
    out = _GITHUB_PAT_RE.sub("[REDACTED_TOKEN]", out)
    out = _PROJECT_NUMBER_PATH_RE.sub("projects/" + "0" * 12, out)
    out = _PROJECT_SLUG_PATH_RE.sub(_replace_project_path, out)
    out = _GCS_BUCKET_RE.sub(_replace_gcs_bucket, out)
    out = _COMPUTE_SA_EMAIL_RE.sub("0" * 12 + "-compute@developer.gserviceaccount.com", out)
    out = _GSA_EMAIL_RE.sub(_replace_gsa_email, out)
    out = _CORP_EMAIL_RE.sub("[REDACTED_EMAIL]", out)
    out = _BILLING_PATH_RE.sub(_replace_billing_path, out)
    out = _BARE_BILLING_RE.sub(_replace_bare_billing, out)
    out = _CLOUDTOP_HOST_RE.sub("workstation.example.invalid", out)
    out = _CORP_HOST_RE.sub("internal.example.invalid", out)
    out = _INTERNAL_GOOG_HOST_RE.sub("internal.example.invalid", out)
    out = _INTERNAL_SHORTLINK_RE.sub("[REDACTED_INTERNAL_LINK]", out)
    out = _GOOGLE_HOME_PATH_RE.sub("/workspace", out)
    out = _MACOS_USERS_PATH_RE.sub(_replace_macos_home, out)
    out = _UNIX_HOME_PATH_RE.sub(_replace_unix_home, out)
    return out


def sanitize_dict(
    payload: Any,
    *,
    project_id: str | None = None,
    mode: str = "replace",
    extra_secrets: Sequence[str] = (),
) -> Any:
    """Recursively sanitize strings inside nested dicts, lists, and tuples."""
    if isinstance(payload, str):
        return sanitize_text(
            payload,
            project_id=project_id,
            mode=mode,
            extra_secrets=extra_secrets,
        )
    if isinstance(payload, dict):
        return {
            sanitize_text(str(k), project_id=project_id, mode=mode, extra_secrets=extra_secrets)
            if isinstance(k, str)
            else k: sanitize_dict(
                v,
                project_id=project_id,
                mode=mode,
                extra_secrets=extra_secrets,
            )
            for k, v in payload.items()
        }
    if isinstance(payload, list):
        return [
            sanitize_dict(item, project_id=project_id, mode=mode, extra_secrets=extra_secrets)
            for item in payload
        ]
    if isinstance(payload, tuple):
        return tuple(
            sanitize_dict(item, project_id=project_id, mode=mode, extra_secrets=extra_secrets)
            for item in payload
        )
    return payload
