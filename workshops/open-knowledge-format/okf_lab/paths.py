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
"""Bundle containment, file classification, link resolution, and cycle-safe `superseded_by` traversal."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any, Literal
from urllib.parse import unquote, urlsplit

_URI_SCHEME_RE: re.Pattern[str] = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")


class PathSecurityError(ValueError):
    """Raised when a bundle path or link escapes the bundle root, uses a forbidden scheme, or touches hidden segments."""


class SupersededCycleError(ValueError):
    """Raised when a `superseded_by` chain cycles or exceeds `max_hops`."""


def is_hidden_path(rel_path: Path) -> bool:
    """Return True when any path component starts with `.` (excluding `.` and `..`)."""
    return any(part.startswith(".") and part not in {".", ".."} for part in Path(rel_path).parts)


def _check_containment(bundle_root: Path, candidate: Path) -> tuple[str, str, Path]:
    """Validate `candidate` stays inside `bundle_root` via `realpath` + `commonpath`."""
    if "\x00" in str(bundle_root) or "\x00" in str(candidate):
        raise PathSecurityError("NUL byte is forbidden in bundle paths.")
    root_path = Path(bundle_root)
    cand_path = Path(candidate)
    full_cand = cand_path if cand_path.is_absolute() else (root_path / cand_path)
    root_real = os.path.realpath(root_path)
    cand_real = os.path.realpath(full_cand)
    try:
        common = os.path.commonpath([root_real, cand_real])
    except ValueError as exc:
        raise PathSecurityError(
            f"Candidate path {candidate!s} is incompatible with bundle root {bundle_root!s}."
        ) from exc
    if common != root_real:
        raise PathSecurityError(
            f"Path {candidate!s} escapes bundle root {bundle_root!s} (resolved to {cand_real})."
        )
    return root_real, cand_real, full_cand


def _has_hidden_segment_relative_to_root(
    bundle_root: Path,
    candidate: Path,
    root_real: str,
    cand_real: str,
) -> bool:
    """Detect dot-prefixed segments on both resolved and lexical bundle-relative paths."""
    rel_resolved = Path(os.path.relpath(cand_real, root_real))
    if is_hidden_path(rel_resolved):
        return True

    root_path = Path(bundle_root)
    cand_path = Path(candidate)
    if not cand_path.is_absolute():
        if is_hidden_path(cand_path):
            return True
    else:
        if cand_path.parts[: len(root_path.parts)] == root_path.parts:
            tail = Path(*cand_path.parts[len(root_path.parts) :])
            if is_hidden_path(tail):
                return True
        abs_root = Path(os.path.abspath(root_path))
        abs_cand = Path(os.path.abspath(cand_path))
        if abs_cand.parts[: len(abs_root.parts)] == abs_root.parts:
            tail_abs = Path(*abs_cand.parts[len(abs_root.parts) :])
            if is_hidden_path(tail_abs):
                return True
    return False


def ensure_within_bundle(bundle_root: Path, candidate: Path) -> Path:
    """Resolve symlinks and enforce bundle containment plus dot-segment rejection."""
    root_real, cand_real, _ = _check_containment(bundle_root, candidate)
    if _has_hidden_segment_relative_to_root(bundle_root, candidate, root_real, cand_real):
        raise PathSecurityError(
            f"Hidden dot-prefixed path components are forbidden inside OKF bundles: {candidate!s}"
        )
    return Path(cand_real)


def classify_bundle_file(
    bundle_root: Path,
    file_path: Path,
    *,
    has_type_frontmatter: bool = False,
) -> Literal["concept", "non_concept", "reserved_index", "reserved_log", "asset", "hidden"]:
    """Classify a file inside an OKF v0.3 bundle (`concept`, `non_concept`, `reserved_index`, `reserved_log`, `asset`, or `hidden`)."""
    root_real, cand_real, full_cand = _check_containment(bundle_root, file_path)
    if _has_hidden_segment_relative_to_root(bundle_root, file_path, root_real, cand_real):
        return "hidden"
    name = full_cand.name
    if name == "index.md":
        return "reserved_index"
    if name == "log.md":
        return "reserved_log"
    if full_cand.suffix.lower() != ".md":
        return "asset"
    if has_type_frontmatter:
        return "concept"
    return "non_concept"


def path_to_concept_id(bundle_root: Path, file_path: Path) -> str:
    """Return the POSIX relative concept ID (without trailing `.md`) for a file inside `bundle_root`."""
    safe_path = ensure_within_bundle(bundle_root, file_path)
    root_real = os.path.realpath(bundle_root)
    rel_posix = Path(os.path.relpath(safe_path, root_real)).as_posix()
    if rel_posix in {"", "."}:
        raise PathSecurityError("Bundle root itself does not have a concept ID.")
    if rel_posix.endswith(".md"):
        rel_posix = rel_posix[:-3]
    if not rel_posix:
        raise PathSecurityError(f"Invalid concept file path: {file_path!s}")
    return rel_posix


def concept_id_to_path(bundle_root: Path, concept_id: str) -> Path:
    """Resolve a POSIX concept ID (with or without `.md`) to a validated path inside `bundle_root`."""
    if not isinstance(concept_id, str) or not concept_id.strip():
        raise PathSecurityError("Concept ID must be a non-empty string.")
    cleaned = concept_id.strip()
    if "\x00" in cleaned or "\\" in cleaned or cleaned.startswith("/"):
        raise PathSecurityError(f"Invalid concept ID: {concept_id!r}")
    if cleaned.endswith(".md"):
        cleaned = cleaned[:-3]
    if not cleaned:
        raise PathSecurityError(f"Invalid concept ID: {concept_id!r}")
    return ensure_within_bundle(bundle_root, Path(f"{cleaned}.md"))


def _validate_link_syntax(raw_target: str) -> str:
    if not isinstance(raw_target, str) or not raw_target.strip():
        raise PathSecurityError("Link target must be a non-empty string.")
    cleaned = raw_target.strip()
    if cleaned.startswith("<") and cleaned.endswith(">") and len(cleaned) >= 2:
        cleaned = cleaned[1:-1].strip()
    if not cleaned:
        raise PathSecurityError("Link target must be a non-empty string.")
    if "\x00" in cleaned or "\\" in cleaned:
        raise PathSecurityError(f"Forbidden characters in OKF link target: {raw_target!r}")
    if cleaned.startswith("//"):
        raise PathSecurityError(f"Protocol-relative URL is forbidden in OKF link: {raw_target!r}")
    parsed = urlsplit(cleaned)
    if parsed.scheme or _URI_SCHEME_RE.match(cleaned):
        raise PathSecurityError(f"Non-file URI scheme is forbidden in OKF link: {raw_target!r}")
    path_part = cleaned.split("#", 1)[0].split("?", 1)[0]
    decoded = unquote(path_part)
    if "\x00" in decoded or "\\" in decoded:
        raise PathSecurityError(f"Forbidden encoded characters in OKF link: {raw_target!r}")
    if decoded.startswith("//"):
        raise PathSecurityError(f"Encoded protocol-relative URL is forbidden: {raw_target!r}")
    if urlsplit(decoded).scheme or _URI_SCHEME_RE.match(decoded):
        raise PathSecurityError(f"Encoded URI scheme is forbidden in OKF link: {raw_target!r}")
    return decoded


def resolve_okf_link(
    bundle_root: Path,
    source_file: Path,
    raw_target: str,
    *,
    allow_v02_root_fallback: bool = False,
) -> Path:
    """Resolve an OKF v0.3 link target with strict bundle containment and optional v0.2 root fallback."""
    decoded = _validate_link_syntax(raw_target)
    source_real = ensure_within_bundle(bundle_root, source_file)
    root_real = Path(os.path.realpath(bundle_root))

    if not decoded:
        return source_real

    if decoded.startswith("/"):
        rel_from_root = decoded.lstrip("/")
        return ensure_within_bundle(root_real, root_real / rel_from_root)

    rel_candidate = source_real.parent / decoded
    resolved_rel = ensure_within_bundle(root_real, rel_candidate)
    if allow_v02_root_fallback and not resolved_rel.exists():
        fallback_resolved = ensure_within_bundle(root_real, root_real / decoded)
        if fallback_resolved.exists():
            return fallback_resolved
    return resolved_rel


def _normalize_posix_concept_target(base_parts: list[str], target_path: str) -> str:
    """Normalize a POSIX `superseded_by` target against `base_parts`, rejecting escapes and hidden segments."""
    stack = list(base_parts)
    for segment in target_path.split("/"):
        if segment in {"", "."}:
            continue
        if segment == "..":
            if not stack:
                raise PathSecurityError(
                    f"`superseded_by` target {target_path!r} escapes above the bundle root."
                )
            stack.pop()
            continue
        if segment.startswith("."):
            raise PathSecurityError(
                f"Hidden dot-prefixed segment forbidden in `superseded_by`: {target_path!r}"
            )
        stack.append(segment)
    if not stack:
        raise PathSecurityError(f"`superseded_by` target resolves to empty concept ID: {target_path!r}")
    normalized = "/".join(stack)
    if normalized.endswith(".md"):
        normalized = normalized[:-3]
    if not normalized:
        raise PathSecurityError(f"`superseded_by` target resolves to empty concept ID: {target_path!r}")
    return normalized


def _extract_frontmatter(entry: Any) -> Mapping[str, Any] | None:
    if isinstance(entry, Mapping):
        return entry
    fm = getattr(entry, "frontmatter", None)
    if isinstance(fm, Mapping):
        return fm
    return None


def resolve_superseded_chain(
    concepts_by_id: Mapping[str, Any],
    start_id: str,
    *,
    max_hops: int = 16,
) -> tuple[str, list[str]]:
    """Follow `superseded_by` links on deprecated concepts with cycle and escape protection."""
    if not isinstance(start_id, str) or not start_id.strip():
        raise PathSecurityError("`start_id` must be a non-empty concept ID.")
    if max_hops < 1:
        raise ValueError(f"`max_hops` must be >= 1, got {max_hops}.")

    current_id = start_id.strip()
    if current_id.endswith(".md") and current_id not in concepts_by_id:
        trimmed = current_id[:-3]
        if trimmed in concepts_by_id:
            current_id = trimmed

    visited: list[str] = [current_id]
    visited_set: set[str] = {current_id}
    hops = 0

    while True:
        entry = concepts_by_id.get(current_id)
        if entry is None:
            break
        fm = _extract_frontmatter(entry)
        if fm is None:
            break
        status = str(fm.get("status", "stable") or "stable").strip().lower()
        raw_next = fm.get("superseded_by")
        if status != "deprecated" or not isinstance(raw_next, str) or not raw_next.strip():
            break

        decoded = _validate_link_syntax(raw_next)
        if not decoded:
            raise PathSecurityError(f"Empty `superseded_by` path on concept {current_id!r}.")

        if decoded.startswith("/"):
            next_id = _normalize_posix_concept_target([], decoded.lstrip("/"))
        else:
            parent_posix = PurePosixPath(current_id).parent
            base_parts = [] if str(parent_posix) in {"", "."} else list(parent_posix.parts)
            next_id = _normalize_posix_concept_target(base_parts, decoded)
            # Support bare bundle-root concept IDs when file-relative candidate is absent.
            if (
                next_id not in concepts_by_id
                and ".." not in decoded.split("/")
                and not decoded.startswith("./")
            ):
                bare_id = _normalize_posix_concept_target([], decoded)
                if bare_id in concepts_by_id:
                    next_id = bare_id

        hops += 1
        if next_id in visited_set:
            cycle_chain = [*visited, next_id]
            raise SupersededCycleError(
                f"Cycle detected in `superseded_by` chain: {' -> '.join(cycle_chain)}"
            )
        if hops > max_hops:
            over_chain = [*visited, next_id]
            raise SupersededCycleError(
                f"`superseded_by` chain exceeded max_hops={max_hops}: {' -> '.join(over_chain)}"
            )
        visited.append(next_id)
        visited_set.add(next_id)
        current_id = next_id

    return current_id, visited
