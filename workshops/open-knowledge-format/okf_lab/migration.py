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
"""Lossless bidirectional OKF v0.2 <-> v0.3 migrator supporting legacy bundles and Context Sets."""

from __future__ import annotations

import os
import posixpath
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml
from okf_lab.parser import (
    MAX_FILE_BYTES,
    MAX_FRONTMATTER_BYTES,
    OkfDocument,
    OkfParseError,
    YAML12SafeLoader,
    dump_okf_document,
    normalize_frontmatter,
    parse_okf_file,
    parse_rfc3339,
)
from okf_lab.paths import PathSecurityError, ensure_within_bundle, is_hidden_path, resolve_okf_link
from okf_lab.trust import partition_verifications

_DEFAULT_MIGRATION_TS = "2026-01-01T00:00:00Z"

_KNOWN_V03_KEYS: frozenset[str] = frozenset(
    {
        "okf_version",
        "type",
        "title",
        "description",
        "license",
        "tags",
        "status",
        "stale_after",
        "superseded_by",
        "generated",
        "sources",
        "verified",
        "resource",
        "runtime",
        "parameters",
        "computation",
        "executor",
        "attester",
        "semantic_model",
        "semantic_model_version",
        "metric",
        "dimensions",
        "default_time_dimension",
    }
)

_MD_LINK_CAPTURE_RE: re.Pattern[str] = re.compile(r"(!?\[[^\]]*\])\(([^)\n]+)\)")
_EXTERNAL_PREFIXES: tuple[str, ...] = (
    "https://",
    "http://",
    "mailto:",
    "#",
    "javascript:",
    "data:",
    "vbscript:",
    "file:",
    "//",
)


@dataclass(frozen=True)
class MigrationReport:
    """Summary emitted by `migrate_v02_to_v03` and `export_v03_to_v02_context_set`."""

    source_version: str
    target_version: str
    source_layout: Literal["legacy_v02", "context_set_v02", "okf_v03"]
    files_processed: int
    links_rewritten: int
    trust_downgrades: tuple[str, ...]
    preserved_extension_keys: tuple[str, ...]
    dry_run: bool
    written_files: tuple[str, ...]


def _ensure_target_outside_source(src_root: Path, dst_root: Path) -> None:
    """Reject `target_dir` equal to or nested inside `source_dir` so source stays strictly read-only."""
    src_real = os.path.realpath(src_root)
    dst_real = os.path.realpath(dst_root)
    try:
        common = os.path.commonpath([src_real, dst_real])
    except ValueError:
        return
    if common == src_real:
        raise PathSecurityError(
            f"`target_dir` ({dst_root}) must not equal or be nested inside `source_dir` ({src_root})."
        )


def _safe_load_yaml_file(bundle_root: Path, path: Path) -> Any:
    if not path.exists() and not path.is_symlink():
        return None
    safe_path = ensure_within_bundle(bundle_root, path)
    if not safe_path.is_file():
        return None
    file_size = safe_path.stat().st_size
    if file_size > MAX_FRONTMATTER_BYTES:
        raise OkfParseError(
            f"Control YAML file {safe_path.name!r} ({file_size} bytes) exceeds {MAX_FRONTMATTER_BYTES} bytes.",
            code="FILE_TOO_LARGE",
        )
    raw_bytes = safe_path.read_bytes()
    if len(raw_bytes) > MAX_FRONTMATTER_BYTES:
        raise OkfParseError(
            f"Control YAML file {safe_path.name!r} ({len(raw_bytes)} bytes) exceeds {MAX_FRONTMATTER_BYTES} bytes.",
            code="FILE_TOO_LARGE",
        )
    raw = raw_bytes.decode("utf-8")
    if not raw.strip():
        return None
    return yaml.load(raw, Loader=YAML12SafeLoader)  # noqa: S506


def _iter_non_hidden_files(bundle_dir: Path) -> list[Path]:
    files: list[Path] = []
    for root, dirs, filenames in os.walk(bundle_dir):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        root_path = Path(root)
        for fname in sorted(filenames):
            if fname.startswith("."):
                continue
            full = root_path / fname
            if is_hidden_path(full.relative_to(bundle_dir)):
                continue
            files.append(full)
    return files


def _extract_v02_bool_verified(raw_verified: Any) -> tuple[bool, bool]:
    """Detect v0.2 boolean `verified` before or after `normalize_frontmatter` list-wrapping."""
    if isinstance(raw_verified, bool):
        return True, raw_verified
    if isinstance(raw_verified, list) and len(raw_verified) == 1 and isinstance(raw_verified[0], bool):
        return True, raw_verified[0]
    return False, False


def detect_bundle_layout(
    bundle_dir: Path,
) -> Literal["legacy_v02", "context_set_v02", "okf_v03"]:
    """Detect whether `bundle_dir` is a Context Set v0.2, legacy v0.2, or OKF v0.3 bundle."""
    root = Path(bundle_dir).resolve()
    if (root / "catalog.yaml").is_file() or (root / "_links.yaml").is_file():
        return "context_set_v02"

    root_index = root / "index.md"
    if root_index.is_file():
        try:
            idx_doc = parse_okf_file(root, root_index)
            ver = str(idx_doc.frontmatter.get("okf_version", "")).strip()
            if ver.startswith("0.2"):
                return "legacy_v02"
            if ver.startswith("0.3"):
                return "okf_v03"
        except (OkfParseError, PathSecurityError):
            pass

    for path in _iter_non_hidden_files(root):
        if path.suffix.lower() != ".md":
            continue
        try:
            doc = parse_okf_file(root, path)
        except (OkfParseError, PathSecurityError):
            continue
        fm = doc.frontmatter
        is_v02_ver, _ = _extract_v02_bool_verified(fm.get("verified"))
        if "provenance" in fm or is_v02_ver:
            return "legacy_v02"
        if str(fm.get("okf_version", "")).strip().startswith("0.2"):
            return "legacy_v02"

    return "okf_v03"


def _compute_file_relative_path(from_rel_posix: str, to_rel_posix: str) -> str:
    from_dir = posixpath.dirname(from_rel_posix) or "."
    rel = posixpath.relpath(to_rel_posix, start=from_dir)
    return rel


def _rewrite_body_links_to_file_relative(
    body: str,
    source_rel_posix: str,
    known_bundle_paths: set[str],
) -> tuple[str, int]:
    """Rewrite bundle-root v0.2 links in Markdown body to v0.3 file-relative paths."""
    rewritten = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal rewritten
        label = match.group(1)
        raw_dest = match.group(2).strip()
        lower = raw_dest.lower()
        if not raw_dest or lower.startswith(_EXTERNAL_PREFIXES):
            return match.group(0)

        target_part, sep, suffix = raw_dest.partition("#")
        fragment = f"{sep}{suffix}" if sep else ""
        cleaned_target = target_part.lstrip("/")

        # Check if target resolves relative to the source file already.
        from_dir = posixpath.dirname(source_rel_posix)
        rel_candidate = posixpath.normpath(
            posixpath.join(from_dir, target_part) if from_dir else target_part
        )
        if not target_part.startswith("/") and rel_candidate in known_bundle_paths:
            return match.group(0)

        # Otherwise check if target is a bundle-root path and rewrite to file-relative.
        root_norm = posixpath.normpath(cleaned_target)
        if root_norm in known_bundle_paths:
            new_rel = _compute_file_relative_path(source_rel_posix, root_norm)
            if new_rel != target_part:
                rewritten += 1
                return f"{label}({new_rel}{fragment})"
        return match.group(0)

    updated = _MD_LINK_CAPTURE_RE.sub(_replace, body)
    return updated, rewritten


def _coerce_rfc3339_str(value: Any, default: str = _DEFAULT_MIGRATION_TS) -> str:
    if isinstance(value, str) and value.strip():
        candidate = value.strip()
        try:
            parse_rfc3339(candidate)
            return candidate
        except OkfParseError:
            pass
    return default


def _normalize_actor_for_team(raw_attestation: Any) -> str:
    if isinstance(raw_attestation, str) and raw_attestation.strip():
        cleaned = raw_attestation.strip()
        if cleaned.startswith(("human:", "team:", "process:")) or "/" in cleaned:
            return cleaned
        slug = re.sub(r"[^A-Za-z0-9._@+-]+", "-", cleaned).strip("-") or "v02-migrated"
        return f"team:{slug}"
    return "team:v02-migrated"


def _upgrade_v02_frontmatter(
    raw_fm: Mapping[str, Any],
    *,
    rel_posix: str,
    known_bundle_paths: set[str],
    default_type: str | None = None,
) -> tuple[dict[str, Any], int, list[str], list[str]]:
    """Upgrade a single v0.2 frontmatter mapping into compliant OKF v0.3 frontmatter."""
    fm = dict(raw_fm)
    links_rewritten = 0
    preserved_keys: list[str] = []
    downgrades: list[str] = []

    if default_type and not fm.get("type"):
        fm["type"] = default_type

    # 1. Upgrade `provenance` -> `generated` + `sources`
    provenance = fm.pop("provenance", None)
    if provenance is not None:
        if isinstance(provenance, Mapping):
            gen_by = (
                str(
                    provenance.get("by")
                    or provenance.get("producer")
                    or provenance.get("author")
                    or "okf-v02-migrator/0.3"
                ).strip()
            )
            if not gen_by.startswith(("human:", "team:", "process:")) and "/" not in gen_by:
                gen_by = f"{re.sub(r'[^a-z0-9._-]+', '-', gen_by.lower()).strip('-') or 'migrator'}/0.2"
            gen_at = _coerce_rfc3339_str(
                provenance.get("at") or provenance.get("generated_at") or provenance.get("date")
            )
            fm.setdefault("generated", {"by": gen_by, "at": gen_at})

            src_list: list[dict[str, Any]] = list(fm.get("sources") or []) if isinstance(fm.get("sources"), list) else []
            prov_sources = provenance.get("sources")
            if isinstance(prov_sources, list):
                for item in prov_sources:
                    if isinstance(item, Mapping) and item.get("resource"):
                        src_list.append(dict(item))
                    elif isinstance(item, str) and item.strip():
                        src_list.append({"resource": item.strip()})
            elif isinstance(provenance.get("source"), str) and provenance["source"].strip():
                src_list.append({"resource": provenance["source"].strip()})
            elif isinstance(provenance.get("resource"), str) and provenance["resource"].strip():
                src_list.append({"resource": provenance["resource"].strip()})
            if src_list:
                fm["sources"] = src_list
            fm["x-okf-v02-provenance"] = dict(provenance)
        elif isinstance(provenance, str) and provenance.strip():
            fm.setdefault("generated", {"by": "okf-v02-migrator/0.3", "at": _DEFAULT_MIGRATION_TS})
            fm.setdefault("sources", [{"resource": provenance.strip()}])
            fm["x-okf-v02-provenance"] = provenance.strip()

    if "generated" not in fm and fm.get("type"):
        fm["generated"] = {"by": "okf-v02-migrator/0.3", "at": _DEFAULT_MIGRATION_TS}

    # Normalize any bare string items in `sources` to `{resource: ...}` mappings
    if isinstance(fm.get("sources"), list):
        upgraded_sources: list[dict[str, Any]] = []
        for item in fm["sources"]:
            if isinstance(item, Mapping) and item.get("resource"):
                upgraded_sources.append(dict(item))
            elif isinstance(item, str) and item.strip():
                upgraded_sources.append({"resource": item.strip()})
        if upgraded_sources:
            fm["sources"] = upgraded_sources
        else:
            fm.pop("sources", None)

    # 2. Upgrade boolean `verified: true` (or `[True]` after parser normalization) + optional `attestation`
    raw_verified = fm.get("verified")
    raw_attestation = fm.pop("attestation", None)
    raw_verified_at = fm.pop("verified_at", None)
    is_bool_ver, bool_val = _extract_v02_bool_verified(raw_verified)
    if is_bool_ver:
        if bool_val:
            actor = _normalize_actor_for_team(raw_attestation)
            gen_at_fallback = (
                fm["generated"].get("at", _DEFAULT_MIGRATION_TS)
                if isinstance(fm.get("generated"), Mapping)
                else _DEFAULT_MIGRATION_TS
            )
            ver_at = _coerce_rfc3339_str(raw_verified_at, default=str(gen_at_fallback))
            fm["verified"] = [{"by": actor, "at": ver_at}]
        else:
            fm.pop("verified", None)

    # 3. Rewrite bundle-root `related_paths` (used by legacy_v02_bundle) to file-relative paths
    related_paths = fm.get("related_paths")
    if isinstance(related_paths, list):
        rewritten_list: list[str] = []
        for item in related_paths:
            if not isinstance(item, str) or not item.strip():
                continue
            cleaned = item.strip().lstrip("/")
            norm = posixpath.normpath(cleaned)
            if norm in known_bundle_paths:
                new_rel = _compute_file_relative_path(rel_posix, norm)
                if new_rel != item.strip():
                    links_rewritten += 1
                rewritten_list.append(new_rel)
            else:
                rewritten_list.append(item.strip())
        if rewritten_list:
            fm["x-okf-related-paths"] = rewritten_list
        fm.pop("related_paths", None)

    fm["x-okf-migrated-from"] = "0.2"
    normalized = normalize_frontmatter(fm)

    # Track preserved extension/unknown keys
    for key in sorted(normalized.keys()):
        if key.startswith("x-") or key not in _KNOWN_V03_KEYS:
            preserved_keys.append(key)

    # Check if verification recency downgraded any historical verification (`I204`)
    _, historical = partition_verifications(normalized)
    if historical:
        concept_id = rel_posix[:-3] if rel_posix.endswith(".md") else rel_posix
        downgrades.append(concept_id)

    return normalized, links_rewritten, preserved_keys, downgrades


def _parse_context_set_links(links_raw: Any) -> list[dict[str, str]]:
    """Extract normalized `(source, target, relation)` edges from a v0.2 `_links.yaml` file."""
    if links_raw is None:
        return []
    raw_items: list[Any]
    if isinstance(links_raw, list):
        raw_items = links_raw
    elif isinstance(links_raw, Mapping):
        candidate = links_raw.get("links") or links_raw.get("edges") or []
        raw_items = candidate if isinstance(candidate, list) else []
    else:
        return []

    edges: list[dict[str, str]] = []
    for item in raw_items:
        if not isinstance(item, Mapping):
            continue
        src = str(item.get("source") or item.get("from") or "").strip().lstrip("/")
        tgt = str(item.get("target") or item.get("to") or "").strip().lstrip("/")
        rel = str(item.get("type") or item.get("relation") or "related").strip()
        if src and tgt:
            edges.append({"source": src, "target": tgt, "relation": rel})
    return edges


def _default_type_for_context_set_path(rel_posix: str) -> str | None:
    if rel_posix.startswith("assets/"):
        return "Data Asset"
    if rel_posix.startswith("documents/concepts/"):
        return "Concept"
    if rel_posix.startswith("learnings/"):
        return "Learning"
    if rel_posix == "agents.md":
        return "Agent Guide"
    return "Concept"


def migrate_v02_to_v03(
    source_dir: Path,
    target_dir: Path,
    *,
    dry_run: bool = True,
) -> MigrationReport:
    """Losslessly upgrade a v0.2 legacy bundle or Context Set to OKF v0.3 without mutating `source_dir`."""
    src_root = Path(source_dir).resolve()
    dst_root = Path(target_dir).resolve()
    if not src_root.is_dir():
        raise ValueError(f"Source bundle directory does not exist: {src_root}")
    if not dry_run:
        _ensure_target_outside_source(src_root, dst_root)

    layout = detect_bundle_layout(src_root)
    all_src_files = _iter_non_hidden_files(src_root)
    known_bundle_paths = {f.relative_to(src_root).as_posix() for f in all_src_files}

    # Strictly read-only inspection of `catalog.yaml` and `_links.yaml` if present.
    catalog_meta = _safe_load_yaml_file(src_root, src_root / "catalog.yaml")
    catalog_dict = dict(catalog_meta) if isinstance(catalog_meta, Mapping) else {}
    links_raw = _safe_load_yaml_file(src_root, src_root / "_links.yaml")
    context_edges = _parse_context_set_links(links_raw)

    edges_by_source: dict[str, list[dict[str, str]]] = {}
    for edge in context_edges:
        edges_by_source.setdefault(edge["source"], []).append(edge)

    planned_outputs: dict[str, str | bytes] = {}
    files_processed = 0
    total_links_rewritten = 0
    all_downgrades: list[str] = []
    all_preserved_keys: set[str] = set()
    subdirs_with_docs: set[str] = set()
    concept_summaries: list[tuple[str, str]] = []

    for file_path in all_src_files:
        rel_posix = file_path.relative_to(src_root).as_posix()

        # Tool-managed v0.2 control files are absorbed into v0.3 metadata, never mutated in source.
        if rel_posix in {"catalog.yaml", "_links.yaml"}:
            continue

        if file_path.suffix.lower() != ".md":
            safe_asset = ensure_within_bundle(src_root, file_path)
            asset_size = safe_asset.stat().st_size
            if asset_size > MAX_FILE_BYTES:
                raise OkfParseError(
                    f"Asset {rel_posix!r} ({asset_size} bytes) exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES}).",
                    code="FILE_TOO_LARGE",
                )
            asset_bytes = safe_asset.read_bytes()
            if len(asset_bytes) > MAX_FILE_BYTES:
                raise OkfParseError(
                    f"Asset {rel_posix!r} ({len(asset_bytes)} bytes) exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES}).",
                    code="FILE_TOO_LARGE",
                )
            planned_outputs[rel_posix] = asset_bytes
            files_processed += 1
            continue

        doc = parse_okf_file(src_root, file_path)
        files_processed += 1
        parent_dir = posixpath.dirname(rel_posix)
        if parent_dir:
            subdirs_with_docs.add(parent_dir)

        # Reserved root index.md
        if rel_posix == "index.md":
            new_fm = dict(doc.frontmatter)
            new_fm["okf_version"] = "0.3"
            new_fm["x-okf-migrated-from"] = "0.2"
            if catalog_dict:
                if catalog_dict.get("id"):
                    new_fm["x-kc-context-set-id"] = str(catalog_dict["id"])
                if catalog_dict.get("managed_by"):
                    new_fm["x-kc-managed-by"] = str(catalog_dict["managed_by"])
            new_body, rewrites = _rewrite_body_links_to_file_relative(
                doc.body, rel_posix, known_bundle_paths
            )
            total_links_rewritten += rewrites
            for k in new_fm:
                if k.startswith("x-") or k not in _KNOWN_V03_KEYS:
                    all_preserved_keys.add(k)
            planned_outputs[rel_posix] = dump_okf_document(new_fm, new_body)
            continue

        # Subdirectory index.md MUST stay frontmatter-free in OKF v0.3
        if Path(rel_posix).name == "index.md":
            new_body, rewrites = _rewrite_body_links_to_file_relative(
                doc.body, rel_posix, known_bundle_paths
            )
            total_links_rewritten += rewrites
            planned_outputs[rel_posix] = new_body.lstrip("\n")
            continue

        # Reserved log.md stays frontmatter-free
        if Path(rel_posix).name == "log.md":
            new_body, rewrites = _rewrite_body_links_to_file_relative(
                doc.body, rel_posix, known_bundle_paths
            )
            total_links_rewritten += rewrites
            planned_outputs[rel_posix] = new_body.lstrip("\n")
            continue

        default_type = (
            _default_type_for_context_set_path(rel_posix) if layout == "context_set_v02" else None
        )
        new_fm, fm_rewrites, preserved, downgrades = _upgrade_v02_frontmatter(
            doc.frontmatter,
            rel_posix=rel_posix,
            known_bundle_paths=known_bundle_paths,
            default_type=default_type,
        )
        total_links_rewritten += fm_rewrites
        all_preserved_keys.update(preserved)
        all_downgrades.extend(downgrades)

        new_body, body_rewrites = _rewrite_body_links_to_file_relative(
            doc.body, rel_posix, known_bundle_paths
        )
        total_links_rewritten += body_rewrites

        # Materialize `_links.yaml` edges into `x-kc-links` + file-relative Markdown cross-links
        doc_edges = edges_by_source.get(rel_posix, [])
        if doc_edges:
            rel_edge_records: list[dict[str, str]] = []
            link_lines: list[str] = []
            for edge in doc_edges:
                target_posix = edge["target"]
                if target_posix in known_bundle_paths:
                    rel_href = _compute_file_relative_path(rel_posix, target_posix)
                    total_links_rewritten += 1
                else:
                    # Validate unmatched targets strictly against schemes, hidden segments, and traversal.
                    resolved_edge = resolve_okf_link(src_root, doc.path, target_posix)
                    rel_target = Path(os.path.relpath(resolved_edge, os.path.realpath(src_root))).as_posix()
                    rel_href = _compute_file_relative_path(rel_posix, rel_target)
                rel_edge_records.append(
                    {"target": rel_href, "relation": edge["relation"]}
                )
                link_lines.append(f"- ({edge['relation']}) [{Path(target_posix).stem}]({rel_href})")
            new_fm["x-kc-links"] = rel_edge_records
            all_preserved_keys.add("x-kc-links")
            if link_lines and "## Related Context Links" not in new_body:
                new_body = (
                    new_body.rstrip()
                    + "\n\n## Related Context Links\n\n"
                    + "\n".join(link_lines)
                    + "\n"
                )

        if new_fm.get("type"):
            title = str(new_fm.get("title") or Path(rel_posix).stem)
            concept_summaries.append((rel_posix, title))
        planned_outputs[rel_posix] = dump_okf_document(new_fm, new_body)

    # Synthesize root `index.md` for Context Set bundles (which start without `index.md`).
    if "index.md" not in planned_outputs:
        root_fm: dict[str, Any] = {
            "okf_version": "0.3",
            "title": str(
                catalog_dict.get("title")
                or catalog_dict.get("id")
                or src_root.name.replace("_", " ").title()
            ),
            "description": str(
                catalog_dict.get("description")
                or f"Migrated OKF v0.3 bundle from {src_root.name}."
            ),
            "x-okf-migrated-from": "0.2",
        }
        if catalog_dict.get("id"):
            root_fm["x-kc-context-set-id"] = str(catalog_dict["id"])
            all_preserved_keys.add("x-kc-context-set-id")
        if catalog_dict.get("managed_by"):
            root_fm["x-kc-managed-by"] = str(catalog_dict["managed_by"])
            all_preserved_keys.add("x-kc-managed-by")
        all_preserved_keys.add("x-okf-migrated-from")

        lines = [f"# {root_fm['title']}", "", "## Migrated Concepts", ""]
        for rel_posix, title in sorted(concept_summaries):
            lines.append(f"- [{title}]({rel_posix})")
        lines.append("")
        planned_outputs["index.md"] = dump_okf_document(root_fm, "\n".join(lines))

    # Synthesize frontmatter-free subdirectory index.md where missing
    for subdir in sorted(subdirs_with_docs):
        idx_rel = f"{subdir}/index.md"
        if idx_rel not in planned_outputs:
            sub_items = [
                (rel, title)
                for rel, title in sorted(concept_summaries)
                if posixpath.dirname(rel) == subdir
            ]
            sub_lines = [f"# {subdir.split('/')[-1].replace('-', ' ').title()}", ""]
            for rel, title in sub_items:
                sub_lines.append(f"- [{title}]({Path(rel).name})")
            sub_lines.append("")
            planned_outputs[idx_rel] = "\n".join(sub_lines)

    written_files: list[str] = []
    if not dry_run:
        dst_root.mkdir(parents=True, exist_ok=True)
        for rel_posix, content in sorted(planned_outputs.items()):
            dest = ensure_within_bundle(dst_root, dst_root / rel_posix)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                dest.write_bytes(content)
            else:
                dest.write_text(content, encoding="utf-8")
            written_files.append(rel_posix)

    return MigrationReport(
        source_version="0.2" if layout != "okf_v03" else "0.3",
        target_version="0.3",
        source_layout=layout,
        files_processed=files_processed,
        links_rewritten=total_links_rewritten,
        trust_downgrades=tuple(sorted(set(all_downgrades))),
        preserved_extension_keys=tuple(sorted(all_preserved_keys)),
        dry_run=dry_run,
        written_files=tuple(written_files),
    )


def _classify_v02_context_set_dest(doc: OkfDocument) -> str:
    doc_type = str(doc.frontmatter.get("type", "")).lower()
    fname = Path(doc.rel_path).name
    if any(tok in doc_type for tok in ("table", "dataset", "asset")) or doc.rel_path.startswith(
        ("tables/", "datasets/", "assets/")
    ):
        return f"assets/{fname}"
    return f"documents/concepts/{fname}"


def export_v03_to_v02_context_set(
    source_dir: Path,
    target_dir: Path,
    *,
    dry_run: bool = True,
) -> MigrationReport:
    """Project an OKF v0.3 bundle into OKF v0.2 Context Set layout without forging `catalog.yaml`."""
    src_root = Path(source_dir).resolve()
    dst_root = Path(target_dir).resolve()
    if not src_root.is_dir():
        raise ValueError(f"Source bundle directory does not exist: {src_root}")
    if not dry_run:
        _ensure_target_outside_source(src_root, dst_root)

    layout = detect_bundle_layout(src_root)
    concepts: list[OkfDocument] = []
    for path in _iter_non_hidden_files(src_root):
        if path.suffix.lower() != ".md":
            continue
        try:
            doc = parse_okf_file(src_root, path)
        except (OkfParseError, PathSecurityError):
            continue
        if doc.kind == "concept":
            concepts.append(doc)

    # Map source rel_path -> exported v0.2 context-set rel_path
    dest_map: dict[str, str] = {}
    used_dests: set[str] = set()
    for doc in sorted(concepts, key=lambda d: d.rel_path):
        candidate = _classify_v02_context_set_dest(doc)
        if candidate in used_dests:
            stem = doc.concept_id.replace("/", "__")
            folder = posixpath.dirname(candidate)
            candidate = f"{folder}/{stem}.md"
        used_dests.add(candidate)
        dest_map[doc.rel_path] = candidate

    planned_outputs: dict[str, str] = {}
    edges: list[dict[str, str]] = []
    links_rewritten = 0
    preserved_keys: set[str] = set()
    agent_lines: list[str] = [
        "# Context Set Agent Guide",
        "",
        "Generated from OKF v0.3 source bundle (tool-managed `catalog.yaml` is intentionally omitted until `kcmd init`/`push`).",
        "",
        "## Included Assets & Concepts",
        "",
    ]

    for doc in sorted(concepts, key=lambda d: d.rel_path):
        dest_rel = dest_map[doc.rel_path]
        fm = dict(doc.frontmatter)
        v02_fm: dict[str, Any] = {}
        for k, v in fm.items():
            if k == "generated":
                v02_fm["provenance"] = dict(v) if isinstance(v, Mapping) else v
            elif k == "verified":
                current, _ = partition_verifications(fm)
                v02_fm["verified"] = bool(current)
                if current:
                    v02_fm["attestation"] = str(current[0].get("by", ""))
                    v02_fm["x-okf-v03-verified"] = v
                    preserved_keys.add("x-okf-v03-verified")
            else:
                v02_fm[k] = v
                if k.startswith("x-") or k not in _KNOWN_V03_KEYS:
                    preserved_keys.add(k)
        v02_fm["x-okf-exported-from"] = "0.3"
        preserved_keys.add("x-okf-exported-from")

        # Extract inter-concept links into `_links.yaml` and rewrite body links
        def _extract_and_rewrite(match: re.Match[str], _src_doc: OkfDocument = doc, _dest: str = dest_rel) -> str:
            nonlocal links_rewritten
            label = match.group(1)
            raw_target = match.group(2).strip()
            lower = raw_target.lower()
            if not raw_target or lower.startswith(_EXTERNAL_PREFIXES):
                return match.group(0)
            target_path, sep, frag = raw_target.partition("#")
            frag_suffix = f"{sep}{frag}" if sep else ""
            src_dir_rel = posixpath.dirname(_src_doc.rel_path)
            resolved_src_rel = posixpath.normpath(
                target_path.lstrip("/")
                if target_path.startswith("/")
                else posixpath.join(src_dir_rel, target_path)
            )
            if resolved_src_rel in dest_map:
                mapped_target = dest_map[resolved_src_rel]
                edges.append({"source": _dest, "target": mapped_target, "relation": "references"})
                new_rel = _compute_file_relative_path(_dest, mapped_target)
                if new_rel != target_path:
                    links_rewritten += 1
                return f"{label}({new_rel}{frag_suffix})"
            return match.group(0)

        new_body = _MD_LINK_CAPTURE_RE.sub(_extract_and_rewrite, doc.body)
        planned_outputs[dest_rel] = dump_okf_document(v02_fm, new_body)
        title = str(fm.get("title") or Path(doc.rel_path).stem)
        agent_lines.append(f"- [{title}]({dest_rel}) (`{fm.get('type', 'Concept')}`)")

    agent_lines.append("")
    planned_outputs["agents.md"] = "\n".join(agent_lines)

    # Deduplicate edges deterministically
    unique_edges = [
        dict(t)
        for t in sorted({(e["source"], e["target"], e["relation"]) for e in edges})
        for t in ({"source": t[0], "target": t[1], "relation": t[2]},)
    ]
    links_doc = {"okf_version": "0.2", "links": unique_edges}
    planned_outputs["_links.yaml"] = yaml.safe_dump(links_doc, sort_keys=False)

    written_files: list[str] = []
    if not dry_run:
        (dst_root / "assets").mkdir(parents=True, exist_ok=True)
        (dst_root / "documents" / "concepts").mkdir(parents=True, exist_ok=True)
        for rel_posix, content in sorted(planned_outputs.items()):
            dest = ensure_within_bundle(dst_root, dst_root / rel_posix)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")
            written_files.append(rel_posix)

    return MigrationReport(
        source_version="0.3",
        target_version="0.2",
        source_layout=layout,
        files_processed=len(concepts),
        links_rewritten=links_rewritten,
        trust_downgrades=(),
        preserved_extension_keys=tuple(sorted(preserved_keys)),
        dry_run=dry_run,
        written_files=tuple(written_files),
    )
