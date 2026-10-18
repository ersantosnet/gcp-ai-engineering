#!/usr/bin/env python3
"""Markdown Hygiene & Structural Validator (`tools/check_markdown.py`).

Checks:
1. Zero `Documentation Theme` find-and-replace corruption strings.
2. Zero `**— ` or `# — ` leading em-dash title artifacts.
3. Zero empty bold `****` artifacts.
4. Zero raw numeric NotebookLM citation brackets like `[668, 675]` outside fenced/inline code blocks.
5. Zero `NotebookLM` mentions inside student-facing `workshops/**/*.md` files.
6. Zero literal `\\n` escapes inside ` ```mermaid ` diagrams.
7. Zero ML boilerplate mismatch phrases (`uncalibrated outputs`, `data leakage`) inside `workshops/google-adk-*` READMEs.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MERMAID_BLOCK_RE = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
RAW_CITATION_RE = re.compile(r"\[(\d{1,4}(?:\s*,\s*\d{1,4})+)\]")


def strip_code(md_text: str) -> str:
    text = FENCED_CODE_RE.sub("", md_text)
    return INLINE_CODE_RE.sub("CODE", text)


def check_markdown_text(md_text: str, source_path: Path) -> list[str]:
    """Validate `md_text` from `source_path` and return a list of errors."""
    errors: list[str] = []
    cleaned = strip_code(md_text)
    path_str = str(source_path).replace("\\", "/")

    if "Documentation Theme" in md_text:
        errors.append(f"{source_path}: Found `Documentation Theme` find-and-replace corruption artifact")

    if "****" in cleaned:
        errors.append(f"{source_path}: Found empty bold `****` markdown artifact")

    if "**— " in md_text or re.search(r"^#+\s+—\s+", md_text, flags=re.MULTILINE):
        errors.append(f"{source_path}: Found leading em-dash title typo (`**— ` or `# — `)")

    for m in RAW_CITATION_RE.finditer(cleaned):
        errors.append(f"{source_path}: Found raw numeric citation `[{m.group(1)}]` in prose")

    for mb in MERMAID_BLOCK_RE.finditer(md_text):
        if "\\n" in mb.group(1):
            errors.append(f"{source_path}: Found literal `\\n` inside ```mermaid block")

    if "workshops/" in path_str and "notebooklm" in md_text.lower():
        errors.append(f"{source_path}: Found prohibited `NotebookLM` string in student-facing workshop file")

    if "workshops/google-adk-" in path_str:
        lower = cleaned.lower()
        if "uncalibrated outputs" in lower or "data leakage" in lower:
            errors.append(f"{source_path}: Found copy-pasted ML boilerplate (`data leakage` / `uncalibrated outputs`) in ADK README")

    return errors


def check_markdown_file(fpath: Path) -> list[str]:
    if not fpath.exists():
        return [f"{fpath}: File does not exist"]
    return check_markdown_text(fpath.read_text(encoding="utf-8"), fpath)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Markdown files for formatting, citations, and boilerplate hygiene.")
    parser.add_argument("files", nargs="*", help="Explicit Markdown files to check (defaults to git ls-files '*.md')")
    parser.add_argument("--workshop", type=str, default=None, help="Scope check to a single workshop name or path")
    args = parser.parse_args()

    if args.files:
        targets = [Path(f) for f in args.files]
    else:
        if args.workshop:
            wpath = args.workshop if args.workshop.startswith("workshops/") else f"workshops/{args.workshop}"
            out = subprocess.check_output(
                ["git", "ls-files", "--cached", "--others", "--exclude-standard", wpath],
                cwd=REPO_ROOT,
                text=True,
            ).splitlines()
        else:
            out = subprocess.check_output(
                ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                cwd=REPO_ROOT,
                text=True,
            ).splitlines()
        targets = [
            REPO_ROOT / f
            for f in out
            if f.endswith(".md") and not f.startswith("tests/fixtures/") and (REPO_ROOT / f).exists()
        ]

    all_errors: list[str] = []
    for t in targets:
        all_errors.extend(check_markdown_file(t))

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} markdown error(s) across {len(targets)} scanned files.", file=sys.stderr)
        return 1

    print(f"OK: 0 markdown errors across {len(targets)} scanned files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
