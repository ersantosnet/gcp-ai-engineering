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
"""OKF v0.3 Authoring & Enrichment ADK 2.15 agent (`dry_run=True` default, host-confined roots, non-shrinkage, zero fabricated `verified`)."""

from __future__ import annotations

import difflib
import functools
import os
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from okf_lab.config import (
    DEFAULT_GEMINI_LITE_MODEL,
    DEFAULT_GEMINI_MODEL,
    WORKSHOP_ROOT,
    load_config,
)
from okf_lab.parser import (
    OkfDocument,
    OkfParseError,
    dump_okf_document,
    normalize_frontmatter,
    parse_okf_file,
    parse_okf_text,
    parse_rfc3339,
)
from okf_lab.paths import (
    PathSecurityError,
    classify_bundle_file,
    concept_id_to_path,
    ensure_within_bundle,
    is_hidden_path,
)
from okf_lab.scanner import regenerate_indexes
from okf_lab.trust import should_bump_generated_at

SUMMARY_MODEL: str = DEFAULT_GEMINI_LITE_MODEL
_DEFAULT_BUNDLE_SUBPATH: tuple[str, ...] = ("data", "bundles", "acme_retail_v03")
DEFAULT_ALLOWED_BUNDLE_ROOTS: tuple[Path, ...] = (
    WORKSHOP_ROOT / "data" / "bundles",
    WORKSHOP_ROOT / "data" / "ossie_model_sample",
)
_RESERVED_CONCEPT_FILENAMES: frozenset[str] = frozenset({"index.md", "log.md"})
_SCHEMA_HEADING_RE: re.Pattern[str] = re.compile(r"(?im)^#{1,3}\s+Schema\b")
_COMPUTATION_HEADING_RE: re.Pattern[str] = re.compile(r"(?im)^#{1,3}\s+Computation\b")


def _enricher_tool[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """Preserve wrapped function signature and ADK FunctionTool schema metadata."""

    @functools.wraps(fn)
    def _wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        return fn(*args, **kwargs)

    return _wrapped


def _effective_allowed_roots(allowed_roots: Sequence[Path] | None = None) -> tuple[Path, ...]:
    """Return host-configured allowed bundle base directories (never controllable by LLM args)."""
    if allowed_roots is not None:
        return tuple(Path(r).expanduser().resolve() for r in allowed_roots)
    roots: list[Path] = list(DEFAULT_ALLOWED_BUNDLE_ROOTS)
    env_extra = os.environ.get("OKF_ALLOWED_BUNDLE_ROOTS", "").strip()
    if env_extra:
        for raw in env_extra.split(os.pathsep):
            entry = raw.strip()
            if not entry or "\x00" in entry:
                continue
            cand = Path(entry).expanduser()
            if cand.is_absolute():
                resolved = cand.resolve()
                if resolved != Path(resolved.anchor):
                    roots.append(resolved)
    return tuple(roots)


def _resolve_bundle_root(
    bundle_path: str = "",
    *,
    allowed_roots: Sequence[Path] | None = None,
) -> Path:
    """Resolve and strictly confine the target OKF bundle path within host-configured base roots."""
    bases = _effective_allowed_roots(allowed_roots)
    if not bases:
        raise PathSecurityError("No allowed OKF bundle base roots are configured.")

    cleaned = str(bundle_path or "").strip()
    if "\x00" in cleaned:
        raise PathSecurityError("NUL byte is forbidden in `bundle_path`.")

    candidate = (
        Path(cleaned).expanduser()
        if cleaned
        else WORKSHOP_ROOT.joinpath(*_DEFAULT_BUNDLE_SUBPATH)
    )
    cand_real = os.path.realpath(candidate)

    for base in bases:
        base_real = os.path.realpath(base)
        try:
            common = os.path.commonpath([base_real, cand_real])
        except ValueError:
            continue
        if common == base_real:
            rel_path = Path(os.path.relpath(cand_real, base_real))
            if is_hidden_path(rel_path):
                raise PathSecurityError(
                    f"Hidden dot-prefixed segments are forbidden in bundle path: {bundle_path!r}"
                )
            return Path(cand_real)

    raise PathSecurityError(
        f"Bundle path {bundle_path!r} is outside host-configured allowed OKF bundle roots."
    )


def _extract_source_resources(frontmatter: Mapping[str, Any]) -> list[str]:
    raw_sources = frontmatter.get("sources")
    if not raw_sources:
        return []
    items = raw_sources if isinstance(raw_sources, list) else [raw_sources]
    resources: list[str] = []
    for item in items:
        if isinstance(item, Mapping):
            res = str(item.get("resource") or "").strip()
            if res:
                resources.append(res)
    return resources


def _validate_timestamps(frontmatter: Mapping[str, Any], violations: list[str]) -> None:
    if frontmatter.get("stale_after") is not None:
        try:
            parse_rfc3339(frontmatter["stale_after"])
        except OkfParseError as exc:
            violations.append(f"Invalid RFC 3339 `stale_after`: {exc}")

    generated = frontmatter.get("generated")
    if isinstance(generated, Mapping) and generated.get("at") is not None:
        try:
            parse_rfc3339(generated["at"])
        except OkfParseError as exc:
            violations.append(f"Invalid RFC 3339 `generated.at`: {exc}")

    raw_sources = frontmatter.get("sources")
    if isinstance(raw_sources, list):
        for idx, src in enumerate(raw_sources):
            if isinstance(src, Mapping) and src.get("last_modified") is not None:
                try:
                    parse_rfc3339(src["last_modified"])
                except OkfParseError as exc:
                    violations.append(f"Invalid RFC 3339 `sources[{idx}].last_modified`: {exc}")


def _plan_enrichment_write_impl(
    concept_id: str,
    proposed_frontmatter: dict[str, Any],
    proposed_body: str,
    *,
    bundle_path: str = "",
    dry_run: bool = True,
    allowed_roots: Sequence[Path] | None = None,
    allow_disk_writes: bool = False,
) -> dict[str, Any]:
    """Core host-confined enrichment planner enforcing non-shrinkage, anti-fabrication, and reserved-file guards."""
    violations: list[str] = []

    if not isinstance(proposed_frontmatter, Mapping):
        return {
            "allowed": False,
            "written": False,
            "dry_run": bool(dry_run),
            "concept_id": concept_id,
            "violations": ["`proposed_frontmatter` must be a mapping."],
            "unified_diff": "",
        }

    try:
        root = _resolve_bundle_root(bundle_path, allowed_roots=allowed_roots)
        target_path = concept_id_to_path(root, concept_id)
    except PathSecurityError as exc:
        return {
            "allowed": False,
            "written": False,
            "dry_run": bool(dry_run),
            "concept_id": concept_id,
            "violations": [f"Path security violation: {exc}"],
            "unified_diff": "",
        }

    # Guard 0: Refuse writing concept frontmatter into reserved OKF filenames (`index.md`, `log.md`).
    leaf_lower = target_path.name.lower()
    file_kind = classify_bundle_file(root, target_path, has_type_frontmatter=True)
    if file_kind == "reserved_index" or leaf_lower == "index.md":
        return {
            "allowed": False,
            "written": False,
            "dry_run": bool(dry_run),
            "concept_id": concept_id,
            "target_path": str(target_path),
            "violations": [
                "Reserved OKF filename `index.md` cannot be written as a concept via "
                "`plan_enrichment_write` (subdirectory `index.md` must stay frontmatter-free "
                "per E201; use `preview_index_regeneration`)."
            ],
            "unified_diff": "",
        }
    if file_kind == "reserved_log" or leaf_lower == "log.md":
        return {
            "allowed": False,
            "written": False,
            "dry_run": bool(dry_run),
            "concept_id": concept_id,
            "target_path": str(target_path),
            "violations": [
                "Reserved OKF filename `log.md` must stay frontmatter-free per E202 and "
                "cannot be written as a concept via `plan_enrichment_write`."
            ],
            "unified_diff": "",
        }

    existing_doc: OkfDocument | None = None
    existing_text = ""
    if target_path.is_file():
        try:
            existing_text = target_path.read_text(encoding="utf-8")
            existing_doc = parse_okf_file(root, target_path)
        except (OSError, OkfParseError, PathSecurityError) as exc:
            return {
                "allowed": False,
                "written": False,
                "dry_run": bool(dry_run),
                "concept_id": concept_id,
                "violations": [f"Unable to read existing concept file: {exc}"],
                "unified_diff": "",
            }

    norm_fm = normalize_frontmatter(proposed_frontmatter)
    if not isinstance(norm_fm.get("type"), str) or not norm_fm["type"].strip():
        violations.append("OKF v0.3 concept frontmatter must declare a non-empty `type`.")

    # Guard 1: Refuse to fabricate or alter `verified` sign-off entries.
    existing_verified = existing_doc.frontmatter.get("verified") if existing_doc is not None else None
    proposed_verified = norm_fm.get("verified")
    if proposed_verified is not None:
        if existing_doc is None:
            violations.append(
                "Fabricated `verified` entries are forbidden: new concepts must start unverified "
                "until reviewed by a genuine human or verification pipeline."
            )
        elif proposed_verified != existing_verified:
            violations.append(
                "Fabricating or modifying `verified` entries during enrichment is forbidden; "
                "preserve existing `verified` records verbatim or omit them."
            )

    # Guard 2: Non-shrinkage invariants on updates to existing concepts.
    if existing_doc is not None:
        if _SCHEMA_HEADING_RE.search(existing_doc.body) and not _SCHEMA_HEADING_RE.search(
            proposed_body
        ):
            violations.append(
                "Non-shrinkage violation: proposed update drops existing `# Schema` / `## Schema` section."
            )
        if _COMPUTATION_HEADING_RE.search(existing_doc.body) and not _COMPUTATION_HEADING_RE.search(
            proposed_body
        ):
            violations.append(
                "Non-shrinkage violation: proposed update drops existing `## Computation` section."
            )

        existing_resources = _extract_source_resources(existing_doc.frontmatter)
        proposed_resources = _extract_source_resources(norm_fm)
        if existing_resources:
            if not proposed_resources:
                violations.append(
                    "Non-shrinkage violation: proposed update drops existing `sources` metadata."
                )
            else:
                missing_sources = sorted(set(existing_resources) - set(proposed_resources))
                if missing_sources:
                    violations.append(
                        "Non-shrinkage violation: proposed update removed existing `sources` "
                        f"entries: {', '.join(missing_sources)}."
                    )

        if len(existing_doc.body.strip()) >= 80 and not proposed_body.strip():
            violations.append(
                "Non-shrinkage violation: proposed body cannot erase an existing concept body."
            )

    # Guard 3: RFC 3339 timestamps & YAML 1.2 round-trip conformance.
    _validate_timestamps(norm_fm, violations)

    proposed_text = dump_okf_document(norm_fm, proposed_body)
    try:
        parse_okf_text(proposed_text, path=target_path, bundle_root=root)
    except (OkfParseError, PathSecurityError) as exc:
        violations.append(f"Serialized OKF v0.3 document failed parser validation: {exc}")

    # Guard 4: Require explicit host-side `allow_disk_writes=True` before mutating disk.
    if not dry_run and not allow_disk_writes:
        violations.append(
            "Autonomous LLM disk writes are disabled (`allow_disk_writes=False`); rerun with "
            "`dry_run=True` for a diff preview or enable host-side approval."
        )

    if violations:
        return {
            "allowed": False,
            "written": False,
            "dry_run": bool(dry_run),
            "concept_id": concept_id,
            "target_path": str(target_path),
            "violations": violations,
            "unified_diff": "",
        }

    bump_generated_at = (
        True
        if existing_doc is None
        else should_bump_generated_at(existing_doc, proposed_body, norm_fm)
    )
    diff_lines = list(
        difflib.unified_diff(
            existing_text.splitlines(keepends=True),
            proposed_text.splitlines(keepends=True),
            fromfile=f"a/{concept_id}.md",
            tofile=f"b/{concept_id}.md",
        )
    )
    unified_diff = "".join(diff_lines)

    written = False
    if not dry_run and allow_disk_writes:
        safe_dest = ensure_within_bundle(root, target_path)
        safe_dest.parent.mkdir(parents=True, exist_ok=True)
        safe_dest.write_text(proposed_text, encoding="utf-8")
        written = True

    return {
        "allowed": True,
        "written": written,
        "dry_run": bool(dry_run),
        "concept_id": concept_id,
        "target_path": str(target_path),
        "bump_generated_at": bump_generated_at,
        "historical_verification_warning": bool(bump_generated_at and existing_verified),
        "violations": [],
        "unified_diff": unified_diff,
        "proposed_text": proposed_text,
    }


def _build_deterministic_directory_summary(
    directory_rel_path: str,
    concept_ids: list[str],
) -> str:
    clean_dir = directory_rel_path.strip().strip("/") or "bundle root"
    clean_ids = [cid.strip() for cid in concept_ids if cid.strip()]
    if not clean_ids:
        return f"Contains curated OKF v0.3 documentation under `{clean_dir}/`."
    preview = ", ".join(clean_ids[:4])
    suffix = f", and {len(clean_ids) - 4} more" if len(clean_ids) > 4 else ""
    return (
        f"Organizes {len(clean_ids)} OKF v0.3 concept(s) under `{clean_dir}/` "
        f"covering {preview}{suffix}."
    )


def _summarize_directory_for_index_impl(
    directory_rel_path: str,
    concept_ids: list[str],
    *,
    bundle_path: str = "",
    use_llm: bool = False,
    allowed_roots: Sequence[Path] | None = None,
) -> dict[str, Any]:
    if str(bundle_path or "").strip():
        try:
            _resolve_bundle_root(bundle_path, allowed_roots=allowed_roots)
        except PathSecurityError as exc:
            return {
                "allowed": False,
                "directory": directory_rel_path,
                "model": SUMMARY_MODEL,
                "error": str(exc),
                "summary": "",
            }

    cfg = load_config()
    target_model = cfg.gemini_lite_model or SUMMARY_MODEL
    fallback_summary = _build_deterministic_directory_summary(directory_rel_path, concept_ids)

    if not use_llm:
        return {
            "directory": directory_rel_path,
            "model": target_model,
            "mode": "deterministic_preview",
            "summary": fallback_summary,
        }

    if not cfg.is_valid_project:
        return {
            "directory": directory_rel_path,
            "model": target_model,
            "mode": "deterministic_fallback",
            "summary": fallback_summary,
            "note": "No valid GOOGLE_CLOUD_PROJECT configured for live Vertex AI summary generation.",
        }

    from google import genai

    client = genai.Client(vertexai=True, project=cfg.project_id, location=cfg.location)
    prompt = (
        "Write exactly one concise, factual sentence (maximum 25 words) summarizing an OKF v0.3 "
        f"knowledge bundle subdirectory `{directory_rel_path}` containing concept IDs: "
        f"{', '.join(concept_ids[:20])}. Do not include markdown headings or bullet points."
    )
    response = client.models.generate_content(model=target_model, contents=prompt)
    raw_text = " ".join(str(getattr(response, "text", "") or "").split()).strip()
    summary = raw_text or fallback_summary
    return {
        "directory": directory_rel_path,
        "model": target_model,
        "mode": "vertex_ai_lite",
        "summary": summary,
    }


def _preview_index_regeneration_impl(
    bundle_path: str = "",
    dry_run: bool = True,
    *,
    allowed_roots: Sequence[Path] | None = None,
    allow_disk_writes: bool = False,
) -> dict[str, Any]:
    try:
        root = _resolve_bundle_root(bundle_path, allowed_roots=allowed_roots)
    except PathSecurityError as exc:
        return {
            "allowed": False,
            "dry_run": bool(dry_run),
            "error": str(exc),
            "indexes": {},
        }

    if not dry_run and not allow_disk_writes:
        return {
            "allowed": False,
            "dry_run": False,
            "error": (
                "Autonomous LLM disk writes are disabled (`allow_disk_writes=False`); rerun with "
                "`dry_run=True` for an index preview."
            ),
            "indexes": {},
        }

    if not root.is_dir():
        return {
            "allowed": False,
            "dry_run": bool(dry_run),
            "error": f"OKF bundle directory does not exist: {root.name}",
            "indexes": {},
        }

    def _synthesizer(sub_dir: str, ids: list[str]) -> str:
        return str(
            _summarize_directory_for_index_impl(
                sub_dir,
                ids,
                use_llm=False,
                allowed_roots=allowed_roots,
            ).get("summary", "")
        )

    indexes = regenerate_indexes(root, dry_run=bool(dry_run), synthesizer=_synthesizer)
    return {
        "allowed": True,
        "dry_run": bool(dry_run),
        "model": SUMMARY_MODEL,
        "index_count": len(indexes),
        "indexes": indexes,
    }


def build_enricher_tools(
    *,
    allowed_roots: Sequence[Path] | None = None,
    allow_disk_writes: bool = False,
) -> tuple[Callable[..., Any], Callable[..., Any], Callable[..., Any]]:
    """Build host-confined enricher tools (strictly preview-only unless `allow_disk_writes=True`)."""
    pinned_roots = tuple(allowed_roots) if allowed_roots is not None else None
    host_writes = bool(allow_disk_writes)

    @_enricher_tool
    def plan_enrichment_write(
        concept_id: str,
        proposed_frontmatter: dict[str, Any],
        proposed_body: str,
        bundle_path: str = "",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Plan (or write when host-approved and `dry_run=False`) an OKF v0.3 concept update with non-shrinkage and anti-fabrication guards."""
        return _plan_enrichment_write_impl(
            concept_id,
            proposed_frontmatter,
            proposed_body,
            bundle_path=bundle_path,
            dry_run=dry_run,
            allowed_roots=pinned_roots,
            allow_disk_writes=host_writes,
        )

    @_enricher_tool
    def summarize_directory_for_index(
        directory_rel_path: str,
        concept_ids: list[str],
        bundle_path: str = "",
        use_llm: bool = False,
    ) -> dict[str, Any]:
        """Generate a concise one-sentence `index.md` summary targeting `gemini-3.5-flash-lite`."""
        return _summarize_directory_for_index_impl(
            directory_rel_path,
            concept_ids,
            bundle_path=bundle_path,
            use_llm=use_llm,
            allowed_roots=pinned_roots,
        )

    @_enricher_tool
    def preview_index_regeneration(
        bundle_path: str = "",
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Preview (or write when host-approved and `dry_run=False`) root and subdirectory `index.md` files."""
        return _preview_index_regeneration_impl(
            bundle_path=bundle_path,
            dry_run=dry_run,
            allowed_roots=pinned_roots,
            allow_disk_writes=host_writes,
        )

    return (
        plan_enrichment_write,
        summarize_directory_for_index,
        preview_index_regeneration,
    )


plan_enrichment_write, summarize_directory_for_index, preview_index_regeneration = (
    build_enricher_tools(allowed_roots=None, allow_disk_writes=False)
)


def build_agent(
    model: Any | None = None,
    *,
    name: str = "okf_enricher",
    allowed_roots: Sequence[Path] | None = None,
    allow_disk_writes: bool = False,
) -> LlmAgent:
    """Build the OKF v0.3 Authoring & Enrichment `LlmAgent` (preview-only by default)."""
    tools = (
        [plan_enrichment_write, summarize_directory_for_index, preview_index_regeneration]
        if (allowed_roots is None and not allow_disk_writes)
        else list(
            build_enricher_tools(
                allowed_roots=allowed_roots,
                allow_disk_writes=allow_disk_writes,
            )
        )
    )
    return LlmAgent(
        name=name,
        model=model if model is not None else DEFAULT_GEMINI_MODEL,
        description=(
            "Authoring and enrichment agent for Open Knowledge Format (OKF v0.3) bundles with "
            "host-confined roots, dry-run-by-default diffs, non-shrinkage protection, and "
            "anti-fabrication guards."
        ),
        instruction=(
            "You are the OKF v0.3 Enrichment Agent. Always call `plan_enrichment_write` with "
            "`dry_run=True` first so a human reviewer can inspect the unified diff before any "
            "file is modified. Never target reserved filenames (`index.md`, `log.md`) via "
            "`plan_enrichment_write`, never remove `# Schema`, `## Schema`, `## Computation`, or "
            "existing `sources` entries when updating a concept, and NEVER fabricate or alter "
            "`verified` entries. Respect the trivial-edit rule so formatting fixes do not "
            "unnecessarily invalidate prior verifications. Use `summarize_directory_for_index` "
            "(backed by `gemini-3.5-flash-lite`) and `preview_index_regeneration` for "
            "frontmatter-free subdirectory `index.md` updates."
        ),
        tools=tools,
    )


root_agent: LlmAgent = build_agent()
