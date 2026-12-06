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
"""Open Knowledge Format (OKF v0.2) Context Set parser, validator, and budget loader."""

from __future__ import annotations

import datetime
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

OKF_SPEC_VERSION: str = "0.2"
TOOL_MANAGED_MANIFEST: str = "catalog.yaml"


def validate_okf_frontmatter(frontmatter: Mapping[str, Any]) -> dict[str, Any]:
    """Validate required OKF v0.2 trust signals (`provenance`, `stale_after`, `attestation`|`verified`)."""
    if not isinstance(frontmatter, Mapping):
        raise ValueError("OKF frontmatter must be a YAML mapping.")
    provenance = frontmatter.get("provenance")
    if not provenance or (isinstance(provenance, str) and not provenance.strip()):
        raise ValueError("OKF v0.2 frontmatter requires non-empty `provenance`.")

    stale_after = frontmatter.get("stale_after")
    if not stale_after:
        raise ValueError("OKF v0.2 frontmatter requires `stale_after` (ISO-8601 date).")
    if isinstance(stale_after, str):
        try:
            datetime.date.fromisoformat(stale_after.strip()[:10])
        except ValueError as exc:
            raise ValueError(f"Invalid ISO date for `stale_after`: {stale_after!r}.") from exc
    elif not isinstance(stale_after, (datetime.date, datetime.datetime)):
        raise ValueError(f"Invalid type for `stale_after`: {type(stale_after).__name__}.")

    has_attestation = "attestation" in frontmatter and frontmatter["attestation"] not in (None, "")
    has_verified = "verified" in frontmatter and frontmatter["verified"] is not None
    if not (has_attestation or has_verified):
        raise ValueError(
            "OKF v0.2 frontmatter requires at least one trust flag: `attestation` or `verified`."
        )
    return dict(frontmatter)


def parse_okf_markdown(path: Path) -> dict[str, Any]:
    """Parse an OKF v0.2 Markdown document with leading YAML frontmatter."""
    text = Path(path).read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{path.name}: missing opening YAML frontmatter delimiter '---'.")
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
    if end_idx == -1:
        raise ValueError(f"{path.name}: unclosed YAML frontmatter.")
    raw_fm = "\n".join(lines[1:end_idx])
    parsed_fm = yaml.safe_load(raw_fm) or {}
    frontmatter = validate_okf_frontmatter(parsed_fm)
    body = "\n".join(lines[end_idx + 1 :]).strip()
    return {
        "path": path.name,
        "frontmatter": frontmatter,
        "body": body,
        "char_count": len(body) + len(raw_fm),
    }


def check_catalog_yaml_readonly(bundle_dir: Path) -> dict[str, Any]:
    """Read tool-managed `catalog.yaml` without mutating it (`@google-cloud/kcmd` owns writes)."""
    cat_path = Path(bundle_dir) / TOOL_MANAGED_MANIFEST
    if not cat_path.is_file():
        return {"present": False, "tool_managed": True, "data": {}}
    data = yaml.safe_load(cat_path.read_text(encoding="utf-8")) or {}
    return {
        "present": True,
        "tool_managed": True,
        "path": str(cat_path.name),
        "data": dict(data) if isinstance(data, Mapping) else {},
    }


def _priority_key(rel_posix: str) -> tuple[int, str]:
    """Order progressive-disclosure hops: agents -> assets -> concepts -> query-templates -> learnings."""
    if rel_posix.startswith("agents"):
        return (0, rel_posix)
    if rel_posix.startswith("assets/"):
        return (1, rel_posix)
    if rel_posix.startswith("documents/concepts/"):
        return (2, rel_posix)
    if rel_posix.startswith("query-templates/") or "query" in rel_posix:
        return (3, rel_posix)
    return (4, rel_posix)


def load_okf_bundle(
    bundle_dir: Path,
    *,
    context_budget: int | None = None,
) -> dict[str, Any]:
    """Load and validate an OKF v0.2 Context Set bundle with optional soft character budget."""
    root = Path(bundle_dir)
    if not root.is_dir():
        raise ValueError(f"OKF bundle directory does not exist: {root}")
    if context_budget is not None:
        if isinstance(context_budget, bool) or not isinstance(context_budget, int) or context_budget <= 0:
            raise ValueError(f"`context_budget` must be a positive integer, got {context_budget!r}.")

    catalog_info = check_catalog_yaml_readonly(root)
    md_files = sorted(
        (p for p in root.rglob("*.md") if p.is_file()),
        key=lambda p: _priority_key(p.relative_to(root).as_posix()),
    )
    if not md_files:
        raise ValueError(f"No OKF v0.2 Markdown documents found in {root}")

    selected: list[dict[str, Any]] = []
    skipped: list[str] = []
    used_chars = 0

    for md_path in md_files:
        rel = md_path.relative_to(root).as_posix()
        doc = parse_okf_markdown(md_path)
        doc["relative_path"] = rel
        size = int(doc["char_count"])
        if context_budget is None:
            selected.append(doc)
            used_chars += size
            continue
        if not selected:
            # Always include the highest-priority document, truncating body if larger than budget.
            if size > context_budget:
                trimmed = doc["body"][: max(64, context_budget - 120)]
                doc = {**doc, "body": trimmed + "\n... [truncated to context_budget]", "truncated": True}
                size = min(size, context_budget)
            selected.append(doc)
            used_chars += size
        elif used_chars + size <= context_budget:
            selected.append(doc)
            used_chars += size
        else:
            skipped.append(rel)

    return {
        "okf_version": OKF_SPEC_VERSION,
        "bundle_name": root.name,
        "catalog_manifest": catalog_info,
        "documents": selected,
        "skipped_by_budget": skipped,
        "total_chars": used_chars,
        "context_budget": context_budget,
    }
