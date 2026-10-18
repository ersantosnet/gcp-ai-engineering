#!/usr/bin/env python3
"""Markdown & Notebook Link Validator (`tools/check_links.py`).

Checks:
1. No hardcoded developer machine `file:///usr/local/...` or broken `file://` links inside `workshops/` (or any explicitly passed test fixture).
2. All relative Markdown links `[label](path)` in `.md` and `.ipynb` markdown cells resolve to an existing file or directory on disk.
3. No known broken `https://adk.dev/...` URLs from `tools/adk_link_map.json` remain in `workshops/`.
4. Optional `--online` mode: sends HTTP HEAD/GET requests to verify external `https://` URLs return HTTP 200.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ADK_LINK_MAP_PATH = REPO_ROOT / "tools" / "adk_link_map.json"

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def strip_code(md_text: str) -> str:
    text = FENCED_CODE_RE.sub("", md_text)
    return INLINE_CODE_RE.sub("", text)


def load_broken_adk_urls() -> dict[str, str]:
    if ADK_LINK_MAP_PATH.exists():
        return json.loads(ADK_LINK_MAP_PATH.read_text(encoding="utf-8"))
    return {}


def check_markdown_links(
    md_text: str,
    source_path: Path,
    broken_adk_map: dict[str, str] | None = None,
    online: bool = False,
) -> list[str]:
    """Check all markdown links in `md_text` originating from `source_path`."""
    errors: list[str] = []
    if broken_adk_map is None:
        broken_adk_map = load_broken_adk_urls()

    cleaned = strip_code(md_text)
    base_dir = source_path.resolve().parent

    try:
        rel_source = source_path.resolve().relative_to(REPO_ROOT)
        is_root_governance = (
            str(rel_source) in {"AGENTS.md", "GEMINI.md"}
            or str(rel_source).startswith((".gemini/", "demos/"))
        )
    except ValueError:
        is_root_governance = False

    for match in MD_LINK_RE.finditer(cleaned):
        raw_target = match.group(1).strip().strip("<>")
        if not raw_target or raw_target.startswith("#") or raw_target.startswith("mailto:"):
            continue

        if raw_target.startswith("file://"):
            if not is_root_governance:
                errors.append(f"{source_path}: Prohibited or non-portable `file://` link: {raw_target}")
                continue
            file_part = raw_target[len("file://") :].split("#", 1)[0]
            if not Path(file_part).exists():
                errors.append(f"{source_path}: Broken file:// target does not exist: {raw_target}")
            continue

        if raw_target.startswith(("http://", "https://")):
            if raw_target in broken_adk_map:
                errors.append(
                    f"{source_path}: Stale adk.dev URL `{raw_target}` (replace with `{broken_adk_map[raw_target]}`)"
                )
            elif online:
                req = urllib.request.Request(
                    raw_target.split("#", 1)[0],
                    headers={"User-Agent": "Mozilla/5.0 (GCP-AI-Engineering-LinkChecker/1.0)"},
                )
                try:
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        if resp.status >= 400:
                            errors.append(f"{source_path}: HTTP {resp.status} for {raw_target}")
                except Exception as exc:
                    errors.append(f"{source_path}: HTTP request failed for {raw_target}: {exc}")
            continue

        # Relative file/directory path
        path_only = raw_target.split("#", 1)[0].split("?", 1)[0]
        if not path_only:
            continue
        resolved = (base_dir / path_only).resolve()
        if not resolved.exists():
            errors.append(f"{source_path}: Broken relative link `{raw_target}` -> `{resolved}` does not exist")

    return errors


def check_file(fpath: Path, broken_adk_map: dict[str, str], online: bool = False) -> list[str]:
    if not fpath.exists():
        return [f"{fpath}: File does not exist"]
    if fpath.suffix == ".md":
        return check_markdown_links(fpath.read_text(encoding="utf-8"), fpath, broken_adk_map, online=online)
    if fpath.suffix == ".ipynb":
        try:
            nb = json.loads(fpath.read_text(encoding="utf-8"))
        except Exception as exc:
            return [f"{fpath}: Invalid notebook JSON: {exc}"]
        errs: list[str] = []
        for cell in nb.get("cells", []):
            if cell.get("cell_type") == "markdown":
                src = "".join(cell.get("source", []))
                errs.extend(check_markdown_links(src, fpath, broken_adk_map, online=online))
        return errs
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate relative and external links across Markdown and Notebooks.")
    parser.add_argument("files", nargs="*", help="Explicit files to check (defaults to git ls-files)")
    parser.add_argument("--workshop", type=str, default=None, help="Scope check to a single workshop name or path")
    parser.add_argument("--relative-only", action="store_true", default=True, help="Check relative & mapped links offline")
    parser.add_argument("--online", action="store_true", help="Also verify external HTTP/HTTPS links live")
    args = parser.parse_args()

    broken_adk_map = load_broken_adk_urls()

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
            if (f.endswith(".md") or f.endswith(".ipynb"))
            and not f.startswith("tests/fixtures/")
            and (REPO_ROOT / f).exists()
        ]

    all_errors: list[str] = []
    for t in targets:
        all_errors.extend(check_file(t, broken_adk_map, online=args.online))

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} link error(s) across {len(targets)} scanned files.", file=sys.stderr)
        return 1

    print(f"OK: 0 link errors across {len(targets)} scanned files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
