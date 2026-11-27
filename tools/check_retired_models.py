#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Guard script that fails if any retired/deprecated Gemini model ID appears in workshops/.

Reads disallowed prefixes/substrings from `tools/retired_models.txt` and scans
Git-tracked files under `workshops/` (or explicit target paths passed on the CLI).
Uses `git ls-files` to avoid traversing `.venv/` directories.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"
DEFAULT_PATTERNS_FILE = REPO_ROOT / "tools" / "retired_models.txt"
TEXT_EXTENSIONS = {
    ".py",
    ".sql",
    ".ipynb",
    ".md",
    ".yaml",
    ".yml",
    ".json",
    ".toml",
    ".sh",
    ".txt",
    ".example",
    ".tf",
    ".tfvars",
    ".html",
    ".htm",
    ".js",
    ".mjs",
    ".ts",
    ".jsx",
    ".tsx",
    ".dockerfile",
}
EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".adk",
        ".terraform",
        "node_modules",
        ".agents",
    }
)


DISPLAY_PREFIX = "display:"


def is_dockerfile(path: pathlib.Path) -> bool:
    """Return True when `path` is a Dockerfile (`Dockerfile`, `Dockerfile.*`, `Dockerfile-*`, or `*.dockerfile`)."""
    lower = path.name.lower()
    return (
        lower == "dockerfile"
        or lower.startswith(("dockerfile.", "dockerfile-"))
        or path.suffix.lower() == ".dockerfile"
    )


def is_candidate_file(path: pathlib.Path) -> bool:
    """Return True when `path` should be scanned for retired Gemini model IDs."""
    return (
        path.suffix.lower() in TEXT_EXTENSIONS
        or path.name.endswith(".env.example")
        or path.name.startswith(".env")
        or is_dockerfile(path)
    )


def load_patterns(
    patterns_file: pathlib.Path = DEFAULT_PATTERNS_FILE,
    *,
    include_display_names: bool = False,
) -> list[str]:
    patterns: list[str] = []
    for raw in patterns_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(DISPLAY_PREFIX):
            if include_display_names:
                val = line[len(DISPLAY_PREFIX) :].strip()
                if val:
                    patterns.append(val)
        else:
            patterns.append(line)
    return patterns


def load_retired_models(*, include_display_names: bool = False) -> list[str]:
    return load_patterns(DEFAULT_PATTERNS_FILE, include_display_names=include_display_names)


def load_retired_display_names(patterns_file: pathlib.Path = DEFAULT_PATTERNS_FILE) -> list[str]:
    display_names: list[str] = []
    for raw in patterns_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith(DISPLAY_PREFIX):
            val = line[len(DISPLAY_PREFIX) :].strip()
            if val:
                display_names.append(val)
    return display_names


def _pattern_to_regex_fragment(pat: str) -> str:
    escaped = re.escape(pat)
    if " " in pat:
        prefix = r"\b" if pat[0].isalnum() else ""
        suffix = r"\b" if pat[-1].isalnum() else ""
        return f"{prefix}{escaped}{suffix}"
    return escaped


def compile_pattern_regex(
    patterns: list[str],
    *,
    case_insensitive: bool = False,
) -> re.Pattern[str]:
    ordered = sorted(set(patterns), key=len, reverse=True)
    flags = re.IGNORECASE if case_insensitive else 0
    return re.compile("|".join(_pattern_to_regex_fragment(p) for p in ordered), flags)


def scan_file(
    file_path: pathlib.Path,
    patterns: list[str],
    *,
    case_insensitive: bool = False,
) -> list[tuple[int, str, str]]:
    if not patterns:
        return []
    regex = compile_pattern_regex(patterns, case_insensitive=case_insensitive)
    hits: list[tuple[int, str, str]] = []
    try:
        text = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    for lineno, line in enumerate(text.splitlines(), 1):
        m = regex.search(line)
        if m:
            hits.append((lineno, m.group(0), line.strip()[:140]))
    return hits


def list_candidate_files(targets: list[str]) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    repo_resolved = REPO_ROOT.resolve()
    for target in targets:
        p = pathlib.Path(target)
        abs_p = (p if p.is_absolute() else (REPO_ROOT / p)).resolve()
        if abs_p.is_file():
            files.append(abs_p)
            continue
        if not abs_p.is_relative_to(repo_resolved):
            if abs_p.is_dir():
                for candidate in abs_p.rglob("*"):
                    if not candidate.is_file():
                        continue
                    rel_parts = candidate.relative_to(abs_p).parts
                    if any(part in EXCLUDED_DIRS for part in rel_parts):
                        continue
                    if is_candidate_file(candidate):
                        files.append(candidate)
            continue
        rel = abs_p.relative_to(repo_resolved)
        out = subprocess.run(
            [GIT_BIN, "-C", str(REPO_ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "--", str(rel)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        for item in out:
            if item.startswith(".agents/"):
                continue
            candidate = REPO_ROOT / item
            if is_candidate_file(candidate) and candidate.is_file():
                files.append(candidate)
    return sorted(set(files))


def scan_files(
    files: list[pathlib.Path],
    patterns: list[str],
    *,
    case_insensitive: bool = False,
) -> list[str]:
    if not patterns:
        return []
    regex = compile_pattern_regex(patterns, case_insensitive=case_insensitive)
    findings: list[str] = []
    for file_path in files:
        try:
            text = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        rel = file_path.relative_to(REPO_ROOT) if file_path.is_relative_to(REPO_ROOT) else file_path
        for lineno, line in enumerate(text.splitlines(), 1):
            m = regex.search(line)
            if m:
                findings.append(f"{rel}:{lineno}: found retired model pattern '{m.group(0)}' -> {line.strip()[:140]}")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check for retired Gemini model IDs.")
    parser.add_argument(
        "targets",
        nargs="*",
        default=["workshops"],
        help="Directories or files to scan (default: workshops).",
    )
    parser.add_argument(
        "--patterns-file",
        type=pathlib.Path,
        default=DEFAULT_PATTERNS_FILE,
        help="Path to retired_models.txt.",
    )
    parser.add_argument(
        "--include-display-names",
        action="store_true",
        help="Also scan case-insensitively for retired display names (display: lines).",
    )
    args = parser.parse_args(argv)

    patterns = load_patterns(args.patterns_file, include_display_names=args.include_display_names)
    files = list_candidate_files(args.targets)
    findings = scan_files(files, patterns, case_insensitive=args.include_display_names)

    if findings:
        print(f"FAIL: Found {len(findings)} retired model occurrence(s) across {len(files)} scanned files:")
        for f in findings:
            print(f"  {f}")
        return 1

    print(f"OK: 0 retired model occurrences across {len(files)} scanned files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
