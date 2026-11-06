#!/usr/bin/env python3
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
}


def load_patterns(patterns_file: pathlib.Path = DEFAULT_PATTERNS_FILE) -> list[str]:
    patterns: list[str] = []
    for raw in patterns_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            patterns.append(line)
    return patterns


def load_retired_models() -> list[str]:
    return load_patterns(DEFAULT_PATTERNS_FILE)


def scan_file(file_path: pathlib.Path, patterns: list[str]) -> list[tuple[int, str, str]]:
    if not patterns:
        return []
    regex = re.compile("|".join(re.escape(p) for p in patterns))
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
    for target in targets:
        p = pathlib.Path(target)
        abs_p = p if p.is_absolute() else (REPO_ROOT / p)
        if abs_p.is_file():
            files.append(abs_p)
            continue
        rel = abs_p.relative_to(REPO_ROOT) if abs_p.is_relative_to(REPO_ROOT) else p
        out = subprocess.run(  # noqa: S603
            [GIT_BIN, "-C", str(REPO_ROOT), "ls-files", "--cached", "--others", "--exclude-standard", "--", str(rel)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        for item in out:
            if item.startswith(".agents/"):
                continue
            candidate = REPO_ROOT / item
            if candidate.suffix in TEXT_EXTENSIONS or candidate.name.endswith(".env.example"):
                if candidate.is_file():
                    files.append(candidate)
    return sorted(set(files))


def scan_files(files: list[pathlib.Path], patterns: list[str]) -> list[str]:
    if not patterns:
        return []
    regex = re.compile("|".join(re.escape(p) for p in patterns))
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
    args = parser.parse_args(argv)

    patterns = load_patterns(args.patterns_file)
    files = list_candidate_files(args.targets)
    findings = scan_files(files, patterns)

    if findings:
        print(f"FAIL: Found {len(findings)} retired model occurrence(s) across {len(files)} scanned files:")
        for f in findings:
            print(f"  {f}")
        return 1

    print(f"OK: 0 retired model occurrences across {len(files)} scanned files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
