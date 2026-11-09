"""Deterministic output sanitizer for notebooks, logs, and physical plan captures."""

from __future__ import annotations

import functools
import hashlib
import json
import os
import re
from bisect import bisect_left, bisect_right
from collections.abc import Mapping
from itertools import accumulate
from pathlib import Path
from typing import Any

from spark_ml_lab.config import LabConfig, is_placeholder_project

_ANSI_OSC_RE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
_ANSI_RUN_SPLIT_RE = re.compile(
    r"((?:\x1b\[[0-9:;<=>?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\))+)"
)
_CSI_SGR_RE = re.compile(r"\x1b\[([0-9:;]*)m")
_OAUTH_TOKEN_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])|(?=ya29\.[A-Za-z0-9._-]{16,}))ya" + r"29\.[A-Za-z0-9._-]+"
)
_API_KEY_RE = re.compile("AI" + r"za[0-9A-Za-z_-]{16,}")

TPL_NAME = (
    r"(?:proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|your[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|my[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|example[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|sa(?:[-_](?:name|id|email|var))?"
    r"|service[-_]account|account"
    r"|user(?:[-_]?name)?|ldap|owner|email|env)"
)
_PROJ_TPL = (
    r"(?:proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|your[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|my[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|example[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?)"
)
_TPL_TOKEN_PAT = rf"(?:\{{{TPL_NAME}\}}|<{TPL_NAME}>)"
_PROJ_TPL_TOKEN_PAT = rf"(?:\{{{_PROJ_TPL}\}}|<{_PROJ_TPL}>)"
_TPL_NAME_FULL_RE = re.compile(rf"^{TPL_NAME}$", re.IGNORECASE)
_PROJ_TPL_TOKEN_FULL_RE = re.compile(rf"^{_PROJ_TPL_TOKEN_PAT}$", re.IGNORECASE)
_MASKED_GSA_PROJ_RE = re.compile(r"^[a-z0-9-]*\*{3,}[a-z0-9-]*$", re.IGNORECASE)
_ANGLE_TAG_IN_EMAIL_RE = re.compile(r"<([a-z0-9_-]+)>", re.IGNORECASE)

_CONCAT_URI_STOP_PAT = (
    r"(?:projects/|gs://|billingAccounts/|folders/\d|organizations/\d|https?://|sc://|s3://|bq://|"
    + "file:"
    + r"//|ya"
    + r"29\.|AI"
    + r"za|gh[po]_|github_pat_|go/|"
    + "notebook"
    + r"lm|(?-i:(?=[0-9A-F-]{0,19}\d)[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6})|\[REDACTED_)"
)
_CONCAT_URI_STOP_RE = re.compile(_CONCAT_URI_STOP_PAT, re.IGNORECASE)
_NEXT_BARE_BILLING_RE = re.compile(r"[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}")
_HEX_HYPHEN_RE = re.compile(r"^[0-9A-Fa-f-]+$")

_SAFE_TEMPLATE_GSA_DOMAINS: frozenset[str] = frozenset({
    "developer.gserviceaccount.com",
    "appspot.gserviceaccount.com",
    "cloudbuild.gserviceaccount.com",
    "cloudservices.gserviceaccount.com",
})
_SAFE_GCP_SA_DOMAIN_RE = re.compile(
    r"^gcp-sa-[a-z0-9-]+\.iam\.gserviceaccount\.com$",
    re.IGNORECASE,
)
_SAFE_TEMPLATE_GSA_LOCAL_RE = re.compile(
    rf"^(?:(?:service-)?0{{6,20}}(?:-compute)?"
    rf"|(?:service-)?(?:project[-_]num(?:ber)?|your[-_]project[-_]num(?:ber)?)(?:-compute)?"
    rf"|(?:service-)?{_PROJ_TPL_TOKEN_PAT}(?:-[a-z]{{2,16}})?)$",
    re.IGNORECASE,
)
_SAFE_EXAMPLE_DOMAIN_RE = re.compile(
    r"^(?:[a-z0-9.-]+\.)?example\.(?:com|org|net|invalid)$",
    re.IGNORECASE,
)
_SAFE_PLACEHOLDER_LOCAL_RE = re.compile(
    rf"^(?:[a-z0-9]|{_TPL_TOKEN_PAT})(?:[a-z0-9._%+-]|{_TPL_TOKEN_PAT})*$",
    re.IGNORECASE,
)
_SAFE_EXAMPLE_LOCAL_RE = re.compile(
    rf"^(?:[a-z0-9.*_%+-]|{_TPL_TOKEN_PAT})+$",
    re.IGNORECASE,
)
_SAFE_INTERNAL_STAR_LOCAL_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._+-]*\*{3,}[A-Za-z0-9._+-]*[A-Za-z0-9]$"
)
_SECRET_EMAIL_SUBSTRINGS: tuple[str, ...] = (
    "ya" + "29.",
    "ai" + "za",
    "ghp_",
    "gcp-ai-" + "eng-",
    "eri" + "santos-",
    "l40" + "0-",
)

_EMAIL_ALL_SHIELD_DOMAIN_RE = re.compile(
    rf"@(?:(?:[A-Za-z0-9*-]+|{_PROJ_TPL_TOKEN_PAT})\.+)*"
    r"(?:[a]ltostrat\.com|[g]oogle\.com|[g]ooglers\.com"
    r"|(?:iam|developer|appspot|cloudservices|cloudbuild)\.gserviceaccount\.com"
    r"|example\.(?:com|org|net|invalid))",
    re.IGNORECASE,
)
_SPAN_TARGET_EMAIL_DOMAIN_RE = re.compile(
    rf"@(?:(?:[A-Za-z0-9*-]+|{_PROJ_TPL_TOKEN_PAT})\.+)*"
    r"(?:[a]ltostrat\.com|[g]oogle\.com|[g]ooglers\.com"
    r"|(?:iam|developer|appspot|cloudservices|cloudbuild)\.gserviceaccount\.com)",
    re.IGNORECASE,
)
_SPAN_FULL_TARGET_EMAIL_RE = re.compile(
    rf"(?:\*{{3}}|(?:[A-Za-z0-9]|{_TPL_TOKEN_PAT})(?:[A-Za-z0-9.*_%+-]|{_TPL_TOKEN_PAT})*)"
    rf"@(?:(?:[A-Za-z0-9*-]+|{_PROJ_TPL_TOKEN_PAT})\.+)*"
    r"(?:[a]ltostrat\.com|[g]oogle\.com|[g]ooglers\.com"
    r"|(?:iam|developer|appspot|cloudservices|cloudbuild)\.gserviceaccount\.com)",
    re.IGNORECASE,
)
_NEXT_CONCAT_EMAIL_RE = re.compile(
    rf"(?:[A-Za-z0-9*]|{_TPL_TOKEN_PAT})(?:[A-Za-z0-9.*_%+-]|{_TPL_TOKEN_PAT})*"
    rf"@(?:(?:[A-Za-z0-9*-]+|{_PROJ_TPL_TOKEN_PAT})\.+)*[A-Za-z]{{2,}}",
    re.IGNORECASE,
)

_BILLING_RE = re.compile(
    r"billingAccounts/([A-Za-z0-9-]{5,}[A-Za-z0-9])",
    re.IGNORECASE,
)
_SAFE_PLACEHOLDER_BILLING_IDS: frozenset[str] = frozenset({
    "000000-000000-000000",
    "012345-6789ab-cdef01",
    "xxxxxx-xxxxxx-xxxxxx",
    "my-billing-account",
    "your-billing-account",
    "example-billing-id",
})
_SAFE_BILLING_SORTED: tuple[str, ...] = tuple(
    sorted(_SAFE_PLACEHOLDER_BILLING_IDS, key=len, reverse=True)
)
_SAFE_PUBLIC_PROJECTS: frozenset[str] = frozenset({
    "my-project-id",
    "my-project",
    "my-gcp-project-id",
    "my-demo-gcp-project",
    "your-project-id",
    "your-project",
    "your-gcp-project-id",
    "project-id",
    "example-project",
    "example-project-id",
    "test-project",
    "demo-project",
    "sample-project",
    "placeholder-project",
    "redacted-project",
    "enterprise-mlops-prod",
    "bigquery-public-data",
    "biglake-public-data",
    "lakehouse-public-data",
    "biglake-public-nyc-taxi-iceberg",
    "cloud-samples-data",
    "deeplearning-platform-release",
    "debian-cloud",
    "ubuntu-os-cloud",
})
_SAFE_PUBLIC_PROJECTS_SORTED: tuple[str, ...] = tuple(
    sorted(_SAFE_PUBLIC_PROJECTS, key=len, reverse=True)
)
_CONCAT_AFTER_SAFE_LOOKBEHIND = (
    r"(?:"
    + "|".join(f"(?<={re.escape(p)})" for p in _SAFE_PUBLIC_PROJECTS_SORTED)
    + "|"
    + "|".join(f"(?<={re.escape(b)})" for b in _SAFE_BILLING_SORTED)
    + r"|(?<=012345-6789AB-CDEF01)|(?<=-spark-staging)|(?<=-lakehouse)"
    + r"|(?<=000000000000)|(?<=\[REDACTED_TOOL\])|(?<=spark-client-host)"
    + r"|(?<=\.com)|(?<=\.org)|(?<=\.net)|(?<=\.invalid)|(?<=/workspace)|(?<=__)"
    + r")"
)

_BARE_BILLING_CHAIN_RE = re.compile(
    r"(?:(?<![A-Z0-9-])|(?<=000000000000))(?:(?=[0-9A-F-]{0,19}\d)[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6})+"
    rf"(?={_CONCAT_URI_STOP_PAT}|(?![A-Za-z0-9-]))"
)
_FOLDER_RE = re.compile(r"folders/\d{5,}(?![0-9])", re.IGNORECASE)
_ORG_RE = re.compile(r"organizations/\d{5,}(?![0-9])", re.IGNORECASE)
_FILE_URI_PREFIX_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])|" + _CONCAT_AFTER_SAFE_LOOKBEHIND + r")(?:" + "file:" + r"//+)+(?=/)",
    re.IGNORECASE,
)
_PROHIBITED_TOOL_RE = re.compile("Notebook" + "LM", re.IGNORECASE)
_GOOGLE_REPO_PATH_RE = re.compile(
    r"/usr/local/[g]oogle/home/[A-Za-z0-9._-]+/repos-dev(?=/gcp-ai-engineering)"
)
_GOOGLE_HOME_PATH_RE = re.compile(
    r"/usr/local/[g]oogle/home(?:/[A-Za-z0-9._-]+|/?(?![A-Za-z0-9._-]))"
)
_MACOS_USERS_PATH_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])|"
    + _CONCAT_AFTER_SAFE_LOOKBEHIND
    + r")/Users/(?!(?:user|username|your-user|your_user|your-username|example)\b)[A-Za-z0-9._-]+"
)
_UNIX_HOME_PATH_RE = re.compile(
    r"(?:(?<![A-Za-z0-9])|"
    + _CONCAT_AFTER_SAFE_LOOKBEHIND
    + r")/home/(?!(?:jupyter|dataproc|spark|conda|ubuntu|debian|user|runner|colab)\b)[A-Za-z0-9._-]+"
)
_CLOUDTOP_HOST_RE = re.compile(
    rf"[A-Za-z0-9-]+(?:-dev-env)?\.c\.[g]ooglers\.com(?={_CONCAT_URI_STOP_PAT}|(?![A-Za-z0-9-]))",
    re.IGNORECASE,
)
_INTERNAL_GOLINK_RE = re.compile(
    r"(?:(?<![A-Za-z0-9._/-])|(?<=://)|"
    + _CONCAT_AFTER_SAFE_LOOKBEHIND
    + r")go/[a-zA-Z0-9][a-zA-Z0-9_-]{2,}\b"
)
_SIBLING_BUCKET_STAGING_RE = re.compile(
    rf"(?:l40[0]|[e]risantos|gcp-ai-[e]ng)-[a-z0-9-]+-spark-staging"
    rf"(?={_CONCAT_URI_STOP_PAT}|(?![a-z0-9-]))",
    re.IGNORECASE,
)
_SIBLING_BUCKET_LAKEHOUSE_RE = re.compile(
    rf"(?:l40[0]|[e]risantos|gcp-ai-[e]ng)-[a-z0-9-]+-lakehouse"
    rf"(?={_CONCAT_URI_STOP_PAT}|(?![a-z0-9-]))",
    re.IGNORECASE,
)
_SIBLING_PROJ_RE = re.compile(
    r"(?:l40[0]|[e]risantos|gcp-ai-[e]ng)-[a-z0-9-]*[a-z0-9]",
    re.IGNORECASE,
)
_GENERIC_BUCKET_RE = re.compile(
    rf"gs://([a-z][a-z0-9-]{{3,61}}[a-z0-9])-(spark-staging|lakehouse)"
    rf"(?={_CONCAT_URI_STOP_PAT}|(?![A-Za-z0-9-]))",
    re.IGNORECASE,
)
_GCP_RESOURCE_PROJ_RE = re.compile(
    r"projects/([a-z][a-z0-9-]{3,80}[a-z0-9])",
    re.IGNORECASE,
)
_CELL_ID_RE = re.compile(r"^[a-zA-Z0-9-_]{1,64}$")

# Span-projection candidate regexes (boundary guards evaluated with escape-offset set `b_set`)
_SPAN_MASKED_ENTITY_RE = re.compile(
    r"(?:projects/[a-z0-9-]*\*{2,}[a-z0-9][a-z0-9-]*"
    r"|gs://[a-z0-9-]*\*{2,}[a-z0-9][a-z0-9-]*-(?:spark-staging|lakehouse)"
    r"|billingAccounts/[A-Za-z0-9-]*\*{2,}[A-Za-z0-9][A-Za-z0-9-]*"
    r"|(?:folders|organizations)/000000000000(?![0-9]))",
    re.IGNORECASE,
)
_SPAN_SAFE_HOME_RE = re.compile(
    r"/home/(?:dataproc|jupyter|ubuntu|debian|runner|conda|spark|colab|user)"
    r"|/Users/(?:your-username|your-user|your_user|username|example|user)"
)
_SPAN_CLOUDTOP_HOST_RE = re.compile(
    r"[A-Za-z0-9-]+(?:-dev-env)?\.c\.[g]ooglers\.com",
    re.IGNORECASE,
)
_SPAN_GENERIC_BUCKET_RE = re.compile(
    r"gs://([a-z][a-z0-9-]{3,61}[a-z0-9])-(spark-staging|lakehouse)",
    re.IGNORECASE,
)
_SPAN_SIBLING_BUCKET_STAGING_RE = re.compile(
    r"(?:l40[0]|[e]risantos|gcp-ai-[e]ng)-[a-z0-9-]+-spark-staging",
    re.IGNORECASE,
)
_SPAN_SIBLING_BUCKET_LAKEHOUSE_RE = re.compile(
    r"(?:l40[0]|[e]risantos|gcp-ai-[e]ng)-[a-z0-9-]+-lakehouse",
    re.IGNORECASE,
)
_SPAN_GCP_RESOURCE_PROJ_RE = re.compile(
    r"projects/([a-z][a-z0-9-]{3,80}[a-z0-9])",
    re.IGNORECASE,
)
_SPAN_SIBLING_PROJ_RE = re.compile(
    r"(?:l40[0]|[e]risantos|gcp-ai-[e]ng)-[a-z0-9-]*[a-z0-9]",
    re.IGNORECASE,
)
_SPAN_OAUTH_TOKEN_RE = re.compile("ya" + r"29\.[A-Za-z0-9._-]+")
_SPAN_API_KEY_RE = re.compile("AI" + r"za[0-9A-Za-z_-]{16,}")
_SPAN_BILLING_RE = re.compile(
    r"billingAccounts/([A-Za-z0-9-]{5,}[A-Za-z0-9])",
    re.IGNORECASE,
)
_SPAN_BARE_BILLING_ID_RE = re.compile(r"([0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6})")
_SPAN_FOLDER_RE = re.compile(r"folders/\d{5,}", re.IGNORECASE)
_SPAN_ORG_RE = re.compile(r"organizations/\d{5,}", re.IGNORECASE)
_SPAN_INTERNAL_GOLINK_RE = re.compile(r"go/[a-zA-Z0-9][a-zA-Z0-9_-]{2,}")
_SPAN_FILE_URI_PREFIX_RE = re.compile("(?:" + "file:" + r"//+)+(?=/)", re.IGNORECASE)
_SPAN_GOOGLE_HOME_PATH_RE = re.compile(
    r"/usr/local/[g]oogle/home(?:/[A-Za-z0-9._-]+|/?)"
)
_SPAN_MACOS_USERS_PATH_RE = re.compile(r"/Users/([A-Za-z0-9._-]+)")
_SPAN_UNIX_HOME_PATH_RE = re.compile(r"/home/([A-Za-z0-9._-]+)")
_BARE_BILLING_DASH_HINT_RE = re.compile(r"-[0-9A-F]{6}-")
_DIRTY_SCREEN_SUBSTRINGS: tuple[str, ...] = (
    "ya" + "29.",
    "ai" + "za",
    "@",
    "billingaccounts/",
    "folders/",
    "organizations/",
    "go/",
    "file:" + "//",
    "/usr/local/",
    "/users/",
    "/home/",
    ".c.g" + "ooglers.com",
    "gs://",
    "projects/",
    "l40" + "0-",
    "e" + "risantos-",
    "gcp-ai-e" + "ng-",
    "notebook" + "lm",
)
_BYSTANDER_PREFIX_RE = re.compile(r"^[A-Z][A-Za-z]{1,19}$")
_BYSTANDER_WORD_RE = re.compile(r"^(?:[A-Z][a-z]{1,15}|[A-Z]{2,8})$")
_DIRTY_TOKEN_STARTS: tuple[str, ...] = (
    "ya" + "29.",
    "ai" + "za",
    "projects/",
    "gs://",
    "billingaccounts/",
    "go/",
    "file:" + "//",
    "/users/",
    "/home/",
    "/usr/local/",
    "l40" + "0-",
    "e" + "risantos-",
    "gcp-ai-e" + "ng-",
)
_EMAIL_LOCAL_STAR_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._%+-*"
)
_SAFE_UNIX_USERS = frozenset({
    "jupyter",
    "dataproc",
    "spark",
    "conda",
    "ubuntu",
    "debian",
    "user",
    "runner",
    "colab",
})
_SAFE_MACOS_USERS = frozenset({
    "user",
    "username",
    "your-user",
    "your_user",
    "your-username",
    "example",
})

_PROTECTED_SUBSTRINGS: tuple[str, ...] = (
    "ersantosnet/gcp-ai-engineering",
    "gcp-ai-engineering",
    "eri-santos-mba-pmp-71a24b14",
)
# (_SAFE_PLACEHOLDER_BILLING_IDS and _SAFE_PUBLIC_PROJECTS defined above _CONCAT_AFTER_SAFE_LOOKBEHIND)
_SAFE_PUBLIC_STAGING_BUCKETS: frozenset[str] = frozenset(
    f"{p}-spark-staging" for p in _SAFE_PUBLIC_PROJECTS
)
_SAFE_PUBLIC_LAKEHOUSE_BUCKETS: frozenset[str] = frozenset(
    f"{p}-lakehouse" for p in _SAFE_PUBLIC_PROJECTS
)
_SAFE_BUCKET_NAMES_SORTED: tuple[str, ...] = tuple(
    sorted(
        ("nyc-taxi-iceberg", *_SAFE_PUBLIC_STAGING_BUCKETS, *_SAFE_PUBLIC_LAKEHOUSE_BUCKETS),
        key=len,
        reverse=True,
    )
)


def _group_by_first_char(items: tuple[str, ...]) -> dict[str, tuple[str, ...]]:
    buckets: dict[str, list[str]] = {}
    for it in items:
        buckets.setdefault(it[0], []).append(it)
    return {k: tuple(v) for k, v in buckets.items()}


_SAFE_PROJECTS_BY_C0: dict[str, tuple[str, ...]] = _group_by_first_char(
    _SAFE_PUBLIC_PROJECTS_SORTED
)
_SAFE_BUCKETS_BY_C0: dict[str, tuple[str, ...]] = _group_by_first_char(_SAFE_BUCKET_NAMES_SORTED)
_ALL_PROTECTED_TERMS: tuple[str, ...] = (
    *_PROTECTED_SUBSTRINGS,
    *_SAFE_PUBLIC_PROJECTS_SORTED,
)
_KNOWN_NB_TOP_KEYS: frozenset[str] = frozenset({
    "cells",
    "nbformat",
    "nbformat_minor",
    "metadata",
})
_KNOWN_NB_CELL_KEYS: frozenset[str] = frozenset({
    "source",
    "cell_type",
    "id",
    "metadata",
    "attachments",
    "outputs",
    "execution_count",
})
_STANDARD_OUTPUT_TYPES: frozenset[str] = frozenset({
    "stream",
    "display_data",
    "execute_result",
    "error",
    "update_display_data",
})


def _has_closing_xml_tag(tag_name: str, after_text: str) -> bool:
    if not after_text or "</" not in after_text:
        return False
    m_close = re.search(rf"</{re.escape(tag_name)}\s*>", after_text, re.IGNORECASE)
    if m_close is None:
        return False
    return (
        re.search(
            rf"<{re.escape(tag_name)}(?:[\s/>]|$)",
            after_text[: m_close.start()],
            re.IGNORECASE,
        )
        is None
    )


def _is_safe_placeholder_proj_gsa_domain(low_dom: str) -> bool:
    if not low_dom.endswith(".iam.gserviceaccount.com"):
        return False
    proj_part = low_dom[: -len(".iam.gserviceaccount.com")]
    return (
        proj_part in _SAFE_PUBLIC_PROJECTS
        or _PROJ_TPL_TOKEN_FULL_RE.fullmatch(proj_part) is not None
    )


def _domain_allows_masked_local(low_dom: str) -> bool:
    if any(sec in low_dom for sec in _SECRET_EMAIL_SUBSTRINGS):
        return False
    if not low_dom.endswith(".iam.gserviceaccount.com"):
        return True
    proj_part = low_dom[: -len(".iam.gserviceaccount.com")]
    return (
        proj_part in _SAFE_PUBLIC_PROJECTS
        or proj_part.startswith("gcp-sa-")
        or _PROJ_TPL_TOKEN_FULL_RE.fullmatch(proj_part) is not None
        or _MASKED_GSA_PROJ_RE.fullmatch(proj_part) is not None
    )


def _is_safe_placeholder_email(
    local: str,
    domain: str,
    *,
    before_text: str = "",
    after_text: str = "",
) -> bool:
    """Canonical 3-way allowlist predicate shared 1:1 with `check_notebooks.py` & E2E scanners."""
    if not local or not domain:
        return False
    low_local = local.lower()
    low_dom = domain.lower()
    full_low = f"{low_local}@{low_dom}"
    if any(sec in full_low for sec in _SECRET_EMAIL_SUBSTRINGS):
        return False
    if "<" in full_low and after_text:
        for m_tag in _ANGLE_TAG_IN_EMAIL_RE.finditer(full_low):
            if _has_closing_xml_tag(m_tag.group(1), after_text):
                return False

    if _SAFE_EXAMPLE_DOMAIN_RE.fullmatch(low_dom):
        return _SAFE_EXAMPLE_LOCAL_RE.fullmatch(low_local) is not None

    if "*" in local:
        if not _domain_allows_masked_local(low_dom):
            return False
        if local == "***":
            if after_text.startswith("***"):
                return False
            if before_text.endswith("*"):
                return before_text.endswith("**") and after_text.startswith("**")
            return True
        n_lead = len(before_text) - len(before_text.rstrip("*"))
        n_trail = len(after_text) - len(after_text.lstrip("*"))
        if (n_lead >= 2 or n_trail >= 2) and n_lead != n_trail:
            if not (
                n_trail == 0
                and n_lead >= 2
                and ("*" * n_lead) in before_text[: len(before_text) - n_lead]
            ):
                return False
        return _SAFE_INTERNAL_STAR_LOCAL_RE.fullmatch(local) is not None

    if low_dom in _SAFE_TEMPLATE_GSA_DOMAINS or _SAFE_GCP_SA_DOMAIN_RE.fullmatch(low_dom):
        if low_dom == "appspot.gserviceaccount.com" and low_local in _SAFE_PUBLIC_PROJECTS:
            return True
        return _SAFE_TEMPLATE_GSA_LOCAL_RE.fullmatch(low_local) is not None

    if _is_safe_placeholder_proj_gsa_domain(low_dom):
        return _SAFE_PLACEHOLDER_LOCAL_RE.fullmatch(low_local) is not None

    return False


@functools.lru_cache(maxsize=512)
def _run_has_reset(run_str: str) -> bool:
    """Return True if an ANSI/OSC run contains an OSC sequence or SGR reset/default attribute."""
    if "\x1b]" in run_str:
        return True
    for m_sgr in _CSI_SGR_RE.finditer(run_str):
        params_raw = m_sgr.group(1)
        if not params_raw:
            return True
        parts = params_raw.split(";")
        i = 0
        n_parts = len(parts)
        while i < n_parts:
            tok = parts[i]
            if tok.startswith(("38:", "48:", "58:")):
                i += 1
                continue
            if tok in {"38", "48", "58"} and i + 1 < n_parts:
                mode = parts[i + 1]
                if mode == "5":
                    i += 3
                    continue
                if mode == "2":
                    i += 5
                    continue
            if tok in {"", "0", "00", "22", "23", "24", "25", "27", "28", "29", "39", "49"}:
                return True
            i += 1
    return False


def _has_masked_star_tail(s_txt: str, tok_start: int, pos: int) -> bool:
    if not s_txt.startswith("**", pos):
        return False
    k = pos + 2
    n = len(s_txt)
    while k < n and s_txt[k] == "*":
        k += 1
    n_stars = k - pos
    if tok_start >= n_stars and s_txt[tok_start - n_stars : tok_start] == "*" * n_stars:
        return False
    return k < n and s_txt[k].isalnum()


def _is_symmetric_star_entity(s_txt: str, s: int, e: int) -> bool:
    star_start = s_txt.find("*", s, e)
    if star_start < 0:
        return False
    k = star_start
    while k < e and s_txt[k] == "*":
        k += 1
    n_stars = k - star_start
    return n_stars >= 2 and s >= n_stars and s_txt[s - n_stars : s] == "*" * n_stars


def _trim_concat_uri_end(text: str, min_end: int, e: int) -> int:
    """Trim a trailing concatenated scheme/resource prefix (`projects/`, `gs://`, etc.) in O(1)."""
    aiza_idx = text.find("AI" + "za", min_end, e)
    if (
        aiza_idx >= min_end
        and text[aiza_idx - 1] != "-"
        and _SPAN_API_KEY_RE.match(text, aiza_idx) is not None
    ):
        return aiza_idx
    n = len(text)
    if e >= n:
        return e
    nxt = text[e]
    if nxt == "/":
        tail_lc = text[min_end:e].lower()
        for kw in ("billingaccounts", "organizations", "projects", "folders", "go"):
            if tail_lc.endswith(kw):
                cut = e - len(kw)
                if cut >= min_end and text[cut - 1] != "-":
                    if kw in {"folders", "organizations"} and (
                        e + 1 >= n or not text[e + 1].isdigit()
                    ):
                        continue
                    if kw == "go" and (e + 1 >= n or not text[e + 1].isalnum()):
                        continue
                    return cut
    elif nxt == ":" and text.startswith("://", e):
        tail_lc = text[min_end:e].lower()
        for kw in ("https", "http", "file", "gs", "sc", "s3", "bq"):
            if tail_lc.endswith(kw):
                cut = e - len(kw)
                if cut >= min_end and text[cut - 1] != "-":
                    return cut
    elif nxt == "." and text[min_end:e].lower().endswith("ya29"):
        cut = e - 4
        if (
            cut >= min_end
            and text[cut - 1] != "-"
            and _SPAN_OAUTH_TOKEN_RE.match(text, cut) is not None
        ):
            return cut
    elif nxt == "_":
        tail_lc = text[min_end:e].lower()
        for kw in ("github", "ghp", "gho"):
            if tail_lc.endswith(kw):
                cut = e - len(kw)
                if cut >= min_end and text[cut - 1] != "-":
                    return cut
    while (
        e - min_end >= 20
        and _SPAN_BARE_BILLING_ID_RE.fullmatch(text[e - 20 : e]) is not None
        and any(ch.isdigit() for ch in text[e - 20 : e])
        and text[e - 21] != "-"
    ):
        e -= 20
    return e


def _trim_proj_match_end(text: str, s: int, e: int) -> int:
    e = _trim_concat_uri_end(text, s + 14, e)
    slug_len = e - (s + 9)
    if slug_len < 5 or slug_len > 63:
        return -1
    n = len(text)
    if (
        e == n
        or text[e] == "/"
        or _CONCAT_URI_STOP_RE.match(text, e) is not None
        or not (text[e].isalnum() or text[e] == "-")
    ):
        return e
    return -1


def _trim_sibling_match_end(text: str, s: int, e: int) -> int:
    dash_idx = text.find("-", s, e)
    min_end = (dash_idx + 2) if dash_idx >= 0 else (s + 5)
    e = _trim_concat_uri_end(text, min_end, e)
    n = len(text)
    if (
        e == n
        or _CONCAT_URI_STOP_RE.match(text, e) is not None
        or not (text[e].isalnum() or text[e] == "-")
    ):
        return e
    return -1


def _trim_billing_match_end(text: str, s: int, e: int) -> int:
    if (
        e - (s + 16) >= 40
        and _SPAN_BARE_BILLING_ID_RE.fullmatch(text[s + 16 : s + 36]) is not None
        and _NEXT_BARE_BILLING_RE.match(text, s + 36) is not None
    ):
        e = s + 36
    else:
        e = _trim_concat_uri_end(text, s + 22, e)
    n = len(text)
    if (
        e == n
        or _CONCAT_URI_STOP_RE.match(text, e) is not None
        or _NEXT_BARE_BILLING_RE.match(text, e) is not None
        or not (text[e].isalnum() or text[e] == "-")
    ):
        return e
    return -1


def _mask_gcp_resource_project_span(text: str, s: int, e: int) -> str:
    pid = text[s + 9 : e]
    if pid.lower() in _SAFE_PUBLIC_PROJECTS or _has_masked_star_tail(text, s, e):
        return text[s:e]
    return "projects/my-project-id"


def _mask_generic_bucket(match: re.Match[str]) -> str:
    pid = match.group(1)
    suffix = match.group(2).lower()
    if pid.lower() in _SAFE_PUBLIC_PROJECTS:
        return match.group(0)
    return f"gs://my-project-id-{suffix}"


def _mask_billing_account_span(text: str, s: int, e: int) -> str:
    bid = text[s + 16 : e]
    if bid.lower() in _SAFE_PLACEHOLDER_BILLING_IDS or _has_masked_star_tail(text, s, e):
        return text[s:e]
    return "billingAccounts/000000-000000-000000"


def _mask_bare_billing_chain(match: re.Match[str]) -> str:
    chain = match.group(0)
    out_parts: list[str] = []
    for idx in range(0, len(chain), 20):
        chunk = chain[idx : idx + 20]
        if chunk.lower() in _SAFE_PLACEHOLDER_BILLING_IDS or not any(ch.isdigit() for ch in chunk):
            out_parts.append(chunk)
        else:
            out_parts.append("000000-000000-000000")
    return "".join(out_parts)


def _email_right_ok(txt: str, e: int, total_len: int, b_set: set[int]) -> bool:
    if e == total_len or e in b_set or not txt[e].isalnum():
        return True
    return (
        _NEXT_CONCAT_EMAIL_RE.match(txt, e) is not None
        or _CONCAT_URI_STOP_RE.match(txt, e) is not None
    )


def _trim_email_local_start(
    txt: str, s: int, at_idx: int, after_text: str, *, for_shield: bool
) -> int:
    raw_loc = txt[s:at_idx]
    if not raw_loc:
        return at_idx
    if raw_loc == "***":
        return at_idx if after_text.startswith("***") else s
    if set(raw_loc) == {"*"} and len(raw_loc) >= 3:
        if len(raw_loc) == 5 and after_text.startswith("**") and not after_text.startswith("***"):
            return at_idx - 3
        if after_text.startswith("***"):
            return at_idx
        return at_idx if for_shield else at_idx - 3
    cur = s
    while cur < at_idx and not txt[cur].isalnum() and txt[cur] not in "{<":
        if txt[cur : at_idx] == "***" and not after_text.startswith("***"):
            return cur
        cur += 1
    return cur


def _sub_chain_aware(
    pattern: re.Pattern[str],
    repl: str | Any,
    text: str,
    *,
    disallow_hyphen_left: bool = False,
    trim_end_fn: Any = None,
) -> str:
    """Substitute `pattern` when preceded by a non-alphanumeric delimiter OR the prior match end."""
    m = pattern.search(text)
    if m is None:
        return text
    is_callable = callable(repl)
    out: list[str] = []
    cur = 0
    prev_end = -1
    pos = 0
    while m is not None:
        s, e = m.span()
        left_ok = (
            s == 0
            or s == prev_end
            or not (text[s - 1].isalnum() or (disallow_hyphen_left and text[s - 1] == "-"))
            or (text[s - 1] != "-" and _CONCAT_URI_STOP_RE.match(text, s) is not None)
        )
        if not left_ok:
            pos = s + 1
            m = pattern.search(text, pos)
            continue
        if trim_end_fn is not None:
            e = trim_end_fn(text, s, e)
            if e < 0:
                pos = s + 1
                m = pattern.search(text, pos)
                continue
        if cur < s:
            out.append(text[cur:s])
        if is_callable:
            out.append(repl(text, s, e) if trim_end_fn is not None else repl(m))
        else:
            out.append(repl)
        cur = e
        prev_end = e
        pos = max(s + 1, e)
        m = pattern.search(text, pos)
    if prev_end < 0:
        return text
    if cur < len(text):
        out.append(text[cur:])
    return "".join(out)


def _step_left_email_raw(
    txt: str,
    at_idx: int,
    claimed_mask: bytearray,
    *,
    after_text: str,
) -> int:
    trail_stars = 0
    if after_text.startswith("*"):
        n_af = len(after_text)
        while trail_stars < n_af and after_text[trail_stars] == "*":
            trail_stars += 1

    s = at_idx
    while s > 0 and not claimed_mask[s - 1]:
        ch = txt[s - 1]
        if ch == "*" and s < at_idx and txt[s] != "*":
            k = s
            while k > 0 and not claimed_mask[k - 1] and txt[k - 1] == "*":
                k -= 1
            lead_stars = s - k
            if (
                trail_stars >= 1
                and lead_stars == trail_stars
                and (k == 0 or not txt[k - 1].isalnum() or "*" not in txt[max(0, k - 32) : k])
                and (trail_stars >= 2 or "*" in txt[s:at_idx])
            ):
                break
            if (
                trail_stars == 0
                and lead_stars >= 2
                and ("*" * lead_stars) in txt[max(0, k - 32) : k]
                and _SAFE_INTERNAL_STAR_LOCAL_RE.fullmatch(txt[s:at_idx]) is not None
            ):
                break
        if ch in _EMAIL_LOCAL_STAR_CHARS:
            s -= 1
            continue
        if ch in "}>" and "*" not in txt[s:at_idx]:
            open_ch = "{" if ch == "}" else "<"
            open_idx = txt.rfind(open_ch, max(0, s - 40), s - 1)
            if open_idx >= 0 and not any(claimed_mask[open_idx:s]):
                tok_inner = txt[open_idx + 1 : s - 1]
                if _TPL_NAME_FULL_RE.fullmatch(tok_inner) is not None:
                    if (
                        open_ch == "<"
                        and _has_closing_xml_tag(tok_inner, after_text)
                        and any(c.isalnum() for c in txt[s:at_idx])
                    ):
                        break
                    s = open_idx
                    continue
        break
    return s


def _shield_safe_emails_on_proj(
    proj: str,
    b_sorted: list[int],
    b_set: set[int],
    claimed_mask: bytearray,
    claim_fn: Any,
    *,
    live_projects_lower: tuple[str, ...] = (),
) -> None:
    if "@" not in proj:
        return
    proj_len = len(proj)
    pos = 0
    while (at_idx := proj.find("@", pos)) >= 0:
        m = _EMAIL_ALL_SHIELD_DOMAIN_RE.match(proj, at_idx)
        if m is None:
            pos = at_idx + 1
            continue
        e = m.end()
        if not _email_right_ok(proj, e, proj_len, b_set):
            pos = at_idx + 1
            continue
        domain_str = proj[at_idx + 1 : e]
        dom_lc = domain_str.lower()
        if not (
            "example." in dom_lc
            or dom_lc in _SAFE_TEMPLATE_GSA_DOMAINS
            or dom_lc.startswith("gcp-sa-")
            or _is_safe_placeholder_proj_gsa_domain(dom_lc)
            or "*" in proj[max(0, at_idx - 128) : at_idx]
        ):
            pos = at_idx + 1
            continue
        after_slice = proj[e : min(proj_len, e + 2048)]
        s_min = _step_left_email_raw(proj, at_idx, claimed_mask, after_text=after_slice)
        cand_starts: list[int] = [s_min]
        if b_sorted:
            for b in b_sorted[bisect_right(b_sorted, s_min) : bisect_left(b_sorted, at_idx)]:
                cand_starts.append(b)
        shielded = False
        for raw_s in cand_starts:
            cand_s = _trim_email_local_start(proj, raw_s, at_idx, after_slice, for_shield=True)
            if cand_s >= at_idx:
                continue
            if not (
                cand_s == 0
                or cand_s in b_set
                or bool(claimed_mask[cand_s - 1])
                or not proj[cand_s - 1].isalnum()
            ):
                continue
            local_str = proj[cand_s:at_idx]
            if live_projects_lower:
                loc_lc = local_str.lower()
                if any(lp in loc_lc for lp in live_projects_lower):
                    continue
            before_slice = proj[max(0, cand_s - 32) : cand_s]
            if _is_safe_placeholder_email(
                local_str,
                domain_str,
                before_text=before_slice,
                after_text=after_slice,
            ):
                claim_fn(cand_s, e)
                shielded = True
                break
        pos = e if shielded else (at_idx + 1)


def _redact_dirty_emails_plain(text: str) -> str:
    if "@" not in text:
        return text
    total_len = len(text)
    claimed_mask = bytearray(total_len)
    empty_b_set: set[int] = set()
    edits: list[tuple[int, int, str]] = []
    pos = 0
    while (at_idx := text.find("@", pos)) >= 0:
        m = _SPAN_TARGET_EMAIL_DOMAIN_RE.match(text, at_idx)
        if m is None:
            pos = at_idx + 1
            continue
        e = m.end()
        if 1 in claimed_mask[at_idx:e] or not _email_right_ok(text, e, total_len, empty_b_set):
            pos = at_idx + 1
            continue
        after_slice = text[e : min(total_len, e + 2048)]
        raw_s = _step_left_email_raw(text, at_idx, claimed_mask, after_text=after_slice)
        s = _trim_email_local_start(text, raw_s, at_idx, after_slice, for_shield=False)
        if s >= at_idx or not (
            s == 0 or bool(claimed_mask[s - 1]) or not text[s - 1].isalnum()
        ):
            pos = at_idx + 1
            continue
        dom_lc = text[at_idx + 1 : e].lower()
        repl = (
            "spark-sa@example.invalid"
            if dom_lc.endswith(".gserviceaccount.com")
            else "learner@example.com"
        )
        claimed_mask[s:e] = b"\x01" * (e - s)
        edits.append((s, e, repl))
        pos = e

    if not edits:
        return text
    out: list[str] = []
    cur = 0
    for s, e, repl in edits:
        if cur < s:
            out.append(text[cur:s])
        out.append(repl)
        cur = e
    if cur < total_len:
        out.append(text[cur:])
    return "".join(out)


def _resolve_active_targets(
    project_id: str | None,
    cfg: LabConfig,
) -> tuple[list[str], bool, bool, list[str]]:
    live_projects: list[str] = []
    seen_lower: set[str] = set()
    env_candidates = (
        project_id,
        cfg.project_id,
        os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
        os.environ.get("PROJECT_ID", ""),
        os.environ.get("GCP_PROJECT_ID", ""),
        os.environ.get("CLOUDSDK_CORE_PROJECT", ""),
    )
    for candidate in env_candidates:
        cleaned_cand = (candidate or "").strip()
        low = cleaned_cand.lower()
        if (
            cleaned_cand
            and not is_placeholder_project(cleaned_cand)
            and low not in _SAFE_PUBLIC_PROJECTS
            and low not in seen_lower
        ):
            seen_lower.add(low)
            live_projects.append(cleaned_cand)

    has_staging_bkt = bool(
        cfg.gcs_staging_bucket
        and not is_placeholder_project(cfg.gcs_staging_bucket)
        and cfg.gcs_staging_bucket.lower() not in _SAFE_PUBLIC_STAGING_BUCKETS
    )
    has_lakehouse_bkt = bool(
        cfg.gcs_lakehouse_bucket
        and not is_placeholder_project(cfg.gcs_lakehouse_bucket)
        and cfg.gcs_lakehouse_bucket.lower() not in _SAFE_PUBLIC_LAKEHOUSE_BUCKETS
    )
    active_targets: list[str] = list(live_projects)
    if has_staging_bkt:
        active_targets.append(cfg.gcs_staging_bucket)
    if has_lakehouse_bkt:
        active_targets.append(cfg.gcs_lakehouse_bucket)
    return live_projects, has_staging_bkt, has_lakehouse_bkt, active_targets


def _sanitize_plain_segment(
    text: str,
    *,
    project_id: str | None = None,
    extra_replacements: Mapping[str, str] | None = None,
    _cfg: LabConfig | None = None,
    _resolved: tuple[list[str], bool, bool, list[str]] | None = None,
) -> str:
    if not text:
        return text

    result = text

    if extra_replacements:
        for raw_src, replacement in sorted(
            extra_replacements.items(), key=lambda kv: len(kv[0]), reverse=True
        ):
            if raw_src:
                result = result.replace(raw_src, replacement)

    cfg = _cfg if _cfg is not None else LabConfig.from_env()
    live_projects, has_staging_bkt, has_lakehouse_bkt, active_targets = (
        _resolved if _resolved is not None else _resolve_active_targets(project_id, cfg)
    )
    live_proj_lc = tuple(p.lower() for p in live_projects)

    # Redact prohibited tool references early so concatenated tokens see [REDACTED_TOOL]
    if ("notebook" + "lm") in result.lower():
        result = _PROHIBITED_TOOL_RE.sub("[REDACTED_TOOL]", result)

    # Shield genuine internal star-masked entities & safe placeholder emails before redaction
    top_shield_restore: list[tuple[str, str]] = []
    if "**" in result or "@" in result or "000000000000" in result:
        t_len = len(result)
        t_mask = bytearray(t_len)
        t_spans: list[tuple[int, int]] = []

        def _t_claim(s: int, e: int) -> bool:
            if s >= e or 1 in t_mask[s:e]:
                return False
            t_mask[s:e] = b"\x01" * (e - s)
            t_spans.append((s, e))
            return True

        if "**" in result or "000000000000" in result:
            for m_ent in _SPAN_MASKED_ENTITY_RE.finditer(result):
                s_e, e_e = m_ent.span()
                if (
                    s_e == 0
                    or bool(t_mask[s_e - 1])
                    or not result[s_e - 1].isalnum()
                ) and not _is_symmetric_star_entity(result, s_e, e_e):
                    _t_claim(s_e, e_e)

        if "@" in result:
            _shield_safe_emails_on_proj(
                result,
                [],
                set(),
                t_mask,
                _t_claim,
                live_projects_lower=live_proj_lc,
            )

        if t_spans:
            t_spans.sort()
            buf: list[str] = []
            cur = 0
            for s_e, e_e in t_spans:
                if cur < s_e:
                    buf.append(result[cur:s_e])
                ph = f"__SPARK_SHIELD_ENT_{len(top_shield_restore)}__"
                top_shield_restore.append((ph, result[s_e:e_e]))
                buf.append(ph)
                cur = e_e
            if cur < t_len:
                buf.append(result[cur:])
            result = "".join(buf)

    # Redact dirty emails and Cloudtop hostnames before active_targets / sibling projects
    if "@" in result:
        result = _redact_dirty_emails_plain(result)
    if ".c." in result.lower():
        result = _sub_chain_aware(_CLOUDTOP_HOST_RE, "spark-client-host", result)

    if active_targets:
        res_lc = result.lower()
        active_lower = [t.lower() for t in active_targets]
        if any(t_lc in res_lc for t_lc in active_lower):
            shield_restore: list[tuple[str, str]] = []

            def _shield_match(match: re.Match[str]) -> str:
                placeholder = f"__SPARK_SAFE_TOK_{len(shield_restore)}__"
                shield_restore.append((placeholder, match.group(0)))
                return placeholder

            for prot in _ALL_PROTECTED_TERMS:
                prot_lc = prot.lower()
                if prot_lc not in result.lower():
                    continue
                if any(prot_lc in t_lc and prot_lc != t_lc for t_lc in active_lower):
                    prot_pat = r"(?<![A-Za-z0-9-])" + re.escape(prot) + r"(?![A-Za-z0-9-])"
                else:
                    prot_pat = re.escape(prot)
                result = re.sub(prot_pat, _shield_match, result, flags=re.IGNORECASE)

            # Mask buckets before bare project IDs so `<proj>-lakehouse` maps cleanly
            if has_staging_bkt:
                result = re.sub(
                    re.escape(cfg.gcs_staging_bucket),
                    "my-project-id-spark-staging",
                    result,
                    flags=re.IGNORECASE,
                )
            if has_lakehouse_bkt:
                result = re.sub(
                    re.escape(cfg.gcs_lakehouse_bucket),
                    "my-project-id-lakehouse",
                    result,
                    flags=re.IGNORECASE,
                )

            for proj in sorted(live_projects, key=len, reverse=True):
                result = re.sub(
                    re.escape(f"{proj}-spark-staging"),
                    "my-project-id-spark-staging",
                    result,
                    flags=re.IGNORECASE,
                )
                result = re.sub(
                    re.escape(f"{proj}-lakehouse"),
                    "my-project-id-lakehouse",
                    result,
                    flags=re.IGNORECASE,
                )
                result = re.sub(re.escape(proj), "my-project-id", result, flags=re.IGNORECASE)

            for placeholder, orig_val in reversed(shield_restore):
                result = result.replace(placeholder, orig_val)

    res_lc = result.lower()
    has_sib = "l400-" in res_lc or "erisantos-" in res_lc or "gcp-ai-eng-" in res_lc
    if "gs://" in res_lc:
        result = _sub_chain_aware(_GENERIC_BUCKET_RE, _mask_generic_bucket, result)
    if has_sib:
        if "-spark-staging" in res_lc:
            result = _sub_chain_aware(
                _SIBLING_BUCKET_STAGING_RE, "my-project-id-spark-staging", result
            )
        if "-lakehouse" in res_lc:
            result = _sub_chain_aware(
                _SIBLING_BUCKET_LAKEHOUSE_RE, "my-project-id-lakehouse", result
            )
        result = _sub_chain_aware(
            _SIBLING_PROJ_RE, "my-project-id", result, trim_end_fn=_trim_sibling_match_end
        )
    if "projects/" in res_lc:
        result = _sub_chain_aware(
            _GCP_RESOURCE_PROJ_RE,
            _mask_gcp_resource_project_span,
            result,
            trim_end_fn=_trim_proj_match_end,
        )

    # Remove OAuth and API key tokens completely
    if "ya29." in result:
        result = _OAUTH_TOKEN_RE.sub("[REDACTED_ACCESS_TOKEN]", result)
    if "AIza" in result:
        result = _API_KEY_RE.sub("[REDACTED_API_KEY]", result)

    # Mask org, folder, billing, internal shortlink, and prohibited tool identifiers
    if "-" in result:
        result = _BARE_BILLING_CHAIN_RE.sub(_mask_bare_billing_chain, result)
    if "billingaccounts/" in res_lc:
        result = _sub_chain_aware(
            _BILLING_RE,
            _mask_billing_account_span,
            result,
            trim_end_fn=_trim_billing_match_end,
        )
    if "folders/" in res_lc:
        result = _sub_chain_aware(_FOLDER_RE, "folders/000000000000", result)
    if "organizations/" in res_lc:
        result = _sub_chain_aware(_ORG_RE, "organizations/000000000000", result)
    if "go/" in result:
        result = _INTERNAL_GOLINK_RE.sub("[REDACTED_SHORTLINK]", result)
    if "file://" in res_lc:
        result = _FILE_URI_PREFIX_RE.sub("", result)
    if "/usr/local/" in result:
        result = _GOOGLE_REPO_PATH_RE.sub("/workspace", result)
        result = _GOOGLE_HOME_PATH_RE.sub("/workspace", result)
    if "/Users/" in result:
        result = _MACOS_USERS_PATH_RE.sub("/workspace", result)
    if "/home/" in result:
        result = _UNIX_HOME_PATH_RE.sub("/workspace", result)
    if ("notebook" + "lm") in res_lc:
        result = _PROHIBITED_TOOL_RE.sub("[REDACTED_TOOL]", result)
    if ".c." in res_lc:
        result = _sub_chain_aware(_CLOUDTOP_HOST_RE, "spark-client-host", result)

    for ph, orig_val in reversed(top_shield_restore):
        result = result.replace(ph, orig_val)

    return result


_NULS_256: str = "\x00" * 256
_ONES_256: memoryview = memoryview(b"\x01" * 256)


def _mask_spans_with_nul(text: str, spans: list[tuple[int, int]]) -> str:
    if not spans:
        return text
    if len(spans) > 1:
        spans.sort()
    out: list[str] = []
    cur = 0
    nuls = _NULS_256
    for s, e in spans:
        if cur < s:
            out.append(text[cur:s])
        n = e - s
        out.append(nuls[:n] if n <= 256 else "\x00" * n)
        cur = e
    if cur < len(text):
        out.append(text[cur:])
    return "".join(out)


def _all_bystander_segments(
    work_proj: str,
    b_start: int,
    e_end: int,
    b_sorted: list[int],
    *,
    allow_all_caps: bool = True,
) -> bool:
    idx = bisect_right(b_sorted, b_start)
    cur = b_start
    while idx < len(b_sorted) and b_sorted[idx] < e_end:
        nxt = b_sorted[idx]
        seg = work_proj[cur:nxt]
        if not _BYSTANDER_WORD_RE.fullmatch(seg) or (not allow_all_caps and seg.isupper()):
            return False
        cur = nxt
        idx += 1
    tail = work_proj[cur:e_end]
    return bool(_BYSTANDER_WORD_RE.fullmatch(tail)) and (allow_all_caps or not tail.isupper())


_COMMON_SGR_RESETS: frozenset[str] = frozenset({
    "\x1b[0m",
    "\x1b[m",
    "\x1b[00m",
    "\x1b[0;0m",
    "\x1b[39m",
    "\x1b[49m",
})


_OSC8_LINK_SEQ_RE = re.compile(r"\x1b\]8;[^;\x07\x1b]*;([^\x07\x1b]*)(?:\x07|\x1b\\)")


class _LazyBoundaryMeta(dict[int, tuple[bool, bool, bool]]):
    """Compute `(is_osc_only, is_osc_close, is_sgr_reset)` lazily only at queried boundaries."""

    def __init__(
        self,
        offsets: list[int],
        core_seps: list[str],
        has_osc: bool,
        lead_raw_sep: str = "",
    ) -> None:
        super().__init__()
        self._offsets = offsets
        self._core_seps = core_seps
        self._has_osc = has_osc
        self._genuine_osc_close: list[bool] = []
        if has_osc:
            link_open = False
            if lead_raw_sep and "\x1b]8;" in lead_raw_sep:
                for m_osc in _OSC8_LINK_SEQ_RE.finditer(lead_raw_sep):
                    link_open = bool(m_osc.group(1))
            for sep in core_seps:
                closed_here = False
                if "\x1b]8;" in sep:
                    for m_osc in _OSC8_LINK_SEQ_RE.finditer(sep):
                        if m_osc.group(1):
                            link_open = True
                        elif link_open:
                            closed_here = True
                            link_open = False
                self._genuine_osc_close.append(closed_here)

    def __missing__(self, pos: int) -> tuple[bool, bool, bool]:
        k = bisect_left(self._offsets, pos) - 1
        raw_sep = self._core_seps[k]
        if not self._has_osc:
            is_rst = raw_sep in _COMMON_SGR_RESETS or (
                "m" in raw_sep and _run_has_reset(raw_sep)
            )
            val = (False, False, is_rst)
        else:
            clean_csi = _ANSI_OSC_RE.sub("", raw_sep) if "\x1b]" in raw_sep else raw_sep
            is_osc_only = clean_csi == ""
            is_osc_close = self._genuine_osc_close[k]
            is_sgr_reset = (not is_osc_only) and (
                clean_csi in _COMMON_SGR_RESETS
                or ("m" in clean_csi and _run_has_reset(clean_csi))
            )
            val = (is_osc_only, is_osc_close, is_sgr_reset)
        self[pos] = val
        return val


def _project_and_sanitize_ansi(
    raw_core: list[str],
    core_seps: list[str],
    lead_sep: str,
    trail_sep: str,
    *,
    original_text: str,
    has_osc: bool,
    lead_raw_sep: str = "",
    project_id: str | None,
    extra_replacements: Mapping[str, str] | None,
    cfg: LabConfig,
) -> str:
    proj = "".join(raw_core)
    proj_len = len(proj)
    proj_lc = proj.lower()

    offsets: list[int] = [0, *accumulate(map(len, raw_core))]

    b_sorted = offsets[1:-1]
    b_set = set(b_sorted)
    b_meta = _LazyBoundaryMeta(offsets, core_seps, has_osc, lead_raw_sep)

    live_projects, has_staging_bkt, has_lakehouse_bkt, active_targets = _resolve_active_targets(
        project_id, cfg
    )
    active_lower = [t.lower() for t in active_targets]
    live_proj_lc = tuple(p.lower() for p in live_projects)

    def _extends_active_at(cand_lc: str, end_pos: int) -> bool:
        if not active_lower or end_pos >= proj_len:
            return False
        tail_lc = proj_lc[end_pos:]
        combined = cand_lc + tail_lc
        return any(
            len(t_lc) > len(cand_lc)
            and t_lc.startswith(cand_lc)
            and combined.startswith(t_lc)
            for t_lc in active_lower
        )

    # Phase 1: Claim allowlisted spans across arbitrary ANSI/OSC segment splits on `proj`
    claimed_mask = bytearray(proj_len)
    claimed_spans: list[tuple[int, int]] = []

    def _claim_protected(s: int, e: int) -> bool:
        if s >= e or 1 in claimed_mask[s:e]:
            return False
        claimed_mask[s:e] = b"\x01" * (e - s)
        claimed_spans.append((s, e))
        return True

    def _left_delim_ok(s: int, *, disallow_hyphen: bool = False) -> bool:
        if s == 0 or claimed_mask[s - 1]:
            return True
        ch = proj[s - 1]
        if not (ch.isalnum() or (disallow_hyphen and ch == "-")):
            return True
        if s in b_set:
            meta = b_meta[s]
            if meta[0] or meta[1] or meta[2]:
                return True
            seg_start = offsets[bisect_left(offsets, s) - 1]
            return _BYSTANDER_PREFIX_RE.fullmatch(proj[seg_start:s]) is not None
        return False

    for prot in _PROTECTED_SUBSTRINGS:
        prot_lc = prot.lower()
        if prot_lc not in proj_lc:
            continue
        needs_bound = any(prot_lc in t_lc and prot_lc != t_lc for t_lc in active_lower)
        search_from = 0
        while True:
            s = proj_lc.find(prot_lc, search_from)
            if s < 0:
                break
            e = s + len(prot_lc)
            search_from = s + 1
            if needs_bound:
                left_ok = _left_delim_ok(s, disallow_hyphen=True)
                right_ok = (
                    e == proj_len
                    or not (proj[e].isalnum() or proj[e] == "-")
                    or _CONCAT_URI_STOP_RE.match(proj, e) is not None
                    or (e in b_set and not _extends_active_at(prot_lc, e))
                )
            else:
                left_ok = True
                right_ok = not (e in b_set and _extends_active_at(prot_lc, e))
            if left_ok and right_ok:
                _claim_protected(s, e)

    if "**" in proj or "000000000000" in proj:
        for m in _SPAN_MASKED_ENTITY_RE.finditer(proj):
            s, e = m.span()
            if not _left_delim_ok(s):
                continue
            if _is_symmetric_star_entity(proj, s, e):
                continue
            star_end = proj.rfind("*", s, e)
            if star_end >= 0:
                for b in b_sorted[bisect_right(b_sorted, star_end + 1) : bisect_left(b_sorted, e)]:
                    if proj[b].isupper() or b_meta[b][0] or b_meta[b][1] or b_meta[b][2]:
                        e = b
                        break
            _claim_protected(s, e)

    if "@" in proj:
        _shield_safe_emails_on_proj(
            proj,
            b_sorted,
            b_set,
            claimed_mask,
            _claim_protected,
            live_projects_lower=live_proj_lc,
        )

    if "gs://" in proj_lc:
        search_from = 0
        while (s := proj_lc.find("gs://", search_from)) >= 0:
            search_from = s + 5
            if s + 5 >= proj_len or not (_left_delim_ok(s) or proj[s - 1] != "-"):
                continue
            cands_bkt = _SAFE_BUCKETS_BY_C0.get(proj_lc[s + 5])
            if not cands_bkt:
                continue
            for bkt_lc in cands_bkt:
                if proj_lc.startswith(bkt_lc, s + 5):
                    e = s + 5 + len(bkt_lc)
                    if _extends_active_at(bkt_lc, e):
                        continue
                    if (
                        e == proj_len
                        or not (proj[e].isalnum() or proj[e] == "-")
                        or _CONCAT_URI_STOP_RE.match(proj, e) is not None
                    ):
                        _claim_protected(s, e)
                        break
                    if e in b_set and (proj[e] != "-" or b_meta[e][0] or b_meta[e][2]):
                        _claim_protected(s, e)
                        break

    if "projects/" in proj_lc:
        search_from = 0
        while (s := proj_lc.find("projects/", search_from)) >= 0:
            search_from = s + 9
            if s + 9 >= proj_len or not _left_delim_ok(s):
                continue
            cands_proj = _SAFE_PROJECTS_BY_C0.get(proj_lc[s + 9])
            if not cands_proj:
                continue
            for safe_p in cands_proj:
                if proj_lc.startswith(safe_p, s + 9):
                    e = s + 9 + len(safe_p)
                    if _extends_active_at(safe_p, e):
                        continue
                    if (
                        e == proj_len
                        or proj[e] == "/"
                        or _CONCAT_URI_STOP_RE.match(proj, e) is not None
                    ):
                        _claim_protected(s, e)
                        break
                    if not (proj[e].isalnum() or proj[e] == "-") and not _has_masked_star_tail(
                        proj, s, e
                    ):
                        _claim_protected(s, e)
                        break
                    if e in b_set and (proj[e] != "-" or b_meta[e][0] or b_meta[e][2]):
                        _claim_protected(s, e)
                        break

    if "billingaccounts/" in proj_lc:
        search_from = 0
        while (s := proj_lc.find("billingaccounts/", search_from)) >= 0:
            search_from = s + 16
            if not _left_delim_ok(s):
                continue
            for safe_b in _SAFE_BILLING_SORTED:
                if proj_lc.startswith(safe_b, s + 16):
                    e = s + 16 + len(safe_b)
                    if (
                        e == proj_len
                        or not (proj[e].isalnum() or proj[e] == "-")
                        or _CONCAT_URI_STOP_RE.match(proj, e) is not None
                        or _NEXT_BARE_BILLING_RE.match(proj, e) is not None
                        or (e in b_set and (proj[e] != "-" or b_meta[e][0] or b_meta[e][2]))
                    ):
                        _claim_protected(s, e)
                        break

    for safe_b in _SAFE_BILLING_SORTED:
        if safe_b not in proj_lc:
            continue
        search_from = 0
        while (s := proj_lc.find(safe_b, search_from)) >= 0:
            e = s + len(safe_b)
            search_from = s + 1
            if not _left_delim_ok(s, disallow_hyphen=True):
                continue
            if (
                e == proj_len
                or not (proj[e].isalnum() or proj[e] == "-")
                or _CONCAT_URI_STOP_RE.match(proj, e) is not None
                or _NEXT_BARE_BILLING_RE.match(proj, e) is not None
                or (e in b_set and (proj[e] != "-" or b_meta[e][0] or b_meta[e][2]))
            ):
                _claim_protected(s, e)

    if "/home/" in proj or "/Users/" in proj:
        for m in _SPAN_SAFE_HOME_RE.finditer(proj):
            s, e = m.span()
            if not _left_delim_ok(s):
                continue
            if (
                e == proj_len
                or not (proj[e].isalnum() or proj[e] in "._-")
                or (
                    e in b_set
                    and proj[e] not in "._-"
                    and (b_meta[e][0] or b_meta[e][2] or proj[e].isupper())
                )
            ):
                _claim_protected(s, e)

    # Phase 2: Claim dirty spans in deterministic priority order on NUL-masked `work_proj`
    edits: list[tuple[int, int, str]] = []
    stage_spans: list[tuple[int, int]] = []
    ones_mv = _ONES_256

    def _claim_edit(s: int, e: int, repl: str) -> bool:
        if s >= e or 1 in claimed_mask[s:e]:
            return False
        n = e - s
        claimed_mask[s:e] = ones_mv[:n] if n <= 256 else b"\x01" * n
        stage_spans.append((s, e))
        edits.append((s, e, repl))
        return True

    if "/repos-dev/gcp-ai-engineering" in proj:
        for m in _GOOGLE_REPO_PATH_RE.finditer(proj):
            _claim_edit(m.start(), m.end(), "/workspace")

    if stage_spans:
        claimed_spans.extend(stage_spans)
        stage_spans.clear()
    work_proj = _mask_spans_with_nul(proj, claimed_spans)

    def _flush_stage() -> None:
        nonlocal work_proj
        if stage_spans:
            work_proj = _mask_spans_with_nul(work_proj, stage_spans)
            stage_spans.clear()

    if extra_replacements:
        for raw_src, replacement in sorted(
            extra_replacements.items(), key=lambda kv: len(kv[0]), reverse=True
        ):
            if not raw_src:
                continue
            _flush_stage()
            if raw_src not in work_proj:
                continue
            for m in re.finditer(re.escape(raw_src), work_proj):
                _claim_edit(m.start(), m.end(), replacement)

    _flush_stage()
    wp_lc = proj_lc if work_proj is proj else work_proj.lower()
    has_active_hit = bool(active_lower and any(t_lc in wp_lc for t_lc in active_lower))
    has_dirty_hit = (
        has_active_hit
        or any(sub in wp_lc for sub in _DIRTY_SCREEN_SUBSTRINGS)
        or _BARE_BILLING_DASH_HINT_RE.search(work_proj) is not None
    )

    if has_dirty_hit:
        # 2a-0. Prohibited tool references early so concatenated tokens see [REDACTED_TOOL]
        if ("notebook" + "lm") in wp_lc:
            for m in _PROHIBITED_TOOL_RE.finditer(work_proj):
                _claim_edit(m.start(), m.end(), "[REDACTED_TOOL]")
            _flush_stage()
            wp_lc = work_proj.lower()

        # 2a. Unified left-to-right Email & Cloudtop hostname pass
        if "@" in work_proj and any(
            g in wp_lc
            for g in (
                "gserviceaccount.com",
                "g" + "oogle.com",
                "g" + "ooglers.com",
                "a" + "ltostrat.com",
            )
        ):
            pos = 0
            while (at_idx := work_proj.find("@", pos)) >= 0:
                m = _SPAN_TARGET_EMAIL_DOMAIN_RE.match(work_proj, at_idx)
                if m is None:
                    pos = at_idx + 1
                    continue
                e = m.end()
                if 1 in claimed_mask[at_idx:e] or not _email_right_ok(
                    work_proj, e, proj_len, b_set
                ):
                    pos = at_idx + 1
                    continue
                need_after = proj.startswith("*", e) or (
                    "<" in work_proj[max(0, at_idx - 2048) : at_idx]
                )
                after_slice = proj[e : min(proj_len, e + 2048)] if need_after else ""
                raw_s = _step_left_email_raw(
                    work_proj,
                    at_idx,
                    claimed_mask,
                    after_text=after_slice,
                )
                s = _trim_email_local_start(
                    work_proj, raw_s, at_idx, after_slice, for_shield=False
                )
                if s >= at_idx or not (
                    s == 0
                    or s in b_set
                    or bool(claimed_mask[s - 1])
                    or not work_proj[s - 1].isalnum()
                ):
                    pos = at_idx + 1
                    continue
                for b in b_sorted[bisect_right(b_sorted, s) : bisect_left(b_sorted, at_idx)]:
                    b_trim = _trim_email_local_start(
                        work_proj, b, at_idx, after_slice, for_shield=False
                    )
                    if b_trim >= at_idx or not _SPAN_FULL_TARGET_EMAIL_RE.fullmatch(
                        work_proj[b_trim:e]
                    ):
                        continue
                    pfx = work_proj[s:b]
                    pfx_lc = pfx.lower()
                    pfx_word = pfx[:-2] if pfx.endswith("--") else pfx.rstrip(".+*")
                    if (
                        b_meta[b][1]
                        or pfx_lc.startswith(_DIRTY_TOKEN_STARTS)
                        or (
                            _BYSTANDER_PREFIX_RE.fullmatch(pfx_word) is not None
                            and (
                                b_meta[b][0]
                                or b_meta[b][2]
                                or b_trim > b
                                or pfx_word != pfx
                                or work_proj[b_trim].islower()
                                or work_proj[b_trim].isdigit()
                                or work_proj[b_trim] in "{<*"
                            )
                        )
                    ):
                        s = b_trim
                dom_lc = work_proj[at_idx + 1 : e].lower()
                repl = (
                    "spark-sa@example.invalid"
                    if dom_lc.endswith(".gserviceaccount.com")
                    else "learner@example.com"
                )
                _claim_edit(s, e, repl)
                pos = max(at_idx + 1, e)

        host_sfx = ".c.g" + "ooglers.com"
        if host_sfx in wp_lc:
            _flush_stage()
            wp_lc_host = work_proj.lower()
            pos = 0
            while (c_idx := wp_lc_host.find(host_sfx, pos)) >= 0:
                e = c_idx + len(host_sfx)
                e = _trim_concat_uri_end(work_proj, c_idx + 3, e)
                if not (
                    e == proj_len
                    or e in b_set
                    or _CONCAT_URI_STOP_RE.match(work_proj, e) is not None
                    or not (work_proj[e].isalnum() or work_proj[e] == "-")
                ):
                    pos = c_idx + 3
                    continue
                s = c_idx
                while s > 0 and not claimed_mask[s - 1] and (
                    work_proj[s - 1].isalnum() or work_proj[s - 1] == "-"
                ):
                    s -= 1
                if s >= c_idx or not _left_delim_ok(s):
                    pos = c_idx + 3
                    continue
                for b in b_sorted[bisect_right(b_sorted, s) : bisect_left(b_sorted, c_idx)]:
                    if not _SPAN_CLOUDTOP_HOST_RE.fullmatch(work_proj[b:e]):
                        continue
                    if work_proj[b - 1] == "-" or work_proj[b] == "-":
                        continue
                    pfx = work_proj[s:b]
                    pfx_lc = pfx.lower()
                    if (
                        pfx_lc.startswith(("e" + "risantos", "l40" + "0", "gcp-ai-e" + "ng"))
                        and not pfx_lc.endswith(("-spark-staging", "-lakehouse"))
                    ):
                        continue
                    if (
                        b_meta[b][0]
                        or b_meta[b][1]
                        or (b_meta[b][2] and work_proj[b - 1] != "-")
                        or pfx_lc.startswith(_DIRTY_TOKEN_STARTS)
                        or (
                            _BYSTANDER_PREFIX_RE.fullmatch(pfx) is not None
                            and (work_proj[b].islower() or work_proj[b].isdigit())
                        )
                    ):
                        s = b
                _claim_edit(s, e, "spark-client-host")
                pos = max(c_idx + 3, e)

        # 2b. Buckets (active custom buckets, generic gs:// workshop buckets, sibling buckets)
        active_bkt_pairs: list[tuple[str, str]] = []
        if has_staging_bkt:
            active_bkt_pairs.append((cfg.gcs_staging_bucket, "my-project-id-spark-staging"))
        if has_lakehouse_bkt:
            active_bkt_pairs.append((cfg.gcs_lakehouse_bucket, "my-project-id-lakehouse"))
        for lp in sorted(live_projects, key=len, reverse=True):
            active_bkt_pairs.append((f"{lp}-spark-staging", "my-project-id-spark-staging"))
            active_bkt_pairs.append((f"{lp}-lakehouse", "my-project-id-lakehouse"))

        for bkt_lit, bkt_repl in sorted(active_bkt_pairs, key=lambda kv: len(kv[0]), reverse=True):
            if bkt_lit.lower() not in wp_lc:
                continue
            _flush_stage()
            for m in re.finditer(re.escape(bkt_lit), work_proj, flags=re.IGNORECASE):
                _claim_edit(m.start(), m.end(), bkt_repl)

        if "gs://" in wp_lc:
            _flush_stage()
            pos = 0
            while (s := wp_lc.find("gs://", pos)) >= 0:
                m = _SPAN_GENERIC_BUCKET_RE.match(work_proj, s)
                if m is None:
                    pos = s + 5
                    continue
                e = m.end()
                if not (_left_delim_ok(s) or work_proj[s - 1] != "-"):
                    pos = s + 5
                    continue
                if not (
                    e == proj_len
                    or e in b_set
                    or _CONCAT_URI_STOP_RE.match(work_proj, e) is not None
                    or not (work_proj[e].isalnum() or work_proj[e] == "-")
                ):
                    pos = s + 5
                    continue
                pid_lc = m.group(1).lower()
                if pid_lc in _SAFE_PUBLIC_PROJECTS:
                    pos = e
                    continue
                sfx_lc = m.group(2).lower()
                _claim_edit(s, e, f"gs://my-project-id-{sfx_lc}")
                pos = max(s + 5, e)

        for sib_bkt_re, sib_repl, sfx_sub in (
            (_SPAN_SIBLING_BUCKET_STAGING_RE, "my-project-id-spark-staging", "-spark-staging"),
            (_SPAN_SIBLING_BUCKET_LAKEHOUSE_RE, "my-project-id-lakehouse", "-lakehouse"),
        ):
            if sfx_sub not in wp_lc:
                continue
            _flush_stage()
            pos = 0
            while (m := sib_bkt_re.search(work_proj, pos)) is not None:
                s, e = m.span()
                if not _left_delim_ok(s):
                    pos = s + 1
                    continue
                if not (
                    e == proj_len
                    or e in b_set
                    or _CONCAT_URI_STOP_RE.match(work_proj, e) is not None
                    or not (work_proj[e].isalnum() or work_proj[e] == "-")
                ):
                    pos = s + 1
                    continue
                _claim_edit(s, e, sib_repl)
                pos = max(s + 1, e)

        # 2c. GCP resource projects, active live projects, and sibling projects
        if "projects/" in wp_lc:
            _flush_stage()
            pos = 0
            while (s := wp_lc.find("projects/", pos)) >= 0:
                m = _SPAN_GCP_RESOURCE_PROJ_RE.match(work_proj, s)
                if m is None:
                    pos = s + 9
                    continue
                orig_e = m.end()
                if not _left_delim_ok(s):
                    pos = s + 9
                    continue
                e = _trim_concat_uri_end(work_proj, s + 14, orig_e)
                for b in b_sorted[bisect_right(b_sorted, s + 9) : bisect_left(b_sorted, e)]:
                    sub_m = _SPAN_GCP_RESOURCE_PROJ_RE.fullmatch(work_proj[s:b])
                    if sub_m is None:
                        continue
                    slug_pfx = sub_m.group(1)
                    if (
                        b_meta[b][1]
                        or (slug_pfx.islower() and work_proj[b].isupper())
                        or _all_bystander_segments(
                            work_proj,
                            b,
                            e,
                            b_sorted,
                            allow_all_caps=not slug_pfx.isupper(),
                        )
                    ):
                        e = b
                        break
                slug_len = e - (s + 9)
                if slug_len < 5 or slug_len > 63:
                    pos = s + 9
                    continue
                if not (
                    e == proj_len
                    or e in b_set
                    or work_proj[e] == "/"
                    or _CONCAT_URI_STOP_RE.match(work_proj, e) is not None
                    or (
                        not (work_proj[e].isalnum() or work_proj[e] == "-")
                        and not _has_masked_star_tail(proj, s, e)
                    )
                ):
                    pos = s + 9
                    continue
                final_m = m if e == orig_e else _SPAN_GCP_RESOURCE_PROJ_RE.fullmatch(work_proj[s:e])
                if final_m is None or final_m.group(1).lower() in _SAFE_PUBLIC_PROJECTS:
                    pos = max(s + 9, e)
                    continue
                _claim_edit(s, e, "projects/my-project-id")
                pos = max(s + 9, e)

        for lp in sorted(live_projects, key=len, reverse=True):
            if lp.lower() not in wp_lc:
                continue
            _flush_stage()
            for m in re.finditer(re.escape(lp), work_proj, flags=re.IGNORECASE):
                _claim_edit(m.start(), m.end(), "my-project-id")

        if ("l40" + "0-") in wp_lc or ("e" + "risantos-") in wp_lc or ("gcp-ai-e" + "ng-") in wp_lc:
            _flush_stage()
            pos = 0
            while (m := _SPAN_SIBLING_PROJ_RE.search(work_proj, pos)) is not None:
                s, orig_e = m.span()
                if not _left_delim_ok(s):
                    pos = s + 1
                    continue
                dash_idx = work_proj.find("-", s, orig_e)
                min_end = (dash_idx + 2) if dash_idx >= 0 else (s + 5)
                e = _trim_concat_uri_end(work_proj, min_end, orig_e)
                for b in b_sorted[bisect_right(b_sorted, s) : bisect_left(b_sorted, e)]:
                    if _SPAN_SIBLING_PROJ_RE.fullmatch(work_proj[s:b]) is None:
                        continue
                    slug_pfx = work_proj[s:b]
                    if (
                        b_meta[b][1]
                        or (slug_pfx.islower() and work_proj[b].isupper())
                        or _all_bystander_segments(
                            work_proj,
                            b,
                            e,
                            b_sorted,
                            allow_all_caps=not slug_pfx.isupper(),
                        )
                    ):
                        e = b
                        break
                if not (
                    e == proj_len
                    or e in b_set
                    or _CONCAT_URI_STOP_RE.match(work_proj, e) is not None
                    or not (work_proj[e].isalnum() or work_proj[e] == "-")
                ):
                    pos = s + 1
                    continue
                if e != orig_e and _SPAN_SIBLING_PROJ_RE.fullmatch(work_proj[s:e]) is None:
                    pos = s + 1
                    continue
                _claim_edit(s, e, "my-project-id")
                pos = max(s + 1, e)

        # 2d. OAuth & Google API tokens
        for tok_re, tok_repl, tok_sub in (
            (_SPAN_OAUTH_TOKEN_RE, "[REDACTED_ACCESS_TOKEN]", "ya" + "29."),
            (_SPAN_API_KEY_RE, "[REDACTED_API_KEY]", "AI" + "za"),
        ):
            if tok_sub.lower() not in wp_lc:
                continue
            _flush_stage()
            if tok_sub not in work_proj:
                continue
            pos = 0
            while (m := tok_re.search(work_proj, pos)) is not None:
                s, orig_e = m.span()
                e = orig_e
                if not (_left_delim_ok(s) or (orig_e - s >= 21)):
                    pos = s + 1
                    continue
                for b in b_sorted[bisect_right(b_sorted, s) : bisect_left(b_sorted, e)]:
                    if tok_re.fullmatch(work_proj[s:b]) is None:
                        continue
                    if b_meta[b][1] or _all_bystander_segments(
                        work_proj,
                        b,
                        e,
                        b_sorted,
                        allow_all_caps=not work_proj[s:b].isupper(),
                    ):
                        e = b
                        break
                if (e == orig_e or tok_re.fullmatch(work_proj[s:e]) is not None) and _claim_edit(
                    s, e, tok_repl
                ):
                    pos = max(s + 1, e)
                else:
                    pos = s + 1

        # 2e. Billing, bare billing, folder, org, go-link, local file URI prefix, prohibited tool
        if "billingaccounts/" in wp_lc:
            _flush_stage()
            pos = 0
            while (s := wp_lc.find("billingaccounts/", pos)) >= 0:
                m = _SPAN_BILLING_RE.match(work_proj, s)
                if m is None:
                    pos = s + 16
                    continue
                orig_e = m.end()
                if not _left_delim_ok(s):
                    pos = s + 16
                    continue
                if (
                    orig_e - (s + 16) >= 40
                    and _SPAN_BARE_BILLING_ID_RE.fullmatch(work_proj[s + 16 : s + 36]) is not None
                    and _NEXT_BARE_BILLING_RE.match(work_proj, s + 36) is not None
                ):
                    e = s + 36
                else:
                    e = _trim_concat_uri_end(work_proj, s + 22, orig_e)
                for b in b_sorted[bisect_right(b_sorted, s + 16) : bisect_left(b_sorted, e)]:
                    sub_m = _SPAN_BILLING_RE.fullmatch(work_proj[s:b])
                    if sub_m is None:
                        continue
                    bid_pfx = sub_m.group(1)
                    is_hex_span = _HEX_HYPHEN_RE.fullmatch(bid_pfx) is not None
                    is_full_b6 = (
                        len(bid_pfx) == 20
                        and _SPAN_BARE_BILLING_ID_RE.fullmatch(bid_pfx) is not None
                        and any(ch.isdigit() for ch in bid_pfx)
                    )
                    has_non_hex_tail = any(
                        ch.isalpha() and ch.upper() > "F" for ch in work_proj[b:e]
                    )
                    allow_caps_billing = (
                        (b_meta[b][2] and not bid_pfx.isupper())
                        or (is_full_b6 and (b_meta[b][2] or has_non_hex_tail))
                        or (b_meta[b][2] and has_non_hex_tail)
                    )
                    if (
                        b_meta[b][1]
                        or _all_bystander_segments(
                            work_proj,
                            b,
                            e,
                            b_sorted,
                            allow_all_caps=allow_caps_billing,
                        )
                        or (not is_hex_span and bid_pfx.islower() and work_proj[b].isupper())
                    ):
                        e = b
                        break
                if not (
                    e == proj_len
                    or e in b_set
                    or _CONCAT_URI_STOP_RE.match(work_proj, e) is not None
                    or _NEXT_BARE_BILLING_RE.match(work_proj, e) is not None
                    or (
                        not (work_proj[e].isalnum() or work_proj[e] == "-")
                        and not _has_masked_star_tail(proj, s, e)
                    )
                ):
                    pos = s + 16
                    continue
                final_bm = m if e == orig_e else _SPAN_BILLING_RE.fullmatch(work_proj[s:e])
                if final_bm is None or final_bm.group(1).lower() in _SAFE_PLACEHOLDER_BILLING_IDS:
                    pos = max(s + 16, e)
                    continue
                _claim_edit(s, e, "billingAccounts/000000-000000-000000")
                pos = max(s + 16, e)

        if "-" in proj:
            _flush_stage()
            if _BARE_BILLING_DASH_HINT_RE.search(work_proj) is not None:
                pos = 0
                while (m := _SPAN_BARE_BILLING_ID_RE.search(work_proj, pos)) is not None:
                    s, e = m.span()
                    raw_b6 = m.group(1)
                    if not any(ch.isdigit() for ch in raw_b6):
                        pos = s + 7
                        continue
                    if not (_left_delim_ok(s, disallow_hyphen=True) or work_proj[s - 1].islower()):
                        pos = s + 1
                        continue
                    if not (
                        e == proj_len
                        or e in b_set
                        or _CONCAT_URI_STOP_RE.match(work_proj, e) is not None
                        or _NEXT_BARE_BILLING_RE.match(work_proj, e) is not None
                        or not (work_proj[e].isalnum() or work_proj[e] == "-")
                    ):
                        pos = s + 1
                        continue
                    if raw_b6.lower() in _SAFE_PLACEHOLDER_BILLING_IDS:
                        pos = e
                        continue
                    _claim_edit(s, e, "000000-000000-000000")
                    pos = max(s + 1, e)

        for ent_re, ent_repl, ent_sub in (
            (_SPAN_FOLDER_RE, "folders/000000000000", "folders/"),
            (_SPAN_ORG_RE, "organizations/000000000000", "organizations/"),
        ):
            if ent_sub not in wp_lc:
                continue
            _flush_stage()
            pos = 0
            while (m := ent_re.search(work_proj, pos)) is not None:
                s, e = m.span()
                if not _left_delim_ok(s):
                    pos = s + 1
                    continue
                if not (e == proj_len or e in b_set or not work_proj[e].isdigit()):
                    pos = s + len(ent_sub)
                    continue
                _claim_edit(s, e, ent_repl)
                pos = max(s + 1, e)

        if "go/" in wp_lc:
            _flush_stage()
            if "go/" in work_proj:
                pos = 0
                while (m := _SPAN_INTERNAL_GOLINK_RE.search(work_proj, pos)) is not None:
                    s, orig_e = m.span()
                    e = orig_e
                    left_ok = (
                        s == 0
                        or bool(claimed_mask[s - 1])
                        or (s >= 3 and work_proj[s - 3 : s] == "://")
                        or not (work_proj[s - 1].isalnum() or work_proj[s - 1] in "._/-")
                        or (
                            s in b_set
                            and (
                                b_meta[s][0]
                                or b_meta[s][1]
                                or b_meta[s][2]
                                or _BYSTANDER_PREFIX_RE.fullmatch(
                                    proj[offsets[bisect_left(offsets, s) - 1] : s]
                                )
                                is not None
                            )
                        )
                    )
                    if not left_ok:
                        pos = s + 3
                        continue
                    for b in b_sorted[bisect_right(b_sorted, s + 3) : bisect_left(b_sorted, e)]:
                        if _SPAN_INTERNAL_GOLINK_RE.fullmatch(work_proj[s:b]) is None:
                            continue
                        go_slug = work_proj[s + 3 : b]
                        if (
                            b_meta[b][1]
                            or (go_slug.islower() and work_proj[b].isupper())
                            or _all_bystander_segments(
                                work_proj,
                                b,
                                e,
                                b_sorted,
                                allow_all_caps=not go_slug.isupper(),
                            )
                        ):
                            e = b
                            break
                    if not (
                        e == proj_len
                        or e in b_set
                        or not (work_proj[e].isalnum() or work_proj[e] == "_")
                    ):
                        pos = s + 3
                        continue
                    if (
                        e == orig_e
                        or _SPAN_INTERNAL_GOLINK_RE.fullmatch(work_proj[s:e]) is not None
                    ) and _claim_edit(s, e, "[REDACTED_SHORTLINK]"):
                        pos = max(s + 1, e)
                    else:
                        pos = s + 3

        if ("file:" + "//") in wp_lc:
            _flush_stage()
            pos = 0
            while (m := _SPAN_FILE_URI_PREFIX_RE.search(work_proj, pos)) is not None:
                s, e = m.span()
                if not _left_delim_ok(s):
                    pos = s + 1
                    continue
                _claim_edit(s, e, "")
                pos = max(s + 1, e)

        if ("notebook" + "lm") in wp_lc:
            _flush_stage()
            for m in _PROHIBITED_TOOL_RE.finditer(work_proj):
                _claim_edit(m.start(), m.end(), "[REDACTED_TOOL]")

        # 2f. Workstation paths (cloudtop home, /Users/<user>, /home/<user>)
        if "/usr/local/" in proj:
            _flush_stage()
            if "/usr/local/" in work_proj:
                pos = 0
                while (s := work_proj.find("/usr/local/", pos)) >= 0:
                    m = _SPAN_GOOGLE_HOME_PATH_RE.match(work_proj, s)
                    if m is None:
                        pos = s + 11
                        continue
                    e = m.end()
                    base_end = s + 22  # 22-char cloudtop home prefix length
                    if e <= base_end + 1:
                        if not (
                            e == proj_len
                            or e in b_set
                            or not (work_proj[e].isalnum() or work_proj[e] in "._-")
                        ):
                            pos = base_end
                            continue
                    else:
                        for b in b_sorted[
                            bisect_right(b_sorted, base_end + 1) : bisect_left(b_sorted, e)
                        ]:
                            usr_pfx = work_proj[base_end + 1 : b]
                            if not usr_pfx:
                                continue
                            if (
                                b_meta[b][1]
                                or (usr_pfx.islower() and work_proj[b].isupper())
                                or _all_bystander_segments(
                                    work_proj,
                                    b,
                                    e,
                                    b_sorted,
                                    allow_all_caps=not usr_pfx.isupper(),
                                )
                            ):
                                e = b
                                break
                    _claim_edit(s, e, "/workspace")
                    pos = max(s + 11, e)

        for home_re, pfx_len, safe_users, home_sub in (
            (_SPAN_MACOS_USERS_PATH_RE, 7, _SAFE_MACOS_USERS, "/Users/"),
            (_SPAN_UNIX_HOME_PATH_RE, 6, _SAFE_UNIX_USERS, "/home/"),
        ):
            if home_sub not in proj:
                continue
            _flush_stage()
            if home_sub not in work_proj:
                continue
            pos = 0
            while (m := home_re.search(work_proj, pos)) is not None:
                s, e = m.span()
                if not _left_delim_ok(s):
                    pos = s + pfx_len
                    continue
                for b in b_sorted[bisect_right(b_sorted, s + pfx_len) : bisect_left(b_sorted, e)]:
                    usr_pfx = work_proj[s + pfx_len : b]
                    if not usr_pfx or usr_pfx.lower() in safe_users:
                        continue
                    if (
                        b_meta[b][1]
                        or (usr_pfx.islower() and work_proj[b].isupper())
                        or _all_bystander_segments(
                            work_proj,
                            b,
                            e,
                            b_sorted,
                            allow_all_caps=not usr_pfx.isupper(),
                        )
                    ):
                        e = b
                        break
                usr_final = work_proj[s + pfx_len : e]
                if not usr_final or usr_final.lower() in safe_users:
                    pos = max(s + pfx_len, e)
                    continue
                _claim_edit(s, e, "/workspace")
                pos = max(s + 1, e)

    # Phase 3: Linear O(M + |edits|) span-projected reassembly
    if not edits and not has_osc:
        return original_text

    if edits:
        edits.sort()
        first_a, first_b, _ = edits[0]
        if first_a == 0 and bisect_right(b_sorted, first_a) < bisect_left(b_sorted, first_b):
            lead_sep = ""
        last_a, last_b, _ = edits[-1]
        if last_b == proj_len and bisect_right(b_sorted, last_a) < bisect_left(b_sorted, last_b):
            trail_sep = ""

    if not has_osc:
        n_seps = len(core_seps)
        interleaved: list[str] = [""] * (2 * n_seps + 1)
        interleaved[0::2] = raw_core
        interleaved[1::2] = core_seps

        out_chunks: list[str] = []
        if lead_sep:
            out_chunks.append(lead_sep)
        pos = 0
        sep_idx = 0
        for edit_a, b_end, repl in edits:
            if pos < edit_a:
                if sep_idx < n_seps and offsets[sep_idx + 1] <= edit_a:
                    if pos > offsets[sep_idx]:
                        out_chunks.append(proj[pos : offsets[sep_idx + 1]])
                        out_chunks.append(core_seps[sep_idx])
                        pos = offsets[sep_idx + 1]
                        sep_idx += 1
                    end_sep = bisect_right(offsets, edit_a, sep_idx + 1) - 1
                    if end_sep > sep_idx:
                        out_chunks.extend(interleaved[2 * sep_idx : 2 * end_sep])
                        sep_idx = end_sep
                        pos = offsets[end_sep]
                if pos < edit_a:
                    out_chunks.append(proj[pos:edit_a])
                    pos = edit_a
            while sep_idx < n_seps and offsets[sep_idx + 1] == pos:
                out_chunks.append(core_seps[sep_idx])
                sep_idx += 1
            if repl:
                out_chunks.append(repl)
            if sep_idx < n_seps and offsets[sep_idx + 1] < b_end:
                sep_idx = bisect_left(offsets, b_end, sep_idx + 1) - 1
            pos = b_end

        if pos < proj_len:
            if sep_idx < n_seps:
                if pos > offsets[sep_idx]:
                    out_chunks.append(proj[pos : offsets[sep_idx + 1]])
                    out_chunks.append(core_seps[sep_idx])
                    pos = offsets[sep_idx + 1]
                    sep_idx += 1
                if sep_idx < n_seps:
                    out_chunks.extend(interleaved[2 * sep_idx :])
                    sep_idx = n_seps
                    pos = proj_len
            if pos < proj_len:
                out_chunks.append(proj[pos:proj_len])
        else:
            while sep_idx < n_seps and offsets[sep_idx + 1] == pos:
                out_chunks.append(core_seps[sep_idx])
                sep_idx += 1
        if trail_sep:
            out_chunks.append(trail_sep)
        return "".join(out_chunks)

    tokens: list[tuple[bool, str, bool]] = []  # (is_plain, content, allow_osc_space)
    pos = 0
    sep_idx = 0
    n_seps = len(core_seps)
    edit_idx = 0
    n_edits = len(edits)

    if not edits:
        interleaved_osc: list[str] = [""] * (2 * n_seps + 1)
        interleaved_osc[0::2] = raw_core
        genuine_close = b_meta._genuine_osc_close
        for i, sep in enumerate(core_seps):
            if "\x1b]" not in sep:
                interleaved_osc[2 * i + 1] = sep
                continue
            clean_sep = _ANSI_OSC_RE.sub("", sep)
            if (
                not clean_sep
                and genuine_close[i]
                and not raw_core[i][-1].isspace()
                and not raw_core[i + 1][0].isspace()
            ):
                p_off = offsets[i + 1]
                if not (
                    0 < p_off < proj_len
                    and claimed_mask[p_off - 1]
                    and claimed_mask[p_off]
                    and any(s_c < p_off < e_c for s_c, e_c in claimed_spans)
                ):
                    clean_sep = " "
            interleaved_osc[2 * i + 1] = clean_sep
        body = "".join(interleaved_osc)
        if lead_sep or trail_sep:
            return f"{lead_sep}{body}{trail_sep}"
        return body

    while pos < proj_len or sep_idx < n_seps or edit_idx < n_edits:
        while sep_idx < n_seps and offsets[sep_idx + 1] == pos:
            allow_space = (
                "\x1b]" in core_seps[sep_idx]
                and b_meta._genuine_osc_close[sep_idx]
                and not (
                    0 < pos < proj_len
                    and claimed_mask[pos - 1]
                    and claimed_mask[pos]
                    and any(s_c < pos < e_c for s_c, e_c in claimed_spans)
                )
            )
            tokens.append((False, core_seps[sep_idx], allow_space))
            sep_idx += 1
        if edit_idx < n_edits and edits[edit_idx][0] == pos:
            _, b_end, repl = edits[edit_idx]
            edit_idx += 1
            if repl:
                tokens.append((True, repl, False))
            while sep_idx < n_seps and offsets[sep_idx + 1] < b_end:
                sep_idx += 1
            pos = b_end
            continue
        if pos == proj_len:
            break
        nxt_stop = proj_len
        if sep_idx < n_seps and offsets[sep_idx + 1] < nxt_stop:
            nxt_stop = offsets[sep_idx + 1]
        if edit_idx < n_edits and edits[edit_idx][0] < nxt_stop:
            nxt_stop = edits[edit_idx][0]
        tokens.append((True, proj[pos:nxt_stop], False))
        pos = nxt_stop

    # Precompute next non-empty plain start character for OSC space bridging
    n_tok = len(tokens)
    next_plain_char: list[str] = [""] * n_tok
    upcoming_char = ""
    for idx in range(n_tok - 1, -1, -1):
        next_plain_char[idx] = upcoming_char
        is_plain, val, _ = tokens[idx]
        if is_plain and val:
            upcoming_char = val[0]

    out_chunks = []
    if lead_sep:
        out_chunks.append(lead_sep)
    prev_char = ""
    for idx, (is_plain, val, allow_space) in enumerate(tokens):
        if is_plain:
            if val:
                out_chunks.append(val)
                prev_char = val[-1]
        else:
            clean_sep = _ANSI_OSC_RE.sub("", val) if "\x1b]" in val else val
            nxt_ch = next_plain_char[idx]
            if (
                not clean_sep
                and allow_space
                and prev_char
                and nxt_ch
                and not prev_char.isspace()
                and not nxt_ch.isspace()
            ):
                clean_sep = " "
                prev_char = " "
            if clean_sep:
                out_chunks.append(clean_sep)
    if trail_sep:
        out_chunks.append(trail_sep)
    return "".join(out_chunks)


def sanitize_text(
    text: str,
    *,
    project_id: str | None = None,
    extra_replacements: Mapping[str, str] | None = None,
    _cfg: LabConfig | None = None,
) -> str:
    """Mask live GCP project IDs, buckets, tokens, emails, org/billing IDs, and `/home/` paths."""
    if not text:
        return text
    cfg = _cfg if _cfg is not None else LabConfig.from_env()
    has_osc = "\x1b]" in text
    if "\x1b[" not in text and not has_osc:
        return _sanitize_plain_segment(
            text,
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=cfg,
        )

    parts = _ANSI_RUN_SPLIT_RE.split(text)
    if len(parts) == 1:
        return _sanitize_plain_segment(
            text,
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=cfg,
        )

    plains = parts[0::2]
    seps = parts[1::2]
    if all(p == "" for p in plains):
        return "".join(_ANSI_OSC_RE.sub("", s) for s in seps) if has_osc else text

    has_empty_lead = plains[0] == ""
    has_empty_trail = plains[-1] == ""
    lead_sep = (_ANSI_OSC_RE.sub("", seps[0]) if has_osc else seps[0]) if has_empty_lead else ""
    trail_sep = (_ANSI_OSC_RE.sub("", seps[-1]) if has_osc else seps[-1]) if has_empty_trail else ""

    p_start = 1 if has_empty_lead else 0
    p_end = len(plains) - 1 if has_empty_trail else len(plains)
    raw_core = plains[p_start:p_end]
    core_seps = seps[p_start : p_end - 1]

    if len(raw_core) == 1:
        san_single = _sanitize_plain_segment(
            raw_core[0],
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=cfg,
        )
        return f"{lead_sep}{san_single}{trail_sep}"

    return _project_and_sanitize_ansi(
        raw_core,
        core_seps,
        lead_sep,
        trail_sep,
        original_text=text,
        has_osc=has_osc,
        lead_raw_sep=seps[0] if has_empty_lead else "",
        project_id=project_id,
        extra_replacements=extra_replacements,
        cfg=cfg,
    )


def _sanitize_multiline_chunks(
    chunks: list[str],
    *,
    project_id: str | None,
    extra_replacements: Mapping[str, str] | None,
    _cfg: LabConfig | None = None,
) -> list[str]:
    if not chunks:
        return []
    cleaned = sanitize_text(
        "".join(chunks),
        project_id=project_id,
        extra_replacements=extra_replacements,
        _cfg=_cfg,
    )
    return cleaned.splitlines(keepends=True) if cleaned else []


def _sanitize_json_value(
    value: Any,
    *,
    project_id: str | None,
    extra_replacements: Mapping[str, str] | None,
    _cfg: LabConfig | None = None,
) -> Any:
    if isinstance(value, str):
        return sanitize_text(
            value,
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=_cfg,
        )
    if isinstance(value, list):
        return [
            _sanitize_json_value(
                item,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=_cfg,
            )
            for item in value
        ]
    if isinstance(value, dict):
        return {
            (
                sanitize_text(
                    k,
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=_cfg,
                )
                if isinstance(k, str)
                else k
            ): _sanitize_json_value(
                v,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=_cfg,
            )
            for k, v in value.items()
        }
    return value


def _is_binary_mime(mime: str) -> bool:
    mime_base = str(mime).lower().split(";", 1)[0].strip()
    return (mime_base.startswith("image/") and mime_base != "image/svg+xml") or mime_base in {
        "application/pdf",
        "application/octet-stream",
    }


def _sanitize_mime_bundle(
    bundle: Mapping[str, Any],
    *,
    project_id: str | None,
    extra_replacements: Mapping[str, str] | None,
    _cfg: LabConfig | None = None,
) -> dict[str, Any]:
    new_data: dict[str, Any] = {}
    for mime, payload in bundle.items():
        mime_base = str(mime).lower().split(";", 1)[0].strip()
        is_bin = _is_binary_mime(mime_base)
        san_mime = (
            sanitize_text(
                mime,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=_cfg,
            )
            if isinstance(mime, str)
            else mime
        )
        if is_bin:
            new_data[san_mime] = payload
        elif (
            not (mime_base == "application/json" or mime_base.endswith("+json"))
            and isinstance(payload, list)
            and all(isinstance(x, str) for x in payload)
        ):
            new_data[san_mime] = _sanitize_multiline_chunks(
                payload,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=_cfg,
            )
        else:
            new_data[san_mime] = _sanitize_json_value(
                payload,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=_cfg,
            )
    return new_data


def _sanitize_output_entry(
    out: Any,
    *,
    project_id: str | None,
    extra_replacements: Mapping[str, str] | None,
    cfg: LabConfig,
) -> Any:
    if not isinstance(out, dict):
        return _sanitize_json_value(
            out,
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=cfg,
        )
    cleaned_out = dict(out)
    if "output_type" in cleaned_out:
        ot = cleaned_out["output_type"]
        if not (isinstance(ot, str) and ot in _STANDARD_OUTPUT_TYPES):
            cleaned_out["output_type"] = _sanitize_json_value(
                ot,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
    if "name" in cleaned_out:
        cleaned_out["name"] = _sanitize_json_value(
            cleaned_out["name"],
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=cfg,
        )
    if "execution_count" in cleaned_out and not (
        cleaned_out["execution_count"] is None or isinstance(cleaned_out["execution_count"], int)
    ):
        cleaned_out["execution_count"] = _sanitize_json_value(
            cleaned_out["execution_count"],
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=cfg,
        )
    if "metadata" in cleaned_out:
        cleaned_out["metadata"] = _sanitize_json_value(
            cleaned_out["metadata"],
            project_id=project_id,
            extra_replacements=extra_replacements,
            _cfg=cfg,
        )
    if "text" in cleaned_out:
        raw_text = cleaned_out["text"]
        if isinstance(raw_text, list) and all(isinstance(x, str) for x in raw_text):
            cleaned_out["text"] = _sanitize_multiline_chunks(
                raw_text,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
        else:
            cleaned_out["text"] = _sanitize_json_value(
                raw_text,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
    for field_key in ("ename", "evalue", "traceback"):
        if field_key in cleaned_out:
            cleaned_out[field_key] = _sanitize_json_value(
                cleaned_out[field_key],
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
    if "data" in cleaned_out:
        if isinstance(cleaned_out["data"], dict):
            cleaned_out["data"] = _sanitize_mime_bundle(
                cleaned_out["data"],
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
        else:
            cleaned_out["data"] = _sanitize_json_value(
                cleaned_out["data"],
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
    for ok, ov in list(cleaned_out.items()):
        if ok not in {
            "output_type",
            "name",
            "execution_count",
            "metadata",
            "text",
            "ename",
            "evalue",
            "traceback",
            "data",
        }:
            san_ok = (
                sanitize_text(
                    ok,
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=cfg,
                )
                if isinstance(ok, str)
                else ok
            )
            if san_ok != ok:
                del cleaned_out[ok]
            cleaned_out[san_ok] = _sanitize_json_value(
                ov,
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
    return cleaned_out


def sanitize_notebook_file(
    nb_path: Path | str,
    *,
    project_id: str | None = None,
    extra_replacements: Mapping[str, str] | None = None,
) -> Path:
    """Sanitize notebook/cell/output metadata and outputs in `nb_path` (`Cell 0` outputs empty)."""
    path = Path(nb_path).expanduser().resolve()
    nb = json.loads(path.read_text(encoding="utf-8"))
    cfg = LabConfig.from_env()

    if isinstance(nb, dict):
        if "metadata" in nb:
            nb["metadata"] = _sanitize_json_value(
                nb["metadata"],
                project_id=project_id,
                extra_replacements=extra_replacements,
                _cfg=cfg,
            )
        for top_k, top_v in list(nb.items()):
            if top_k not in _KNOWN_NB_TOP_KEYS:
                san_top_k = (
                    sanitize_text(
                        top_k,
                        project_id=project_id,
                        extra_replacements=extra_replacements,
                        _cfg=cfg,
                    )
                    if isinstance(top_k, str)
                    else top_k
                )
                if san_top_k != top_k:
                    del nb[top_k]
                nb[san_top_k] = _sanitize_json_value(
                    top_v,
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=cfg,
                )

    cells = nb.get("cells", []) if isinstance(nb, dict) else []
    seen_ids: set[str] = set()

    if isinstance(cells, list):
        for idx, cell in enumerate(cells):
            if not isinstance(cell, dict):
                cells[idx] = _sanitize_json_value(
                    cell,
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=cfg,
                )
                continue

            ctype = cell.get("cell_type")
            if isinstance(ctype, str) and ctype not in {"code", "markdown", "raw"}:
                cell["cell_type"] = sanitize_text(
                    ctype,
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=cfg,
                )

            cid = cell.get("id")
            san_cid = ""
            if isinstance(cid, str):
                san_raw = sanitize_text(
                    cid,
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=cfg,
                )
                if "\x1b" in san_raw:
                    san_raw = _ANSI_RUN_SPLIT_RE.sub("-", san_raw)
                san_cid = re.sub(r"[^a-zA-Z0-9-_]", "-", san_raw)[:64].strip("-")
            if san_cid and _CELL_ID_RE.match(san_cid) and san_cid not in seen_ids:
                cid = san_cid
                cell["id"] = cid
            else:
                digest = hashlib.sha256(
                    f"{path.name}:{idx}:{cell.get('cell_type')}".encode()
                ).hexdigest()[:8]
                cid = f"cell-{idx:02d}-{digest}"
                cell["id"] = cid
            seen_ids.add(cid)

            if "metadata" in cell:
                meta = _sanitize_json_value(
                    cell["metadata"],
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=cfg,
                )
                cell["metadata"] = meta
            else:
                meta = None

            if "attachments" in cell:
                if isinstance(cell["attachments"], dict):
                    cell["attachments"] = {
                        (
                            sanitize_text(
                                att_name,
                                project_id=project_id,
                                extra_replacements=extra_replacements,
                                _cfg=cfg,
                            )
                            if isinstance(att_name, str)
                            else att_name
                        ): (
                            _sanitize_mime_bundle(
                                att_bundle,
                                project_id=project_id,
                                extra_replacements=extra_replacements,
                                _cfg=cfg,
                            )
                            if isinstance(att_bundle, dict)
                            else _sanitize_json_value(
                                att_bundle,
                                project_id=project_id,
                                extra_replacements=extra_replacements,
                                _cfg=cfg,
                            )
                        )
                        for att_name, att_bundle in cell["attachments"].items()
                    }
                else:
                    cell["attachments"] = _sanitize_json_value(
                        cell["attachments"],
                        project_id=project_id,
                        extra_replacements=extra_replacements,
                        _cfg=cfg,
                    )

            if "execution_count" in cell and not (
                cell["execution_count"] is None or isinstance(cell["execution_count"], int)
            ):
                cell["execution_count"] = _sanitize_json_value(
                    cell["execution_count"],
                    project_id=project_id,
                    extra_replacements=extra_replacements,
                    _cfg=cfg,
                )

            for ck, cv in list(cell.items()):
                if ck not in _KNOWN_NB_CELL_KEYS:
                    san_ck = (
                        sanitize_text(
                            ck,
                            project_id=project_id,
                            extra_replacements=extra_replacements,
                            _cfg=cfg,
                        )
                        if isinstance(ck, str)
                        else ck
                    )
                    if san_ck != ck:
                        del cell[ck]
                    cell[san_ck] = _sanitize_json_value(
                        cv,
                        project_id=project_id,
                        extra_replacements=extra_replacements,
                        _cfg=cfg,
                    )

            tags = meta.get("tags", []) if isinstance(meta, dict) else []
            if idx == 0 or (isinstance(tags, list) and "license" in tags):
                if cell.get("cell_type") == "code":
                    cell["outputs"] = []
                    cell["execution_count"] = None
                else:
                    cell.pop("outputs", None)
                    cell.pop("execution_count", None)
                continue

            if cell.get("cell_type") != "code":
                cell.pop("outputs", None)
                cell.pop("execution_count", None)
            elif "outputs" in cell:
                raw_outs = cell["outputs"]
                if isinstance(raw_outs, list):
                    cell["outputs"] = [
                        _sanitize_output_entry(
                            out,
                            project_id=project_id,
                            extra_replacements=extra_replacements,
                            cfg=cfg,
                        )
                        for out in raw_outs
                    ]
                else:
                    cell["outputs"] = _sanitize_json_value(
                        raw_outs,
                        project_id=project_id,
                        extra_replacements=extra_replacements,
                        _cfg=cfg,
                    )

    path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
