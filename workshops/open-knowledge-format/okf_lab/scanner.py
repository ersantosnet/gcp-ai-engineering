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
"""Progressive-disclosure OKF v0.3 bundle scanner, context-budget packer, and index regenerator."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from okf_lab.parser import (
    OkfDocument,
    OkfParseError,
    dump_okf_document,
    parse_okf_file,
    parse_rfc3339,
)
from okf_lab.paths import PathSecurityError, ensure_within_bundle, is_hidden_path
from okf_lab.trust import STATUS_RANK, TRUST_RANK, derive_trust_tier, effective_status, is_stale

_H1_RE: re.Pattern[str] = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class ScanEntry:
    """Compact metadata summary for a single OKF v0.3 concept file."""

    concept_id: str
    rel_path: str
    type: str
    title: str
    description: str
    tags: tuple[str, ...]
    status: str
    trust_tier: str
    stale: bool
    stale_reason: str
    generated_at: str | None
    char_len: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "concept_id": self.concept_id,
            "rel_path": self.rel_path,
            "type": self.type,
            "title": self.title,
            "description": self.description,
            "tags": list(self.tags),
            "status": self.status,
            "trust_tier": self.trust_tier,
            "stale": self.stale,
            "stale_reason": self.stale_reason,
            "generated_at": self.generated_at,
            "char_len": self.char_len,
        }


def _extract_title(doc: OkfDocument) -> str:
    raw_title = doc.frontmatter.get("title")
    if isinstance(raw_title, str) and raw_title.strip():
        return raw_title.strip()
    m_h1 = _H1_RE.search(doc.body)
    if m_h1:
        return m_h1.group(1).strip()
    return Path(doc.concept_id).name.replace("-", " ").replace("_", " ").title()


def _extract_description(doc: OkfDocument) -> str:
    raw_desc = doc.frontmatter.get("description")
    if isinstance(raw_desc, str) and raw_desc.strip():
        return " ".join(raw_desc.split())
    for line in doc.body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "```", "---", "|", ">", "- ")):
            continue
        return stripped[:200]
    return ""


def _iter_bundle_concept_docs(bundle_root: Path) -> list[OkfDocument]:
    root = Path(bundle_root).resolve()
    if not root.is_dir():
        return []
    docs: list[OkfDocument] = []
    for walk_root, dirs, filenames in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        walk_path = Path(walk_root)
        for fname in sorted(filenames):
            if fname.startswith(".") or not fname.lower().endswith(".md"):
                continue
            full_path = walk_path / fname
            if is_hidden_path(full_path.relative_to(root)):
                continue
            try:
                doc = parse_okf_file(root, full_path)
            except (OkfParseError, PathSecurityError):
                continue
            if doc.kind == "concept":
                docs.append(doc)
    return docs


def _entry_sort_key(entry: ScanEntry) -> tuple[int, int, int, int, float, str]:
    missing_gen = 1
    neg_ts = 0.0
    if entry.generated_at:
        try:
            neg_ts = -parse_rfc3339(entry.generated_at).timestamp()
            missing_gen = 0
        except OkfParseError:
            missing_gen = 1
    return (
        -STATUS_RANK.get(entry.status, 0),
        -TRUST_RANK.get(entry.trust_tier, 0),
        1 if entry.stale else 0,
        missing_gen,
        neg_ts,
        entry.concept_id,
    )


def scan_bundle(
    bundle_root: Path,
    *,
    concept_type: str | None = None,
    tag: str | None = None,
    grep: str | None = None,
    current_only: bool = False,
    stale_only: bool = False,
    deprecated_only: bool = False,
    unverified_only: bool = False,
    as_of: datetime.datetime | None = None,
) -> list[ScanEntry]:
    """Scan an OKF v0.3 bundle and return concept entries matching the requested filters."""
    root = Path(bundle_root).resolve()
    now = as_of if as_of is not None else datetime.datetime.now(datetime.UTC)
    type_filter = concept_type.strip().lower() if concept_type else None
    tag_filter = tag.strip().lower() if tag else None
    grep_filter = grep.strip().lower() if grep else None

    entries: list[ScanEntry] = []
    for doc in _iter_bundle_concept_docs(root):
        fm = doc.frontmatter
        doc_type = str(fm.get("type", "")).strip()
        raw_tags = fm.get("tags") or []
        tags = tuple(str(t).strip() for t in raw_tags if str(t).strip())
        status = effective_status(fm)
        trust_tier = derive_trust_tier(fm)
        stale_flag, stale_reason = is_stale(fm, as_of=now)

        gen_obj = fm.get("generated")
        gen_at = (
            str(gen_obj["at"]).strip()
            if isinstance(gen_obj, dict) and gen_obj.get("at") is not None
            else None
        )
        title = _extract_title(doc)
        description = _extract_description(doc)
        char_len = len(doc.raw_frontmatter) + len(doc.body)

        if type_filter and doc_type.lower() != type_filter:
            continue
        if tag_filter and tag_filter not in {t.lower() for t in tags}:
            continue
        if grep_filter:
            haystack = "\n".join(
                [doc.concept_id, doc.rel_path, doc_type, title, description, " ".join(tags), doc.body]
            ).lower()
            if grep_filter not in haystack:
                continue
        if current_only and status not in {"stable", "draft"}:
            continue
        if stale_only and not stale_flag:
            continue
        if deprecated_only and status != "deprecated":
            continue
        if unverified_only and trust_tier != "unverified":
            continue

        entries.append(
            ScanEntry(
                concept_id=doc.concept_id,
                rel_path=doc.rel_path,
                type=doc_type,
                title=title,
                description=description,
                tags=tags,
                status=status,
                trust_tier=trust_tier,
                stale=stale_flag,
                stale_reason=stale_reason,
                generated_at=gen_at,
                char_len=char_len,
            )
        )

    entries.sort(key=_entry_sort_key)
    return entries


def pack_context_budget(
    bundle_root: Path,
    entries: Sequence[ScanEntry],
    *,
    context_budget: int = 4000,
) -> dict[str, Any]:
    """Greedily pack root `index.md` and priority-ranked concept entries within a soft character budget."""
    if context_budget <= 0:
        raise ValueError(f"`context_budget` must be positive, got {context_budget}.")
    root = Path(bundle_root).resolve()
    included: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    used_chars = 0

    root_index = root / "index.md"
    if root_index.is_file():
        try:
            safe_index = ensure_within_bundle(root, root_index)
            index_chars = len(safe_index.read_text(encoding="utf-8"))
        except (OSError, PathSecurityError):
            index_chars = 0
        included.append(
            {
                "concept_id": "index",
                "rel_path": "index.md",
                "type": "Index",
                "char_len": index_chars,
                "preserved_root_index": True,
            }
        )
        used_chars += index_chars

    ranked = sorted(
        entries,
        key=lambda e: (
            *_entry_sort_key(e)[:5],
            e.rel_path.count("/"),
            e.concept_id,
        ),
    )

    for entry in ranked:
        item = entry.to_dict()
        if used_chars + entry.char_len <= context_budget:
            included.append(item)
            used_chars += entry.char_len
        else:
            skipped.append(item)

    return {
        "budget_chars": int(context_budget),
        "used_chars": int(used_chars),
        "included": included,
        "skipped": skipped,
    }


def regenerate_indexes(
    bundle_root: Path,
    *,
    dry_run: bool = True,
    synthesizer: Callable[[str, list[str]], str] | None = None,
) -> dict[str, str]:
    """Generate/preview root `index.md` (with frontmatter) and frontmatter-free subdirectory `index.md` files."""
    root = Path(bundle_root).resolve()
    if not root.is_dir():
        raise ValueError(f"Bundle root directory does not exist: {root}")

    docs = _iter_bundle_concept_docs(root)
    docs_by_dir: dict[str, list[OkfDocument]] = {}
    for doc in docs:
        parent_rel = Path(doc.rel_path).parent.as_posix()
        parent_key = "" if parent_rel == "." else parent_rel
        docs_by_dir.setdefault(parent_key, []).append(doc)

    # Also include existing subdirectories that contain child directories or files.
    all_subdirs: set[str] = set(docs_by_dir.keys())
    all_subdirs.discard("")
    for sub in list(all_subdirs):
        parts = Path(sub).parts
        for depth in range(1, len(parts)):
            all_subdirs.add(Path(*parts[:depth]).as_posix())

    generated: dict[str, str] = {}

    # 1. Root index.md (preserves existing root frontmatter, defaulting okf_version: "0.3").
    root_index_path = root / "index.md"
    root_fm: dict[str, Any] = {}
    if root_index_path.is_file():
        try:
            existing_root = parse_okf_file(root, root_index_path)
            root_fm = dict(existing_root.frontmatter)
        except (OkfParseError, PathSecurityError):
            root_fm = {}
    root_fm.setdefault("okf_version", "0.3")
    root_fm.setdefault("title", root.name.replace("_", " ").replace("-", " ").title())
    root_fm.setdefault("description", f"OKF v0.3 knowledge bundle index for {root.name}.")

    root_title = str(root_fm.get("title", root.name))
    top_subdirs = sorted(d for d in all_subdirs if "/" not in d)
    root_concepts = sorted(docs_by_dir.get("", []), key=lambda d: d.rel_path)

    root_lines: list[str] = [f"# {root_title}", ""]
    if synthesizer is not None:
        child_labels = [*top_subdirs, *[d.concept_id for d in root_concepts]]
        summary = synthesizer(".", child_labels).strip()
        if summary:
            root_lines.extend([summary, ""])

    if top_subdirs:
        root_lines.extend(["## Sections", ""])
        for sub in top_subdirs:
            sub_docs = docs_by_dir.get(sub, [])
            summary_tail = (
                synthesizer(sub, [d.concept_id for d in sub_docs]).strip()
                if synthesizer is not None
                else f"Concepts under `{sub}/`."
            )
            root_lines.append(f"- [{sub}]({sub}/index.md) — {summary_tail}")
        root_lines.append("")

    if root_concepts:
        root_lines.extend(["## Concepts", ""])
        for doc in root_concepts:
            desc = _extract_description(doc) or doc.frontmatter.get("type", "Concept")
            root_lines.append(f"- [{_extract_title(doc)}]({doc.rel_path}) — {desc}")
        root_lines.append("")

    generated["index.md"] = dump_okf_document(root_fm, "\n".join(root_lines).rstrip() + "\n")

    # 2. Subdirectory index.md files (strictly frontmatter-free per OKF v0.3).
    for sub in sorted(all_subdirs):
        sub_title = sub.split("/")[-1].replace("-", " ").replace("_", " ").title()
        sub_docs = sorted(docs_by_dir.get(sub, []), key=lambda d: d.rel_path)
        child_dirs = sorted(
            d
            for d in all_subdirs
            if d.startswith(f"{sub}/") and "/" not in d[len(sub) + 1 :]
        )
        lines: list[str] = [f"# {sub_title}", ""]
        if synthesizer is not None:
            summary = synthesizer(sub, [d.concept_id for d in sub_docs]).strip()
            if summary:
                lines.extend([summary, ""])
        for child_dir in child_dirs:
            leaf = child_dir.split("/")[-1]
            lines.append(f"- [{leaf}]({leaf}/index.md)")
        for doc in sub_docs:
            leaf_file = Path(doc.rel_path).name
            desc = _extract_description(doc) or str(doc.frontmatter.get("type", "Concept"))
            lines.append(f"- [{_extract_title(doc)}]({leaf_file}) — {desc}")
        lines.append("")
        generated[f"{sub}/index.md"] = "\n".join(lines).rstrip() + "\n"

    if not dry_run:
        for rel_path, content in generated.items():
            target = ensure_within_bundle(root, root / rel_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

    return generated


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint implementing all 7 OKF scan filter flags plus `--json` and `--budget`."""
    parser = argparse.ArgumentParser(
        prog="okf-scan",
        description="Scan an Open Knowledge Format (OKF v0.3) bundle with trust and lifecycle filters.",
    )
    parser.add_argument("bundle_root", type=Path, help="Path to the OKF bundle directory.")
    parser.add_argument("--type", dest="concept_type", default=None, help="Filter by concept `type`.")
    parser.add_argument("--tag", default=None, help="Filter by exact tag membership.")
    parser.add_argument("--grep", default=None, help="Case-insensitive substring search.")
    parser.add_argument("--current", action="store_true", help="Exclude deprecated/unknown concepts.")
    parser.add_argument("--stale", action="store_true", help="Return only stale concepts.")
    parser.add_argument("--deprecated", action="store_true", help="Return only deprecated concepts.")
    parser.add_argument("--unverified", action="store_true", help="Return only unverified concepts.")
    parser.add_argument(
        "--budget",
        type=int,
        default=None,
        help="Optional soft character budget to pack root index.md + ranked entries.",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    entries = scan_bundle(
        args.bundle_root,
        concept_type=args.concept_type,
        tag=args.tag,
        grep=args.grep,
        current_only=args.current,
        stale_only=args.stale,
        deprecated_only=args.deprecated,
        unverified_only=args.unverified,
    )

    if args.budget is not None:
        packed = pack_context_budget(args.bundle_root, entries, context_budget=args.budget)
        if args.as_json:
            print(json.dumps(packed, indent=2, sort_keys=False))
        else:
            print(
                f"Packed {len(packed['included'])} item(s) "
                f"({packed['used_chars']}/{packed['budget_chars']} chars; "
                f"skipped={len(packed['skipped'])})"
            )
            for item in packed["included"]:
                print(f"  + {item['rel_path']} ({item['char_len']} chars)")
        return 0

    if args.as_json:
        print(json.dumps([e.to_dict() for e in entries], indent=2, sort_keys=False))
    else:
        for entry in entries:
            stale_marker = " [STALE]" if entry.stale else ""
            print(
                f"{entry.concept_id} | {entry.type} | {entry.status} | "
                f"{entry.trust_tier}{stale_marker} | {entry.title}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
