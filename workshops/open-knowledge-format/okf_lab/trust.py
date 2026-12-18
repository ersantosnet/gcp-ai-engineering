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
"""OKF v0.3 actor classification, verification recency, trust tiers, freshness, conflict resolution, and trivial-edit rules."""

from __future__ import annotations

import datetime
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from okf_lab.parser import OkfDocument, OkfParseError, normalize_frontmatter, parse_rfc3339

TRUST_RANK: dict[str, int] = {
    "human-reviewed": 3,
    "machine-confirmed": 2,
    "unverified": 1,
}

STATUS_RANK: dict[str, int] = {
    "stable": 3,
    "draft": 2,
    "deprecated": 1,
    "unknown": 0,
}

ACTOR_SCHEME_RE: re.Pattern[str] = re.compile(
    r"^(?:(human|team|process):[A-Za-z0-9._@+-]+|[a-z0-9][a-z0-9._-]*/[A-Za-z0-9._+-]+)$"
)

_FENCED_BLOCK_RE: re.Pattern[str] = re.compile(r"(```[^\n]*\n[\s\S]*?```)", re.MULTILINE)
_MD_LINK_RE: re.Pattern[str] = re.compile(r"(!?\[[^\]]*\])\([^)\n]+\)")
_TRIVIAL_FM_KEYS: frozenset[str] = frozenset({"generated", "verified"})
_WHITESPACE_ONLY_FM_KEYS: frozenset[str] = frozenset({"title", "description"})


def classify_actor(actor: str) -> Literal["human", "team", "process", "producer", "invalid"]:
    """Classify an OKF actor identifier (`human:`, `team:`, `process:`, `<producer>/<version>`, or `invalid`)."""
    if not isinstance(actor, str):
        return "invalid"
    match = ACTOR_SCHEME_RE.match(actor)
    if not match:
        return "invalid"
    scheme = match.group(1)
    if scheme == "human":
        return "human"
    if scheme == "team":
        return "team"
    if scheme == "process":
        return "process"
    return "producer"


def partition_verifications(
    frontmatter: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Partition `verified[]` into `(current, historical)` based on `verified.at >= generated.at`."""
    raw_verified = frontmatter.get("verified")
    if raw_verified is None:
        return [], []
    entries = raw_verified if isinstance(raw_verified, list) else [raw_verified]

    gen_at: datetime.datetime | None = None
    gen_at_invalid = False
    generated = frontmatter.get("generated")
    if isinstance(generated, Mapping) and generated.get("at") is not None:
        raw_gen_at = generated.get("at")
        if raw_gen_at != "":
            try:
                gen_at = parse_rfc3339(raw_gen_at)
            except OkfParseError:
                gen_at_invalid = True

    current: list[dict[str, Any]] = []
    historical: list[dict[str, Any]] = []

    for item in entries:
        if not isinstance(item, Mapping):
            continue
        actor = item.get("by")
        raw_at = item.get("at")
        if not isinstance(actor, str) or not actor.strip() or raw_at is None:
            continue
        try:
            ver_at = parse_rfc3339(raw_at)
        except OkfParseError:
            continue
        if gen_at_invalid:
            historical.append(dict(item))
        elif gen_at is None or ver_at >= gen_at:
            current.append(dict(item))
        else:
            historical.append(dict(item))

    return current, historical


def derive_trust_tier(
    frontmatter: Mapping[str, Any],
) -> Literal["human-reviewed", "machine-confirmed", "unverified"]:
    """Derive OKF v0.3 trust tier strictly from current verifications (`team:` -> `machine-confirmed`)."""
    current, _ = partition_verifications(frontmatter)
    if not current:
        return "unverified"

    has_machine = False
    for entry in current:
        kind = classify_actor(str(entry.get("by", "")))
        if kind == "human":
            return "human-reviewed"
        if kind in {"team", "process", "producer"}:
            has_machine = True

    return "machine-confirmed" if has_machine else "unverified"


def is_stale(
    frontmatter: Mapping[str, Any],
    *,
    as_of: datetime.datetime | None = None,
) -> tuple[bool, str]:
    """Evaluate `stale_after` against `as_of` (UTC now), failing non-fresh on malformed values."""
    raw_stale = frontmatter.get("stale_after")
    if raw_stale is None or raw_stale == "":
        return False, "no stale_after"
    try:
        stale_dt = parse_rfc3339(raw_stale)
    except OkfParseError as exc:
        return True, f"malformed stale_after: {exc}"

    now = as_of if as_of is not None else datetime.datetime.now(datetime.UTC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=datetime.UTC)

    if now >= stale_dt:
        return True, f"stale since {raw_stale}"
    return False, "fresh"


def effective_status(
    frontmatter: Mapping[str, Any],
) -> Literal["stable", "draft", "deprecated", "unknown"]:
    """Normalize OKF lifecycle status (absent -> `stable`, unrecognized -> `unknown`)."""
    raw = frontmatter.get("status")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return "stable"
    if not isinstance(raw, str):
        return "unknown"
    cleaned = raw.strip()
    if cleaned == "stable":
        return "stable"
    if cleaned == "draft":
        return "draft"
    if cleaned == "deprecated":
        return "deprecated"
    return "unknown"


def _generated_timestamp(frontmatter: Mapping[str, Any]) -> tuple[int, float]:
    generated = frontmatter.get("generated")
    if isinstance(generated, Mapping) and generated.get("at") is not None:
        try:
            dt = parse_rfc3339(generated["at"])
            return 0, -dt.timestamp()
        except OkfParseError:
            return 1, 0.0
    return 1, 0.0


def resolve_conflict(
    docs: Sequence[OkfDocument],
    *,
    as_of: datetime.datetime | None = None,
) -> list[OkfDocument]:
    """Sort candidate concepts by OKF v0.3 4-level conflict precedence (highest priority first)."""
    now = as_of if as_of is not None else datetime.datetime.now(datetime.UTC)

    def _sort_key(doc: OkfDocument) -> tuple[int, int, int, int, float, str]:
        status = effective_status(doc.frontmatter)
        tier = derive_trust_tier(doc.frontmatter)
        stale_flag, _ = is_stale(doc.frontmatter, as_of=now)
        missing_gen, neg_ts = _generated_timestamp(doc.frontmatter)
        return (
            -STATUS_RANK[status],
            -TRUST_RANK[tier],
            1 if stale_flag else 0,
            missing_gen,
            neg_ts,
            doc.concept_id,
        )

    return sorted(docs, key=_sort_key)


def _normalize_prose_segment(segment: str) -> str:
    # Strip link destination paths so file-relative link rewrites stay trivial, while keeping link text.
    without_hrefs = _MD_LINK_RE.sub(r"\1", segment)
    return " ".join(without_hrefs.split())


def _canonicalize_body_for_trivial_check(body: str) -> tuple[str, ...]:
    normalized = body.replace("\r\n", "\n").replace("\r", "\n")
    parts = _FENCED_BLOCK_RE.split(normalized)
    tokens: list[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            # Inside fenced code block: preserve code semantics, ignore trailing line whitespace.
            code_lines = [line.rstrip() for line in part.split("\n")]
            tokens.append("\n".join(code_lines).strip())
        else:
            prose = _normalize_prose_segment(part)
            if prose:
                tokens.append(prose)
    return tuple(tokens)


def _canonicalize_fm_for_trivial_check(fm: Mapping[str, Any]) -> dict[str, Any]:
    norm = normalize_frontmatter(fm)
    semantic: dict[str, Any] = {}
    for key, val in norm.items():
        if key in _TRIVIAL_FM_KEYS:
            continue
        if key in _WHITESPACE_ONLY_FM_KEYS and isinstance(val, str):
            semantic[key] = " ".join(val.split())
        else:
            semantic[key] = val
    return semantic


def should_bump_generated_at(
    old_doc: OkfDocument,
    new_body: str,
    new_fm: Mapping[str, Any],
) -> bool:
    """Return False for whitespace/formatting/link-only/verification edits, True for substantive changes."""
    old_sem_fm = _canonicalize_fm_for_trivial_check(old_doc.frontmatter)
    new_sem_fm = _canonicalize_fm_for_trivial_check(new_fm)
    if old_sem_fm != new_sem_fm:
        return True
    return _canonicalize_body_for_trivial_check(
        old_doc.body
    ) != _canonicalize_body_for_trivial_check(new_body)
