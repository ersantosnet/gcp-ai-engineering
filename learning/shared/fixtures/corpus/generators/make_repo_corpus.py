"""Build the frozen "this repository" text corpus used by Folders 07, 08 and 13 (and their mini-projects).

Why a frozen snapshot instead of reading the live repository?
    * ⚡ express notebooks must run alone in a fresh copy of ``learning/`` (quality gate Q17), where the rest of the
      repository does not exist.
    * Labeled retrieval queries (``repo_docs_queries.jsonl``) and every number quoted in a README must not change
      each time someone edits a workshop README.

What it contains (all read from the **committed** ``HEAD`` revision, never from uncommitted working-tree edits):
    * ``repo_docs.jsonl`` — the top-level ``README.md`` files of the repository, ``demos/*`` and ``workshops/*``
      (plus ``ai-apps/`` and ``research/``): one JSON object per file.
    * ``repo_code.jsonl`` — Python sources from ``demos/`` (sorted by path, files ≤ 25 KB, capped at ~160 KB total).
    * ``MANIFEST.json`` — source commit, per-file byte counts and SHA-256 digests, redaction counts.

Each record: ``{"path", "title", "kind", "n_bytes", "sha256", "text"}``.

Secret hygiene (AGENTS.md §4): every text is scanned for credential-like strings (Google API keys, OAuth tokens,
private keys, service-account e-mails, lab project IDs). Matches are replaced by ``<redacted:NAME>`` and counted in
the manifest; the committed sources are already public, so this is defense in depth.

Regenerate (from the repository root)::

    uv run --project learning --offline python learning/shared/fixtures/corpus/generators/make_repo_corpus.py

The output is deterministic for a given commit (sorted paths, sorted JSON keys).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE.parent
GENERATOR_VERSION = 1

DOC_PATTERN = re.compile(r"^(README\.md|(demos|workshops|ai-apps|research)/([^/]+/)?README\.md)$")
CODE_PREFIX = "demos/"
CODE_MAX_FILE_BYTES = 25_000
CODE_MAX_TOTAL_BYTES = 160_000

SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "oauth_access_token": re.compile(r"ya29\.[0-9A-Za-z_\-]{10,}"),
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "service_account_email": re.compile(r"[A-Za-z0-9._\-]+@[A-Za-z0-9\-]+\.iam\.gserviceaccount\.com"),
    "lab_project_id": re.compile(r"qwiklabs-gcp-[0-9a-z\-]+"),
}


def git(*args: str, cwd: Path) -> str:
    # Fixed executable and read-only subcommands (rev-parse, ls-tree, show) with arguments built in this file.
    return subprocess.run(  # noqa: S603
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True  # noqa: S607
    ).stdout


def repo_root() -> Path:
    return Path(git("rev-parse", "--show-toplevel", cwd=HERE).strip())


def committed_text(root: Path, path: str) -> str:
    return git("show", f"HEAD:{path}", cwd=root)


def redact(text: str, counts: dict[str, int]) -> str:
    for name, pattern in SECRET_PATTERNS.items():
        text, n = pattern.subn(f"<redacted:{name}>", text)
        if n:
            counts[name] = counts.get(name, 0) + n
    return text


def title_of(path: str, text: str) -> str:
    if path.endswith(".md"):
        for line in text.splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    return path


def record(path: str, kind: str, text: str) -> dict:
    data = text.encode("utf-8")
    return {
        "path": path,
        "title": title_of(path, text),
        "kind": kind,
        "n_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "text": text,
    }


def main() -> int:
    root = repo_root()
    commit = git("rev-parse", "--short=12", "HEAD", cwd=root).strip()
    tracked = sorted(git("ls-tree", "-r", "--name-only", "HEAD", cwd=root).splitlines())
    counts: dict[str, int] = {}

    docs = [
        record(p, "docs", redact(committed_text(root, p), counts))
        for p in tracked
        if DOC_PATTERN.match(p)
    ]

    code: list[dict] = []
    total = 0
    for p in tracked:
        if not (p.startswith(CODE_PREFIX) and p.endswith(".py")):
            continue
        text = committed_text(root, p)
        n = len(text.encode("utf-8"))
        if n == 0 or n > CODE_MAX_FILE_BYTES or total + n > CODE_MAX_TOTAL_BYTES:
            continue
        code.append(record(p, "code", redact(text, counts)))
        total += n

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, rows in (("repo_docs.jsonl", docs), ("repo_code.jsonl", code)):
        with (OUT_DIR / name).open("w", encoding="utf-8", newline="\n") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    manifest = {
        "generator": "learning/shared/fixtures/corpus/generators/make_repo_corpus.py",
        "generator_version": GENERATOR_VERSION,
        "source_commit": commit,
        "redactions": counts,
        "docs": {"files": len(docs), "bytes": sum(r["n_bytes"] for r in docs),
                 "sha256": {r["path"]: r["sha256"] for r in docs}},
        "code": {"files": len(code), "bytes": sum(r["n_bytes"] for r in code),
                 "sha256": {r["path"]: r["sha256"] for r in code}},
    }
    (OUT_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"docs: {len(docs)} files, {manifest['docs']['bytes']:,} bytes")
    print(f"code: {len(code)} files, {manifest['code']['bytes']:,} bytes")
    print(f"redactions: {counts or 'none'} · source commit {commit}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
