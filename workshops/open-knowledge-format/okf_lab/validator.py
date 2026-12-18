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
"""Deterministic OKF v0.3 bundle conformance validator and CLI."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from okf_lab.parser import OkfDocument, OkfParseError, parse_okf_file, parse_rfc3339
from okf_lab.paths import (
    PathSecurityError,
    SupersededCycleError,
    is_hidden_path,
    resolve_okf_link,
    resolve_superseded_chain,
)
from okf_lab.trust import effective_status, is_stale, partition_verifications

_PARSE_ERROR_TO_CODE: dict[str, str] = {
    "FILE_TOO_LARGE": "E101",
    "FRONTMATTER_TOO_LARGE": "E102",
    "DUPLICATE_KEY": "E103",
    "YAML_ALIAS_FORBIDDEN": "E104",
    "YAML_TAG_FORBIDDEN": "E105",
    "YAML_DEPTH_EXCEEDED": "E106",
    "INVALID_TIMESTAMP": "E212",
}

_NONSTANDARD_LIFECYCLE_KEYS: frozenset[str] = frozenset(
    {
        "ttl",
        "verified_at",
        "review_by",
        "replaced_by",
        "expires_at",
        "last_verified",
        "valid_until",
    }
)

_LOG_HEADING_RE: re.Pattern[str] = re.compile(r"^##\s+([0-9]{4}-[0-9]{2}-[0-9]{2})\b")
_ANY_H2_RE: re.Pattern[str] = re.compile(r"^##\s+")
_FENCE_OPEN_RE: re.Pattern[str] = re.compile(r"^\s*(`{3,}|~{3,})")
_INLINE_CODE_RE: re.Pattern[str] = re.compile(r"`+[^`\n]*`+")
_MD_LINK_RE: re.Pattern[str] = re.compile(r"!?\[[^\]]*\]\(([^)\n]+)\)")
_COMP_SECTION_RE: re.Pattern[str] = re.compile(r"(?im)^##\s+Computation\b")
_FENCED_BLOCK_RE: re.Pattern[str] = re.compile(r"```[^\n]*\n([\s\S]*?)```", re.MULTILINE)
_SAFE_EXTERNAL_SCHEMES: tuple[str, ...] = ("https://", "http://", "mailto:")
_FORBIDDEN_LINK_PREFIXES: tuple[str, ...] = (
    "javascript:",
    "data:",
    "vbscript:",
    "file:",
    "//",
)


@dataclass(frozen=True)
class ValidationFinding:
    """Single OKF v0.3 validation diagnostic."""

    severity: Literal["error", "warning", "info"]
    code: str
    path: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "path": self.path,
            "message": self.message,
        }


@dataclass(frozen=True)
class ValidationReport:
    """Aggregated result from validating an OKF v0.3 bundle directory."""

    bundle_root: str
    ok: bool
    strict: bool
    concept_count: int
    findings: tuple[ValidationFinding, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bundle_root": self.bundle_root,
            "ok": self.ok,
            "strict": self.strict,
            "concept_count": self.concept_count,
            "error_count": sum(1 for f in self.findings if f.severity == "error"),
            "warning_count": sum(1 for f in self.findings if f.severity == "warning"),
            "info_count": sum(1 for f in self.findings if f.severity == "info"),
            "findings": [f.to_dict() for f in self.findings],
        }


def _strip_fenced_blocks(text: str) -> str:
    """Replace fenced code block bodies with empty lines so heading/link scans skip code."""
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip(" \t")
        nl = "\n" if line.endswith("\n") else ""
        if not in_fence:
            m_open = _FENCE_OPEN_RE.match(line)
            if m_open:
                in_fence = True
                fence_char = m_open.group(1)[0]
                fence_len = len(m_open.group(1))
                out.append(nl)
                continue
            out.append(line)
        else:
            if stripped.startswith(fence_char * fence_len) and stripped.strip(fence_char + " \t\r\n") == "":
                in_fence = False
            out.append(nl)
    return "".join(out)


def _extract_markdown_link_targets(body: str) -> list[str]:
    """Extract raw Markdown link destinations outside fenced code blocks and inline code."""
    prose = _INLINE_CODE_RE.sub("", _strip_fenced_blocks(body))
    targets: list[str] = []
    for match in _MD_LINK_RE.finditer(prose):
        raw = match.group(1).strip()
        if not raw:
            continue
        if raw.startswith("<") and ">" in raw:
            raw = raw[1 : raw.index(">")].strip()
        else:
            # Strip optional Markdown link title after whitespace.
            raw = raw.split()[0].strip()
        if raw:
            targets.append(raw)
    return targets


def _iter_bundle_markdown_files(bundle_root: Path) -> list[Path]:
    """Walk `bundle_root` deterministically, skipping hidden dot-prefixed directories and files."""
    files: list[Path] = []
    for root, dirs, filenames in os.walk(bundle_root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        root_path = Path(root)
        for fname in sorted(filenames):
            if fname.startswith(".") or not fname.lower().endswith(".md"):
                continue
            candidate = root_path / fname
            rel = candidate.relative_to(bundle_root)
            if is_hidden_path(rel):
                continue
            files.append(candidate)
    return files


def _validate_log_document(doc: OkfDocument, findings: list[ValidationFinding]) -> None:
    if doc.has_frontmatter:
        findings.append(
            ValidationFinding(
                severity="error",
                code="E202",
                path=doc.rel_path,
                message="Reserved `log.md` must not contain YAML frontmatter.",
            )
        )
    prose = _strip_fenced_blocks(doc.body)
    prev_date: datetime.date | None = None
    for line in prose.splitlines():
        if not _ANY_H2_RE.match(line):
            continue
        m_date = _LOG_HEADING_RE.match(line)
        if not m_date:
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E202",
                    path=doc.rel_path,
                    message=f"Invalid `log.md` level-2 heading (expected `## YYYY-MM-DD`): {line!r}",
                )
            )
            continue
        raw_date = m_date.group(1)
        try:
            parsed_date = datetime.date.fromisoformat(raw_date)
        except ValueError:
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E202",
                    path=doc.rel_path,
                    message=f"Invalid calendar date in `log.md` heading: {raw_date!r}",
                )
            )
            continue
        if prev_date is not None and parsed_date > prev_date:
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E202",
                    path=doc.rel_path,
                    message=(
                        f"`log.md` entries must be ordered newest-first "
                        f"({raw_date} appears after {prev_date.isoformat()})."
                    ),
                )
            )
        prev_date = parsed_date


def _validate_timestamp_field(
    raw_value: Any,
    field_label: str,
    rel_path: str,
    findings: list[ValidationFinding],
) -> bool:
    try:
        parse_rfc3339(raw_value)
        return True
    except OkfParseError as exc:
        findings.append(
            ValidationFinding(
                severity="error",
                code="E212",
                path=rel_path,
                message=f"Invalid RFC 3339 timestamp in `{field_label}`: {exc}",
            )
        )
        return False


def _has_inline_computation_block(body: str) -> bool:
    match = _COMP_SECTION_RE.search(body)
    if match is None:
        return False
    tail = body[match.end() :]
    next_h2 = re.search(r"(?m)^##\s+", tail)
    section = tail[: next_h2.start()] if next_h2 else tail
    block = _FENCED_BLOCK_RE.search(section)
    return block is not None and bool(block.group(1).strip())


def _validate_document_links(
    bundle_root: Path,
    doc: OkfDocument,
    findings: list[ValidationFinding],
) -> None:
    for raw_target in _extract_markdown_link_targets(doc.body):
        lowered = raw_target.lower()
        if lowered.startswith("#") or lowered.startswith(_SAFE_EXTERNAL_SCHEMES):
            continue
        if lowered.startswith(_FORBIDDEN_LINK_PREFIXES):
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E230",
                    path=doc.rel_path,
                    message=f"Forbidden URI scheme in bundle link: {raw_target!r}",
                )
            )
            continue
        try:
            resolved = resolve_okf_link(bundle_root, doc.path, raw_target)
        except PathSecurityError as exc:
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E230",
                    path=doc.rel_path,
                    message=f"Unsafe or escaping bundle link {raw_target!r}: {exc}",
                )
            )
            continue
        if not resolved.exists():
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="W130",
                    path=doc.rel_path,
                    message=f"Broken relative link target {raw_target!r} (expected {resolved.name}).",
                )
            )


def _validate_concept_frontmatter(
    bundle_root: Path,
    doc: OkfDocument,
    findings: list[ValidationFinding],
    *,
    as_of: datetime.datetime | None,
) -> None:
    fm = doc.frontmatter

    # 1. `generated`
    generated = fm.get("generated")
    if generated is not None:
        if not isinstance(generated, Mapping) or not isinstance(generated.get("by"), str) or not generated["by"].strip():
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E210",
                    path=doc.rel_path,
                    message="`generated` must be a mapping containing a non-empty `by` actor.",
                )
            )
        elif generated.get("at") is not None:
            _validate_timestamp_field(generated["at"], "generated.at", doc.rel_path, findings)

    # 2. `verified[]`
    verified = fm.get("verified")
    if verified is not None:
        entries = verified if isinstance(verified, list) else [verified]
        for idx, item in enumerate(entries):
            if (
                not isinstance(item, Mapping)
                or not isinstance(item.get("by"), str)
                or not item["by"].strip()
                or item.get("at") is None
            ):
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="E211",
                        path=doc.rel_path,
                        message=f"`verified[{idx}]` must be a mapping with non-empty `by` and `at`.",
                    )
                )
                continue
            _validate_timestamp_field(item["at"], f"verified[{idx}].at", doc.rel_path, findings)

        _, historical = partition_verifications(fm)
        if historical:
            findings.append(
                ValidationFinding(
                    severity="info",
                    code="I204",
                    path=doc.rel_path,
                    message=(
                        f"Found {len(historical)} historical verification entry(ies) older than `generated.at`."
                    ),
                )
            )

    # 3. `sources[]`
    sources = fm.get("sources")
    if sources is not None:
        src_entries = sources if isinstance(sources, list) else [sources]
        for idx, src in enumerate(src_entries):
            if (
                not isinstance(src, Mapping)
                or not isinstance(src.get("resource"), str)
                or not src["resource"].strip()
            ):
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="E213",
                        path=doc.rel_path,
                        message=f"`sources[{idx}]` must be a mapping containing a non-empty `resource`.",
                    )
                )
                continue
            if src.get("last_modified") is not None:
                _validate_timestamp_field(
                    src["last_modified"], f"sources[{idx}].last_modified", doc.rel_path, findings
                )
            usage_window = src.get("usage_window")
            if isinstance(usage_window, Mapping):
                for bound in ("from", "to"):
                    if usage_window.get(bound) is not None:
                        _validate_timestamp_field(
                            usage_window[bound],
                            f"sources[{idx}].usage_window.{bound}",
                            doc.rel_path,
                            findings,
                        )

    # 4. `stale_after`
    if fm.get("stale_after") is not None:
        if _validate_timestamp_field(fm["stale_after"], "stale_after", doc.rel_path, findings):
            stale_flag, reason = is_stale(fm, as_of=as_of)
            if stale_flag:
                findings.append(
                    ValidationFinding(
                        severity="info",
                        code="I205",
                        path=doc.rel_path,
                        message=f"Concept is stale ({reason}).",
                    )
                )

    # 5. Lifecycle `status` and `superseded_by`
    eff_status = effective_status(fm)
    if "status" in fm and eff_status == "unknown":
        findings.append(
            ValidationFinding(
                severity="warning",
                code="W150",
                path=doc.rel_path,
                message=(
                    f"Non-standard lifecycle status {fm['status']!r}; treated as unknown/non-current."
                ),
            )
        )
    if fm.get("superseded_by") is not None and eff_status != "deprecated":
        findings.append(
            ValidationFinding(
                severity="warning",
                code="W140",
                path=doc.rel_path,
                message="`superseded_by` is present while `status` is not `deprecated`.",
            )
        )
        raw_sup = fm.get("superseded_by")
        if isinstance(raw_sup, str) and raw_sup.strip():
            try:
                resolve_okf_link(bundle_root, doc.path, raw_sup)
            except PathSecurityError as exc:
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="E230",
                        path=doc.rel_path,
                        message=f"Unsafe or escaping `superseded_by` target {raw_sup!r}: {exc}",
                    )
                )

    # 6. Non-standard lifecycle/trust key hints (`W150`)
    for key in sorted(fm.keys()):
        if key in _NONSTANDARD_LIFECYCLE_KEYS:
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="W150",
                    path=doc.rel_path,
                    message=(
                        f"Non-standard lifecycle/trust key {key!r} is ignored by OKF v0.3 consumers."
                    ),
                )
            )

    # 7. `Attested Computation` normative checks
    if str(fm.get("type", "")).strip() == "Attested Computation":
        runtime = fm.get("runtime")
        if not isinstance(runtime, str) or not runtime.strip():
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E220",
                    path=doc.rel_path,
                    message="`Attested Computation` concept must declare a non-empty `runtime`.",
                )
            )
        has_attester = bool(fm.get("attester"))
        comp_ref = fm.get("computation")
        has_comp_block = False
        if isinstance(comp_ref, str) and comp_ref.strip():
            try:
                resolved_comp = resolve_okf_link(bundle_root, doc.path, comp_ref)
                if resolved_comp.is_file():
                    has_comp_block = True
                else:
                    findings.append(
                        ValidationFinding(
                            severity="warning",
                            code="W130",
                            path=doc.rel_path,
                            message=f"External `computation` file not found: {comp_ref!r}",
                        )
                    )
            except PathSecurityError as exc:
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="E230",
                        path=doc.rel_path,
                        message=f"Unsafe `computation` link {comp_ref!r}: {exc}",
                    )
                )
        else:
            has_comp_block = _has_inline_computation_block(doc.body)

        if not has_attester or not has_comp_block:
            missing_parts = []
            if not has_attester:
                missing_parts.append("`attester`")
            if not has_comp_block:
                missing_parts.append("computation block")
            findings.append(
                ValidationFinding(
                    severity="info",
                    code="I206",
                    path=doc.rel_path,
                    message=(
                        f"`Attested Computation` is missing {' and '.join(missing_parts)}."
                    ),
                )
            )


def validate_bundle(
    bundle_root: Path,
    *,
    strict: bool = False,
    as_of: datetime.datetime | None = None,
) -> ValidationReport:
    """Validate an OKF v0.3 bundle directory against SPEC conformance rules."""
    root = Path(bundle_root).resolve()
    findings: list[ValidationFinding] = []
    if not root.is_dir():
        findings.append(
            ValidationFinding(
                severity="error",
                code="E100",
                path=".",
                message=f"Bundle root directory does not exist: {root}",
            )
        )
        return ValidationReport(
            bundle_root=str(root),
            ok=False,
            strict=strict,
            concept_count=0,
            findings=tuple(findings),
        )

    concepts_by_id: dict[str, OkfDocument] = {}
    md_files = _iter_bundle_markdown_files(root)

    for md_path in md_files:
        rel_path = md_path.relative_to(root).as_posix()
        try:
            doc = parse_okf_file(root, md_path)
        except OkfParseError as exc:
            code = _PARSE_ERROR_TO_CODE.get(exc.code, "E100")
            findings.append(
                ValidationFinding(
                    severity="error",
                    code=code,
                    path=rel_path,
                    message=str(exc),
                )
            )
            continue
        except PathSecurityError as exc:
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E230",
                    path=rel_path,
                    message=str(exc),
                )
            )
            continue

        if doc.kind == "reserved_index":
            is_root_index = doc.rel_path == "index.md"
            if not is_root_index and doc.has_frontmatter:
                findings.append(
                    ValidationFinding(
                        severity="error",
                        code="E201",
                        path=doc.rel_path,
                        message="Subdirectory `index.md` must not contain YAML frontmatter.",
                    )
                )
            _validate_document_links(root, doc, findings)
            continue

        if doc.kind == "reserved_log":
            _validate_log_document(doc, findings)
            _validate_document_links(root, doc, findings)
            continue

        if doc.kind == "non_concept":
            findings.append(
                ValidationFinding(
                    severity="warning",
                    code="W120",
                    path=doc.rel_path,
                    message="Non-concept Markdown file lacks YAML frontmatter or `type`.",
                )
            )
            _validate_document_links(root, doc, findings)
            continue

        if doc.kind == "concept":
            concepts_by_id[doc.concept_id] = doc
            _validate_concept_frontmatter(root, doc, findings, as_of=as_of)
            _validate_document_links(root, doc, findings)

    # Validate `superseded_by` chains across all concepts for cycles and escapes.
    for concept_id, doc in sorted(concepts_by_id.items()):
        if doc.frontmatter.get("superseded_by") is None:
            continue
        try:
            resolve_superseded_chain(concepts_by_id, concept_id)
        except (SupersededCycleError, PathSecurityError) as exc:
            findings.append(
                ValidationFinding(
                    severity="error",
                    code="E230",
                    path=doc.rel_path,
                    message=str(exc),
                )
            )

    has_errors = any(f.severity == "error" for f in findings)
    has_warnings = any(f.severity == "warning" for f in findings)
    ok = (not has_errors) and (not strict or not has_warnings)

    return ValidationReport(
        bundle_root=str(root),
        ok=ok,
        strict=strict,
        concept_count=len(concepts_by_id),
        findings=tuple(findings),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for validating an OKF v0.3 bundle directory."""
    parser = argparse.ArgumentParser(
        prog="okf-validate",
        description="Validate an Open Knowledge Format (OKF v0.3) bundle directory.",
    )
    parser.add_argument("bundle_root", type=Path, help="Path to the OKF bundle directory.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings (e.g. W120, W130, W140, W150) as validation failures.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    report = validate_bundle(args.bundle_root, strict=args.strict)

    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=False))
    else:
        status_label = "PASS" if report.ok else "FAIL"
        print(
            f"[{status_label}] {report.bundle_root} "
            f"(concepts={report.concept_count}, findings={len(report.findings)}, strict={report.strict})"
        )
        for item in report.findings:
            print(f"  {item.severity.upper():7s} {item.code} {item.path}: {item.message}")

    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
