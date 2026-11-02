#!/usr/bin/env python3
"""Check that every relative link in Markdown files and notebook Markdown cells resolves.

* Relative file links (``[x](../02-supervised-learning/README.md)``) must exist on disk.
* In-page anchors (``[x](#some-heading)``) must match a heading slug in the same document.
* ``file://`` links are rejected (they only work on one machine).
* ``http(s)://`` links are skipped by default; ``--external`` checks them with HTTP HEAD/GET
  (needs network).

Example::

    uv run python shared/tools/check_links.py 01-exploratory-data-analysis README.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import _ALWAYS_SKIPPED, walk_files  # noqa: E402

LINK_RE = re.compile(r"(?<!!)\[(?P<text>[^\]]*)\]\((?P<target>[^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMG_RE = re.compile(r"!\[[^\]]*\]\((?P<target>[^)\s]+)\)")
HTML_HREF_RE = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*["'](?P<target>[^"']+)["']""", re.IGNORECASE)
HTML_SRC_RE = re.compile(r"""<img\b[^>]*?\bsrc\s*=\s*["'](?P<target>[^"']+)["']""", re.IGNORECASE)
HEADING_RE = re.compile(r"^(#{1,6})\s+(?P<title>.+?)\s*#*\s*$", re.MULTILINE)
CODE_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")


def github_slug(title: str) -> str:
    """Approximate GitHub's heading anchor algorithm."""
    title = re.sub(r"<[^>]+>", "", title)
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)  # links -> text
    title = title.replace("`", "").strip().lower()
    title = re.sub(r"[^\w\- ]", "", title, flags=re.UNICODE)
    return title.replace(" ", "-")


def _markdown_docs(path: Path) -> list[tuple[str, str]]:
    """(label, markdown_text) pairs for a .md file or the Markdown cells of a notebook."""
    if path.suffix == ".md":
        return [(str(path), path.read_text(encoding="utf-8"))]
    if path.suffix == ".ipynb":
        nb = json.loads(path.read_text(encoding="utf-8"))
        text = "\n\n".join("".join(c["source"]) if isinstance(c["source"], list) else c["source"]
                           for c in nb.get("cells", []) if c.get("cell_type") == "markdown")
        return [(str(path), text)]
    return []


def check_file(path: Path, *, external: bool, errors: list[str], seen_external: dict[str, bool]) -> int:
    count = 0
    for label, text in _markdown_docs(path):
        stripped = INLINE_CODE_RE.sub("", CODE_FENCE_RE.sub("", text))
        slugs = {github_slug(m.group("title")) for m in HEADING_RE.finditer(CODE_FENCE_RE.sub("", text))}
        targets = (
            [m.group("target") for m in LINK_RE.finditer(stripped)]
            + [m.group("target") for m in IMG_RE.finditer(stripped)]
            + [m.group("target") for m in HTML_HREF_RE.finditer(stripped)]
            + [m.group("target") for m in HTML_SRC_RE.finditer(stripped)]
        )
        for target in targets:
            count += 1
            if target.startswith(("mailto:", "tel:")):
                continue
            if target.startswith("file://"):
                errors.append(f"❌ {label}: file:// link is not portable → {target}")
                continue
            if target.startswith(("http://", "https://")):
                if external:
                    ok = seen_external.get(target)
                    if ok is None:
                        ok = _url_ok(target)
                        seen_external[target] = ok
                    if not ok:
                        errors.append(f"❌ {label}: external link failed → {target}")
                continue
            if target.startswith("#"):
                if target[1:] not in slugs:
                    errors.append(f"❌ {label}: no heading for anchor {target}")
                continue
            file_part = target.split("#", 1)[0].split("?", 1)[0]
            if not file_part:
                continue
            resolved = (path.parent / file_part).resolve()
            if not resolved.exists():
                errors.append(f"❌ {label}: broken relative link → {target}")
    return count


def _url_ok(url: str) -> bool:
    headers = {"User-Agent": "Mozilla/5.0 (learning link checker)"}
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers=headers)  # noqa: S310 - http(s) only
            with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310 - http(s) only
                if resp.status < 400:
                    return True
        except urllib.error.HTTPError as exc:
            # LinkedIn edge servers return HTTP 999 to unauthenticated automated Python clients.
            if exc.code == 999 and host in {"www.linkedin.com", "linkedin.com"}:
                return True
            continue
        except Exception:  # noqa: BLE001, S112 - try the next method
            continue
    return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--external", action="store_true", help="also check http(s) links (network)")
    args = ap.parse_args(argv)
    files: list[Path] = []
    for raw in args.paths:
        p = Path(raw).resolve()
        if p.is_dir():
            # Templates contain placeholder links that only resolve once copied into a folder.
            files += walk_files(p, {".md", ".ipynb"}, skip_dirs=_ALWAYS_SKIPPED | {"templates"})
        elif p.exists():
            files.append(p)
    errors: list[str] = []
    seen: dict[str, bool] = {}
    total = sum(check_file(f, external=args.external, errors=errors, seen_external=seen) for f in files)
    for e in errors:
        print(e)
    print(f"\nChecked {total} link(s) in {len(files)} file(s): {len(errors)} broken")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
