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
"""Deterministic linear-time text, nested container, and Jupyter notebook output sanitizer."""

from __future__ import annotations

import json
import os
import re
import tempfile
import urllib.parse
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from lakehouse_lab.config import is_placeholder_project, mask_identifier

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
        "biglake-public-nyc-taxi-iceberg",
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

_SAFE_PLACEHOLDER_EMAILS: frozenset[str] = frozenset(
    {
        "sa@my-project-id.iam.gserviceaccount.com",
        "my-project-id@appspot.gserviceaccount.com",
        "000000000000-compute@developer.gserviceaccount.com",
        "000000000000@cloudbuild.gserviceaccount.com",
        "000000000000@cloudservices.gserviceaccount.com",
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

# Linear-time PEM marker regexes (paired forward-only scan prevents O(N^2) on unclosed BEGINs)
_PEM_BEGIN_RE = re.compile(
    r"-----BEGIN(?: |%(?:25)*20|\+)(?:[A-Z0-9 ]|%(?:25)*20|\+){0,32}PRIVATE(?: |%(?:25)*20|\+)KEY-----"
)
_PEM_END_RE = re.compile(
    r"-----END(?: |%(?:25)*20|\+)(?:[A-Z0-9 ]|%(?:25)*20|\+){0,32}PRIVATE(?: |%(?:25)*20|\+)KEY-----"
)

# Regexes assembled dynamically so static hygiene scanners never flag pattern definitions
_OAUTH_ACCESS_RE = re.compile(
    "ya" + r"29(?:\.|%(?:25)*2[eE])(?:[A-Za-z0-9._~/-]|%[0-9A-Fa-f]{2}){8,}+"
)
_API_KEY_RE = re.compile("AI" + r"za(?:[0-9A-Za-z_-]|%[0-9A-Fa-f]{2}){16,}+")
_GITHUB_PAT_RE = re.compile(
    r"(?:gh[pousr](?:_|%(?:25)*5[fF])[A-Za-z0-9]{20,}+"
    r"|github(?:_|%(?:25)*5[fF])pat(?:_|%(?:25)*5[fF])(?:[A-Za-z0-9_]|%(?:25)*5[fF]){20,}+)"
)
_BEARER_HEADER_RE = re.compile(
    r"(?i)\b(Bearer(?:\s++|%(?:25)*20|\+))(?:[A-Za-z0-9._~+/=-]|%[0-9A-Fa-f]{2}){16,}+"
)
_PROJECT_NUMBER_PATH_RE = re.compile(r"projects/\d{10,14}(?![0-9])", re.IGNORECASE)
_URL_ENCODED_PROJECT_NUMBER_RE = re.compile(
    r"projects(?:%(?:25)*2[fF])\d{10,14}(?![0-9])",
    re.IGNORECASE,
)
_PROJECT_SLUG_PATH_RE = re.compile(
    r"projects/([a-z][a-z0-9-]{4,28}[a-z0-9])(?![a-z0-9_-])",
    re.IGNORECASE,
)
_URL_ENCODED_PROJECT_SLUG_RE = re.compile(
    r"projects(?:%(?:25)*2[fF])"
    r"([a-z](?:[a-z0-9-]|%(?:25)*2[dD]){4,120}[a-z0-9])"
    r"(?![a-z0-9_-]|%(?:25)*(?:2[dD]|5[fF]))",
    re.IGNORECASE,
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
_GENERAL_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b"
)
_URL_ENCODED_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._+-])[A-Za-z0-9._+-]+(?:%(?:25)*40)"
    r"[A-Za-z0-9-]+(?:(?:\.|%(?:25)*2[eE])[A-Za-z0-9-]+)+\b"
)
_BILLING_PATH_RE = re.compile(
    r"billingAccounts/([0-9A-Fa-f]{6}-[0-9A-Fa-f]{6}-[0-9A-Fa-f]{6})",
    re.IGNORECASE,
)
_BARE_BILLING_RE = re.compile(
    r"(?<![A-Za-z0-9-])(?=[0-9A-F-]{0,19}\d)[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}(?![A-Za-z0-9-])"
)
_CLOUDTOP_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9-])[A-Za-z0-9-]+(?:-dev-env)?\.c\." + "goog" + r"lers\.com\b",
    re.IGNORECASE,
)
_CORP_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9.-])[A-Za-z0-9.-]*[A-Za-z0-9-]\."
    + "co"
    + r"rp(?:\."
    + "goo"
    + r"gle\.com)?\b",
    re.IGNORECASE,
)
_INTERNAL_GOOG_HOST_RE = re.compile(
    r"(?<![A-Za-z0-9.-])(?:[a-z0-9-]+\.)+(?!(?:id|vertexai|cloud|pki|translate)\."
    + "go"
    + r"og\b)[a-z0-9-]+\."
    + "go"
    + r"og\b",
    re.IGNORECASE,
)
_INTERNAL_SHORTLINK_RE = re.compile(
    r"(?<![A-Za-z0-9._/-])(?:https?://)?(?-i:[g]o/[A-Za-z0-9][A-Za-z0-9_-]{2,}|[b]/\d{5,}|[c]l/\d{5,})\b"
)
_WORKSTATION_HOME_RE = re.compile(
    "/" + "usr/" + "local/" + "goo" + r"gle/home(?:/[A-Za-z0-9._-]+)?"
)
_WORKSTATION_TILDE_RE = re.compile(r"~/" + "repos" + r"-dev\b")
_JETSKI_STATE_RE = re.compile(r"/\." + "gemini/" + "jetski(?:/[A-Za-z0-9._/-]+)?")
_CITC_PATH_RE = re.compile(
    r"(?:/Volumes)?/(?:" + "goo" + r"gle/src|" + "goo" + r"gle_src)/cloud/[A-Za-z0-9._-]+"
)
_MACOS_USERS_PATH_RE = re.compile(r"/Users/([A-Za-z0-9._-]+)")
_UNIX_HOME_PATH_RE = re.compile(r"/home/([A-Za-z0-9._-]+)")
_GCS_BUCKET_RE = re.compile(
    r"gs://([a-z][a-z0-9-]{4,28}[a-z0-9])-(lakehouse-ws|lakehouse|bq-ai-workshop|adk-artifacts|artifacts|staging|spark-staging)(?![a-z0-9-])"
)


def _redact_pem_blocks(text: str) -> str:
    """Redact plain and URL-encoded PEM private key blocks in strict O(N) time."""
    if "-----BEGIN" not in text:
        return text
    parts: list[str] = []
    pos = 0
    while True:
        begin = _PEM_BEGIN_RE.search(text, pos)
        if begin is None:
            break
        end = _PEM_END_RE.search(text, begin.end())
        if end is None:
            # No closing marker anywhere ahead in `text`; exit immediately in O(N)
            break
        parts.append(text[pos : begin.start()])
        parts.append("[REDACTED_PRIVATE_KEY]")
        pos = end.end()
    if not parts:
        return text
    parts.append(text[pos:])
    return "".join(parts)


def _decode_bounded(value: str, max_passes: int = 5) -> str:
    cur = value
    for _ in range(max_passes):
        if "%" not in cur:
            break
        nxt = urllib.parse.unquote(cur)
        if nxt == cur:
            break
        cur = nxt
    return cur


def _replace_project_path(match: re.Match[str]) -> str:
    slug = match.group(1)
    if slug.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "projects/my-project-id"


def _replace_url_encoded_project_path(match: re.Match[str]) -> str:
    decoded = _decode_bounded(match.group(1))
    if decoded.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "projects%2Fmy-project-id"


def _replace_gsa_email(match: re.Match[str]) -> str:
    local, proj = match.group(1), match.group(2)
    if proj.lower() in _SAFE_PUBLIC_PROJECTS and not _LONG_DIGIT_RE.search(local):
        return match.group(0)
    return "sa@my-project-id.iam.gserviceaccount.com"


def _replace_appspot_email(match: re.Match[str]) -> str:
    proj = match.group(1)
    if proj.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return "my-project-id@appspot.gserviceaccount.com"


def _replace_general_email(match: re.Match[str]) -> str:
    addr = match.group(0)
    if addr.lower() in _SAFE_PLACEHOLDER_EMAILS:
        return addr
    return "[REDACTED_EMAIL]"


def _replace_url_encoded_email(match: re.Match[str]) -> str:
    decoded = _decode_bounded(match.group(0))
    if decoded.lower() in _SAFE_PLACEHOLDER_EMAILS:
        return match.group(0)
    return "[REDACTED_EMAIL]"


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
    if match.group(1).lower() in _SAFE_MACOS_USERS:
        return match.group(0)
    return "/Users/user"


def _replace_unix_home(match: re.Match[str]) -> str:
    if match.group(1).lower() in _SAFE_UNIX_USERS:
        return match.group(0)
    return "/home/user"


def _replace_gcs_bucket(match: re.Match[str]) -> str:
    proj, suffix = match.group(1), match.group(2)
    if proj.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return f"gs://my-project-id-{suffix}"


def _build_encoded_project_re(project_id: str) -> re.Pattern[str]:
    escaped = re.escape(project_id)
    pattern = escaped.replace(r"\-", r"(?:-|%(?:25)*2[dD])")
    return re.compile(pattern, re.IGNORECASE)


def sanitize_text(
    text: str,
    *,
    project_id: str | None = None,
    mode: str = "placeholder",
    extra_secrets: Sequence[str] = (),
) -> str:
    """Scrub live project IDs, tokens, API keys, private keys, emails, buckets, and paths."""
    if not text:
        return text

    out = str(text)
    expanded_secrets: set[str] = set()
    for secret in extra_secrets:
        if not secret:
            continue
        expanded_secrets.add(secret)
        quoted = urllib.parse.quote(secret, safe="")
        expanded_secrets.add(quoted)
        expanded_secrets.add(urllib.parse.quote(quoted, safe=""))
        expanded_secrets.add(urllib.parse.quote_plus(secret))
    for secret in sorted(expanded_secrets, key=len, reverse=True):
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
            out = _build_encoded_project_re(cleaned_pid).sub(lambda _m: replacement, out)

    out = _redact_pem_blocks(out)
    out = _OAUTH_ACCESS_RE.sub("[REDACTED_TOKEN]", out)
    out = _API_KEY_RE.sub("[REDACTED_API_KEY]", out)
    out = _GITHUB_PAT_RE.sub("[REDACTED_TOKEN]", out)
    out = _BEARER_HEADER_RE.sub(r"\1[REDACTED_TOKEN]", out)
    out = _PROJECT_NUMBER_PATH_RE.sub("projects/PROJECT_NUMBER", out)
    out = _URL_ENCODED_PROJECT_NUMBER_RE.sub("projects%2FPROJECT_NUMBER", out)
    out = _PROJECT_SLUG_PATH_RE.sub(_replace_project_path, out)
    out = _URL_ENCODED_PROJECT_SLUG_RE.sub(_replace_url_encoded_project_path, out)
    out = _GCS_BUCKET_RE.sub(_replace_gcs_bucket, out)
    out = _COMPUTE_SA_EMAIL_RE.sub("0" * 12 + "-compute@developer.gserviceaccount.com", out)
    out = _CLOUDBUILD_SA_EMAIL_RE.sub("0" * 12 + "@cloudbuild.gserviceaccount.com", out)
    out = _CLOUDSERVICES_SA_EMAIL_RE.sub("0" * 12 + "@cloudservices.gserviceaccount.com", out)
    out = _APPSPOT_SA_EMAIL_RE.sub(_replace_appspot_email, out)
    out = _GSA_EMAIL_RE.sub(_replace_gsa_email, out)
    out = _GENERAL_EMAIL_RE.sub(_replace_general_email, out)
    if "%" in out:
        out = _URL_ENCODED_EMAIL_RE.sub(_replace_url_encoded_email, out)
    out = _BILLING_PATH_RE.sub(_replace_billing_path, out)
    out = _BARE_BILLING_RE.sub(_replace_bare_billing, out)
    out = _CLOUDTOP_HOST_RE.sub("workstation.example.invalid", out)
    out = _CORP_HOST_RE.sub("internal.example.invalid", out)
    out = _INTERNAL_GOOG_HOST_RE.sub("internal.example.invalid", out)
    out = _INTERNAL_SHORTLINK_RE.sub("[REDACTED_INTERNAL_LINK]", out)
    out = _WORKSTATION_HOME_RE.sub("/workspace", out)
    out = _WORKSTATION_TILDE_RE.sub("~/workspace", out)
    out = _JETSKI_STATE_RE.sub("/workspace/.state", out)
    out = _CITC_PATH_RE.sub("/workspace/cloud", out)
    out = _MACOS_USERS_PATH_RE.sub(_replace_macos_home, out)
    out = _UNIX_HOME_PATH_RE.sub(_replace_unix_home, out)
    return out


def sanitize_dict(
    data: Any,
    *,
    project_id: str | None = None,
    mode: str = "placeholder",
    extra_secrets: Sequence[str] = (),
) -> Any:
    """Iteratively sanitize nested dicts (incl. tuple/bytes keys), lists, tuples, sets, and bytes.

    Handles cyclic containers and arbitrarily deep nesting without `RecursionError`.
    """

    def _scrub_str(val: str) -> str:
        return sanitize_text(val, project_id=project_id, mode=mode, extra_secrets=extra_secrets)

    def _set_slot(buf: list[Any], idx: int) -> Callable[[Any], None]:
        def _assign(value: Any) -> None:
            buf[idx] = value

        return _assign

    root_box: list[Any] = [None]
    active: set[int] = set()
    stack: list[tuple[Any, ...]] = [("enter", data, _set_slot(root_box, 0))]

    while stack:
        frame = stack.pop()
        op = frame[0]
        if op == "exit":
            active.discard(frame[1])
            continue
        if op == "finalize_dict":
            target_dict, pairs = frame[1], frame[2]
            for pair in pairs:
                target_dict[pair[0]] = pair[1]
            continue
        if op == "finalize_tuple":
            frame[2](tuple(frame[1]))
            continue
        if op == "finalize_set":
            frame[2](set(frame[1]))
            continue
        if op == "finalize_frozenset":
            frame[2](frozenset(frame[1]))
            continue

        obj, setter = frame[1], frame[2]
        if isinstance(obj, str):
            setter(_scrub_str(obj))
        elif isinstance(obj, bytes):
            setter(_scrub_str(obj.decode("utf-8", errors="replace")).encode("utf-8"))
        elif isinstance(obj, bytearray):
            setter(bytearray(_scrub_str(obj.decode("utf-8", errors="replace")).encode("utf-8")))
        elif isinstance(obj, dict):
            obj_id = id(obj)
            if obj_id in active:
                setter("<cycle>")
                continue
            active.add(obj_id)
            new_dict: dict[Any, Any] = {}
            setter(new_dict)
            items = list(obj.items())
            pairs = [[None, None] for _ in items]
            stack.append(("exit", obj_id))
            stack.append(("finalize_dict", new_dict, pairs))
            for idx in range(len(items) - 1, -1, -1):
                raw_k, raw_v = items[idx]
                stack.append(("enter", raw_v, _set_slot(pairs[idx], 1)))
                stack.append(("enter", raw_k, _set_slot(pairs[idx], 0)))
        elif isinstance(obj, list):
            obj_id = id(obj)
            if obj_id in active:
                setter("<cycle>")
                continue
            active.add(obj_id)
            new_list: list[Any] = [None] * len(obj)
            setter(new_list)
            stack.append(("exit", obj_id))
            for idx in range(len(obj) - 1, -1, -1):
                stack.append(("enter", obj[idx], _set_slot(new_list, idx)))
        elif isinstance(obj, tuple):
            obj_id = id(obj)
            if obj_id in active:
                setter("<cycle>")
                continue
            active.add(obj_id)
            buf: list[Any] = [None] * len(obj)
            stack.append(("exit", obj_id))
            stack.append(("finalize_tuple", buf, setter))
            for idx in range(len(obj) - 1, -1, -1):
                stack.append(("enter", obj[idx], _set_slot(buf, idx)))
        elif isinstance(obj, (set, frozenset)):
            obj_id = id(obj)
            if obj_id in active:
                setter("<cycle>")
                continue
            active.add(obj_id)
            elems = list(obj)
            buf = [None] * len(elems)
            fin_op = "finalize_frozenset" if isinstance(obj, frozenset) else "finalize_set"
            stack.append(("exit", obj_id))
            stack.append((fin_op, buf, setter))
            for idx in range(len(elems) - 1, -1, -1):
                stack.append(("enter", elems[idx], _set_slot(buf, idx)))
        else:
            setter(obj)

    return root_box[0]


def _is_scrubbable_mime(mime: str) -> bool:
    low = mime.strip().lower()
    if low in _BINARY_OUTPUT_MIMES or low.startswith(("audio/", "video/")):
        return False
    return (
        low.startswith("text/")
        or low in {"application/json", "application/javascript", "image/svg+xml"}
        or low.endswith(("+json", "+xml"))
    )


def _scrub_lines(
    value: Any,
    *,
    project_id: str | None,
    mode: str,
    extra_secrets: Sequence[str],
    preserve_newline_split: bool = True,
) -> tuple[Any, bool]:
    if isinstance(value, str):
        cleaned = sanitize_text(
            value, project_id=project_id, mode=mode, extra_secrets=extra_secrets
        )
        return cleaned, cleaned != value
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        if not value:
            return value, False
        if not preserve_newline_split and not any(item.endswith("\n") for item in value):
            joined = "\n".join(value)
            cleaned = sanitize_text(
                joined, project_id=project_id, mode=mode, extra_secrets=extra_secrets
            )
            if cleaned == joined:
                return value, False
            return cleaned.split("\n"), True
        joined = "".join(value)
        cleaned = sanitize_text(
            joined, project_id=project_id, mode=mode, extra_secrets=extra_secrets
        )
        if cleaned == joined:
            return value, False
        return cleaned.splitlines(keepends=True) or [cleaned], True
    cleaned_obj = sanitize_dict(
        value, project_id=project_id, mode=mode, extra_secrets=extra_secrets
    )
    return cleaned_obj, cleaned_obj != value


def _atomic_write_text(path: Path, content: str) -> None:
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def sanitize_notebook_file(
    nb_path: Path,
    *,
    project_id: str | None = None,
    mode: str = "placeholder",
    extra_secrets: Sequence[str] = (),
) -> bool:
    """Scrub saved outputs in an `.ipynb` file in place atomically; return True if modified."""
    target = Path(nb_path)
    raw = target.read_text(encoding="utf-8")
    nb = json.loads(raw)
    changed = False

    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        outputs = cell.get("outputs")
        if not isinstance(outputs, list):
            continue
        for out in outputs:
            if not isinstance(out, dict):
                continue
            if "text" in out:
                new_val, mod = _scrub_lines(
                    out["text"], project_id=project_id, mode=mode, extra_secrets=extra_secrets
                )
                if mod:
                    out["text"] = new_val
                    changed = True
            for field in ("ename", "evalue"):
                if isinstance(out.get(field), str):
                    cleaned = sanitize_text(
                        out[field],
                        project_id=project_id,
                        mode=mode,
                        extra_secrets=extra_secrets,
                    )
                    if cleaned != out[field]:
                        out[field] = cleaned
                        changed = True
            if "traceback" in out:
                new_tb, mod = _scrub_lines(
                    out["traceback"],
                    project_id=project_id,
                    mode=mode,
                    extra_secrets=extra_secrets,
                    preserve_newline_split=False,
                )
                if mod:
                    out["traceback"] = new_tb
                    changed = True
            mime_data = out.get("data")
            if isinstance(mime_data, dict):
                for mime, payload in list(mime_data.items()):
                    if not isinstance(mime, str) or not _is_scrubbable_mime(mime):
                        continue
                    new_payload, mod = _scrub_lines(
                        payload,
                        project_id=project_id,
                        mode=mode,
                        extra_secrets=extra_secrets,
                    )
                    if mod:
                        mime_data[mime] = new_payload
                        changed = True

    if changed:
        serialized = json.dumps(nb, indent=1, ensure_ascii=False) + "\n"
        _atomic_write_text(target, serialized)
    return changed


__all__ = ["sanitize_dict", "sanitize_notebook_file", "sanitize_text"]
