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
"""Public/private repository boundary and local-path leak guards."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.conftest import make_unittest_loader
from tools import verify_workshop

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
MD_REF_DEF_RE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?([^>\s]+)>?", re.MULTILINE)
HTML_HREF_RE = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', re.IGNORECASE)
HTML_SRC_RE = re.compile(r'<img\b[^>]*?\bsrc=["\']([^"\']+)["\']', re.IGNORECASE)

HARNESS_DIR_PREFIXES = (
    ".gemini/",
    ".agents/",
    "_agents/",
    "docs/guides/",
    "docs/url-manifests/",
)
HARNESS_ROOT_FILES = frozenset({"AGENTS.md", "GEMINI.md", "CLAUDE.md"})
HUB_POINTER_FILENAME = ".notebooklm-hub.json"

AUTHORING_TOKEN = ".authoring" + "/"
AUTHORING_DIR_PREFIX = "learning/" + AUTHORING_TOKEN

RULE_C_NEEDLES: tuple[tuple[str, str], ...] = (
    ("corp_email_domain", "@" + "google" + ".com"),
    ("overlay_dir", "battle" + "-" + "overlays"),
    ("jetski_state_dir", "/." + "gemini/" + "jetski/"),
)

RULE_D_NEEDLES: tuple[tuple[str, str], ...] = (
    ("workstation_abs_prefix", "/" + "usr/" + "local/" + "google/"),
    ("workstation_tilde_prefix", "~/" + "repos" + "-dev/"),
    ("nlm_unavailable_banner", "NotebookLM " + "Grounding " + "Unavailable"),
    ("nlm_status_banner", "NotebookLM " + "Grounding " + "Status"),
    ("nlm_refreshed_banner", "NotebookLM " + "authentication was refreshed"),
    ("nlm_login_cmd", "notebooklm " + "login"),
)
RULE_D_ALLOWLIST = frozenset({"learning/shared/fixtures/corpus/repo_docs.jsonl"})


def _tracked_files(repo_root: Path) -> list[str]:
    out = subprocess.run(  # noqa: S603, RUF100
        [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=repo_root,
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")
    return [rel for rel in out.split("\0") if rel]


def _require_git_checkout(repo_root: Path) -> list[str]:
    if not (repo_root / ".git").exists():
        pytest.skip("Repository .git metadata not present in archive export")
    return _tracked_files(repo_root)


def find_authoring_retirement_violations(repo_root: Path = REPO_ROOT) -> list[str]:
    violations: list[str] = []
    authoring_dir = repo_root / AUTHORING_DIR_PREFIX.rstrip("/")
    seen_authoring: set[str] = set()
    if authoring_dir.exists():
        rel_files = sorted(
            p.relative_to(repo_root).as_posix()
            for p in authoring_dir.rglob("*")
            if p.is_file()
        )
        if rel_files:
            for rel in rel_files:
                seen_authoring.add(rel)
                violations.append(f"{rel}: file inside retired {AUTHORING_DIR_PREFIX}")
        else:
            violations.append(f"{AUTHORING_DIR_PREFIX}: retired directory exists")
    for rel in _tracked_files(repo_root):
        if rel.startswith(AUTHORING_DIR_PREFIX):
            if rel not in seen_authoring:
                violations.append(f"{rel}: tracked file inside retired {AUTHORING_DIR_PREFIX}")
            continue
        if rel.startswith("learning/") and rel.endswith(".md"):
            path = repo_root / rel
            if path.is_file() and AUTHORING_TOKEN in path.read_text(encoding="utf-8"):
                violations.append(f"{rel}: tracked learning Markdown mentions {AUTHORING_TOKEN}")
    return violations


def find_private_harness_link_violations(repo_root: Path = REPO_ROOT) -> list[str]:
    violations: list[str] = []
    root_resolved = repo_root.resolve()
    for rel in _tracked_files(repo_root):
        if not rel.endswith(".md") or rel.startswith("tests/"):
            continue
        path = repo_root / rel
        if not path.is_file():
            continue
        cleaned = INLINE_CODE_RE.sub("", FENCED_CODE_RE.sub("", path.read_text(encoding="utf-8")))
        for regex in (MD_LINK_RE, MD_REF_DEF_RE, HTML_HREF_RE, HTML_SRC_RE):
            for match in regex.finditer(cleaned):
                raw = match.group(1).strip().strip("<>")
                if not raw or raw.startswith(
                    ("#", "http://", "https://", "mailto:", "data:", "javascript:", "file://")
                ):
                    continue
                target_part = raw.split("#", 1)[0].split("?", 1)[0]
                if not target_part:
                    continue
                resolved = (path.resolve().parent / target_part).resolve()
                try:
                    rel_target = resolved.relative_to(root_resolved).as_posix()
                except ValueError:
                    continue
                if rel_target in HARNESS_ROOT_FILES or any(
                    rel_target == prefix.rstrip("/") or rel_target.startswith(prefix)
                    for prefix in HARNESS_DIR_PREFIXES
                ):
                    violations.append(f"{rel}: link {raw!r} resolves to private harness path {rel_target!r}")
    return violations


def find_identity_or_overlay_violations(repo_root: Path = REPO_ROOT) -> list[str]:
    violations: list[str] = []
    for rel in _tracked_files(repo_root):
        if rel.startswith("tests/"):
            continue
        path = repo_root / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, needle in RULE_C_NEEDLES:
            count = (text.lower() if label == "corp_email_domain" else text).count(needle)
            if count:
                violations.append(f"{rel}: {count} occurrence(s) of {label}")
    return violations


def find_learning_workstation_or_banner_violations(repo_root: Path = REPO_ROOT) -> list[str]:
    violations: list[str] = []
    for rel in _tracked_files(repo_root):
        if not rel.startswith("learning/") or rel in RULE_D_ALLOWLIST:
            continue
        path = repo_root / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, needle in RULE_D_NEEDLES:
            count = text.count(needle)
            if count:
                violations.append(f"{rel}: {count} occurrence(s) of {label}")
    return violations


def find_hub_pointer_violations(repo_root: Path = REPO_ROOT) -> list[str]:
    violations: list[str] = []
    for rel in _tracked_files(repo_root):
        if Path(rel).name == HUB_POINTER_FILENAME:
            violations.append(
                f"{rel}: tracked or unexcluded {HUB_POINTER_FILENAME} pointer is forbidden in public repo"
            )
    return violations


def test_rule_a_learning_authoring_retired() -> None:
    _require_git_checkout(REPO_ROOT)
    assert find_authoring_retirement_violations(REPO_ROOT) == []


def test_rule_b_no_relative_links_into_private_harness() -> None:
    _require_git_checkout(REPO_ROOT)
    assert find_private_harness_link_violations(REPO_ROOT) == []


def test_rule_c_no_account_identity_or_overlay_leaks() -> None:
    _require_git_checkout(REPO_ROOT)
    assert find_identity_or_overlay_violations(REPO_ROOT) == []


def test_rule_d_no_learning_workstation_paths_or_grounding_banners() -> None:
    _require_git_checkout(REPO_ROOT)
    assert find_learning_workstation_or_banner_violations(REPO_ROOT) == []


def test_rule_e_no_private_keys_or_service_account_keys() -> None:
    tracked_rel_paths = _require_git_checkout(REPO_ROOT)
    violations: list[str] = []
    for rel in tracked_rel_paths:
        path = REPO_ROOT / rel
        if not path.is_file():
            continue
        violations.extend(
            verify_workshop.find_credential_content_violations(path, repo_root=REPO_ROOT)
        )
    assert violations == []


def test_rule_f_no_tracked_notebooklm_hub_pointer() -> None:
    _require_git_checkout(REPO_ROOT)
    assert find_hub_pointer_violations(REPO_ROOT) == []


load_tests = make_unittest_loader(__file__)
