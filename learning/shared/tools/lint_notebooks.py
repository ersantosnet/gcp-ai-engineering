#!/usr/bin/env python3
"""Lint learning/ notebooks and folders against the roadmap's quality gates (§11).

Checks per notebook
  * naming (``NN_snake_case.ipynb``), ``metadata.learning`` block, header card (H1, Prerequisites,
    ``uv sync``, FAST_MODE), the anatomy sections (🧠 🔮 🛠️ 🔬 🎛️ 💥 🏭 ✅ 📚) — Q5, Q7, Q8
  * storytelling: at most two code cells in a row without a Markdown cell — Q6
  * executed cleanly: every code cell ran; errors only in ``raises-exception`` cells — Q1, Q5
  * secrets / tokens / service-account emails / lab project IDs; hard-coded Gemini model IDs — Q10
  * executed size ≤ 2 MB and no saved widget state — Q11
  * no ``0.0.0.0`` binds; no ``alert()/confirm()/prompt()`` in HTML/JS — Q14
  * ☁️ notebooks: pre-flight + cleanup cells, ``maximum_bytes_billed`` for BigQuery, resource labels — Q16
Checks per folder
  * README with an Official Documentation table and a Grounding block — Q8, Q9
  * exactly three ⚡ notebooks (``metadata.learning.express``) and one ☁️ notebook, last — Q17, A4
  * ``challenges/`` and ``challenges/solutions/`` present and non-empty — Q7
  * ``.py`` scripts that import matplotlib select the Agg backend — Q13

Modes
  --run-express-isolated   run every ⚡ notebook alone from a fresh copy of learning/ with an empty
                           artifacts cache (Q17). Downloads are shared unless --fresh-downloads.
  --cloud                  lint only ☁️ notebooks (Phase 6).

Examples::

    uv run python shared/tools/lint_notebooks.py 01-exploratory-data-analysis
    uv run python shared/tools/lint_notebooks.py --allow-unexecuted shared/templates
    uv run python shared/tools/lint_notebooks.py --run-express-isolated 01-exploratory-data-analysis
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import nbformat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import py2nb  # noqa: E402
from _common import (  # noqa: E402
    AUTHOR_LINKEDIN,
    AUTHOR_MARKDOWN,
    AUTHOR_NAME,
    CLOUD_MARKER,
    DOWNLOADS_DIR,
    FOLDER_RE,
    LEARNING_ROOT,
    REPO_GITHUB_SLUG,
    REPO_ROOT,
    find_notebooks,
)

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from tools import check_markdown  # noqa: E402

MAX_BYTES = 2 * 1024 * 1024
NAME_RE = re.compile(r"^\d{2}_[a-z0-9_]+\.ipynb$")
SECTIONS = {  # key -> (emoji codepoints to look for in an H2, human label)
    "intuition": (("\U0001F9E0",), "🧠 Intuition"),
    "predict": (("\U0001F52E",), "🔮 Predict"),
    "build": (("\U0001F6E0",), "🛠️ Build"),
    "verify": (("\U0001F52C",), "🔬 Verify"),
    "play": (("\U0001F39B",), "🎛️ Play"),
    "break": (("\U0001F4A5",), "💥 Break-it"),
    "production": (("\U0001F3ED",), "🏭 Production"),
    "selfcheck": (("\u2705",), "✅ Self-check"),
    "godeeper": (("\U0001F4DA",), "📚 Go deeper"),
}
CLOUD_SECTIONS = {
    "preflight": (("Pre-flight", "Preflight", "pre-flight"), "✈️ Pre-flight"),
    "cleanup": (("Cleanup", "Clean up", "clean-up"), "🧹 Cleanup"),
    "godeeper": (("\U0001F4DA",), "📚 Go deeper"),
}
SECRET_PATTERNS = {
    "Google API key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "OAuth access token": re.compile(r"ya29\.[0-9A-Za-z_\-]{20,}"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "Hugging Face token": re.compile(r"\bhf_[A-Za-z0-9]{30,}"),
    "OpenAI-style key": re.compile(r"\bsk-[A-Za-z0-9]{32,}"),
    "lab project/account": re.compile(r"qwiklabs", re.IGNORECASE),
}
SA_EMAIL = re.compile(r"[a-z0-9][a-z0-9\-]*@([a-z0-9\-]+)\.iam\.gserviceaccount\.com")
SA_PLACEHOLDER_PROJECTS = {
    "[your-project-id]",
    "my-project",
    "my-project-id",
    "my-gcp-project-id",
    "project-id",
    "your-project",
    "your-project-id",
    "your-gcp-project-id",
    "example-project",
}
MODEL_ID_LITERAL = re.compile(r"""["'](gemini-\d[\w.\-]*|gemini-embedding-[\w.\-]+|text-embedding-\d+[\w\-]*|textembedding-gecko[\w@\-]*|text-multilingual-embedding-[\w\-]+)["']""")
JS_DIALOG = re.compile(r"(?<![\w.])(?:window\.)?(alert|confirm|prompt)\s*\(")
WILDCARD_BIND = re.compile(r"0\.0\.0\.0")


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def err(self, where: str, msg: str) -> None:
        self.errors.append(f"❌ {where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"⚠️  {where}: {msg}")


def _parse_dotenv_val(raw_val: str) -> str:
    val = raw_val.strip()
    if len(val) >= 2 and val[0] in {"'", '"'}:
        end_idx = val.find(val[0], 1)
        if end_idx != -1:
            rest = val[end_idx + 1 :].strip()
            if not rest or rest.startswith("#"):
                return val[1:end_idx]
    if " #" in val:
        return val.split(" #", 1)[0].rstrip()
    return val


def _forbidden_strings() -> list[str]:
    out = [s.strip() for s in os.environ.get("LEARNKIT_FORBIDDEN_STRINGS", "").split(",") if s.strip()]
    env_file = LEARNING_ROOT / ".env"
    if env_file.is_file():
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[len("export ") :].strip()
            key, _, raw_val = line.partition("=")
            if key.strip() not in {"GOOGLE_CLOUD_PROJECT", "GCP_PROJECT_ID"}:
                continue
            val = _parse_dotenv_val(raw_val).strip()
            if not val or val in SA_PLACEHOLDER_PROJECTS or (val.startswith("[") and val.endswith("]")):
                continue
            if val not in out:
                out.append(val)
    return out


def _cell_text(cell: dict) -> str:
    src = cell.get("source", "")
    return "".join(src) if isinstance(src, list) else src


def _output_text(cell: dict) -> str:
    parts: list[str] = []
    for out in cell.get("outputs", []) or []:
        if "text" in out:
            parts.append("".join(out["text"]) if isinstance(out["text"], list) else out["text"])
        for key in ("text/plain", "text/html", "text/markdown"):
            val = (out.get("data") or {}).get(key)
            if val:
                parts.append("".join(val) if isinstance(val, list) else val)
        if out.get("output_type") == "error":
            parts.append(out.get("evalue", ""))
    return "\n".join(parts)


def _h2_headings(cells: list[dict]) -> list[tuple[int, str]]:
    heads = []
    for i, c in enumerate(cells):
        if c["cell_type"] != "markdown":
            continue
        for line in _cell_text(c).splitlines():
            if line.startswith("## "):
                heads.append((i, line))
    return heads


def _section_text(cells: list[dict], start_idx: int) -> str:
    """Markdown text from the cell holding a heading up to the next H2 heading."""
    texts = []
    for j in range(start_idx, len(cells)):
        c = cells[j]
        t = _cell_text(c)
        if j > start_idx and c["cell_type"] == "markdown" and any(ln.startswith("## ") for ln in t.splitlines()):
            break
        if c["cell_type"] == "markdown":
            texts.append(t)
    return "\n".join(texts)


def _is_comment_only_code(text: str) -> bool:
    """Return True if a code cell contains only blank lines and '#' comments."""
    return not any(ln.strip() and not ln.lstrip().startswith("#") for ln in text.splitlines())


def lint_notebook(path: Path, rep: Report, *, allow_unexecuted: bool, forbidden: list[str]) -> dict:
    where = str(path.relative_to(LEARNING_ROOT)) if path.is_relative_to(LEARNING_ROOT) else str(path)
    is_template = "templates" in path.parts
    is_cloud = CLOUD_MARKER in path.name
    if not is_template and not NAME_RE.match(path.name):
        rep.err(where, "file name must look like NN_snake_case.ipynb")
    size = path.stat().st_size
    if size > MAX_BYTES:
        rep.err(where, f"executed notebook is {size / 1e6:.2f} MB (> 2 MB, Q11)")
    try:
        nb = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        rep.err(where, f"invalid JSON: {e}")
        return {}
    meta = nb.get("metadata", {})
    learning = meta.get("learning", {})
    if "widgets" in meta:
        rep.err(where, "saved widget state found in metadata (strip it, Q11)")
    if not is_template:
        for key in ("folder", "express", "cloud"):
            if key not in learning:
                rep.err(where, f"metadata.learning.{key} is missing")
        if learning.get("cloud") != is_cloud:
            rep.err(where, "metadata.learning.cloud must be true exactly for *scale_on_gcp* notebooks")
        if is_cloud and learning.get("express"):
            rep.err(where, "☁️ notebooks are never ⚡ express")
    cells = nb.get("cells", [])
    if not cells:
        rep.err(where, "notebook has no cells")
        return learning

    # Cell 0: collapsed Apache-2.0 Copyright & License form cell with author + LinkedIn attribution.
    first_meta = cells[0].get("metadata", {})
    first_tags = set(first_meta.get("tags", []))
    has_license_cell0 = cells[0].get("cell_type") == "code" and "license" in first_tags
    if not has_license_cell0:
        rep.err(where, "cell 0 must be the collapsed Copyright & License code cell (tags=['license'], cellView='form')")
    else:
        lic_text = _cell_text(cells[0])
        if first_meta.get("cellView") != "form":
            rep.err(where, "cell 0 (license) must set metadata.cellView = 'form'")
        if not _is_comment_only_code(lic_text):
            rep.err(where, "cell 0 (license) must contain only '#' comment lines (no executable code)")
        if cells[0].get("outputs"):
            rep.err(where, "cell 0 (license) must have empty outputs")
        if cells[0].get("execution_count") is not None:
            rep.err(where, "cell 0 (license) must have execution_count=None")
        for needle in (AUTHOR_NAME, AUTHOR_LINKEDIN, "Apache License, Version 2.0"):
            if needle not in lic_text:
                rep.err(where, f"cell 0 (license) must include {needle!r}")

    # Cell 1 (or Cell 0 fallback on legacy malformed inputs): Markdown header card + badges + Author LinkedIn.
    header_idx = 1 if has_license_cell0 else 0
    if len(cells) <= header_idx or cells[header_idx]["cell_type"] != "markdown":
        rep.err(where, f"cell {header_idx} must be the Markdown header card")
        return learning
    header = _cell_text(cells[header_idx])
    if not re.search(r"^# \S", header, re.MULTILINE):
        rep.err(where, "header card needs an H1 title")
    for needle in ("Prerequisites", "uv sync", "FAST_MODE"):
        if needle not in header:
            rep.err(where, f"header card must mention {needle!r}")
    for badge_needle in ("Open in Colab", "View on GitHub", AUTHOR_NAME, AUTHOR_LINKEDIN):
        if badge_needle not in header:
            rep.err(where, f"header card must include {badge_needle!r}")
    if re.search(r"<table\b[^>]*\balign\s*=", header, re.IGNORECASE):
        rep.err(where, "header card must use non-floating <table> (no <table align=...>)")
    if header.count(AUTHOR_MARKDOWN) != 1 or header.count("**Author:**") != 1:
        rep.err(where, f"header card must contain {AUTHOR_MARKDOWN!r} exactly once (no duplicate Author lines)")
    if is_cloud:
        for cloud_badge in ("Open in Colab Enterprise", "Open in Vertex AI Workbench"):
            if cloud_badge not in header:
                rep.err(where, f"☁️ header card must include {cloud_badge!r}")
    if not is_template and path.is_relative_to(REPO_ROOT):
        rel_repo = path.relative_to(REPO_ROOT).as_posix()
        expected_blob = f"{REPO_GITHUB_SLUG}/blob/main/{rel_repo}"
        if expected_blob not in header:
            rep.err(where, f"header card launch badges must target {expected_blob!r}")
    if learning.get("express") and "⚡" not in header:
        rep.err(where, "⚡ express notebooks must show ⚡ in the header card")
    if is_cloud and "☁️" not in header and "\u2601" not in header:
        rep.err(where, "☁️ notebooks must show ☁️ in the header card")

    waived = set(learning.get("waive", []))
    heads = _h2_headings(cells)
    required = CLOUD_SECTIONS if is_cloud else SECTIONS
    found_idx: dict[str, int] = {}
    for key, (needles, label) in required.items():
        hit = next((i for i, h in heads if any(n in h for n in needles)), None)
        if hit is None and key not in waived:
            rep.err(where, f"missing section heading: {label}")
        elif hit is not None:
            found_idx[key] = hit
    if not is_cloud and "selfcheck" in found_idx:
        sec = _section_text(cells, found_idx["selfcheck"])
        if len(re.findall(r"^\s*\d+\.\s", sec, re.MULTILINE)) < 3:
            rep.err(where, "✅ Self-check needs at least 3 numbered questions (Q7)")
        if "challenge" not in sec.lower():
            rep.err(where, "✅ Self-check must list the challenges (Q7)")
    if "godeeper" in found_idx and "http" not in _section_text(cells, found_idx["godeeper"]):
        rep.err(where, "📚 Go deeper needs at least one documentation link (Q8)")

    # Storytelling (Q6): no more than two consecutive code cells without Markdown.
    if "story" not in waived:
        run = 0
        for i, c in enumerate(cells):
            run = run + 1 if c["cell_type"] == "code" else 0
            if run == 3:
                rep.err(where, f"3+ code cells in a row at cell {i} — add a Markdown interpretation (Q6)")
                break

    # Execution state (Q1/Q5) and content checks.
    for i, c in enumerate(cells):
        text = _cell_text(c)
        tags = set(c.get("metadata", {}).get("tags", []))
        outputs_text = _output_text(c)
        blob = text + "\n" + outputs_text
        for label, pat in SECRET_PATTERNS.items():
            if pat.search(blob):
                rep.err(where, f"cell {i}: possible {label} (Q10)")
        for m in SA_EMAIL.finditer(blob):
            if m.group(1) not in SA_PLACEHOLDER_PROJECTS:
                rep.err(where, f"cell {i}: service-account email {m.group(0)!r} (Q10)")
        for s in forbidden:
            if s in blob:
                rep.err(where, f"cell {i}: contains a forbidden real identifier (Q10)")
        if c["cell_type"] == "markdown":
            for md_err in check_markdown.check_markdown_text(text, f"{where}#cell-{i}", is_ipynb=True):
                rep.err(where, md_err)
            continue
        if c["cell_type"] != "code":
            continue
        code_no_comments = "\n".join(ln.split("#", 1)[0] if not ln.lstrip().startswith(("'", '"')) else ln for ln in text.splitlines())
        if MODEL_ID_LITERAL.search(code_no_comments):
            rep.err(where, f"cell {i}: hard-coded Gemini/embedding model ID — read GEMINI_MODEL/EMBEDDING_MODEL from .env (Q10)")
        if WILDCARD_BIND.search(code_no_comments):
            rep.err(where, f"cell {i}: binds 0.0.0.0 — use 127.0.0.1 (Q14)")
        if ("<script" in text or "Javascript(" in text) and JS_DIALOG.search(text):
            rep.err(where, f"cell {i}: native browser dialog (alert/confirm/prompt) (Q14)")
        is_comment_license = "license" in tags and _is_comment_only_code(text)
        if is_cloud or is_template or allow_unexecuted or "skip-execution" in tags or is_comment_license:
            continue
        if text.strip() and c.get("execution_count") is None:
            rep.err(where, f"cell {i}: not executed (run the notebook and save outputs, Q1)")
        has_error = any(o.get("output_type") == "error" for o in c.get("outputs", []) or [])
        if has_error and "raises-exception" not in tags:
            rep.err(where, f"cell {i}: error output in a cell not tagged raises-exception (Q1)")
        if "raises-exception" in tags and not has_error:
            rep.err(where, f"cell {i}: tagged raises-exception but produced no error")
    if not is_cloud and not any("💥" in _cell_text(c) for c in cells if c["cell_type"] == "markdown"):
        rep.err(where, "needs at least one 💥 Break-it lab (Q5)")

    if (
        len(cells) <= 2
        or cells[2].get("cell_type") != "code"
        or "setup" not in set(cells[2].get("metadata", {}).get("tags", []))
    ):
        rep.err(where, "cell 2 must be the setup code cell with metadata.tags containing 'setup'")
    all_code = "\n".join(_cell_text(c) for c in cells if c["cell_type"] == "code")
    for bootstrap_needle in (
        'importlib.util.find_spec("learnkit") is None',
        "tempfile.gettempdir()",
        "learnkit.colab_setup(",
    ):
        if bootstrap_needle not in all_code:
            rep.err(where, f"setup cell must include {bootstrap_needle!r} + learnkit.colab_setup(...)")
    if "/content/_gcp_ai_eng" in all_code:
        rep.err(where, "setup cell must not hardcode '/content/_gcp_ai_eng' (use tempfile.gettempdir())")
    setup_src = _cell_text(cells[2]) if len(cells) > 2 else ""
    if "sparse-checkout" in setup_src:
        for bad_file_arg in ('"learning/pyproject.toml"', '"learning/.env.example"'):
            if bad_file_arg in setup_src:
                rep.err(where, f"setup cell sparse-checkout must pass directory paths only in cone mode, not {bad_file_arg}")
        if '"sparse-checkout", "add"' not in setup_src:
            rep.err(where, "setup cell sparse-checkout must use 'sparse-checkout add' on warm _gcp_ai_eng checkouts")

    if is_cloud:
        tags_all = {t for c in cells for t in c.get("metadata", {}).get("tags", [])}
        for needed in ("preflight", "cleanup"):
            if needed not in tags_all:
                rep.err(where, f"☁️ notebook needs a code cell tagged {needed!r} (Q16)")
        if re.search(r"bigquery|bqsql|bigframes|bpd\.", all_code, re.IGNORECASE) and "maximum_bytes_billed" not in all_code:
            rep.err(where, "☁️ BigQuery usage without maximum_bytes_billed (Q16)")
        if "learning-folder" not in all_code:
            rep.err(where, "☁️ notebook must label created resources with learning-folder (Q16)")
        for cloud_hook in (
            "auth.authenticate_user()",
            'os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE"',
            "# @param",
            "learnkit.gcp.preflight(",
        ):
            if cloud_hook not in all_code:
                rep.err(where, f"☁️ notebook pre-flight must include {cloud_hook!r} (Q16)")

    resolved_path = path.resolve()
    learning_root_resolved = LEARNING_ROOT.resolve()
    cand_learning = (
        learning_root_resolved
        if resolved_path.is_relative_to(learning_root_resolved)
        else (
            resolved_path.parents[1]
            if len(resolved_path.parents) >= 2 and resolved_path.parents[1].name == "learning"
            else None
        )
    )
    if not is_template and cand_learning is not None and (cand_learning / ".authoring").is_dir():
        authoring_py = cand_learning / ".authoring" / resolved_path.parent.name / f"{resolved_path.stem}.py"
        if not authoring_py.is_file():
            rep.err(where, f"missing percent-source counterpart {authoring_py.relative_to(cand_learning)}")
        else:
            expected_py = py2nb.notebook_to_py(nbformat.from_dict(nb))
            actual_py = authoring_py.read_text(encoding="utf-8")
            if actual_py != expected_py:
                rep.err(where, f".authoring/{resolved_path.parent.name}/{resolved_path.stem}.py is out of sync with .ipynb")
    return learning


def lint_folder(folder: Path, rep: Report, metas: dict[Path, dict]) -> None:
    where = folder.name
    m = FOLDER_RE.match(folder.name)
    if not m:
        return
    number = m.group(1)
    readme = folder / "README.md"
    if not readme.is_file():
        rep.err(where, "README.md missing")
    else:
        text = readme.read_text(encoding="utf-8")
        if not re.search(r"^#+ .*Official Documentation", text, re.MULTILINE | re.IGNORECASE):
            rep.err(where, "README needs an 'Official Documentation' links section (Q8)")
        if not re.search(r"^#+ .*Grounding", text, re.MULTILINE | re.IGNORECASE):
            rep.err(where, "README needs a Grounding block (Q9)")
    notebooks = sorted(p for p in folder.glob("*.ipynb"))
    if not notebooks:
        rep.warn(where, "no notebooks yet")
        return
    express = [p for p in notebooks if metas.get(p, {}).get("express")]
    cloud = [p for p in notebooks if CLOUD_MARKER in p.name]
    if number != "00":
        if len(express) != 3:
            rep.err(where, f"expected exactly three ⚡ notebooks, found {len(express)}")
        if len(cloud) != 1:
            rep.err(where, f"expected exactly one ☁️ notebook, found {len(cloud)}")
        elif cloud[0] != notebooks[-1]:
            rep.err(where, "the ☁️ notebook must be the last one")
    for sub in ("challenges", "challenges/solutions"):
        d = folder / sub
        if not d.is_dir() or not any(p.name != ".gitkeep" for p in d.iterdir()):
            rep.err(where, f"{sub}/ is missing or empty (Q7)")
    for script in folder.rglob("*.py"):
        if ".cache" in script.parts or ".ipynb_checkpoints" in script.parts:
            continue
        src = script.read_text(encoding="utf-8")
        if "# %%" in src:
            continue  # percent-format notebook source
        if re.search(r"^\s*(import matplotlib|from matplotlib)", src, re.MULTILINE) and 'matplotlib.use("Agg")' not in src and "matplotlib.use('Agg')" not in src:
            rep.err(str(script.relative_to(LEARNING_ROOT)), "scripts must call matplotlib.use(\"Agg\") (Q13)")
    for web in list(folder.rglob("*.html")) + list(folder.rglob("*.js")):
        if JS_DIALOG.search(web.read_text(encoding="utf-8", errors="ignore")):
            rep.err(str(web.relative_to(LEARNING_ROOT)), "native browser dialog (Q14)")


def _fresh_copy(dest: Path) -> None:
    """Copy what a fresh clone of learning/ would contain (tracked + untracked-but-not-ignored)."""
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z", "."], cwd=LEARNING_ROOT,  # noqa: S607
                         check=True, capture_output=True).stdout.decode("utf-8")
    for rel in filter(None, out.split("\0")):
        src = LEARNING_ROOT / rel
        if src.is_file():
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)


def run_express_isolated(folders: list[Path], *, fresh_downloads: bool, timeout: int) -> int:
    from execute_notebooks import execute_one

    failures = 0
    with tempfile.TemporaryDirectory(prefix="learning-q17-") as tmp:
        root = Path(tmp) / "learning"
        _fresh_copy(root)
        artifacts = Path(tmp) / "artifacts"
        # Shared downloads by default (public data is re-downloadable); --fresh-downloads starts empty.
        downloads = Path(tmp) / "downloads" if fresh_downloads else DOWNLOADS_DIR
        for folder in folders:
            rel = folder.resolve().relative_to(LEARNING_ROOT)
            for nb in sorted((root / rel).glob("*.ipynb")):
                meta = json.loads(nb.read_text(encoding="utf-8")).get("metadata", {}).get("learning", {})
                if not meta.get("express"):
                    continue
                if artifacts.exists():
                    shutil.rmtree(artifacts)
                artifacts.mkdir(parents=True)
                res = execute_one(str(nb), timeout=timeout, fast_mode=True, threads=4, save=False,
                                  artifacts_dir=str(artifacts), downloads_dir=str(downloads),
                                  learning_root=str(root))
                icon = "✅" if res["status"] == "passed" else "❌"
                print(f"{icon} Q17 {res['seconds']:7.1f}s  {rel}/{nb.name}", flush=True)
                if res["status"] != "passed":
                    failures += 1
                    print("    " + (res["error"] or "").replace("\n", "\n    ")[-2500:])
    return failures


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="folders and/or notebooks")
    ap.add_argument("--allow-unexecuted", action="store_true", help="do not require saved outputs (templates)")
    ap.add_argument("--cloud", action="store_true", help="lint only ☁️ notebooks")
    ap.add_argument("--run-express-isolated", action="store_true", help="Q17: run each ⚡ notebook alone in a fresh copy")
    ap.add_argument("--fresh-downloads", action="store_true", help="with --run-express-isolated: also start with no downloads (needs network)")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args(argv)

    targets = [Path(p).resolve() for p in args.paths]
    if args.run_express_isolated:
        folders = [t for t in targets if t.is_dir()]
        failures = run_express_isolated(folders, fresh_downloads=args.fresh_downloads, timeout=args.timeout)
        print(f"\nQ17 express isolation: {'PASS' if failures == 0 else f'{failures} FAILED'}")
        return 1 if failures else 0

    rep = Report()
    forbidden = _forbidden_strings()
    metas: dict[Path, dict] = {}
    folders: list[Path] = []
    for t in targets:
        if t.is_dir():
            if FOLDER_RE.match(t.name):
                folders.append(t)
            else:  # e.g. learning/ itself: lint every NN-topic folder below it
                folders += sorted(d for d in t.iterdir() if d.is_dir() and FOLDER_RE.match(d.name))
    for nb in find_notebooks([str(t) for t in targets]):
        if args.cloud and CLOUD_MARKER not in nb.name:
            continue
        metas[nb] = lint_notebook(nb, rep, allow_unexecuted=args.allow_unexecuted, forbidden=forbidden)
    if not args.cloud:
        for folder in dict.fromkeys(folders):
            lint_folder(folder, rep, metas)
    for w in rep.warnings:
        print(w)
    for e in rep.errors:
        print(e)
    print(f"\nLinted {len(metas)} notebook(s) in {len(targets)} path(s): {len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
