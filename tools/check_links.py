#!/usr/bin/env python3
"""Markdown & Notebook Link Validator (`tools/check_links.py`).

Checks:
1. No hardcoded developer machine `file:///usr/local/...` or non-portable `file://` links outside
   allowlisted governance docs (`AGENTS.md`, `GEMINI.md`, `.gemini/rules/**`, `demos/**`) — explicitly
   enforcing zero `file://` links inside `.gemini/skills/`, `learning/`, and `workshops/`.
2. All relative Markdown links `[label](path)` and HTML `<a href="...">` / `<img src="...">` targets
   in `.md` and `.ipynb` markdown cells resolve to an existing file or directory on disk.
3. No known broken `https://adk.dev/...` URLs from `tools/adk_link_map.json` remain.
4. Optional `--online` mode: sends deduplicated HTTP HEAD (with GET fallback) requests to verify
   external `http(s)://` URLs return `< 400` (treating LinkedIn's bot-filter `HTTP 999` as valid).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ADK_LINK_MAP_PATH = REPO_ROOT / "tools" / "adk_link_map.json"
GIT_BIN = shutil.which("git") or "/usr/bin/git"

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_HREF_RE = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', re.IGNORECASE)
HTML_SRC_RE = re.compile(r'<img\b[^>]*?\bsrc=["\']([^"\']+)["\']', re.IGNORECASE)

USER_AGENT = "Mozilla/5.0 (GCP-AI-Engineering-LinkChecker/1.0)"
HEAD_RETRY_CODES = frozenset({403, 405, 406, 429, 501})
LINKEDIN_HOSTS = frozenset({"www.linkedin.com", "linkedin.com"})
SKIP_DIR_NAMES = frozenset({
    ".git",
    ".venv",
    "__pycache__",
    ".ipynb_checkpoints",
    ".cache",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    ".authoring",
    ".agents",
})


def strip_code(md_text: str) -> str:
    text = FENCED_CODE_RE.sub("", md_text)
    return INLINE_CODE_RE.sub("", text)


def load_broken_adk_urls() -> dict[str, str]:
    if ADK_LINK_MAP_PATH.exists():
        return json.loads(ADK_LINK_MAP_PATH.read_text(encoding="utf-8"))
    return {}


def _extract_targets(cleaned_md: str) -> list[str]:
    spans: list[tuple[int, str]] = []
    for regex in (MD_LINK_RE, HTML_HREF_RE, HTML_SRC_RE):
        for match in regex.finditer(cleaned_md):
            spans.append((match.start(), match.group(1)))
    spans.sort(key=lambda item: item[0])
    return [raw for _, raw in spans]


def _probe_external_url(url_no_frag: str, timeout: int = 10) -> str | None:
    parsed = urllib.parse.urlsplit(url_no_frag)
    if parsed.scheme not in {"http", "https"}:
        return f"Unsupported URL scheme {parsed.scheme!r}"
    host = (parsed.hostname or "").lower()

    def _do_request(method: str) -> int:
        req = urllib.request.Request(  # noqa: S310
            url_no_frag,
            headers={"User-Agent": USER_AGENT},
            method=method,
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return int(resp.status)

    try:
        status = _do_request("HEAD")
        if status < 400 or (status == 999 and host in LINKEDIN_HOSTS):
            return None
        if status not in HEAD_RETRY_CODES:
            return f"HTTP {status}"
    except urllib.error.HTTPError as exc:
        if exc.code == 999 and host in LINKEDIN_HOSTS:
            return None
        if exc.code not in HEAD_RETRY_CODES:
            return f"HTTP {exc.code}"
    except Exception:
        status = 0

    try:
        status = _do_request("GET")
        if status < 400 or (status == 999 and host in LINKEDIN_HOSTS):
            return None
        return f"HTTP {status}"
    except urllib.error.HTTPError as exc:
        if exc.code == 999 and host in LINKEDIN_HOSTS:
            return None
        return f"HTTP {exc.code}"
    except Exception as exc:
        return f"HTTP request failed: {exc}"


def check_markdown_links(
    md_text: str,
    source_path: Path,
    broken_adk_map: dict[str, str] | None = None,
    online: bool = False,
    seen_external: dict[str, str | None] | None = None,
) -> list[str]:
    """Check all Markdown and HTML `<a href>` / `<img src>` links in `md_text` from `source_path`."""
    errors: list[str] = []
    if broken_adk_map is None:
        broken_adk_map = load_broken_adk_urls()
    if seen_external is None:
        seen_external = {}

    cleaned = strip_code(md_text)
    base_dir = source_path.resolve().parent

    try:
        rel_posix = source_path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
        is_root_governance = rel_posix in {"AGENTS.md", "GEMINI.md"} or rel_posix.startswith(
            (".gemini/rules/", ".agents/rules/", "demos/")
        )
    except ValueError:
        is_root_governance = False

    for raw_match in _extract_targets(cleaned):
        raw_target = raw_match.strip().strip("<>")
        if (
            not raw_target
            or raw_target.startswith("#")
            or raw_target.startswith(("mailto:", "data:", "javascript:"))
        ):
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
                url_no_frag = raw_target.split("#", 1)[0]
                if url_no_frag not in seen_external:
                    seen_external[url_no_frag] = _probe_external_url(url_no_frag)
                probe_err = seen_external[url_no_frag]
                if probe_err is not None:
                    errors.append(f"{source_path}: {probe_err} for {raw_target}")
            continue

        # Relative file/directory path
        path_only = urllib.parse.unquote(raw_target.split("#", 1)[0].split("?", 1)[0])
        if not path_only:
            continue
        resolved = (base_dir / path_only).resolve()
        if not resolved.exists():
            errors.append(f"{source_path}: Broken relative link `{raw_target}` -> `{resolved}` does not exist")

    return errors


def check_file(
    fpath: Path,
    broken_adk_map: dict[str, str],
    online: bool = False,
    seen_external: dict[str, str | None] | None = None,
) -> list[str]:
    if not fpath.exists():
        return [f"{fpath}: File does not exist"]
    if seen_external is None:
        seen_external = {}
    if fpath.suffix == ".md":
        return check_markdown_links(
            fpath.read_text(encoding="utf-8"),
            fpath,
            broken_adk_map,
            online=online,
            seen_external=seen_external,
        )
    if fpath.suffix == ".ipynb":
        try:
            nb = json.loads(fpath.read_text(encoding="utf-8"))
        except Exception as exc:
            return [f"{fpath}: Invalid notebook JSON: {exc}"]
        errs: list[str] = []
        for cell in nb.get("cells", []):
            if cell.get("cell_type") == "markdown":
                src = "".join(cell.get("source", []))
                errs.extend(
                    check_markdown_links(
                        src,
                        fpath,
                        broken_adk_map,
                        online=online,
                        seen_external=seen_external,
                    )
                )
        return errs
    return []


def expand_targets(raw_items: Sequence[str]) -> list[Path]:
    targets: list[Path] = []
    for raw in raw_items:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if not child.is_file() or child.suffix not in {".md", ".ipynb"}:
                    continue
                if any(part in SKIP_DIR_NAMES for part in child.parts):
                    continue
                child_posix = child.resolve().as_posix()
                if "tests/fixtures/" in child_posix or "learning/shared/templates/" in child_posix:
                    continue
                targets.append(child)
        else:
            targets.append(p)
    return targets


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate relative and external links across Markdown and Notebooks.")
    parser.add_argument("files", nargs="*", help="Explicit files or directories to check (defaults to git ls-files)")
    parser.add_argument("--workshop", type=str, default=None, help="Scope check to a single workshop name or path")
    parser.add_argument("--relative-only", action="store_true", default=True, help="Check relative & mapped links offline")
    parser.add_argument("--online", action="store_true", help="Also verify external HTTP/HTTPS links live")
    args = parser.parse_args(argv)

    broken_adk_map = load_broken_adk_urls()

    if args.files:
        targets = expand_targets(args.files)
    else:
        cmd = [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard"]
        if args.workshop:
            wpath = args.workshop if args.workshop.startswith("workshops/") else f"workshops/{args.workshop}"
            cmd.append(wpath)
        out = subprocess.check_output(cmd, cwd=REPO_ROOT, text=True).splitlines()  # noqa: S603
        targets = [
            REPO_ROOT / f
            for f in out
            if (f.endswith(".md") or f.endswith(".ipynb"))
            and not f.startswith(("tests/fixtures/", ".agents/", "learning/shared/templates/"))
            and (REPO_ROOT / f).exists()
        ]

    seen_external: dict[str, str | None] = {}
    all_errors: list[str] = []
    for t in targets:
        all_errors.extend(check_file(t, broken_adk_map, online=args.online, seen_external=seen_external))

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} link error(s) across {len(targets)} scanned files.", file=sys.stderr)
        return 1

    print(f"OK: 0 link errors across {len(targets)} scanned files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
