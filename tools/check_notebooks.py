"""Jupyter Notebook Hygiene, Boilerplate & Syntax Validator (`tools/check_notebooks.py`).

Checks:
1. Valid JSON structure with `nbformat == 4`, `nbformat_minor >= 4`, and `>= 4` cells.
2. Valid unique `id` fields on all cells when `nbformat_minor >= 5` (zero `MissingIDFieldWarning`).
3. `Cell 0` (`code`): `tags` includes `"license"`, `cellView == "form"`, comment-only Apache-2.0 text
   starting with `# @title Copyright & License (click to expand)` + `Eri Santos` + LinkedIn URL.
4. `Cell 1` (`markdown`): contains `# ` H1 (allowing optional pre-H1 breadcrumbs), non-floating `<table>` launch badge bar targeting
   `ersantosnet/gcp-ai-engineering` (`main`) at exact repo-relative path with expected workshop badge
   tier (`5` / `4` / `2`), and **exactly one** clickable `**Author:** [Eri Santos](...)` attribution.
5. `Cell 2` (`code`): `tags` includes `"setup"`.
6. Clean unexecuted code cells (`outputs == []` and `execution_count is None`) when required.
7. Zero internal grounding-notebook tool strings (case-insensitive) in student-facing `workshops/` notebooks.
8. Valid Python AST + bytecode compilation (`compile()`) in non-magic Python code cells and zero unguarded `__file__` loads.
9. Executed output hygiene (`check_executed_output_hygiene`): `Cell 0` empty outputs, zero untagged `error` outputs on `Cell 1+`,
   and zero leaked OAuth/API tokens, internal emails, home directory paths, `go/` links, local `file:` URIs, prohibited tool strings,
   or unmasked GCP project/billing IDs.
"""

from __future__ import annotations

import argparse
import ast
import functools
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import warnings
from collections.abc import Mapping, Sequence
from pathlib import Path

try:
    import nbformat
except ModuleNotFoundError:  # Allow /usr/bin/python3 stdlib-only execution
    nbformat = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"

AUTHOR_NAME = "Eri Santos"
AUTHOR_LINKEDIN = "https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/"
AUTHOR_MARKDOWN = f"**Author:** [{AUTHOR_NAME}]({AUTHOR_LINKEDIN})"
DEFAULT_REPO_SLUG = "ersantosnet/gcp-ai-engineering"
DEFAULT_BRANCH = "main"

CELL_ID_RE = re.compile(r"^[a-zA-Z0-9-_]{1,64}$")
FLOATING_TABLE_RE = re.compile(r"<table\b[^>]*\balign\s*=", re.IGNORECASE)
FIRST_TABLE_RE = re.compile(r"<table\b[^>]*>.*?</table>", re.DOTALL | re.IGNORECASE)
TABLE_HREF_RE = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', re.IGNORECASE)
ASSIGN_BANG_RE = re.compile(r"^(\s*[a-zA-Z_]\w*(?:\s*,\s*[a-zA-Z_]\w*)*\s*=\s*)!(?!=)(.*)$")
LINE_MAGIC_RE = re.compile(r"^%(?:%|[a-zA-Z_])")
PYTHON_CELL_MAGICS = frozenset({"%%time", "%%timeit", "%%capture", "%%python", "%%python3"})

WORKSHOP_EXPECTED_BADGES: dict[str, int] = {
    "bigquery-ai-ml-bigframes": 5,
    "bigquery-graph": 5,
    "apache-spark-ml": 5,
    "gcp-lakehouse-architecture": 5,
    "knowledge-catalog-conversational-ai": 5,
    "open-knowledge-format": 5,
    "agent-platform-mlops": 4,
    "model-armor": 4,
    "ai-native-harness-engineering": 4,
    "machine-learning": 2,
}
ALLOW_EXECUTED_OUTPUTS_WORKSHOPS: frozenset[str] = frozenset(
    {
        "apache-spark-ml",
        "bigquery-ai-ml-bigframes",
        "gcp-lakehouse-architecture",
        "knowledge-catalog-conversational-ai",
        "open-knowledge-format",
    }
)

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
    ".terraform",
    ".adk",
})

TEXT_OUTPUT_MIMES = (
    "text/plain",
    "text/html",
    "text/markdown",
    "text/latex",
    "image/svg+xml",
    "application/json",
    "application/javascript",
)
ANSI_CSI_RE = re.compile(r"\x1b\[[0-9:;<=>?]*[ -/]*[@-~]")
ANSI_OSC_RE = re.compile(r"\x1b\]([^\x07\x1b]*)(?:\x07|\x1b\\)")
ANSI_ESCAPE_RE = re.compile(r"\x1b(?:\[[0-9:;<=>?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\))")
ANSI_RUN_RE = re.compile(r"((?:\x1b\[[0-9:;<=>?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\))+)")
_CSI_SGR_RE = re.compile(r"\x1b\[([0-9:;<=>?]*)m")
OAUTH_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])ya29\.[A-Za-z0-9._-]{8,}")
GOOGLE_API_KEY_RE = re.compile(r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]{16,}")
LEAKED_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9][A-Za-z0-9._%+-]*@(?:[A-Za-z0-9.-]+\.)?(?:"
    r"altostrat\.com|"
    r"[g]oogle\.com|"
    r"[g]ooglers\.com|"
    r"(?:iam|developer|appspot|cloudservices|cloudbuild)\.gserviceaccount\.com"
    r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)
PROHIBITED_GROUNDING_TOOL_NAME = "Notebook" + "LM"
HOME_PATH_RE = re.compile(
    r"/usr/local/[g]oogle/home(?:/\S*|(?![A-Za-z0-9._-]))"
    + r"|(?<![A-Za-z0-9])/Users/(?!(?:user|username|your-user|your_user|your-username|example)\b)[A-Za-z0-9._-]+(?:/\S*)?"
    + r"|(?<![A-Za-z0-9])/home/(?!(?:jupyter|dataproc|spark|conda|ubuntu|debian|user|runner|colab)\b)[A-Za-z0-9._-]+(?:/\S*)?"
    + r"|(?i:(?<![A-Za-z0-9])[A-Za-z0-9-]+(?:-dev-env)?\.c\.[g]ooglers\.com(?![A-Za-z0-9-]))"
)
INTERNAL_GOLINK_RE = re.compile(r"(?:(?<![A-Za-z0-9._/-])|(?<=://))go/[a-zA-Z0-9][a-zA-Z0-9_-]{2,}\b")
BLOCKED_PROJECT_RE = re.compile(
    r"(?<![a-z0-9])(?:gcp-ai-[e]ng|[e]risantos|l40[0])-[a-z0-9-]+(?![a-z0-9-])",
    re.IGNORECASE,
)
KNOWN_PROJECT_ID_RE = BLOCKED_PROJECT_RE
GCP_RESOURCE_PROJECT_RE = re.compile(
    r"(?<![A-Za-z0-9])projects/([a-z][a-z0-9-]{3,61}[a-z0-9])(?=/|(?![a-z0-9-]|[*]{2,}[a-z0-9]))",
    re.IGNORECASE,
)
GCS_WORKSHOP_BUCKET_RE = re.compile(
    r"(?<![A-Za-z0-9])gs://([a-z][a-z0-9-]{3,61}[a-z0-9])-(?:spark-staging|lakehouse)(?![A-Za-z0-9-])",
    re.IGNORECASE,
)
BILLING_ACCOUNT_RE = re.compile(
    r"(?<![A-Za-z0-9])billingAccounts/([A-Za-z0-9-]{6,})(?![A-Za-z0-9-]|[*]{2,}[A-Za-z0-9])",
    re.IGNORECASE,
)
BARE_BILLING_ID_RE = re.compile(
    r"(?<![A-Za-z0-9])(?=[0-9A-F-]*\d)([0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6})(?![A-Za-z0-9-])"
)
SAFE_PLACEHOLDER_BILLING_IDS = frozenset({
    "000000-000000-000000",
    "012345-6789ab-cdef01",
    "xxxxxx-xxxxxx-xxxxxx",
    "my-billing-account",
    "your-billing-account",
    "example-billing-id",
})
FILE_URI_OUTPUT_RE = re.compile(r"(?<![A-Za-z0-9])" + "file:" + r"//+(?=/)", re.IGNORECASE)
SAFE_PUBLIC_OR_PLACEHOLDER_PROJECTS = frozenset({
    "my-project-id",
    "my-project",
    "my-gcp-project-id",
    "my-demo-gcp-project",
    "your-project-id",
    "your-project",
    "your-gcp-project-id",
    "project-id",
    "example-project",
    "example-project-id",
    "test-project",
    "demo-project",
    "sample-project",
    "placeholder-project",
    "redacted-project",
    "enterprise-mlops-prod",
    "bigquery-public-data",
    "dataplex-types",
    "biglake-public-data",
    "lakehouse-public-data",
    "biglake-public-nyc-taxi-iceberg",
    "cloud-samples-data",
    "deeplearning-platform-release",
    "debian-cloud",
    "ubuntu-os-cloud",
})
_BYSTANDER_WORD_RE = re.compile(r"^[A-Z][a-z]{1,15}$")
_SAFE_PROJECTS_ALT = "|".join(
    re.escape(p) for p in sorted(SAFE_PUBLIC_OR_PLACEHOLDER_PROJECTS, key=len, reverse=True)
)
_SAFE_BILLING_ALT = "|".join(
    re.escape(b) for b in sorted(SAFE_PLACEHOLDER_BILLING_IDS, key=len, reverse=True)
)
_SAFE_CONTAINER_USERS = frozenset({
    "jupyter",
    "dataproc",
    "spark",
    "conda",
    "ubuntu",
    "debian",
    "user",
    "runner",
    "colab",
})
_SAFE_MAC_USERS = frozenset({
    "user",
    "username",
    "your-user",
    "your_user",
    "your-username",
    "example",
})
_SHIELD_GCS_BUCKET_RE = re.compile(
    rf"gs://(?:[a-z0-9-]*\*{{2,}}[a-z0-9-]*|{_SAFE_PROJECTS_ALT})-(?:spark-staging|lakehouse)",
    re.IGNORECASE,
)
_SHIELD_GCP_PROJECT_RE = re.compile(
    rf"projects/(?:[a-z0-9-]*\*{{2,}}[a-z0-9][a-z0-9-]*|{_SAFE_PROJECTS_ALT})",
    re.IGNORECASE,
)
_SHIELD_BILLING_ACC_RE = re.compile(
    rf"billingAccounts/(?:[A-Za-z0-9-]*\*{{2,}}[A-Za-z0-9][A-Za-z0-9-]*|{_SAFE_BILLING_ALT})",
    re.IGNORECASE,
)
_SHIELD_BARE_BILLING_RE = re.compile(rf"(?:{_SAFE_BILLING_ALT})", re.IGNORECASE)
_SHIELD_SAFE_HOME_RE = re.compile(
    r"/home/(?:jupyter|dataproc|spark|conda|ubuntu|debian|user|runner|colab)"
    r"|/Users/(?:your-username|your-user|your_user|username|example|user)"
)
_SHIELD_REPO_SLUG_RE = re.compile(
    r"ersantosnet/gcp-ai-engineering|eri-santos-mba-pmp-71a24b14",
    re.IGNORECASE,
)
_PROJ_TPL_STR = (
    r"(?:proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|your[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|my[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?"
    r"|example[-_]proj(?:ect)?(?:[-_](?:id|num(?:ber)?))?)"
)
TPL_NAME = (
    rf"(?:{_PROJ_TPL_STR}"
    r"|sa(?:[-_](?:name|id|email|var))?"
    r"|service[-_]account|account"
    r"|user(?:[-_]?name)?|ldap|owner|email|env)"
)
_TPL_NAME_RE = re.compile(rf"^{TPL_NAME}$", re.IGNORECASE)
_BRACKETED_PROJ_TPL_STR = rf"(?:\{{{_PROJ_TPL_STR}\}}|<{_PROJ_TPL_STR}>)"
_BRACKETED_PROJ_TPL_RE = re.compile(rf"^{_BRACKETED_PROJ_TPL_STR}$", re.IGNORECASE)
_INTERNAL_EMAIL_MASK_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._+-]*\*{3,}[A-Za-z0-9._+-]*[A-Za-z0-9]$"
)
_SAFE_TEMPLATE_GSA_LOCAL_RE = re.compile(
    rf"^(?:(?:service-)?0{{6,20}}(?:-compute)?"
    rf"|(?:service-)?(?:project[-_]num(?:ber)?|your[-_]project[-_]num(?:ber)?)(?:-compute)?"
    rf"|(?:service-)?{_BRACKETED_PROJ_TPL_STR}(?:-[a-z]{{2,16}})?)$",
    re.IGNORECASE,
)
_SAFE_PLACEHOLDER_LOCAL_RE = re.compile(
    rf"^(?:[A-Za-z0-9]|\{{{TPL_NAME}\}}|<{TPL_NAME}>)(?:[A-Za-z0-9._%+-]|\{{{TPL_NAME}\}}|<{TPL_NAME}>)*$",
    re.IGNORECASE,
)
_GCP_SA_DOMAIN_RE = re.compile(r"^gcp-sa-[a-z0-9-]+\.iam\.gserviceaccount\.com$")
_EXAMPLE_DOMAIN_RE = re.compile(r"^(?:[a-z0-9.-]+\.)?example\.(?:com|org|net|invalid)$")
_MASKED_GSA_PROJ_RE = re.compile(r"^[a-z0-9-]*\*{3,}[a-z0-9-]*$")

_EMAIL_LOCAL_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.*_%+-"
)
_BLOCKED_PROJ_PREFIXES = ("gcp-ai-" + "eng-", "eri" + "santos-", "l40" + "0-")
_FILE_URI_PREFIX = "file:" + "//"
_GCP_COLLECTION_GUARD = (
    r"(?:locations|zones|regions|datasets|tables|models|jobs|batches|sessions"
    r"|clusters|topics|subscriptions|buckets|secrets|instances|global)(?:/|$)"
)
_GCP_COLLECTION_GUARD_RE = re.compile(_GCP_COLLECTION_GUARD, re.IGNORECASE)
_SHIELD_SAFE_ENTITY_RE = re.compile(
    r"(?:folders|organizations)/000000000000", re.IGNORECASE
)
_CONCAT_OTHER_PREFIXES = (
    "gs://",
    "billingaccounts/",
    _FILE_URI_PREFIX,
    "http://",
    "https://",
    "sc://",
    "s3://",
    "bq://",
    "ya29.",
    "aiza",
    "ghp_",
    "gho_",
    "github_pat_",
    "go/",
)
_CONCAT_URI_STARTS = _CONCAT_OTHER_PREFIXES
_CONCAT_STOP_PAT = (
    rf"(?!(?<!-)(?:projects/(?!{_GCP_COLLECTION_GUARD})[a-z]"
    r"|billingaccounts/|gs://|sc://|s3://|bq://|go/[a-z0-9][a-z0-9_-]{2,}|"
    + "file:"
    + r"//|https?://|ya29\.|aiza|gh[po]_|github_pat_))"
)
_CONCAT_NEXT_EMAIL_RE = re.compile(
    r"(?:[A-Za-z0-9*]|(?:\{[A-Za-z0-9_-]+\}|<[A-Za-z0-9_-]+>))"
    r"[A-Za-z0-9.*_%+-{}<>]*@[A-Za-z0-9.{}_<>-]+\.[A-Za-z]{2,}"
)
_PREV_EMAIL_DOM_RE = re.compile(
    r"(?:[A-Za-z0-9-]+\.)+?(?:com|org|net|edu|gov|mil|int|io|dev|ai|co|app|cloud|invalid|internal|local|test|example)(?=[A-Za-z0-9*_{<])",
    re.IGNORECASE,
)
_CAND_OAUTH_RE = re.compile(r"ya29\.[A-Za-z0-9._-]{8,}")
_CAND_GKEY_RE = re.compile(r"AIza[0-9A-Za-z_-]{16,}")
_CAND_EMAIL_DOMAIN_RE = re.compile(
    rf"@(?:(?:{_BRACKETED_PROJ_TPL_STR}|[A-Za-z0-9.*-]+)\.)*(?:"
    r"altostrat\.com|"
    r"[g]oogle\.com|"
    r"[g]ooglers\.com|"
    r"(?:iam|developer|appspot|cloudservices|cloudbuild)\.gserviceaccount\.com"
    r")",
    re.IGNORECASE,
)
_CAND_GOOGLE_HOME_RE = re.compile(r"/usr/local/[g]oogle/home(?:/[^\s\x00]*)?")
_CAND_UNIX_HOME_RE = re.compile(r"/(Users|home)/([A-Za-z0-9._-]+)(?:/[^\s\x00]*)?")
_CAND_CLOUDTOP_SUFFIX_RE = re.compile(r"\.c\.[g]ooglers\.com", re.IGNORECASE)
_CAND_GOLINK_RE = re.compile(r"go/[a-zA-Z0-9][a-zA-Z0-9_-]{2,}")
_CAND_BLOCKED_PROJ_RE = re.compile(
    r"(?:gcp-ai-[e]ng|[e]risantos|l40[0])-[a-z0-9-]+",
    re.IGNORECASE,
)
_CAND_GCP_RES_PROJ_RE = re.compile(
    rf"projects/([a-z](?:{_CONCAT_STOP_PAT}[a-z0-9-])*)",
    re.IGNORECASE,
)
_CAND_GCS_BUCKET_RE = re.compile(
    r"gs://([a-z][a-z0-9-]{3,61}[a-z0-9])-(?:spark-staging|lakehouse)",
    re.IGNORECASE,
)
_CAND_BILLING_ACC_RE = re.compile(
    rf"billingAccounts/((?:{_CONCAT_STOP_PAT}[A-Za-z0-9-]){{6,}})",
    re.IGNORECASE,
)
_CAND_BARE_BILLING_SEQ_RE = re.compile(r"(?:[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6})+")
_CAND_FILE_URI_RE = re.compile("file:" + r"//+(?=/)", re.IGNORECASE)


def _is_safe_template_gsa_domain(domain: str) -> bool:
    low_dom = domain.lower()
    if low_dom in {
        "developer.gserviceaccount.com",
        "cloudservices.gserviceaccount.com",
        "cloudbuild.gserviceaccount.com",
        "appspot.gserviceaccount.com",
    }:
        return True
    return bool(_GCP_SA_DOMAIN_RE.fullmatch(low_dom))


def _is_safe_placeholder_gsa_domain(domain: str) -> bool:
    low_dom = domain.lower()
    if not low_dom.endswith(".iam.gserviceaccount.com"):
        return False
    proj_part = low_dom[: -len(".iam.gserviceaccount.com")]
    return bool(
        proj_part in SAFE_PUBLIC_OR_PLACEHOLDER_PROJECTS
        or _BRACKETED_PROJ_TPL_RE.fullmatch(proj_part)
    )


def _domain_allows_masked_local(low_dom: str) -> bool:
    if any(bp in low_dom for bp in _BLOCKED_PROJ_PREFIXES):
        return False
    if low_dom.endswith(".iam.gserviceaccount.com"):
        proj_part = low_dom[: -len(".iam.gserviceaccount.com")]
        return bool(
            _is_safe_template_gsa_domain(low_dom)
            or _is_safe_placeholder_gsa_domain(low_dom)
            or _MASKED_GSA_PROJ_RE.fullmatch(proj_part)
        )
    return True


_ANGLE_TAG_IN_EMAIL_RE = re.compile(r"<([a-z0-9_-]+)>", re.IGNORECASE)


def _has_closing_xml_tag(txt: str, after_pos: int, tok_low: str) -> bool:
    tail_low = txt[after_pos : after_pos + 2048].lower()
    c_idx = tail_low.find(f"</{tok_low}>")
    if c_idx == -1:
        return False
    open_pat = f"<{tok_low}"
    search_from = 0
    while True:
        o_idx = tail_low.find(open_pat, search_from, c_idx)
        if o_idx == -1:
            break
        end_pos = o_idx + len(open_pat)
        if end_pos < c_idx and (tail_low[end_pos] in "> /\t\r\n"):
            return False
        search_from = end_pos
    return True


def _is_safe_placeholder_email(email: str, *, after_text: str = "") -> bool:
    if "@" not in email:
        return False
    raw_local, raw_domain = email.rsplit("@", 1)
    if raw_local.startswith("**") and raw_domain.endswith("**"):
        return False
    nonstar_local = raw_local.lstrip("._%+-")
    if len(nonstar_local) >= 3 and all(ch == "*" for ch in nonstar_local):
        local = "***"
    else:
        local = raw_local.lstrip("._%+-*")
    if not local or not raw_domain:
        return False
    low_local = local.lower()
    low_dom = raw_domain.lower().rstrip("*")
    if "<" in low_local and after_text:
        for m_tag in _ANGLE_TAG_IN_EMAIL_RE.finditer(low_local):
            if _has_closing_xml_tag(after_text, 0, m_tag.group(1)):
                return False
    if (
        "ya29." in low_local
        or "aiza" in low_local
        or "ghp_" in low_local
        or any(bp in low_local for bp in _BLOCKED_PROJ_PREFIXES)
    ):
        return False
    if "*" in low_local:
        if not _domain_allows_masked_local(low_dom):
            return False
        return low_local == "***" or bool(_INTERNAL_EMAIL_MASK_RE.fullmatch(local))
    if _is_safe_template_gsa_domain(low_dom):
        if low_dom == "appspot.gserviceaccount.com" and low_local in SAFE_PUBLIC_OR_PLACEHOLDER_PROJECTS:
            return True
        return bool(_SAFE_TEMPLATE_GSA_LOCAL_RE.fullmatch(low_local))
    if _is_safe_placeholder_gsa_domain(low_dom) or _EXAMPLE_DOMAIN_RE.fullmatch(low_dom):
        return bool(_SAFE_PLACEHOLDER_LOCAL_RE.fullmatch(local))
    return False


def strip_ipython_magics(code: str) -> str | None:
    """Return Python source with IPython magics stripped, or None if cell is a non-Python cell magic."""
    lines = code.splitlines()
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("%%"):
            magic_head = stripped.split()[0]
            if magic_head in PYTHON_CELL_MAGICS:
                lines[idx] = "# " + line
                break
            return None
        break

    candidate = "\n".join(lines)
    try:
        ast.parse(candidate)
        return candidate
    except SyntaxError:
        pass

    cleaned_lines: list[str] = []
    in_magic_cont = False
    for line in lines:
        if in_magic_cont:
            cleaned_lines.append("# " + line)
            in_magic_cont = line.rstrip().endswith("\\")
            continue
        m_assign = ASSIGN_BANG_RE.match(line)
        if m_assign:
            cleaned_lines.append(f"{m_assign.group(1)}[]")
            in_magic_cont = line.rstrip().endswith("\\")
            continue
        s = line.lstrip()
        if (s.startswith("!") and not s.startswith("!=")) or LINE_MAGIC_RE.match(s):
            cleaned_lines.append("# " + line)
            in_magic_cont = line.rstrip().endswith("\\")
        else:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _infer_rel_repo_path(nb_path: Path) -> str:
    resolved = nb_path.resolve()
    root_resolved = REPO_ROOT.resolve()
    if resolved.is_relative_to(root_resolved):
        return resolved.relative_to(root_resolved).as_posix()
    parts = resolved.parts
    for idx in range(len(parts) - 2, -1 - 1, -1):
        if idx >= 0 and parts[idx] in {"workshops", "learning", "demos"}:
            return "/".join(parts[idx:])
    return nb_path.name


def _is_namespace_call(node: ast.AST, *, allow_local_ns: bool) -> bool:
    if not isinstance(node, ast.Call) or node.args or node.keywords:
        return False
    if not isinstance(node.func, ast.Name):
        return False
    allowed = {"globals", "locals", "vars", "dir"} if allow_local_ns else {"globals"}
    return node.func.id in allowed


def _classify_file_guard(expr: ast.expr, *, allow_local_ns: bool) -> tuple[bool, bool]:
    """Return `(guarantees_when_true, guarantees_when_false)` that `__file__` is defined."""
    if (
        isinstance(expr, ast.Compare)
        and len(expr.ops) == 1
        and len(expr.comparators) == 1
        and isinstance(expr.left, ast.Constant)
        and expr.left.value == "__file__"
        and _is_namespace_call(expr.comparators[0], allow_local_ns=allow_local_ns)
    ):
        if isinstance(expr.ops[0], ast.In):
            return True, False
        if isinstance(expr.ops[0], ast.NotIn):
            return False, True
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        t, f = _classify_file_guard(expr.operand, allow_local_ns=allow_local_ns)
        return f, t
    if isinstance(expr, ast.BoolOp):
        sub = [_classify_file_guard(v, allow_local_ns=allow_local_ns) for v in expr.values]
        if isinstance(expr.op, ast.And):
            return any(t for t, _ in sub), all(f for _, f in sub)
        if isinstance(expr.op, ast.Or):
            return all(t for t, _ in sub), any(f for _, f in sub)
    return False, False


def _block_terminates(stmts: Sequence[ast.stmt]) -> bool:
    return bool(stmts) and isinstance(stmts[-1], (ast.Return, ast.Raise, ast.Continue, ast.Break))


def find_unguarded_dunder_file(tree: ast.AST) -> list[int]:
    """Return sorted 1-based line numbers of any unguarded `__file__` load in `tree`."""
    bad_lines: list[int] = []

    def visit_node(node: ast.AST, *, guarded: bool, allow_local_ns: bool) -> None:
        if isinstance(node, ast.Name) and node.id == "__file__" and isinstance(node.ctx, ast.Load):
            if not guarded:
                bad_lines.append(node.lineno)
            return

        if isinstance(node, ast.IfExp):
            visit_node(node.test, guarded=guarded, allow_local_ns=allow_local_ns)
            t, f = _classify_file_guard(node.test, allow_local_ns=allow_local_ns)
            visit_node(node.body, guarded=guarded or t, allow_local_ns=allow_local_ns)
            visit_node(node.orelse, guarded=guarded or f, allow_local_ns=allow_local_ns)
            return

        if isinstance(node, ast.BoolOp):
            cur_guarded = guarded
            is_and = isinstance(node.op, ast.And)
            for val in node.values:
                visit_node(val, guarded=cur_guarded, allow_local_ns=allow_local_ns)
                t, f = _classify_file_guard(val, allow_local_ns=allow_local_ns)
                if (is_and and t) or (not is_and and f):
                    cur_guarded = True
            return

        if isinstance(node, ast.If):
            visit_node(node.test, guarded=guarded, allow_local_ns=allow_local_ns)
            t, f = _classify_file_guard(node.test, allow_local_ns=allow_local_ns)
            visit_stmts(node.body, guarded=guarded or t, allow_local_ns=allow_local_ns)
            visit_stmts(node.orelse, guarded=guarded or f, allow_local_ns=allow_local_ns)
            return

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for dec in node.decorator_list:
                visit_node(dec, guarded=guarded, allow_local_ns=allow_local_ns)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for default in (*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)):
                    visit_node(default, guarded=guarded, allow_local_ns=allow_local_ns)
                for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
                    if arg.annotation:
                        visit_node(arg.annotation, guarded=guarded, allow_local_ns=allow_local_ns)
                if node.args.vararg and node.args.vararg.annotation:
                    visit_node(node.args.vararg.annotation, guarded=guarded, allow_local_ns=allow_local_ns)
                if node.args.kwarg and node.args.kwarg.annotation:
                    visit_node(node.args.kwarg.annotation, guarded=guarded, allow_local_ns=allow_local_ns)
                if node.returns:
                    visit_node(node.returns, guarded=guarded, allow_local_ns=allow_local_ns)
            else:
                for base in node.bases:
                    visit_node(base, guarded=guarded, allow_local_ns=allow_local_ns)
                for kw in node.keywords:
                    visit_node(kw.value, guarded=guarded, allow_local_ns=allow_local_ns)
            visit_stmts(node.body, guarded=guarded, allow_local_ns=False)
            return

        if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            for child in ast.iter_child_nodes(node):
                visit_node(child, guarded=guarded, allow_local_ns=False)
            return

        if isinstance(node, ast.Module):
            visit_stmts(node.body, guarded=guarded, allow_local_ns=allow_local_ns)
            return

        for child in ast.iter_child_nodes(node):
            visit_node(child, guarded=guarded, allow_local_ns=allow_local_ns)

    def visit_stmts(stmts: Sequence[ast.stmt], *, guarded: bool, allow_local_ns: bool) -> None:
        cur_guarded = guarded
        for stmt in stmts:
            visit_node(stmt, guarded=cur_guarded, allow_local_ns=allow_local_ns)
            if isinstance(stmt, ast.If) and not stmt.orelse and _block_terminates(stmt.body):
                _, f = _classify_file_guard(stmt.test, allow_local_ns=allow_local_ns)
                if f:
                    cur_guarded = True

    visit_node(tree, guarded=False, allow_local_ns=True)
    return sorted(set(bad_lines))


def _check_header_cells(nb_path: Path, cells: list[dict], rel_repo_path: str) -> list[str]:
    errors: list[str] = []
    if not cells:
        return errors

    # Cell 0: Collapsed Apache-2.0 Copyright & License
    c0 = cells[0]
    c0_meta = c0.get("metadata", {}) if isinstance(c0.get("metadata"), dict) else {}
    c0_tags = c0_meta.get("tags", [])
    if c0.get("cell_type") != "code":
        errors.append(f"{nb_path}: Cell 0 must be a 'code' cell, got {c0.get('cell_type')!r}")
    if not isinstance(c0_tags, list) or "license" not in c0_tags:
        errors.append(f"{nb_path}: Cell 0 metadata.tags must include 'license'")
    if c0_meta.get("cellView") != "form":
        errors.append(f"{nb_path}: Cell 0 metadata.cellView must equal 'form'")
    if c0.get("outputs"):
        errors.append(f"{nb_path}: Cell 0 license cell must have empty outputs")
    if c0.get("execution_count") is not None:
        errors.append(f"{nb_path}: Cell 0 license cell must have execution_count=None")

    src0 = "".join(c0.get("source", []))
    src0_lines = src0.splitlines()
    if not src0_lines or src0_lines[0].strip() != "# @title Copyright & License (click to expand)":
        errors.append(f"{nb_path}: Cell 0 must start with '# @title Copyright & License (click to expand)'")
    if any(ln.strip() and not ln.lstrip().startswith("#") for ln in src0_lines):
        errors.append(f"{nb_path}: Cell 0 license cell must contain only '#' comment/blank lines")
    if AUTHOR_NAME not in src0 or AUTHOR_LINKEDIN not in src0:
        errors.append(f"{nb_path}: Cell 0 must include '{AUTHOR_NAME}' and LinkedIn URL '{AUTHOR_LINKEDIN}'")
    if "Apache License, Version 2.0" not in src0:
        errors.append(f"{nb_path}: Cell 0 must reference 'Apache License, Version 2.0'")

    if len(cells) < 2:
        return errors

    # Cell 1: Markdown H1 + non-floating HTML launch badge table + single Author LinkedIn line
    c1 = cells[1]
    if c1.get("cell_type") != "markdown":
        errors.append(f"{nb_path}: Cell 1 must be a 'markdown' cell, got {c1.get('cell_type')!r}")
    else:
        src1 = "".join(c1.get("source", []))
        non_empty_c1 = [ln for ln in src1.splitlines() if ln.strip()]
        if not non_empty_c1 or not any(ln.startswith("# ") and ln[2:].strip() for ln in non_empty_c1):
            errors.append(f"{nb_path}: Cell 1 must contain an H1 '# ' heading")
        if FLOATING_TABLE_RE.search(src1):
            errors.append(f"{nb_path}: Cell 1 badge <table> must not use floating align= attribute")
        table_match = FIRST_TABLE_RE.search(src1)
        if not table_match:
            errors.append(f"{nb_path}: Cell 1 missing HTML <table> launch badge bar")
        else:
            table_html = table_match.group(0)
            hrefs = TABLE_HREF_RE.findall(table_html)
            raw_url = f"https://raw.githubusercontent.com/{DEFAULT_REPO_SLUG}/{DEFAULT_BRANCH}/{rel_repo_path}"
            enc_raw = urllib.parse.quote(raw_url, safe=":")
            expected_gh = f"https://github.com/{DEFAULT_REPO_SLUG}/blob/{DEFAULT_BRANCH}/{rel_repo_path}"
            expected_colab = (
                f"https://colab.research.google.com/github/{DEFAULT_REPO_SLUG}/blob/{DEFAULT_BRANCH}/{rel_repo_path}"
            )
            expected_ce = f"https://console.cloud.google.com/vertex-ai/colab/import/{enc_raw}"
            expected_wb = f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={raw_url}"
            expected_bq = f"https://console.cloud.google.com/bigquery/import?url={raw_url}"
            if expected_gh not in hrefs:
                errors.append(
                    f"{nb_path}: Cell 1 missing exact View on GitHub badge URL '{expected_gh}'"
                )
            if expected_colab not in hrefs:
                errors.append(
                    f"{nb_path}: Cell 1 missing exact Open in Colab badge URL '{expected_colab}'"
                )

            rel_parts = rel_repo_path.split("/")
            if len(rel_parts) >= 3 and rel_parts[0] == "workshops":
                ws_name = rel_parts[1]
                expected_count = WORKSHOP_EXPECTED_BADGES.get(ws_name)
                if expected_count is not None and len(hrefs) != expected_count:
                    errors.append(
                        f"{nb_path}: Expected {expected_count} launch badges for workshop '{ws_name}', got {len(hrefs)}"
                    )
                if expected_count == 5 and expected_bq not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in BigQuery Studio badge URL '{expected_bq}' for '{ws_name}'"
                    )
                if expected_count in {4, 5}:
                    if expected_ce not in hrefs:
                        errors.append(
                            f"{nb_path}: Missing exact Open in Colab Enterprise badge URL '{expected_ce}' for '{ws_name}'"
                        )
                    if expected_wb not in hrefs:
                        errors.append(
                            f"{nb_path}: Missing exact Open in Vertex AI Workbench badge URL '{expected_wb}' for '{ws_name}'"
                        )
            elif rel_parts[0] == "learning" and "templates" not in rel_parts and "scale_on_gcp" in nb_path.name:
                if len(hrefs) not in {4, 5}:
                    errors.append(
                        f"{nb_path}: Expected 4 or 5 launch badges for learning cloud notebook, got {len(hrefs)}"
                    )
                if expected_ce not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in Colab Enterprise badge URL '{expected_ce}'"
                    )
                if expected_wb not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in Vertex AI Workbench badge URL '{expected_wb}'"
                    )
                if (
                    len(hrefs) == 5 or any("console.cloud.google.com/bigquery/import" in h for h in hrefs)
                ) and expected_bq not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in BigQuery Studio badge URL '{expected_bq}'"
                    )

        author_exact_count = src1.count(AUTHOR_MARKDOWN)
        author_label_count = src1.count("**Author:**")
        if author_exact_count != 1 or author_label_count != 1:
            errors.append(
                f"{nb_path}: Cell 1 must contain exactly 1 '{AUTHOR_MARKDOWN}' line "
                f"(found exact={author_exact_count}, '**Author:**'={author_label_count})"
            )

    if len(cells) < 3:
        return errors

    # Cell 2: Setup code cell
    c2 = cells[2]
    c2_meta = c2.get("metadata", {}) if isinstance(c2.get("metadata"), dict) else {}
    c2_tags = c2_meta.get("tags", [])
    if c2.get("cell_type") != "code":
        errors.append(f"{nb_path}: Cell 2 must be a 'code' setup cell, got {c2.get('cell_type')!r}")
    if not isinstance(c2_tags, list) or "setup" not in c2_tags:
        errors.append(f"{nb_path}: Cell 2 metadata.tags must include 'setup'")

    return errors


def _workshop_name(rel_repo_path: str) -> str | None:
    parts = rel_repo_path.split("/")
    if len(parts) >= 3 and parts[0] == "workshops":
        return parts[1]
    return None


def _validate_nb_schema_stdlib(nb_path: Path, nb: dict, cells: list) -> list[str]:
    errors: list[str] = []
    if not isinstance(nb.get("metadata", {}), dict):
        errors.append(f"{nb_path}: nbformat schema validation failed: 'metadata' must be a dict")
    for idx, cell in enumerate(cells):
        if not isinstance(cell, dict):
            errors.append(f"{nb_path}: nbformat schema validation failed: cell {idx} must be a dict")
            continue
        ctype = cell.get("cell_type")
        if ctype not in {"code", "markdown", "raw"}:
            errors.append(
                f"{nb_path}: nbformat schema validation failed: invalid cell_type {ctype!r} in cell {idx}"
            )
        if not isinstance(cell.get("metadata", {}), dict):
            errors.append(f"{nb_path}: nbformat schema validation failed: cell {idx} metadata must be a dict")
        src = cell.get("source")
        if not isinstance(src, (str, list)) or (
            isinstance(src, list) and not all(isinstance(s, str) for s in src)
        ):
            errors.append(f"{nb_path}: nbformat schema validation failed: invalid source in cell {idx}")
        if ctype == "code":
            outs = cell.get("outputs")
            if not isinstance(outs, list):
                errors.append(
                    f"{nb_path}: nbformat schema validation failed: code cell {idx} missing 'outputs' list"
                )
            else:
                for oidx, out in enumerate(outs):
                    if not isinstance(out, dict) or out.get("output_type") not in {
                        "stream",
                        "display_data",
                        "execute_result",
                        "error",
                    }:
                        errors.append(
                            f"{nb_path}: nbformat schema validation failed: invalid output {oidx} in cell {idx}"
                        )
            ec = cell.get("execution_count")
            if "execution_count" not in cell or (ec is not None and not isinstance(ec, int)):
                errors.append(
                    f"{nb_path}: nbformat schema validation failed: invalid execution_count in cell {idx}"
                )
        elif "outputs" in cell or "execution_count" in cell:
            errors.append(
                f"{nb_path}: nbformat schema validation failed: unexpected outputs/execution_count on {ctype} cell {idx}"
            )
    return errors


def _collect_json_strings(obj: object, sink: list[str]) -> None:
    if isinstance(obj, str):
        sink.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            _collect_json_strings(item, sink)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                sink.append(k)
            _collect_json_strings(v, sink)


def _is_binary_mime(mime: object) -> bool:
    mime_base = str(mime).lower().split(";", 1)[0].strip()
    return (mime_base.startswith("image/") and mime_base != "image/svg+xml") or mime_base in {
        "application/pdf",
        "application/octet-stream",
    }


def _collect_mime_bundle_fragments(bundle: Mapping[object, object], fragments: list[str]) -> None:
    for mime, val in bundle.items():
        if isinstance(mime, str):
            fragments.append(mime)
        if _is_binary_mime(mime):
            continue
        mime_base = str(mime).lower().split(";", 1)[0].strip()
        is_json_mime = mime_base == "application/json" or mime_base.endswith("+json")
        if not is_json_mime and isinstance(val, list) and all(isinstance(x, str) for x in val):
            fragments.append("".join(val))
        elif isinstance(val, str):
            fragments.append(val)
        else:
            _collect_json_strings(val, fragments)


def _extract_output_text_fragments(out: dict) -> list[str]:
    fragments: list[str] = []
    otype = out.get("output_type")
    if isinstance(otype, str) and otype not in {
        "stream",
        "display_data",
        "execute_result",
        "update_display_data",
        "error",
    }:
        fragments.append(otype)
    elif otype is not None and not isinstance(otype, str):
        _collect_json_strings(otype, fragments)
    if "name" in out:
        stream_name = out.get("name")
        if isinstance(stream_name, str):
            fragments.append(stream_name)
        elif stream_name is not None:
            _collect_json_strings(stream_name, fragments)
    if "text" in out:
        txt = out.get("text")
        if isinstance(txt, list) and all(isinstance(x, str) for x in txt):
            fragments.append("".join(txt))
        elif isinstance(txt, str):
            fragments.append(txt)
        elif txt is not None:
            _collect_json_strings(txt, fragments)
    for err_k in ("ename", "evalue"):
        if err_k in out:
            ev = out.get(err_k)
            if isinstance(ev, str):
                fragments.append(ev)
            elif ev is not None:
                _collect_json_strings(ev, fragments)
    if "traceback" in out:
        tb = out.get("traceback")
        if isinstance(tb, list):
            fragments.append("\n".join(str(x) for x in tb))
        elif isinstance(tb, str):
            fragments.append(tb)
        elif tb is not None:
            _collect_json_strings(tb, fragments)
    if "data" in out:
        data = out.get("data")
        if isinstance(data, Mapping):
            _collect_mime_bundle_fragments(data, fragments)
        elif data is not None:
            _collect_json_strings(data, fragments)
    if "metadata" in out:
        _collect_json_strings(out.get("metadata"), fragments)
    if "transient" in out:
        _collect_json_strings(out.get("transient"), fragments)
    ec = out.get("execution_count")
    if ec is not None and not isinstance(ec, int):
        _collect_json_strings(ec, fragments)
    for ok, ov in out.items():
        if ok not in {
            "output_type",
            "name",
            "execution_count",
            "metadata",
            "transient",
            "text",
            "ename",
            "evalue",
            "traceback",
            "data",
        }:
            if isinstance(ok, str):
                fragments.append(ok)
            _collect_json_strings(ov, fragments)
    return fragments


@functools.lru_cache(maxsize=256)
def _run_has_reset(run_str: str) -> bool:
    """Return True if an ANSI/OSC escape run contains an OSC sequence or SGR reset/default attribute."""
    if "\x1b]" in run_str:
        return True
    for m_sgr in _CSI_SGR_RE.finditer(run_str):
        params_raw = m_sgr.group(1)
        if not params_raw:
            return True
        parts = params_raw.split(";")
        i = 0
        n_parts = len(parts)
        while i < n_parts:
            tok = parts[i]
            if tok.startswith(("38:", "48:", "58:")):
                i += 1
                continue
            if tok in {"38", "48", "58"} and i + 1 < n_parts:
                mode = parts[i + 1]
                if mode == "5":
                    i += 3
                    continue
                if mode == "2":
                    i += 5
                    continue
            if tok in {"", "0", "00", "22", "23", "24", "25", "27", "28", "29", "39", "49"}:
                return True
            i += 1
    return False


def _project_ansi_text(raw: str) -> tuple[str, frozenset[int], frozenset[int], str]:
    """Project `raw` into `(plain_proj, esc_bounds, reset_bounds, osc_payload_text)` in O(N)."""
    if "\x1b" not in raw:
        return raw, frozenset(), frozenset(), ""
    osc_txt = (
        "\n".join(m.group(1) for m in ANSI_OSC_RE.finditer(raw) if m.group(1))
        if "\x1b]" in raw
        else ""
    )
    parts = ANSI_RUN_RE.split(raw)
    if len(parts) == 1:
        return raw, frozenset(), frozenset(), osc_txt
    esc_set: set[int] = set()
    reset_set: set[int] = set()
    proj_len = 0
    for idx in range(1, len(parts), 2):
        proj_len += len(parts[idx - 1])
        esc_set.add(proj_len)
        run_str = parts[idx]
        if run_str in {"\x1b[0m", "\x1b[m"} or _run_has_reset(run_str):
            reset_set.add(proj_len)
    return "".join(parts[::2]), frozenset(esc_set), frozenset(reset_set), osc_txt


def _left_not_alnum(txt: str, pos: int, esc_bounds: frozenset[int]) -> bool:
    if pos == 0:
        return True
    if txt[pos - 1] == "\x00":
        return False
    return pos in esc_bounds or not txt[pos - 1].isalnum()


def _starts_concat_token(txt: str, txt_low: str, pos: int) -> bool:
    if txt_low.startswith("projects/", pos):
        after_p = pos + 9
        return (
            after_p < len(txt_low)
            and "a" <= txt_low[after_p] <= "z"
            and _GCP_COLLECTION_GUARD_RE.match(txt_low, after_p) is None
        )
    if txt_low.startswith(_CONCAT_OTHER_PREFIXES, pos):
        return True
    m_b = _CAND_BARE_BILLING_SEQ_RE.match(txt, pos)
    return m_b is not None and any(ch.isdigit() for ch in m_b.group(0)[:20])


def _has_slash_in_prev_token(txt: str, pos: int) -> bool:
    i = pos - 1
    while i >= 0 and (txt[i].isalnum() or txt[i] in "-_"):
        i -= 1
    return i >= 0 and txt[i] == "/"


def _left_scheme_bound(
    txt: str,
    txt_low: str,
    pos: int,
    esc_bounds: frozenset[int],
    reset_bounds: frozenset[int],
    concat_seams: set[int],
) -> bool:
    if pos == 0 or pos in concat_seams or pos in reset_bounds:
        return True
    if txt_low.startswith("gs://", pos):
        return True
    if txt[pos - 1] == "\x00":
        return _starts_concat_token(txt, txt_low, pos)
    if txt_low.startswith(("projects/", "billingaccounts/"), pos) and _has_slash_in_prev_token(
        txt, pos
    ):
        return True
    return pos in esc_bounds or not txt[pos - 1].isalnum()


def _is_esc_case_break(txt: str, pos: int, esc_bounds: frozenset[int]) -> bool:
    if pos not in esc_bounds or pos <= 0 or pos >= len(txt) or not txt[pos].isupper():
        return False
    return txt[pos - 1].islower() or (pos + 1 < len(txt) and txt[pos + 1].islower())


def _right_id_bound(
    txt: str,
    pos: int,
    esc_bounds: frozenset[int],
    reset_bounds: frozenset[int],
    txt_low: str | None = None,
) -> bool:
    if pos >= len(txt) or pos in reset_bounds or _is_esc_case_break(txt, pos, esc_bounds):
        return True
    if txt_low is not None and _starts_concat_token(txt, txt_low, pos):
        return True
    nxt = txt[pos]
    return not (nxt.isalnum() or nxt == "-")


def _has_internal_mask_tail(
    txt: str,
    tok_start: int,
    end_pos: int,
    esc_bounds: frozenset[int],
    reset_bounds: frozenset[int],
) -> bool:
    star_end = end_pos
    while star_end < len(txt) and txt[star_end] == "*":
        star_end += 1
    n_stars = star_end - end_pos
    if n_stars < 2 or star_end >= len(txt) or not txt[star_end].isalnum():
        return False
    if tok_start >= n_stars and txt[tok_start - n_stars : tok_start] == "*" * n_stars:
        return False
    if n_stars == 2 and star_end in reset_bounds:
        return False
    return not _is_esc_case_break(txt, star_end, esc_bounds)


def _step_left_email_local(
    txt: str,
    pos: int,
    *,
    min_start: int = 0,
    after_pos: int | None = None,
) -> int:
    s = pos
    while s > min_start:
        ch = txt[s - 1]
        if ch in _EMAIL_LOCAL_CHARS:
            s -= 1
            continue
        if ch in "}>" and s - 2 >= min_start and (s == pos or txt[s] in "-_."):
            open_ch = "{" if ch == "}" else "<"
            k = s - 2
            while k >= min_start and (txt[k].isalnum() or txt[k] in "_-"):
                k -= 1
            if min_start <= k < s - 2 and txt[k] == open_ch:
                tok = txt[k + 1 : s - 1]
                if _TPL_NAME_RE.fullmatch(tok) is not None:
                    if (
                        open_ch == "<"
                        and after_pos is not None
                        and _has_closing_xml_tag(txt, after_pos, tok.lower())
                    ):
                        if s == pos:
                            s = k
                        break
                    s = k
                    continue
        break
    return s


def _extract_email_candidates(
    txt: str,
    txt_low: str,
    esc_bounds: frozenset[int],
) -> list[tuple[int, int, int]]:
    matches = list(_CAND_EMAIL_DOMAIN_RE.finditer(txt))
    if not matches:
        return []
    out: list[tuple[int, int, int]] = []
    prev_valid_e = 0
    n_matches = len(matches)
    for idx_m, m_em in enumerate(matches):
        at_pos, e = m_em.span()
        right_ok = (
            e >= len(txt)
            or e in esc_bounds
            or not txt[e].isalnum()
            or _starts_concat_token(txt, txt_low, e)
            or _CONCAT_NEXT_EMAIL_RE.match(txt, e) is not None
        )
        if not right_ok and idx_m + 1 < n_matches:
            next_at, next_e = matches[idx_m + 1].span()
            if _step_left_email_local(txt, next_at, min_start=e, after_pos=next_e) == e:
                right_ok = True
        if not right_ok:
            continue
        min_start = prev_valid_e
        prev_valid_e = e
        raw_s = _step_left_email_local(txt, at_pos, min_start=min_start, after_pos=e)
        if raw_s > min_start and txt[raw_s - 1] == "@":
            m_pd = _PREV_EMAIL_DOM_RE.match(txt, raw_s, at_pos)
            if m_pd is not None and m_pd.end() < at_pos:
                raw_s = m_pd.end()
        if raw_s >= at_pos:
            continue
        s0 = raw_s
        while s0 < at_pos and not txt[s0].isalnum() and txt[s0] not in "{<*":
            s0 += 1
        if s0 < at_pos and at_pos - s0 >= 3 and all(ch == "*" for ch in txt[s0:at_pos]):
            out.append((at_pos - 3, at_pos, e))
            continue
        st = s0
        while st < at_pos and txt[st] == "*":
            st += 1
        n_lead_stars = st - s0
        s = st
        while s < at_pos and not txt[s].isalnum() and txt[s] not in "{<":
            s += 1
        te = e
        while te < len(txt) and txt[te] == "*":
            te += 1
        n_trail_stars = te - e
        unbalanced = n_trail_stars - n_lead_stars
        while unbalanced >= 2 and s < at_pos:
            step_stars = (
                3
                if unbalanced >= 3 and "***" in txt[s:at_pos]
                else (2 if "**" in txt[s:at_pos] else 0)
            )
            if step_stars == 0:
                break
            d_idx = txt.find("*" * step_stars, s, at_pos)
            if d_idx == -1:
                break
            s = d_idx + step_stars
            unbalanced -= step_stars
            while s < at_pos and not txt[s].isalnum() and txt[s] not in "{<":
                s += 1
        lead_unbalanced = n_lead_stars - n_trail_stars
        while lead_unbalanced >= 2 and s < at_pos:
            step_stars = (
                3
                if lead_unbalanced >= 3 and "***" in txt[s:at_pos]
                else (2 if "**" in txt[s:at_pos] else 0)
            )
            if step_stars == 0:
                break
            d_idx = txt.find("*" * step_stars, s, at_pos)
            if d_idx == -1:
                break
            s = d_idx + step_stars
            lead_unbalanced -= step_stars
            while s < at_pos and not txt[s].isalnum() and txt[s] not in "{<":
                s += 1
        if (
            (unbalanced > 0 or lead_unbalanced > 0)
            and (n_lead_stars >= 2 or n_trail_stars >= 2)
            and "***" in txt[s:at_pos]
        ):
            d_idx = txt.find("***", s, at_pos)
            if d_idx != -1:
                s = d_idx + 3
                while s < at_pos and not txt[s].isalnum() and txt[s] not in "{<":
                    s += 1
        if s < at_pos:
            out.append((s, at_pos, e))
    return out


def _shield_projected_allowlist(
    proj: str,
    esc_bounds: frozenset[int],
    reset_bounds: frozenset[int],
) -> str:
    """Replace bounded allowlisted spans in `proj` with length-preserving `'\x00'` runs."""
    if not proj:
        return proj
    proj_low = proj.lower()
    spans: list[tuple[int, int]] = []
    shield_seams: set[int] = set()

    if "000000000000" in proj_low:
        for m in _SHIELD_SAFE_ENTITY_RE.finditer(proj):
            s, e = m.span()
            if (s == 0 or s in esc_bounds or not proj[s - 1].isalnum()) and (
                e >= len(proj) or e in esc_bounds or not proj[e].isdigit()
            ):
                spans.append((s, e))
                shield_seams.add(e)

    if "gs://" in proj_low:
        for m in _SHIELD_GCS_BUCKET_RE.finditer(proj):
            s, e = m.span()
            if _left_scheme_bound(
                proj, proj_low, s, esc_bounds, reset_bounds, shield_seams
            ) and _right_id_bound(proj, e, esc_bounds, reset_bounds, proj_low):
                spans.append((s, e))
                shield_seams.add(e)

    if "projects/" in proj_low:
        for m in _SHIELD_GCP_PROJECT_RE.finditer(proj):
            s, e = m.span()
            if not _left_scheme_bound(proj, proj_low, s, esc_bounds, reset_bounds, shield_seams):
                continue
            star_idx = proj.find("*", s, e)
            if star_idx != -1 and not _has_internal_mask_tail(proj, s, star_idx, esc_bounds, reset_bounds):
                continue
            if star_idx == -1 and _has_internal_mask_tail(proj, s, e, esc_bounds, reset_bounds):
                continue
            if _right_id_bound(proj, e, esc_bounds, reset_bounds, proj_low):
                spans.append((s, e))
                shield_seams.add(e)

    if "billingaccounts/" in proj_low:
        for m in _SHIELD_BILLING_ACC_RE.finditer(proj):
            s, e = m.span()
            star_idx = proj.find("*", s, e)
            if star_idx != -1 and not _has_internal_mask_tail(proj, s, star_idx, esc_bounds, reset_bounds):
                continue
            if _left_scheme_bound(
                proj, proj_low, s, esc_bounds, reset_bounds, shield_seams
            ) and _right_id_bound(proj, e, esc_bounds, reset_bounds, proj_low):
                spans.append((s, e))
                shield_seams.add(e)

    if any(tok in proj_low for tok in SAFE_PLACEHOLDER_BILLING_IDS):
        for m in _SHIELD_BARE_BILLING_RE.finditer(proj):
            s, e = m.span()
            prev_is_bare_billing = (
                s >= 20 and BARE_BILLING_ID_RE.fullmatch(proj[s - 20 : s]) is not None
            )
            left_ok = (
                s == 0
                or s in esc_bounds
                or s in shield_seams
                or prev_is_bare_billing
                or not (proj[s - 1].isalnum() or proj[s - 1] in "-\x00")
            )
            if left_ok and _right_id_bound(proj, e, esc_bounds, reset_bounds, proj_low):
                spans.append((s, e))
                shield_seams.add(e)

    if "@" in proj:
        for orig_s, at_pos, e in _extract_email_candidates(proj, proj_low, esc_bounds):
            if _is_safe_placeholder_email(proj[orig_s:e], after_text=proj[e : e + 2048]):
                spans.append((orig_s, e))
                shield_seams.add(e)
                continue
            if esc_bounds:
                for b in range(at_pos - 1, orig_s, -1):
                    if (
                        b in esc_bounds
                        and (proj[b].isalnum() or proj[b] in "{<")
                        and proj[b - 1] not in "._%+-"
                        and (
                            b in reset_bounds
                            or _BYSTANDER_WORD_RE.fullmatch(proj[orig_s:b]) is not None
                        )
                    ):
                        if _is_safe_placeholder_email(proj[b:e], after_text=proj[e : e + 2048]):
                            spans.append((b, e))
                            shield_seams.add(e)
                        break

    if "gcp-ai-engineering" in proj_low or "eri-santos-mba-pmp-71a24b14" in proj_low:
        for m in _SHIELD_REPO_SLUG_RE.finditer(proj):
            s, e = m.span()
            if proj_low[:s].endswith("projects/"):
                continue
            left_ok = s == 0 or s in esc_bounds or not (proj[s - 1].isalnum() or proj[s - 1] == "-")
            if left_ok and _right_id_bound(proj, e, esc_bounds, reset_bounds, proj_low):
                spans.append((s, e))

    if "/home/" in proj or "/Users/" in proj:
        for m in _SHIELD_SAFE_HOME_RE.finditer(proj):
            s, e = m.span()
            if not _left_not_alnum(proj, s, esc_bounds):
                continue
            right_ok = (
                e >= len(proj)
                or e in reset_bounds
                or _is_esc_case_break(proj, e, esc_bounds)
                or _starts_concat_token(proj, proj_low, e)
                or not (proj[e].isalnum() or proj[e] in "._-")
            )
            if right_ok:
                spans.append((s, e))

    if not spans:
        return proj
    spans.sort()
    out_parts: list[str] = []
    cur = 0
    for s, e in spans:
        if e <= cur:
            continue
        if s > cur:
            out_parts.append(proj[cur:s])
            out_parts.append("\x00" * (e - s))
        else:
            out_parts.append("\x00" * (e - cur))
        cur = e
    if cur < len(proj):
        out_parts.append(proj[cur:])
    return "".join(out_parts)


def _scan_projected_pass(
    raw_proj: str,
    esc_bounds: frozenset[int],
    reset_bounds: frozenset[int],
    *,
    target_desc: str,
    nb_path: Path,
    errors: list[str],
) -> None:
    """Evaluate all 12 leak detectors in a single offset-preserving pass over `raw_proj`."""
    if not raw_proj:
        return
    txt = _shield_projected_allowlist(raw_proj, esc_bounds, reset_bounds)
    txt_low = txt.lower()
    concat_seams: set[int] = set()

    tok_hit = (
        "ya29." in txt
        and any(
            _left_scheme_bound(txt, txt_low, m.start(), esc_bounds, reset_bounds, concat_seams)
            for m in _CAND_OAUTH_RE.finditer(txt)
        )
    ) or (
        "AIza" in txt
        and any(
            _left_scheme_bound(txt, txt_low, m.start(), esc_bounds, reset_bounds, concat_seams)
            for m in _CAND_GKEY_RE.finditer(txt)
        )
    )
    if tok_hit:
        errors.append(f"{nb_path}: Leaked OAuth/API token in {target_desc}")

    if "@" in txt:
        for s, at_pos, e in _extract_email_candidates(txt, txt_low, esc_bounds):
            concat_seams.add(e)
            if _is_safe_placeholder_email(txt[s:e], after_text=txt[e : e + 2048]):
                continue
            if esc_bounds:
                for b in range(at_pos - 1, s, -1):
                    if (
                        b in esc_bounds
                        and (txt[b].isalnum() or txt[b] in "{<")
                        and txt[b - 1] not in "._%+-"
                        and (
                            b in reset_bounds
                            or _BYSTANDER_WORD_RE.fullmatch(txt[s:b]) is not None
                        )
                    ):
                        s = b
                        break
            cand_em = txt[s:e]
            if not _is_safe_placeholder_email(cand_em, after_text=txt[e : e + 2048]):
                errors.append(f"{nb_path}: Leaked email '{cand_em}' in {target_desc}")
                break

    leaked_home: str | None = None
    if "/usr/local/" in txt:
        for m_gh in _CAND_GOOGLE_HOME_RE.finditer(txt):
            s, e = m_gh.span()
            base_len = 22
            if e - s == base_len and not (
                e >= len(txt) or e in esc_bounds or not (txt[e].isalnum() or txt[e] in "._-")
            ):
                continue
            leaked_home = txt[s:e]
            break
    if leaked_home is None and ("/home/" in txt or "/Users/" in txt):
        for m_uh in _CAND_UNIX_HOME_RE.finditer(txt):
            s, e = m_uh.span()
            if not _left_not_alnum(txt, s, esc_bounds):
                continue
            root_kind, user_name = m_uh.group(1), m_uh.group(2)
            if root_kind == "home" and user_name in _SAFE_CONTAINER_USERS:
                continue
            if root_kind == "Users" and user_name in _SAFE_MAC_USERS:
                continue
            leaked_home = txt[s:e]
            break
    if leaked_home is None and ".c." in txt_low:
        for m_ct in _CAND_CLOUDTOP_SUFFIX_RE.finditer(txt):
            dot_c, e = m_ct.span()
            if not (
                e >= len(txt)
                or e in esc_bounds
                or _starts_concat_token(txt, txt_low, e)
                or not (txt[e].isalnum() or txt[e] == "-")
            ):
                continue
            s = dot_c
            while s > 0 and (txt[s - 1].isalnum() or txt[s - 1] == "-"):
                s -= 1
            if s == dot_c:
                continue
            if esc_bounds:
                for b in range(dot_c - 1, s, -1):
                    if (
                        b in esc_bounds
                        and txt[b].isalnum()
                        and txt[b - 1] != "-"
                        and (
                            b in reset_bounds
                            or _BYSTANDER_WORD_RE.fullmatch(txt[s:b]) is not None
                        )
                    ):
                        s = b
                        break
            while s < dot_c and txt[s] == "-":
                s += 1
            if s >= dot_c or not (s in reset_bounds or _left_not_alnum(txt, s, esc_bounds)):
                continue
            leaked_home = txt[s:e]
            break
    if leaked_home is not None:
        errors.append(f"{nb_path}: Leaked local home path '{leaked_home}' in {target_desc}")

    if "go/" in txt:
        for m_go in _CAND_GOLINK_RE.finditer(txt):
            s, e = m_go.span()
            if s == 0 or txt[max(0, s - 3) : s] == "://":
                go_left_ok = True
            elif txt[s - 1] in "./-":
                go_left_ok = s in reset_bounds and txt[s - 1] != "/"
            elif txt[s - 1] == "_":
                go_left_ok = False
            elif txt[s - 1] == "\x00" or s in concat_seams:
                go_left_ok = True
            elif txt[s - 1].isalnum():
                go_left_ok = s in reset_bounds
            else:
                go_left_ok = True
            if not go_left_ok:
                continue
            if reset_bounds:
                for b in range(s + 6, e):
                    if b in reset_bounds and txt[b] not in "_-" and txt[b - 1] not in "_-":
                        e = b
                        break
            errors.append(f"{nb_path}: Internal shortlink '{txt[s:e]}' in {target_desc}")
            break

    if any(p in txt_low for p in _BLOCKED_PROJ_PREFIXES):
        for m_bp in _CAND_BLOCKED_PROJ_RE.finditer(txt):
            s, e = m_bp.span()
            if not (s in reset_bounds or _left_not_alnum(txt, s, esc_bounds)):
                continue
            dash_idx = txt.find("-", s, e)
            min_end = (dash_idx + 2) if dash_idx != -1 else (s + 5)
            if esc_bounds:
                for b in range(min_end, e):
                    if (b in reset_bounds and txt[b] != "-" and txt[b - 1] != "-") or (
                        b in esc_bounds and txt[b].isupper() and txt[b - 1].islower()
                    ):
                        e = b
                        break
            cand_bp = txt[s:e].rstrip("-")
            low_bp = cand_bp.lower()
            if low_bp == "gcp-ai-engineering" or low_bp.startswith("gcp-ai-engineering-"):
                continue
            if "-" in cand_bp:
                errors.append(f"{nb_path}: Unmasked GCP project ID '{cand_bp}' in {target_desc}")
                break

    if "gs://" in txt_low:
        for m_bkt in _CAND_GCS_BUCKET_RE.finditer(txt):
            s, e = m_bkt.span()
            if not _left_scheme_bound(txt, txt_low, s, esc_bounds, reset_bounds, concat_seams):
                continue
            if not (e in esc_bounds or _right_id_bound(txt, e, esc_bounds, reset_bounds, txt_low)):
                continue
            concat_seams.add(e)
            bkt_proj = m_bkt.group(1).lower()
            if bkt_proj not in SAFE_PUBLIC_OR_PLACEHOLDER_PROJECTS and "***" not in bkt_proj:
                errors.append(
                    f"{nb_path}: Unmasked GCS workshop bucket '{txt[s:e]}' in {target_desc}"
                )

    if "projects/" in txt_low:
        for m_res in _CAND_GCP_RES_PROJ_RE.finditer(txt):
            s = m_res.start()
            if not _left_scheme_bound(txt, txt_low, s, esc_bounds, reset_bounds, concat_seams):
                continue
            p_start, p_end = m_res.span(1)
            if esc_bounds:
                for b in range(p_start + 5, p_end):
                    if (b in reset_bounds and txt[b] != "-" and txt[b - 1] != "-") or (
                        b in esc_bounds and txt[b].isupper() and txt[b - 1].islower()
                    ):
                        p_end = b
                        break
            proj_id = txt[p_start:p_end].rstrip("-")
            if not (5 <= len(proj_id) <= 63 and proj_id[-1].isalnum()):
                continue
            proj_end = p_start + len(proj_id)
            if _has_internal_mask_tail(txt, s, proj_end, esc_bounds, reset_bounds):
                continue
            concat_seams.add(proj_end)
            if (
                txt[p_start : p_start + 14].upper() == "PROJECT_NUMBER"
                and (
                    p_start + 14 == len(txt)
                    or not (txt[p_start + 14].isalnum() or txt[p_start + 14] in "-_")
                )
            ):
                continue
            if proj_id.lower() not in SAFE_PUBLIC_OR_PLACEHOLDER_PROJECTS and "***" not in proj_id:
                errors.append(
                    f"{nb_path}: Unmasked GCP resource project 'projects/{proj_id}' in {target_desc}"
                )

    if "billingaccounts/" in txt_low:
        for m_bill in _CAND_BILLING_ACC_RE.finditer(txt):
            s = m_bill.start()
            if not _left_scheme_bound(txt, txt_low, s, esc_bounds, reset_bounds, concat_seams):
                continue
            b_start, b_end = m_bill.span(1)
            if esc_bounds:
                for b in range(b_start + 6, b_end):
                    if (b in reset_bounds and txt[b] != "-" and txt[b - 1] != "-") or (
                        b in esc_bounds and txt[b].isupper() and txt[b - 1].islower()
                    ):
                        b_end = b
                        break
            if (
                b_end - b_start >= 40
                and BARE_BILLING_ID_RE.fullmatch(txt[b_start : b_start + 20])
                and _CAND_BARE_BILLING_SEQ_RE.match(txt, b_start + 20)
            ):
                b_end = b_start + 20
            if _has_internal_mask_tail(txt, s, b_end, esc_bounds, reset_bounds):
                continue
            concat_seams.add(b_end)
            bill_cand = txt[b_start:b_end]
            if bill_cand.lower() not in SAFE_PLACEHOLDER_BILLING_IDS and "***" not in bill_cand:
                errors.append(
                    f"{nb_path}: Unmasked GCP billing account ID 'billingAccounts/{bill_cand}' in {target_desc}"
                )

    if "-" in txt:
        for m_seq in _CAND_BARE_BILLING_SEQ_RE.finditer(txt):
            seq_start, seq_end = m_seq.span()
            left_ok = (
                seq_start == 0
                or seq_start in esc_bounds
                or seq_start in concat_seams
                or txt[seq_start - 1] == "\x00"
                or txt[seq_start - 1].islower()
                or not txt[seq_start - 1].isalnum()
            )
            if not left_ok:
                continue
            if not (seq_end in esc_bounds or _right_id_bound(txt, seq_end, esc_bounds, reset_bounds, txt_low)):
                continue
            if txt_low[:seq_start].endswith("billingaccounts/"):
                continue
            concat_seams.add(seq_end)
            for off in range(seq_start, seq_end, 20):
                bare_cand = txt[off : off + 20]
                if not any(ch.isdigit() for ch in bare_cand):
                    continue
                if bare_cand.lower() not in SAFE_PLACEHOLDER_BILLING_IDS and "***" not in bare_cand:
                    errors.append(
                        f"{nb_path}: Unmasked GCP billing account ID '{bare_cand}' in {target_desc}"
                    )

    if _FILE_URI_PREFIX in txt_low:
        for m_file in _CAND_FILE_URI_RE.finditer(txt):
            s, e = m_file.span()
            if _left_scheme_bound(txt, txt_low, s, esc_bounds, reset_bounds, concat_seams):
                errors.append(f"{nb_path}: Leaked local file URI '{txt[s:e]}/' in {target_desc}")
                break

    if PROHIBITED_GROUNDING_TOOL_NAME.lower() in txt_low:
        errors.append(
            f"{nb_path}: Found prohibited '{PROHIBITED_GROUNDING_TOOL_NAME}' string in {target_desc}"
        )


def _scan_hygiene_text(combined_txt: str, *, target_desc: str, nb_path: Path) -> list[str]:
    """Evaluate all 12 leak checks via formal single-pass span projection + OSC payload inspection."""
    if not combined_txt:
        return []
    proj, esc_bounds, reset_bounds, osc_txt = _project_ansi_text(combined_txt)
    errors: list[str] = []
    if osc_txt:
        _scan_projected_pass(
            osc_txt,
            frozenset(),
            frozenset(),
            target_desc=target_desc,
            nb_path=nb_path,
            errors=errors,
        )
    _scan_projected_pass(
        proj,
        esc_bounds,
        reset_bounds,
        target_desc=target_desc,
        nb_path=nb_path,
        errors=errors,
    )
    return list(dict.fromkeys(errors))


def _scan_text_for_leaks(nb_path: Path, target_desc: str, combined_txt: str) -> list[str]:
    """Alias for `_scan_hygiene_text` with `(nb_path, target_desc, combined_txt)` argument order."""
    return _scan_hygiene_text(combined_txt, target_desc=target_desc, nb_path=nb_path)


def check_executed_output_hygiene(
    nb_path: Path,
    cells: list[dict],
    nb_metadata: Mapping[str, object] | None = None,
    *,
    nb_root: Mapping[str, object] | None = None,
) -> list[str]:
    """Validate sanitized notebook/cell/output metadata, cell ids/attachments, extra fields, and outputs."""
    errors: list[str] = []
    eff_meta = (
        nb_metadata
        if nb_metadata is not None
        else (nb_root.get("metadata") if isinstance(nb_root, Mapping) else None)
    )
    if eff_meta is not None:
        nb_meta_fragments: list[str] = []
        _collect_json_strings(eff_meta, nb_meta_fragments)
        if nb_meta_fragments:
            errors.extend(
                _scan_hygiene_text(
                    "\n".join(nb_meta_fragments),
                    target_desc="notebook metadata",
                    nb_path=nb_path,
                )
            )

    if isinstance(nb_root, Mapping):
        nb_extra_fragments: list[str] = []
        for tk, tv in nb_root.items():
            if tk not in {"cells", "metadata", "nbformat", "nbformat_minor"}:
                if isinstance(tk, str):
                    nb_extra_fragments.append(tk)
                _collect_json_strings(tv, nb_extra_fragments)
        if nb_extra_fragments:
            errors.extend(
                _scan_hygiene_text(
                    "\n".join(nb_extra_fragments),
                    target_desc="notebook top-level fields",
                    nb_path=nb_path,
                )
            )

    if not cells:
        return list(dict.fromkeys(errors))

    c0 = cells[0]
    if isinstance(c0, dict) and c0.get("cell_type") == "code":
        if c0.get("outputs"):
            errors.append(f"{nb_path}: Cell 0 license cell must have empty outputs")
        if c0.get("execution_count") is not None:
            errors.append(f"{nb_path}: Cell 0 license cell must have execution_count=None")

    std_cell_keys = {
        "cell_type",
        "id",
        "metadata",
        "source",
        "attachments",
        "outputs",
        "execution_count",
    }
    for idx, cell in enumerate(cells):
        if not isinstance(cell, dict):
            continue
        raw_cell_id = cell.get("id")
        if isinstance(raw_cell_id, str) and raw_cell_id:
            errors.extend(
                _scan_hygiene_text(
                    raw_cell_id,
                    target_desc=f"id of cell {idx}",
                    nb_path=nb_path,
                )
            )
        elif raw_cell_id is not None and not isinstance(raw_cell_id, str):
            cid_frags: list[str] = []
            _collect_json_strings(raw_cell_id, cid_frags)
            if cid_frags:
                errors.extend(
                    _scan_hygiene_text(
                        "\n".join(cid_frags),
                        target_desc=f"id of cell {idx}",
                        nb_path=nb_path,
                    )
                )
        raw_cell_meta = cell.get("metadata")
        if raw_cell_meta is not None:
            cell_meta_fragments: list[str] = []
            _collect_json_strings(raw_cell_meta, cell_meta_fragments)
            if cell_meta_fragments:
                errors.extend(
                    _scan_hygiene_text(
                        "\n".join(cell_meta_fragments),
                        target_desc=f"metadata of cell {idx}",
                        nb_path=nb_path,
                    )
                )
        raw_attachments = cell.get("attachments")
        if raw_attachments is not None:
            att_fragments: list[str] = []
            if isinstance(raw_attachments, Mapping):
                for att_name, att_bundle in raw_attachments.items():
                    if isinstance(att_name, str):
                        att_fragments.append(att_name)
                    if isinstance(att_bundle, Mapping):
                        _collect_mime_bundle_fragments(att_bundle, att_fragments)
                    else:
                        _collect_json_strings(att_bundle, att_fragments)
            else:
                _collect_json_strings(raw_attachments, att_fragments)
            if att_fragments:
                errors.extend(
                    _scan_hygiene_text(
                        "\n".join(att_fragments),
                        target_desc=f"attachments of cell {idx}",
                        nb_path=nb_path,
                    )
                )

        cell_extra_fragments: list[str] = []
        ec_val = cell.get("execution_count")
        if ec_val is not None and not isinstance(ec_val, int):
            _collect_json_strings(ec_val, cell_extra_fragments)
        ctype_val = cell.get("cell_type")
        if isinstance(ctype_val, str) and ctype_val not in {"code", "markdown", "raw"}:
            cell_extra_fragments.append(ctype_val)
        for ck, cv in cell.items():
            if ck not in std_cell_keys:
                if isinstance(ck, str):
                    cell_extra_fragments.append(ck)
                _collect_json_strings(cv, cell_extra_fragments)
        if cell_extra_fragments:
            errors.extend(
                _scan_hygiene_text(
                    "\n".join(cell_extra_fragments),
                    target_desc=f"extra fields of cell {idx}",
                    nb_path=nb_path,
                )
            )

        is_code = ctype_val == "code"
        if not is_code and "outputs" not in cell:
            continue

        meta = raw_cell_meta if isinstance(raw_cell_meta, dict) else {}
        raw_tags = meta.get("tags", [])
        tags = set(raw_tags) if isinstance(raw_tags, list) else set()
        allows_error = bool(tags & {"expected-error", "raises-exception"})
        out_desc = f"output of code cell {idx}" if is_code else f"output of cell {idx}"

        outputs = cell.get("outputs", [])
        if not isinstance(outputs, list):
            nonlist_out_frags: list[str] = []
            _collect_json_strings(outputs, nonlist_out_frags)
            if nonlist_out_frags:
                errors.extend(
                    _scan_hygiene_text(
                        "\n".join(nonlist_out_frags),
                        target_desc=out_desc,
                        nb_path=nb_path,
                    )
                )
            continue
        for out in outputs:
            if not isinstance(out, dict):
                raw_out_frags: list[str] = []
                _collect_json_strings(out, raw_out_frags)
                if raw_out_frags:
                    errors.extend(
                        _scan_hygiene_text(
                            "\n".join(raw_out_frags),
                            target_desc=out_desc,
                            nb_path=nb_path,
                        )
                    )
                continue
            if is_code and idx >= 1 and out.get("output_type") == "error" and not allows_error:
                ename = out.get("ename", "Error")
                evalue = str(out.get("evalue", ""))[:120]
                errors.append(
                    f"{nb_path}: Unhandled error output ({ename}: {evalue}) in code cell {idx} "
                    "(tag cell with 'expected-error' if intentional)"
                )
            combined_txt = "\n".join(_extract_output_text_fragments(out))
            if not combined_txt:
                continue
            errors.extend(
                _scan_hygiene_text(
                    combined_txt,
                    target_desc=out_desc,
                    nb_path=nb_path,
                )
            )
    return list(dict.fromkeys(errors))


def check_notebook_file(
    nb_path: Path,
    require_clean_outputs: bool = True,
    *,
    require_executed_outputs: bool = False,
) -> list[str]:
    if not nb_path.exists():
        return [f"{nb_path}: File does not exist"]
    errors: list[str] = []
    try:
        raw_text = nb_path.read_text(encoding="utf-8")
        nb = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return [f"{nb_path}: Invalid JSON: {exc}"]

    if not isinstance(nb, dict):
        return [f"{nb_path}: Notebook JSON root must be an object"]

    nb_major = nb.get("nbformat")
    nb_minor = nb.get("nbformat_minor", 0)
    if nb_major != 4:
        errors.append(f"{nb_path}: Expected nbformat 4, got {nb_major}")
    if not isinstance(nb_minor, int) or nb_minor < 4:
        errors.append(f"{nb_path}: Expected nbformat_minor >= 4, got {nb_minor}")

    cells = nb.get("cells", [])
    if not isinstance(cells, list):
        return [f"{nb_path}: 'cells' must be a list"]
    if len(cells) < 4:
        errors.append(f"{nb_path}: Expected >= 4 cells, got {len(cells)}")

    if isinstance(nb_minor, int) and nb_minor >= 5:
        seen_ids: set[str] = set()
        for idx, cell in enumerate(cells):
            if not isinstance(cell, dict):
                continue
            cid = cell.get("id")
            if not isinstance(cid, str) or not CELL_ID_RE.match(cid):
                errors.append(f"{nb_path}: Missing or invalid cell id in cell {idx}: {cid!r}")
            elif cid in seen_ids:
                errors.append(f"{nb_path}: Duplicate cell id {cid!r} in cell {idx}")
            else:
                seen_ids.add(cid)

    if nbformat is not None:
        val_err_cls: type[BaseException] = getattr(nbformat, "ValidationError", ValueError)
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                nb_node = nbformat.reads(raw_text, as_version=4)
                nbformat.validate(nb_node)
            for w in caught:
                if "MissingIDFieldWarning" in w.category.__name__:
                    errors.append(f"{nb_path}: nbformat MissingIDFieldWarning: {w.message}")
        except (OSError, TypeError, KeyError, AttributeError, ValueError, val_err_cls) as exc:
            errors.append(f"{nb_path}: nbformat schema validation failed: {exc}")
    else:
        errors.extend(_validate_nb_schema_stdlib(nb_path, nb, cells))

    rel_repo_path = _infer_rel_repo_path(nb_path)
    ws_name = _workshop_name(rel_repo_path)
    effective_require_clean = require_clean_outputs and (ws_name not in ALLOW_EXECUTED_OUTPUTS_WORKSHOPS)

    errors.extend(_check_header_cells(nb_path, cells, rel_repo_path))

    full_source = "\n".join(
        "".join(c.get("source", [])) if isinstance(c, dict) and isinstance(c.get("source"), list) else ""
        for c in cells
    )
    norm_path = str(nb_path).replace("\\", "/")
    if (
        "workshops/" in norm_path or rel_repo_path.startswith("workshops/")
    ) and PROHIBITED_GROUNDING_TOOL_NAME.lower() in full_source.lower():
        errors.append(f"{nb_path}: Found prohibited '{PROHIBITED_GROUNDING_TOOL_NAME}' string in notebook")

    for idx, cell in enumerate(cells):
        if isinstance(cell, dict) and cell.get("cell_type") == "code":
            if effective_require_clean:
                if cell.get("outputs"):
                    errors.append(f"{nb_path}: Non-empty outputs in code cell {idx}")
                if cell.get("execution_count") is not None:
                    errors.append(f"{nb_path}: Non-null execution_count in code cell {idx}")
            src_raw = cell.get("source", [])
            src = "".join(src_raw) if isinstance(src_raw, list) else str(src_raw)
            py_src = strip_ipython_magics(src)
            if py_src is not None and py_src.strip():
                try:
                    tree = ast.parse(py_src, filename=f"{nb_path}#cell-{idx}")
                    compile(
                        py_src,
                        f"{nb_path}#cell-{idx}",
                        "exec",
                        flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
                    )
                except SyntaxError as exc:
                    errors.append(f"{nb_path}: SyntaxError in code cell {idx}: {exc}")
                    continue
                bad_file_lines = find_unguarded_dunder_file(tree)
                for lineno in bad_file_lines:
                    errors.append(
                        f"{nb_path}: Unguarded '__file__' reference in code cell {idx} line {lineno} "
                        "(guard with `'__file__' in globals()`)"
                    )

    learning_root = (REPO_ROOT / "learning").resolve()
    is_learning_nb = nb_path.resolve().is_relative_to(learning_root) or rel_repo_path.startswith("learning/")
    if (
        require_executed_outputs
        or (ws_name in ALLOW_EXECUTED_OUTPUTS_WORKSHOPS)
        or (not effective_require_clean and not is_learning_nb)
    ):
        nb_meta = nb.get("metadata") if isinstance(nb.get("metadata"), dict) else None
        errors.extend(check_executed_output_hygiene(nb_path, cells, nb_meta, nb_root=nb))

    if require_executed_outputs:
        code_cells_1plus = [
            (idx, c)
            for idx, c in enumerate(cells)
            if idx >= 1 and isinstance(c, dict) and c.get("cell_type") == "code"
        ]
        if not code_cells_1plus or not any(bool(c.get("outputs")) for _, c in code_cells_1plus):
            errors.append(
                f"{nb_path}: Expected executed outputs in code cells (--require-executed), found 0 output-bearing cells"
            )
        for idx, c in code_cells_1plus:
            if idx < 3:
                continue
            src_raw = c.get("source", [])
            src_txt = "".join(src_raw) if isinstance(src_raw, list) else str(src_raw)
            has_executable_lines = any(
                ln.strip() and not ln.lstrip().startswith("#") for ln in src_txt.splitlines()
            )
            if has_executable_lines and not c.get("outputs") and c.get("execution_count") is None:
                errors.append(f"{nb_path}: Expected executed outputs in code cell {idx}")

    return list(dict.fromkeys(errors))


def _expand_notebook_targets(raw_items: Sequence[str]) -> list[Path]:
    targets: list[Path] = []
    for raw in raw_items:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.rglob("*.ipynb")):
                if any(part in SKIP_DIR_NAMES for part in child.parts):
                    continue
                targets.append(child)
        else:
            targets.append(p)
    return targets


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Jupyter Notebooks across workshops.")
    parser.add_argument(
        "files",
        nargs="*",
        help="Explicit .ipynb files or directories to check (defaults to git ls-files 'workshops/**/*.ipynb')",
    )
    parser.add_argument("--workshop", type=str, default=None, help="Scope check to a single workshop name or path")
    parser.add_argument("--allow-outputs", action="store_true", help="Do not fail on non-empty cell outputs")
    parser.add_argument(
        "--require-executed",
        action="store_true",
        help="Require non-empty executed outputs on code cells",
    )
    args = parser.parse_args(argv)

    if args.files:
        targets = _expand_notebook_targets(args.files)
    else:
        wpath = (
            (args.workshop if args.workshop.startswith("workshops/") else f"workshops/{args.workshop}")
            if args.workshop
            else "workshops"
        )
        out = subprocess.check_output(  # noqa: S603, RUF100
            [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", wpath],
            cwd=REPO_ROOT,
            text=True,
        ).splitlines()
        targets = [REPO_ROOT / f for f in out if f.endswith(".ipynb") and (REPO_ROOT / f).exists()]

    all_errors: list[str] = []
    for t in targets:
        all_errors.extend(
            check_notebook_file(
                t,
                require_clean_outputs=not args.allow_outputs,
                require_executed_outputs=args.require_executed,
            )
        )

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} notebook error(s) across {len(targets)} notebooks.", file=sys.stderr)
        return 1

    print(f"OK: Verified {len(targets)} notebooks with 0 errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
