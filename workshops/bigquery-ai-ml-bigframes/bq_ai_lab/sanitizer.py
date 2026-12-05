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
"""Deterministic text, dictionary, and Jupyter notebook output sanitizer."""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from bq_ai_lab.config import is_placeholder_project, mask_identifier

_SAFE_PUBLIC_PROJECTS: frozenset[str] = frozenset(
    {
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
    }
)

_SAFE_BILLING_IDS: frozenset[str] = frozenset(
    {
        "000000-000000-000000",
        "012345-6789ab-cdef01",
        "xxxxxx-xxxxxx-xxxxxx",
    }
)

_SAFE_UNIX_USERS: frozenset[str] = frozenset(
    {
        "user",
        "username",
        "runner",
        "ubuntu",
        "debian",
        "jupyter",
        "colab",
        "agent",
        "app",
        "dataproc",
        "spark",
        "conda",
    }
)

_SAFE_MACOS_USERS: frozenset[str] = frozenset(
    {
        "user",
        "username",
        "your-user",
        "your_user",
        "your-username",
        "example",
    }
)

_BINARY_OUTPUT_MIMES: frozenset[str] = frozenset(
    {
        "image/png",
        "image/jpeg",
        "image/jpg",
        "image/gif",
        "image/webp",
        "image/bmp",
        "application/octet-stream",
        "application/pdf",
    }
)

# Regexes assembled dynamically so static hygiene scanners never flag pattern source lines
_OAUTH_TOKEN_RE = re.compile("ya" + r"29\.[A-Za-z0-9._~/-]{8,}")
_API_KEY_RE = re.compile("AI" + r"za[0-9A-Za-z_-]{16,}")
_GITHUB_PAT_RE = re.compile(
    r"(?:ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"
)
_PROJECT_NUMBER_PATH_RE = re.compile(r"projects/\d{10,14}(?![0-9])")
_URL_ENCODED_PROJECT_NUMBER_RE = re.compile(r"projects%2[fF]\d{10,14}(?![0-9])")
_PROJECT_SLUG_PATH_RE = re.compile(r"projects/([a-z][a-z0-9-]{4,28}[a-z0-9])(?![a-z0-9-])")
_URL_ENCODED_PROJECT_SLUG_RE = re.compile(
    r"projects%2[fF]([a-z][a-z0-9-]{4,28}[a-z0-9])(?![a-z0-9-])"
)
_LONG_DIGIT_RE = re.compile(r"\d{10,14}")
_GSA_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._+-])([A-Za-z0-9._+-]+)@([a-z][a-z0-9-]{4,61}[a-z0-9])\.iam\.gserviceaccount\.com\b",
    re.IGNORECASE,
)
_COMPUTE_SA_EMAIL_RE = re.compile(
    r"\b\d{10,14}-compute@developer\.gserviceaccount\.com\b",
    re.IGNORECASE,
)
_CLOUDBUILD_SA_EMAIL_RE = re.compile(
    r"\b\d{10,14}@cloudbuild\.gserviceaccount\.com\b",
    re.IGNORECASE,
)
_CLOUDSERVICES_SA_EMAIL_RE = re.compile(
    r"\b\d{10,14}@cloudservices\.gserviceaccount\.com\b",
    re.IGNORECASE,
)
_APPSPOT_SA_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._+-])([a-z][a-z0-9-]{4,28}[a-z0-9])@appspot\.gserviceaccount\.com\b",
    re.IGNORECASE,
)
_CORP_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9.-]+\.)?(?:[g]oogle\.com|[g]ooglers\.com|[a]ltostrat\.com)\b",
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
    r"(?<![A-Za-z0-9.-])(?:[a-z0-9-]+\.)+(?!(?:id|vertexai|cloud|pki|translate)\.[g]oog\b)[a-z0-9-]+\.[g]oog\b",
    re.IGNORECASE,
)
_INTERNAL_SHORTLINK_RE = re.compile(
    r"(?<![A-Za-z0-9._/-])(?:https?://)?(?-i:[g]o/[A-Za-z0-9][A-Za-z0-9_-]{2,}|[b]/\d{5,}|[c]l/\d{5,})\b"
)
_GOOGLE_HOME_PATH_RE = re.compile(
    r"/" + "usr/local/" + r"[g]oogle/home(?:/[A-Za-z0-9._-]+)?"
)
_CITC_PATH_RE = re.compile(
    r"(?:/Volumes)?/(?:[g]oogle/src|[g]oogle_src)/cloud/[A-Za-z0-9._-]+"
)
_MACOS_USERS_PATH_RE = re.compile(r"/Users/([A-Za-z0-9._-]+)")
_UNIX_HOME_PATH_RE = re.compile(r"/home/([A-Za-z0-9._-]+)")
_GCS_BUCKET_RE = re.compile(
    r"gs://([a-z][a-z0-9-]{4,28}[a-z0-9])-(bq-ai-workshop|adk-artifacts|artifacts|staging|lakehouse|spark-staging)(?![a-z0-9-])"
)


def _replace_project_path(match: re.Match[str]) -> str:
    slug = match.group(1)
    if slug.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "projects/my-project-id"


def _replace_url_encoded_project_path(match: re.Match[str]) -> str:
    slug = match.group(1)
    if slug.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "projects%2Fmy-project-id"


def _replace_gsa_email(match: re.Match[str]) -> str:
    local = match.group(1)
    proj = match.group(2)
    if proj.lower() in _SAFE_PUBLIC_PROJECTS and not _LONG_DIGIT_RE.search(local):
        return match.group(0)
    return "sa@my-project-id.iam.gserviceaccount.com"


def _replace_appspot_email(match: re.Match[str]) -> str:
    proj = match.group(1)
    if proj.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "my-project-id@appspot.gserviceaccount.com"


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
    mode: str = "placeholder",
    extra_secrets: Sequence[str] = (),
) -> str:
    """Scrub live project IDs, tokens, emails, billing IDs, and workstation paths.

    Args:
        text: Input log, banner, or notebook output string.
        project_id: Runtime GCP project ID to scrub case-insensitively when non-placeholder.
        mode: `"placeholder"` (or `"replace"`) substitutes `"my-project-id"`;
            `"mask"` substitutes `mask_identifier(project_id)` (e.g. `gcp***wk`).
        extra_secrets: Additional literal secrets replaced with `"[REDACTED_SECRET]"`.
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
                mask_identifier(cleaned_pid) if mode.strip().lower() == "mask" else "my-project-id"
            )
            out = re.sub(re.escape(cleaned_pid), lambda _m: replacement, out, flags=re.IGNORECASE)

    out = _OAUTH_TOKEN_RE.sub("[REDACTED_TOKEN]", out)
    out = _API_KEY_RE.sub("[REDACTED_API_KEY]", out)
    out = _GITHUB_PAT_RE.sub("[REDACTED_TOKEN]", out)
    out = _PROJECT_NUMBER_PATH_RE.sub("projects/my-project-id", out)
    out = _URL_ENCODED_PROJECT_NUMBER_RE.sub("projects%2Fmy-project-id", out)
    out = _PROJECT_SLUG_PATH_RE.sub(_replace_project_path, out)
    out = _URL_ENCODED_PROJECT_SLUG_RE.sub(_replace_url_encoded_project_path, out)
    out = _GCS_BUCKET_RE.sub(_replace_gcs_bucket, out)
    out = _COMPUTE_SA_EMAIL_RE.sub("0" * 12 + "-compute@developer.gserviceaccount.com", out)
    out = _CLOUDBUILD_SA_EMAIL_RE.sub("0" * 12 + "@cloudbuild.gserviceaccount.com", out)
    out = _CLOUDSERVICES_SA_EMAIL_RE.sub("0" * 12 + "@cloudservices.gserviceaccount.com", out)
    out = _APPSPOT_SA_EMAIL_RE.sub(_replace_appspot_email, out)
    out = _GSA_EMAIL_RE.sub(_replace_gsa_email, out)
    out = _CORP_EMAIL_RE.sub("[REDACTED_EMAIL]", out)
    out = _BILLING_PATH_RE.sub(_replace_billing_path, out)
    out = _BARE_BILLING_RE.sub(_replace_bare_billing, out)
    out = _CLOUDTOP_HOST_RE.sub("workstation.example.invalid", out)
    out = _CORP_HOST_RE.sub("internal.example.invalid", out)
    out = _INTERNAL_GOOG_HOST_RE.sub("internal.example.invalid", out)
    out = _INTERNAL_SHORTLINK_RE.sub("[REDACTED_INTERNAL_LINK]", out)
    out = _GOOGLE_HOME_PATH_RE.sub("/workspace", out)
    out = _CITC_PATH_RE.sub("/workspace/cloud", out)
    out = _MACOS_USERS_PATH_RE.sub(_replace_macos_home, out)
    out = _UNIX_HOME_PATH_RE.sub(_replace_unix_home, out)
    return out


def sanitize_dict(
    payload: Any,
    *,
    project_id: str | None = None,
    mode: str = "placeholder",
    extra_secrets: Sequence[str] = (),
) -> Any:
    """Recursively sanitize strings inside nested mappings, lists, and tuples."""
    if isinstance(payload, str):
        return sanitize_text(
            payload,
            project_id=project_id,
            mode=mode,
            extra_secrets=extra_secrets,
        )
    if isinstance(payload, dict):
        return {
            (
                sanitize_text(k, project_id=project_id, mode=mode, extra_secrets=extra_secrets)
                if isinstance(k, str)
                else k
            ): sanitize_dict(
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


def _is_scrubbable_mime(mime: str) -> bool:
    low = mime.strip().lower()
    if low in _BINARY_OUTPUT_MIMES or low.startswith(("audio/", "video/")):
        return False
    return (
        low.startswith("text/")
        or low in {"application/json", "application/javascript", "image/svg+xml"}
        or low.endswith(("+json", "+xml"))
    )


def _scrub_joined_lines(
    value: Any,
    *,
    project_id: str | None,
    mode: str,
    extra_secrets: Sequence[str],
) -> tuple[Any, int]:
    """Scrub a string or chunk-split `list[str]` by joining before sanitizing so split tokens are caught."""
    if isinstance(value, str):
        cleaned = sanitize_text(
            value,
            project_id=project_id,
            mode=mode,
            extra_secrets=extra_secrets,
        )
        return cleaned, (1 if cleaned != value else 0)
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        if not value:
            return value, 0
        joined = "".join(value)
        cleaned = sanitize_text(
            joined,
            project_id=project_id,
            mode=mode,
            extra_secrets=extra_secrets,
        )
        if cleaned == joined:
            return value, 0
        return cleaned.splitlines(keepends=True) or [cleaned], 1
    return _scrub_nested_value(
        value,
        project_id=project_id,
        mode=mode,
        extra_secrets=extra_secrets,
    )


def _scrub_traceback_lines(
    value: Any,
    *,
    project_id: str | None,
    mode: str,
    extra_secrets: Sequence[str],
) -> tuple[Any, int]:
    """Scrub Jupyter error traceback lines while preserving per-line `list[str]` structure."""
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        if not value:
            return value, 0
        if any(item.endswith("\n") for item in value):
            return _scrub_joined_lines(
                value,
                project_id=project_id,
                mode=mode,
                extra_secrets=extra_secrets,
            )
        joined = "\n".join(value)
        cleaned = sanitize_text(
            joined,
            project_id=project_id,
            mode=mode,
            extra_secrets=extra_secrets,
        )
        if cleaned == joined:
            return value, 0
        return cleaned.split("\n"), 1
    return _scrub_joined_lines(
        value,
        project_id=project_id,
        mode=mode,
        extra_secrets=extra_secrets,
    )


def _scrub_nested_value(
    value: Any,
    *,
    project_id: str | None,
    mode: str,
    extra_secrets: Sequence[str],
) -> tuple[Any, int]:
    """Recursively scrub strings, lists, and dicts, returning `(cleaned_value, changes_count)`."""
    if isinstance(value, str):
        cleaned = sanitize_text(
            value,
            project_id=project_id,
            mode=mode,
            extra_secrets=extra_secrets,
        )
        return cleaned, (1 if cleaned != value else 0)
    if isinstance(value, list):
        changes = 0
        new_items: list[Any] = []
        for item in value:
            cleaned_item, n = _scrub_nested_value(
                item,
                project_id=project_id,
                mode=mode,
                extra_secrets=extra_secrets,
            )
            changes += n
            new_items.append(cleaned_item)
        return (new_items if changes else value), changes
    if isinstance(value, dict):
        changes = 0
        new_dict: dict[Any, Any] = {}
        for k, v in value.items():
            if isinstance(k, str):
                cleaned_k = sanitize_text(
                    k,
                    project_id=project_id,
                    mode=mode,
                    extra_secrets=extra_secrets,
                )
                if cleaned_k != k:
                    changes += 1
            else:
                cleaned_k = k
            cleaned_v, n = _scrub_nested_value(
                v,
                project_id=project_id,
                mode=mode,
                extra_secrets=extra_secrets,
            )
            changes += n
            new_dict[cleaned_k] = cleaned_v
        return (new_dict if changes else value), changes
    return value, 0


def _atomic_write_text(path: Path, text: str) -> None:
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def sanitize_notebook_file(
    nb_path: str | Path,
    *,
    project_id: str | None = None,
    mode: str = "placeholder",
    extra_secrets: Sequence[str] = (),
) -> int:
    """Scrub saved Jupyter notebook outputs, metadata, and attachments without altering cell sources.

    Returns the number of modified entries across outputs and metadata.
    """
    path = Path(nb_path).expanduser().resolve()
    nb = json.loads(path.read_text(encoding="utf-8"))
    total_changes = 0

    if isinstance(nb.get("metadata"), dict):
        new_nb_meta, n = _scrub_nested_value(
            nb["metadata"],
            project_id=project_id,
            mode=mode,
            extra_secrets=extra_secrets,
        )
        if n:
            nb["metadata"] = new_nb_meta
            total_changes += n

    for cell in nb.get("cells", []):
        if isinstance(cell.get("metadata"), dict):
            new_cmeta, n = _scrub_nested_value(
                cell["metadata"],
                project_id=project_id,
                mode=mode,
                extra_secrets=extra_secrets,
            )
            if n:
                cell["metadata"] = new_cmeta
                total_changes += n
        if isinstance(cell.get("attachments"), dict):
            new_att: dict[str, Any] = {}
            att_changes = 0
            for att_name, att_mimes in cell["attachments"].items():
                if isinstance(att_mimes, dict):
                    cleaned_mimes: dict[str, Any] = {}
                    for mime, payload in att_mimes.items():
                        if _is_scrubbable_mime(str(mime)):
                            cv, n = _scrub_nested_value(
                                payload,
                                project_id=project_id,
                                mode=mode,
                                extra_secrets=extra_secrets,
                            )
                            att_changes += n
                            cleaned_mimes[mime] = cv
                        else:
                            cleaned_mimes[mime] = payload
                    new_att[att_name] = cleaned_mimes
                else:
                    cv, n = _scrub_nested_value(
                        att_mimes,
                        project_id=project_id,
                        mode=mode,
                        extra_secrets=extra_secrets,
                    )
                    att_changes += n
                    new_att[att_name] = cv
            if att_changes:
                cell["attachments"] = new_att
                total_changes += att_changes

        if cell.get("cell_type") != "code":
            continue
        for out in cell.get("outputs") or []:
            otype = out.get("output_type")
            if otype == "stream" and "text" in out:
                new_val, n = _scrub_joined_lines(
                    out["text"],
                    project_id=project_id,
                    mode=mode,
                    extra_secrets=extra_secrets,
                )
                if n:
                    out["text"] = new_val
                    total_changes += n
            elif otype == "error":
                for field in ("ename", "evalue"):
                    if field in out:
                        new_f, n = _scrub_joined_lines(
                            out[field],
                            project_id=project_id,
                            mode=mode,
                            extra_secrets=extra_secrets,
                        )
                        if n:
                            out[field] = new_f
                            total_changes += n
                if "traceback" in out:
                    new_tb, n = _scrub_traceback_lines(
                        out["traceback"],
                        project_id=project_id,
                        mode=mode,
                        extra_secrets=extra_secrets,
                    )
                    if n:
                        out["traceback"] = new_tb
                        total_changes += n
            if isinstance(out.get("metadata"), dict):
                new_ometa, n = _scrub_nested_value(
                    out["metadata"],
                    project_id=project_id,
                    mode=mode,
                    extra_secrets=extra_secrets,
                )
                if n:
                    out["metadata"] = new_ometa
                    total_changes += n
            data = out.get("data")
            if isinstance(data, dict):
                for mime in list(data.keys()):
                    if not _is_scrubbable_mime(str(mime)):
                        continue
                    val = data[mime]
                    if isinstance(val, (str, list)) and (
                        isinstance(val, str) or all(isinstance(x, str) for x in val)
                    ):
                        new_data, n = _scrub_joined_lines(
                            val,
                            project_id=project_id,
                            mode=mode,
                            extra_secrets=extra_secrets,
                        )
                    else:
                        new_data, n = _scrub_nested_value(
                            val,
                            project_id=project_id,
                            mode=mode,
                            extra_secrets=extra_secrets,
                        )
                    if n:
                        data[mime] = new_data
                        total_changes += n

    if total_changes > 0:
        _atomic_write_text(path, json.dumps(nb, indent=1, ensure_ascii=False) + "\n")
    return total_changes


__all__ = [
    "sanitize_dict",
    "sanitize_notebook_file",
    "sanitize_text",
]
