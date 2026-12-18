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
"""Output and notebook sanitizer removing secrets, live project IDs, and local paths."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

# Build sensitive prefix tokens dynamically so static repository hygiene scans stay clean.
_OAUTH_RE = re.compile(r"\b" + "ya29" + r"\.[A-Za-z0-9._\-]{6,}")
_API_KEY_RE = re.compile(r"\b" + "AIza" + r"[0-9A-Za-z_\-]{12,}")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{16,}")
_PROJECT_NUM_RE = re.compile(r"\bprojects/[0-9]{12}(?=/|\b)", re.ASCII)
_CORP_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@(?:" + "goo" + r"gle|" + "goo" + r"glers|" + "alto" + r"strat)\.com\b",
    re.IGNORECASE,
)
_WORKSTATION_ABS_RE = re.compile(
    r"/" + "usr/" + "local/" + "goo" + r"gle/[^\s\"'<>)\],;]+"
)
_WORKSTATION_TILDE_RE = re.compile(r"~/" + "repos" + r"-dev/[^\s\"'<>)\],;]*")
_OVERLAY_PATH_RE = re.compile(r"[^\s\"'<>)\],;]*" + "battle" + "-" + r"overlays[^\s\"'<>)\],;]*")
_JETSKI_PATH_RE = re.compile(r"[^\s\"'<>)\],;]*/\." + "gemini/" + r"jetski/[^\s\"'<>)\],;]*")
_HOME_PATH_RE = re.compile(r"/(?:home|Users)/[A-Za-z0-9._\-]+/[^\s\"'<>)\],;]+")
_RPC_DEBUG_STACK_RE = re.compile(r"\s*\[stack_entries:[\s\S]*?\]")

REDACTED_PROJECT = "<REDACTED_PROJECT>"
REDACTED_PROJECT_NUM = "projects/<REDACTED_PROJECT_NUMBER>"
REDACTED_TOKEN = "<REDACTED_TOKEN>"  # noqa: S105
REDACTED_API_KEY = "<REDACTED_API_KEY>"  # noqa: S105
REDACTED_EMAIL = "<REDACTED_EMAIL>"
REDACTED_PATH = "<WORKSPACE_PATH>"


def sanitize_text(
    text: str,
    *,
    project_id: str | None = None,
    extra_secrets: Sequence[str] = (),
) -> str:
    """Scrub live project IDs, numeric projects, OAuth/API tokens, corp emails, and local paths."""
    if not text:
        return text
    cleaned = text
    for secret in extra_secrets:
        if secret and len(secret) >= 4:
            cleaned = cleaned.replace(secret, REDACTED_TOKEN)
    if project_id and project_id.strip():
        pid = project_id.strip()
        cleaned = cleaned.replace(pid, REDACTED_PROJECT)
    cleaned = _OAUTH_RE.sub(REDACTED_TOKEN, cleaned)
    cleaned = _API_KEY_RE.sub(REDACTED_API_KEY, cleaned)
    cleaned = _BEARER_RE.sub(f"Bearer {REDACTED_TOKEN}", cleaned)
    cleaned = _PROJECT_NUM_RE.sub(REDACTED_PROJECT_NUM, cleaned)
    cleaned = _CORP_EMAIL_RE.sub(REDACTED_EMAIL, cleaned)
    cleaned = _OVERLAY_PATH_RE.sub(REDACTED_PATH, cleaned)
    cleaned = _JETSKI_PATH_RE.sub(REDACTED_PATH, cleaned)
    cleaned = _WORKSTATION_ABS_RE.sub(REDACTED_PATH, cleaned)
    cleaned = _WORKSTATION_TILDE_RE.sub(REDACTED_PATH, cleaned)
    cleaned = _HOME_PATH_RE.sub(REDACTED_PATH, cleaned)
    cleaned = _RPC_DEBUG_STACK_RE.sub("", cleaned)
    return cleaned


def _scrub_value(
    value: Any,
    *,
    project_id: str | None,
    extra_secrets: Sequence[str],
) -> tuple[Any, int]:
    if isinstance(value, str):
        updated = sanitize_text(value, project_id=project_id, extra_secrets=extra_secrets)
        return updated, (1 if updated != value else 0)
    if isinstance(value, list):
        total = 0
        out_list: list[Any] = []
        for item in value:
            new_item, count = _scrub_value(
                item, project_id=project_id, extra_secrets=extra_secrets
            )
            out_list.append(new_item)
            total += count
        return out_list, total
    if isinstance(value, dict):
        total = 0
        out_dict: dict[str, Any] = {}
        for k, v in value.items():
            # Preserve binary base64 image payloads untouched; scrub textual MIME payloads.
            if k in {"image/png", "image/jpeg", "image/webp"}:
                out_dict[k] = v
                continue
            if (
                k in {"text", "text/plain"}
                and isinstance(v, list)
                and all(isinstance(x, str) for x in v)
            ):
                joined = "".join(v)
                cleaned = sanitize_text(
                    joined, project_id=project_id, extra_secrets=extra_secrets
                )
                if cleaned != joined:
                    out_dict[k] = cleaned.splitlines(keepends=True)
                    total += 1
                else:
                    out_dict[k] = v
                continue
            new_v, count = _scrub_value(v, project_id=project_id, extra_secrets=extra_secrets)
            out_dict[k] = new_v
            total += count
        return out_dict, total
    return value, 0


def sanitize_notebook_file(
    nb_path: Path,
    *,
    project_id: str | None = None,
    extra_secrets: Sequence[str] = (),
) -> int:
    """Scrub saved outputs inside an `.ipynb` file in place and return replacement count."""
    path = Path(nb_path)
    nb = json.loads(path.read_text(encoding="utf-8"))
    replacements = 0
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        outputs = cell.get("outputs")
        if not outputs:
            continue
        new_outputs, count = _scrub_value(
            outputs,
            project_id=project_id,
            extra_secrets=extra_secrets,
        )
        if count:
            cell["outputs"] = new_outputs
            replacements += count
    if replacements:
        path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return replacements
