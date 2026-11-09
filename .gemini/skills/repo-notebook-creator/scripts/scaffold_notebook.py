"""Deterministic notebook scaffolder and 5-runtime boilerplate upgrader for gcp-ai-engineering.

Supports 5 profiles:
  * learning-cpu      -> learning/.authoring/<folder>/<stem>.py + learning/<folder>/<stem>.ipynb
  * learning-express  -> same with express=True, ⚡ in H1, Q17 standalone structure
  * learning-cloud    -> *scale_on_gcp*.ipynb with 4 GCP badges, guarded preflight, cleanup
  * workshop-local    -> standalone workshops/ or demos/ .ipynb with 2 badges + 5-runtime setup
  * workshop-gcp      -> standalone workshops/ or demos/ .ipynb with 4/5 GCP badges + setup/preflight

Also supports --upgrade-boilerplate to idempotently stamp Cell 0 (Apache-2.0 License + LinkedIn),
Cell 1 (tiered launch badges + single Eri Santos LinkedIn line), Cell 2 (tags=["setup"] on
workshops/<ws>/), deterministic cell IDs, and clean workshop outputs.
"""

from __future__ import annotations

import argparse
import atexit
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import warnings
from collections.abc import Sequence
from pathlib import Path

sys.dont_write_bytecode = True

try:
    import nbformat
    from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook
except ModuleNotFoundError:
    if __name__ == "__main__":
        _repo_cand = Path(__file__).resolve().parents[4]
        for _venv_rel in ("tools/.venv/bin/python", "learning/.venv/bin/python"):
            _venv_py = _repo_cand / _venv_rel
            if _venv_py.is_file() and _venv_py.resolve() != Path(sys.executable).resolve():
                os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
                os.execv(str(_venv_py), [str(_venv_py), __file__, *sys.argv[1:]])  # noqa: S606, RUF100
    raise

_PYCACHE_DIR = Path(__file__).resolve().parent / "__pycache__"
shutil.rmtree(_PYCACHE_DIR, ignore_errors=True)
atexit.register(shutil.rmtree, _PYCACHE_DIR, True)

PROFILES = (
    "learning-cpu",
    "learning-express",
    "learning-cloud",
    "workshop-local",
    "workshop-gcp",
)

DEFAULT_REPO_SLUG = "ersantosnet/gcp-ai-engineering"
DEFAULT_BRANCH = "main"
AUTHOR_NAME = "Eri Santos"
AUTHOR_LINKEDIN = "https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/"
AUTHOR_MARKDOWN = f"**Author:** [{AUTHOR_NAME}]({AUTHOR_LINKEDIN})"

COLAB_ICON_URL = "https://www.gstatic.com/pantheon/images/bigquery/welcome_page/colab-logo.svg"
COLAB_ENTERPRISE_ICON_URL = (
    "https://lh3.googleusercontent.com/JmcxdQi-qOpctIvWKgPtrzZdJJK-J3sWE1RsfjZNwshCFgE_9fULcNpuXYTilIR2hjwN"
)
WORKBENCH_ICON_URL = "https://storage.googleapis.com/github-repo/workbench-icon.svg"
BIGQUERY_STUDIO_ICON_URL = "https://www.gstatic.com/images/branding/gcpiconscolors/bigquery/v1/32px.svg"
GITHUB_ICON_URL = (
    "https://raw.githubusercontent.com/googleapis/python-bigquery-dataframes/refs/heads/main/third_party/logo/github-logo.png"
)

FIVE_BADGE_WORKSHOPS = frozenset({"apache-spark-ml", "bigquery-ai-ml-bigframes", "bigquery-graph"})
FOUR_BADGE_WORKSHOPS = frozenset({
    "agent-platform-mlops",
    "model-armor",
    "ai-native-harness-engineering",
})
TWO_BADGE_WORKSHOPS = frozenset({"machine-learning"})
PRESERVE_EXECUTED_OUTPUTS_WORKSHOPS = frozenset({"apache-spark-ml"})

WORKSHOP_CLOUD_EXTRAS: dict[str, list[str]] = {
    "apache-spark-ml": [
        "google-cloud-spark-connect",
        "google-cloud-dataproc",
        "google-cloud-bigquery",
        "google-cloud-bigquery-storage",
        "google-cloud-aiplatform",
        "google-genai",
        "pyiceberg",
        "xgboost",
    ],
    "bigquery-ai-ml-bigframes": [
        "google-cloud-bigquery",
        "google-cloud-bigquery-storage",
        "bigquery-magics",
        "bigframes",
    ],
    "bigquery-graph": [
        "google-cloud-bigquery",
        "bigquery-magics",
        "networkx",
    ],
    "agent-platform-mlops": ["google-cloud-aiplatform"],
}

LICENSE_CELL_SOURCE = (
    "# @title Copyright & License (click to expand)\n"
    f"# Copyright 2026 {AUTHOR_NAME} ({AUTHOR_LINKEDIN})\n"
    "#\n"
    '# Licensed under the Apache License, Version 2.0 (the "License");\n'
    "# you may not use this file except in compliance with the License.\n"
    "# You may obtain a copy of the License at\n"
    "#\n"
    "#     https://www.apache.org/licenses/LICENSE-2.0\n"
    "#\n"
    "# Unless required by applicable law or agreed to in writing, software\n"
    '# distributed under the License is distributed on an "AS IS" BASIS,\n'
    "# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.\n"
    "# See the License for the specific language governing permissions and\n"
    "# limitations under the License."
)

HTML_TABLE_BLOCK_RE = re.compile(
    r"\n*<table\b[^>]*>.*?</table>(?:\s*\*\*Author:\*\*[^\n]*)*\n*",
    re.DOTALL | re.IGNORECASE,
)
BADGE_TABLE_MARKERS = (
    "colab.research.google.com",
    "console.cloud.google.com/vertex-ai",
    "console.cloud.google.com/bigquery",
    "View on GitHub",
    "Open in Colab",
)
STANDALONE_AUTHOR_LINE_RE = re.compile(r"^\s*\*\*Author:\*\*[^\n]*\n?", re.MULTILINE)


def _is_badge_table_block(block: str) -> bool:
    return bool(re.search(r"<table\b[^>]*\balign\s*=", block, re.IGNORECASE)) or any(
        marker in block for marker in BADGE_TABLE_MARKERS
    )


def _detect_repo_root() -> Path:
    here = Path(__file__).resolve()
    if len(here.parents) >= 5 and (here.parents[4] / "AGENTS.md").is_file():
        return here.parents[4]
    return Path.cwd().resolve()


def _resolve_rel_repo_path(nb_path: Path, repo_root: Path) -> str:
    resolved_nb = nb_path.resolve()
    resolved_root = repo_root.resolve()
    if resolved_nb.is_relative_to(resolved_root):
        return resolved_nb.relative_to(resolved_root).as_posix()
    parts = resolved_nb.parts
    for idx in range(len(parts) - 2, -1, -1):
        if parts[idx] in {"workshops", "learning", "demos"}:
            return "/".join(parts[idx:])
    return nb_path.name


def _classify_workshop_path(rel_repo_path: str) -> tuple[bool, str, str]:
    parts = [p for p in rel_repo_path.strip("/").split("/") if p]
    if len(parts) >= 3 and parts[0] == "workshops":
        ws_name = parts[1]
        lesson_parts = parts[2:-1]
        return True, ws_name, ("/".join(lesson_parts) if lesson_parts else ".")
    return False, "", "."


def _workshop_tier_settings(
    ws_name: str,
    *,
    explicit_cloud: bool | None,
    explicit_bq: bool,
) -> tuple[bool, bool, bool, str, list[str]]:
    if ws_name in FIVE_BADGE_WORKSHOPS:
        loc = "us-central1" if ws_name == "apache-spark-ml" else "US"
        return True, True, True, loc, list(WORKSHOP_CLOUD_EXTRAS.get(ws_name, []))
    if ws_name in FOUR_BADGE_WORKSHOPS:
        loc = "global" if ws_name == "ai-native-harness-engineering" else "us-central1"
        return True, False, True, loc, list(WORKSHOP_CLOUD_EXTRAS.get(ws_name, []))
    if ws_name in TWO_BADGE_WORKSHOPS:
        return False, False, False, "us-central1", []
    use_cloud = bool(explicit_cloud) or explicit_bq
    return use_cloud, explicit_bq, use_cloud, "us-central1", []


def build_badge_table(
    rel_repo_path: str,
    *,
    cloud: bool = False,
    bigquery_studio: bool = False,
    repo_slug: str = DEFAULT_REPO_SLUG,
    branch: str = DEFAULT_BRANCH,
) -> str:
    rel = rel_repo_path.lstrip("/")
    colab_url = f"https://colab.research.google.com/github/{repo_slug}/blob/{branch}/{rel}"
    github_url = f"https://github.com/{repo_slug}/blob/{branch}/{rel}"
    raw_url = f"https://raw.githubusercontent.com/{repo_slug}/{branch}/{rel}"
    encoded_raw = urllib.parse.quote(raw_url, safe=":")

    items: list[tuple[str, str, str, str]] = [
        (colab_url, COLAB_ICON_URL, "Google Colaboratory logo", "Open in Colab"),
    ]
    if cloud:
        items.append((
            f"https://console.cloud.google.com/vertex-ai/colab/import/{encoded_raw}",
            COLAB_ENTERPRISE_ICON_URL,
            "Google Cloud Colab Enterprise logo",
            "Open in Colab Enterprise",
        ))
        items.append((
            f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={raw_url}",
            WORKBENCH_ICON_URL,
            "Vertex AI Workbench logo",
            "Open in Vertex AI Workbench",
        ))
    if bigquery_studio:
        items.append((
            f"https://console.cloud.google.com/bigquery/import?url={raw_url}",
            BIGQUERY_STUDIO_ICON_URL,
            "BigQuery Studio logo",
            "Open in BigQuery Studio",
        ))
    items.append((github_url, GITHUB_ICON_URL, "GitHub logo", "View on GitHub"))

    cells_html = [
        '    <td style="text-align: center">\n'
        f'      <a href="{href}">\n'
        f'        <img width="32px" src="{icon}" alt="{alt}"><br>{label}\n'
        "      </a>\n"
        "    </td>"
        for href, icon, alt, label in items
    ]
    return "<table>\n  <tr>\n" + "\n".join(cells_html) + "\n  </tr>\n</table>"


def _comment_markdown(md_text: str) -> str:
    return "\n".join(f"# {ln}" if ln else "#" for ln in md_text.splitlines())


def _build_learning_colab_bootstrap(
    folder_name: str,
    groups: Sequence[str],
    repo_slug: str = DEFAULT_REPO_SLUG,
    *,
    repo_root: Path | None = None,
) -> str:
    for base in ([repo_root] if repo_root else []) + [_detect_repo_root()]:
        common_py = base / "learning" / "shared" / "tools" / "_common.py"
        if common_py.is_file() and 'find_spec("learnkit")' in common_py.read_text(encoding="utf-8"):
            spec = importlib.util.spec_from_file_location("_learning_common_mod", common_py)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                fn = getattr(mod, "build_colab_bootstrap_snippet", None)
                if callable(fn):
                    return str(fn(folder_name, groups, repo_slug=repo_slug))

    sparse_dirs = ['"learning/shared"']
    if folder_name and not folder_name.startswith("NN"):
        sparse_dirs.append(f'"learning/{folder_name}"')
    sparse_expr = (
        f"({sparse_dirs[0]},)" if len(sparse_dirs) == 1 else f"({', '.join(sparse_dirs)})"
    )
    groups_repr = json.dumps(list(groups))
    return (
        "# Setup — remote bootstrap (0.00 ms local no-op) + import learnkit FIRST "
        "(sets learning/.cache)\n"
        "import importlib.util\n"
        "import sys\n"
        "\n"
        'if importlib.util.find_spec("learnkit") is None:\n'
        "    import shutil as _shutil\n"
        "    import subprocess as _sp\n"
        "    import tempfile as _tempfile\n"
        "    from pathlib import Path as _Path\n"
        "\n"
        '    _repo_dir = _Path(_tempfile.gettempdir()) / "_gcp_ai_eng"\n'
        '    _git = _shutil.which("git") or "/usr/bin/git"\n'
        f"    _sparse_dirs = {sparse_expr}\n"
        '    if not (_repo_dir / ".git").is_dir():\n'
        "        _sp.run(  # noqa: S603\n"
        '            [_git, "clone", "--depth=1", "--filter=blob:none", "--sparse",\n'
        f'             "https://github.com/{repo_slug}.git", str(_repo_dir)],\n'
        "            check=False,\n"
        "        )\n"
        "        _sp.run(  # noqa: S603\n"
        '            [_git, "-C", str(_repo_dir), "sparse-checkout", "set", *_sparse_dirs],\n'
        "            check=False,\n"
        "        )\n"
        "    elif any(not (_repo_dir / _d).is_dir() for _d in _sparse_dirs):\n"
        "        _sp.run(  # noqa: S603\n"
        '            [_git, "-C", str(_repo_dir), "sparse-checkout", "add", *_sparse_dirs],\n'
        "            check=False,\n"
        "        )\n"
        '    if str(_repo_dir / "learning" / "shared") not in sys.path:\n'
        '        sys.path.insert(0, str(_repo_dir / "learning" / "shared"))\n'
        "\n"
        "import learnkit  # noqa: I001\n"
        "\n"
        f'learnkit.colab_setup(folder="{folder_name}", groups={groups_repr})'
    )


_WS_SETUP_BASE_TMPL = """\
# 5-Runtime Environment Setup (Local uv no-op; single-file sparse-checkout in Colab / Workbench / BQ Studio)
import os
import random
import sys
from pathlib import Path

_WS_NAME = __WS_NAME__
_REL_LESSON = __REL_LESSON__
_EXTRA_PKGS = __EXTRAS__
REPO_ROOT: Path | None = None
WORKSHOP_DIR: Path | None = None

_env_root = os.environ.get("GCP_AI_ENG_REPO_ROOT", "").strip()
_search_roots = ([Path(_env_root).expanduser().resolve()] if _env_root else []) + [
    Path.cwd().resolve(),
    *Path.cwd().resolve().parents,
]
for _cand in _search_roots:
    if _WS_NAME and (_cand / "workshops" / _WS_NAME / "pyproject.toml").is_file():
        REPO_ROOT = _cand
        WORKSHOP_DIR = _cand / "workshops" / _WS_NAME
        break
    if _WS_NAME and _cand.name == _WS_NAME and (_cand / "pyproject.toml").is_file():
        WORKSHOP_DIR = _cand
        REPO_ROOT = _cand.parent.parent if _cand.parent.name == "workshops" else _cand.parent
        break
    if not _WS_NAME and ((_cand / "pyproject.toml").is_file() or (_cand / "AGENTS.md").is_file()):
        WORKSHOP_DIR = Path.cwd().resolve()
        REPO_ROOT = _cand if (_cand / "AGENTS.md").is_file() else None
        break

if WORKSHOP_DIR is None:
    import importlib.metadata as _im
    import re as _re
    import shutil as _shutil
    import subprocess as _sp
    import tempfile as _tempfile
    import tomllib as _tomllib

    REPO_ROOT = Path(_tempfile.gettempdir()) / "_gcp_ai_eng"
    _git = _shutil.which("git") or "/usr/bin/git"
    _sparse_target = f"workshops/{_WS_NAME}" if _WS_NAME else "workshops"
    if not (REPO_ROOT / ".git").is_dir():
        _sp.run(  # noqa: S603
            [_git, "clone", "--depth=1", "--filter=blob:none", "--sparse",
             "https://github.com/__REPO_SLUG__.git", str(REPO_ROOT)],
            check=False,
        )
        _sp.run(  # noqa: S603
            [_git, "-C", str(REPO_ROOT), "sparse-checkout", "set", _sparse_target],
            check=False,
        )
    elif not (REPO_ROOT / _sparse_target).is_dir():
        _sp.run(  # noqa: S603
            [_git, "-C", str(REPO_ROOT), "sparse-checkout", "add", _sparse_target],
            check=False,
        )
    WORKSHOP_DIR = (REPO_ROOT / _sparse_target) if (REPO_ROOT / _sparse_target).is_dir() else Path.cwd().resolve()
    _remote_lesson = WORKSHOP_DIR if _REL_LESSON in {"", "."} else (WORKSHOP_DIR / _REL_LESSON)
    if _remote_lesson.is_dir():
        os.chdir(_remote_lesson)
    _reqs: list[str] = []
    _pyproject = WORKSHOP_DIR / "pyproject.toml"
    if _pyproject.is_file():
        with _pyproject.open("rb") as _f:
            _reqs.extend(_tomllib.load(_f).get("project", {}).get("dependencies", []))
    _reqs.extend(_EXTRA_PKGS)
    _skip = {"jupyter", "ipykernel", "jupyterlab"}
    _seen: set[str] = set()
    _missing: list[str] = []
    for _spec in _reqs:
        _dist = _re.split(r"[<>=!~;\\[\\s]", _spec.strip(), maxsplit=1)[0].strip()
        _norm = _dist.lower().replace("_", "-")
        if not _norm or _norm in _skip or _norm in _seen:
            continue
        _seen.add(_norm)
        try:
            _im.distribution(_dist)
        except _im.PackageNotFoundError:
            _missing.append("scikit-learn" if _norm == "scikit-learn" else _spec)
    if _missing:
        _sp.run([sys.executable, "-m", "pip", "install", "-q", *_missing], check=False)  # noqa: S603

LESSON_DIR = (
    WORKSHOP_DIR
    if _REL_LESSON in {"", "."}
    else (WORKSHOP_DIR / _REL_LESSON if (WORKSHOP_DIR / _REL_LESSON).is_dir() else Path.cwd().resolve())
)
for _p in (str(WORKSHOP_DIR), str(LESSON_DIR)):
    if _p in sys.path:
        sys.path.remove(_p)
sys.path.insert(0, str(WORKSHOP_DIR))
sys.path.insert(0, str(LESSON_DIR))

_PLACEHOLDERS = {
    "", "[your-project-id]", "[your-gcp-location]", "my-project", "my-project-id",
    "my-gcp-project-id", "your-gcp-project-id", "your-project-id", "your-project",
    "project-id", "example-project", "enterprise-mlops-prod",
}


def _is_placeholder(val: str | None) -> bool:
    s = (val or "").strip()
    return s.lower() in _PLACEHOLDERS or (s.startswith("[") and s.endswith("]"))


_dotenv_values: dict[str, str] = {}
_env_search = [Path.cwd() / ".env", LESSON_DIR / ".env", WORKSHOP_DIR / ".env"]
if REPO_ROOT is not None:
    _env_search.append(REPO_ROOT / ".env")
for _ef in dict.fromkeys(p.resolve() for p in _env_search):
    if _ef.name == ".env" and _ef.is_file():
        for _raw_ln in _ef.read_text(encoding="utf-8", errors="ignore").splitlines():
            _ln = _raw_ln.strip()
            if not _ln or _ln.startswith("#") or "=" not in _ln:
                continue
            _k, _v = _ln.removeprefix("export ").split("=", 1)
            _k, _v = _k.strip(), _v.strip()
            if len(_v) >= 2 and _v[0] == _v[-1] and _v[0] in {"'", '"'}:
                _v = _v[1:-1]
            if _k and _k not in _dotenv_values and not _is_placeholder(_v):
                _dotenv_values[_k] = _v
                if _k not in os.environ or _is_placeholder(os.environ.get(_k)):
                    os.environ[_k] = _v

SEED = 42
random.seed(SEED)"""

_WS_SETUP_BQ_TMPL = """\
try:
    import importlib.util as _ilu

    from IPython import get_ipython as _get_ipython

    _ip = _get_ipython()
    if _ip is not None and "bigquery" not in _ip.magics_manager.magics.get("cell", {}):
        if _ilu.find_spec("bigquery_magics") is not None:
            _ip.extension_manager.load_extension("bigquery_magics")
        elif _ilu.find_spec("google.cloud.bigquery") is not None:
            _ip.extension_manager.load_extension("google.cloud.bigquery")
except Exception:
    _ip = None"""

_WS_SETUP_GCP_TMPL = """\

if "google.colab" in sys.modules and os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE":
    from google.colab import auth as _colab_auth

    _colab_auth.authenticate_user()

PROJECT_ID = "[your-project-id]"  # @param {type: "string", placeholder: "[your-project-id]", isTemplate: true}
LOCATION = __DEFAULT_LOC__  # @param {type: "string"}

_is_remote_runtime = (
    "google.colab" in sys.modules
    or os.environ.get("VERTEX_PRODUCT", "").strip() in {"COLAB_ENTERPRISE", "WORKBENCH_INSTANCE"}
    or bool(os.environ.get("DL_ANACONDA_HOME", "").strip())
)
for _cand_proj in (
    PROJECT_ID,
    _dotenv_values.get("GOOGLE_CLOUD_PROJECT", ""),
    _dotenv_values.get("GCP_PROJECT_ID", ""),
    os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
    os.environ.get("GCP_PROJECT_ID", ""),
    os.environ.get("CLOUDSDK_CORE_PROJECT", ""),
):
    if not _is_placeholder(_cand_proj):
        PROJECT_ID = _cand_proj.strip()
        break

if _is_placeholder(PROJECT_ID) and _is_remote_runtime:
    if "google.colab" in sys.modules:
        for _ukey in ("GOOGLE_CLOUD_PROJECT", "GCP_PROJECT_ID"):
            try:
                from google.colab import userdata as _colab_userdata

                _uval = _colab_userdata.get(_ukey)
            except Exception:
                _uval = None
            if _uval and not _is_placeholder(str(_uval)):
                PROJECT_ID = str(_uval).strip()
                break
    if _is_placeholder(PROJECT_ID):
        try:
            import google.auth as _google_auth

            _, _adc_proj = _google_auth.default()
        except Exception:
            _adc_proj = None
        if _adc_proj and not _is_placeholder(str(_adc_proj)):
            PROJECT_ID = str(_adc_proj).strip()

_default_loc = __DEFAULT_LOC__
if _is_placeholder(LOCATION) or LOCATION == _default_loc:
    for _loc_cand in (
        _dotenv_values.get("MODEL_ARMOR_LOCATION", "") if _WS_NAME == "model-armor" else "",
        _dotenv_values.get("GOOGLE_CLOUD_LOCATION", ""),
        _dotenv_values.get("GOOGLE_CLOUD_REGION", ""),
        os.environ.get("MODEL_ARMOR_LOCATION", "") if _WS_NAME == "model-armor" else "",
        os.environ.get("GOOGLE_CLOUD_LOCATION", ""),
        os.environ.get("GOOGLE_CLOUD_REGION", ""),
    ):
        if _loc_cand and not _is_placeholder(_loc_cand):
            LOCATION = _loc_cand.strip()
            break
    else:
        LOCATION = _default_loc

if not _is_placeholder(PROJECT_ID):
    os.environ["GOOGLE_CLOUD_PROJECT"] = PROJECT_ID
    os.environ["GCP_PROJECT_ID"] = PROJECT_ID
os.environ["GOOGLE_CLOUD_LOCATION"] = LOCATION
os.environ["GOOGLE_CLOUD_REGION"] = LOCATION__MODEL_ARMOR_ENV__
_masked_project = (
    PROJECT_ID
    if _is_placeholder(PROJECT_ID)
    else ("***" if len(PROJECT_ID) <= 6 else f"{PROJECT_ID[:3]}***{PROJECT_ID[-2:]}")
)
print(f"Environment ready · project={_masked_project} · location={LOCATION} · seed={SEED}")"""


def _build_workshop_setup_source(
    *,
    ws_name: str,
    rel_lesson_dir: str,
    include_gcp_preflight: bool,
    default_location: str = "us-central1",
    extra_packages: Sequence[str] = (),
    repo_slug: str = DEFAULT_REPO_SLUG,
) -> str:
    chunks = [
        _WS_SETUP_BASE_TMPL.replace("__WS_NAME__", json.dumps(ws_name))
        .replace("__REL_LESSON__", json.dumps(rel_lesson_dir))
        .replace("__EXTRAS__", json.dumps(list(extra_packages)))
        .replace("__REPO_SLUG__", repo_slug)
    ]
    if ws_name in FIVE_BADGE_WORKSHOPS:
        chunks.append(_WS_SETUP_BQ_TMPL)
    if include_gcp_preflight:
        extra_env = ""
        if ws_name == "model-armor":
            extra_env = '\nos.environ["MODEL_ARMOR_LOCATION"] = LOCATION'
        elif ws_name == "apache-spark-ml":
            extra_env = (
                '\nBQ_LOCATION = (_dotenv_values.get("BQ_LOCATION") or os.environ.get("BQ_LOCATION") or "US").strip()'
                '\nos.environ["BQ_LOCATION"] = BQ_LOCATION'
            )
        chunks.append(
            _WS_SETUP_GCP_TMPL.replace("__DEFAULT_LOC__", json.dumps(default_location)).replace(
                "__MODEL_ARMOR_ENV__", extra_env
            )
        )
    else:
        chunks.append('print(f"Environment ready · Python {sys.version.split()[0]} · seed={SEED}")')
    return "\n".join(chunks)


def _normalize_cell_ids(nb: nbformat.NotebookNode, seed_key: str) -> None:
    seen: set[str] = set()
    id_re = re.compile(r"^[a-zA-Z0-9-_]{1,64}$")
    for idx, cell in enumerate(nb.cells):
        cid = cell.get("id")
        if not isinstance(cid, str) or not id_re.match(cid) or cid in seen:
            digest = hashlib.sha256(f"{seed_key}:{idx}:{cell.cell_type}".encode()).hexdigest()[:8]
            cid = f"cell-{idx:02d}-{digest}"
            while cid in seen:
                cid = f"{cid}-x"
            cell["id"] = cid
        seen.add(cid)


def _clean_header_markdown(raw_md: str, badges: str, *, default_title: str = "Notebook") -> str:
    cleaned = HTML_TABLE_BLOCK_RE.sub(
        lambda m: "\n\n" if _is_badge_table_block(m.group(0)) else m.group(0),
        raw_md,
    )
    cleaned = STANDALONE_AUTHOR_LINE_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    lines = cleaned.splitlines()
    h1_idx = next((i for i, ln in enumerate(lines) if ln.startswith("# ") and ln[2:].strip()), None)
    if h1_idx is None:
        head = [f"# {default_title}"]
        tail = [ln for ln in lines if not (ln.startswith("#") and not ln.lstrip("#").strip())]
    else:
        head = lines[: h1_idx + 1]
        tail = lines[h1_idx + 1 :]
    while tail and not tail[0].strip():
        tail.pop(0)
    return (
        "\n".join(head) + f"\n\n{badges}\n\n{AUTHOR_MARKDOWN}\n" + ("\n" + "\n".join(tail) if tail else "")
    ).rstrip()


def _build_learning_percent_source(
    *,
    profile: str,
    rel_repo_path: str,
    folder_name: str,
    nb_number: int,
    title: str,
    groups: list[str],
    minutes: int,
    bigquery_studio: bool,
    repo_slug: str,
    repo_root: Path | None = None,
) -> str:
    is_express = profile == "learning-express"
    is_cloud = profile == "learning-cloud"
    folder_num = folder_name.split("-", 1)[0]
    effective_groups = list(groups)
    if is_cloud and "gcp" not in effective_groups:
        effective_groups.append("gcp")

    meta = {
        "folder": folder_num,
        "number": nb_number,
        "title": title,
        "express": is_express,
        "cloud": is_cloud,
        "minutes": minutes,
        "groups": effective_groups,
    }
    suffix = " ⚡" if is_express else (" ☁️" if is_cloud else "")
    badges = build_badge_table(
        rel_repo_path,
        cloud=is_cloud,
        bigquery_studio=bigquery_studio,
        repo_slug=repo_slug,
    )
    install_cmd = f"`uv sync --group {effective_groups[0]}`" if effective_groups else "`uv sync`"

    header_md = (
        f"# {nb_number:02d} · {title}{suffix}\n\n"
        f"{badges}\n\n"
        f"{AUTHOR_MARKDOWN}\n\n"
        "> **Promise:** describe in one concrete sentence what the learner will build and verify.\n\n"
        "| | |\n"
        "| :--- | :--- |\n"
        "| 🎯 **Goals** | 1) understand the intuition · 2) implement and verify · 3) connect to production AI systems |\n"
        f"| ⏱️ **Time** | ≈ {minutes} min reading + doing · measured FAST_MODE run: ≈ 1 min |\n"
        "| 💻 **Compute** | `FAST_MODE=1` finishes in ≤ 10 min on CPU (☁️ requires GCP credentials when run live) |\n"
        f"| 📋 **Prerequisites** | Folder {folder_num} fundamentals (zero cross-notebook file dependencies) |\n"
        f"| 📦 **Install** | From `learning/`: {install_cmd} (or `uv sync --all-groups`) |\n"
        "| 🚀 **FAST_MODE** | `FAST_MODE=1` (default) subsamples data for fast iteration; `FAST_MODE=0` runs full scale |"
    )
    bootstrap = _build_learning_colab_bootstrap(folder_name, effective_groups, repo_slug, repo_root=repo_root)

    parts: list[str] = [
        f"# learning-meta: {json.dumps(meta, sort_keys=True, ensure_ascii=False)}",
        '# %% tags=["license"]',
        LICENSE_CELL_SOURCE,
        "",
        "# %% [markdown]",
        _comment_markdown(header_md),
        "",
        '# %% tags=["setup"]',
        bootstrap,
    ]
    if not is_cloud:
        parts.extend([
            "import matplotlib.pyplot as plt",
            "import numpy as np",
        ])
    parts.extend([
        "",
        "rng = learnkit.setup()",
        "FAST_MODE = learnkit.FAST_MODE",
        "",
    ])

    if is_cloud:
        cloud_body = """\
# %% [markdown]
# ## 🧠 Intuition
#
# Explain what scaling this workflow to managed Google Cloud infrastructure unlocks compared to single-node CPU execution.
#
# ## ✈️ Pre-flight
#
# Authenticate (in Consumer Colab), resolve `PROJECT_ID` and `LOCATION` from `# @param` or `learning/.env`, enforce `maximum_bytes_billed`, and attach `learning-folder` cost-attribution labels.

# %% tags=["preflight"]
# ✈️ Google Cloud & Colab Pre-flight
import os
import secrets
import sys

if "google.colab" in sys.modules and os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE":
    from google.colab import auth

    auth.authenticate_user()

PROJECT_ID = "[your-project-id]"  # @param {type: "string", placeholder: "[your-project-id]", isTemplate: true}
LOCATION = "[your-gcp-location]"  # @param {type: "string", placeholder: "us-central1", isTemplate: true}

gcp_cfg = learnkit.gcp.preflight(
    folder="__FOLDER_NUM__",
    project_id=PROJECT_ID,
    location=LOCATION,
    default_location="us-central1",
)
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "model-placeholder")
RUN_SUFFIX = secrets.token_hex(3)
RESOURCE_LABELS = {"learning-folder": "__FOLDER_NUM__", "learning-run": RUN_SUFFIX}
maximum_bytes_billed = 1 * 1024**3  # 1 GiB BigQuery safety cap
print(f"Labels: {RESOURCE_LABELS} · maximum_bytes_billed={maximum_bytes_billed:,}")

# %% [markdown]
# ## 🛠️ Managed Cloud Workflow
#
# Implement the Google Cloud step-by-step workflow here (reading model IDs from environment variables).
#
# ## 🧹 Cleanup
#
# Delete every temporary cloud resource created in this run and verify deletion.

# %% tags=["cleanup"]
# Delete temporary cloud artifacts created with RUN_SUFFIX and confirm cleanup
print(f"🧹 Verified cleanup for run suffix: {RUN_SUFFIX}")

# %% [markdown]
# ## 📚 Go deeper
#
# | Resource | Why read it |
# | :--- | :--- |
# | [Google Cloud Documentation](https://cloud.google.com/docs) | Official product guides and API reference |"""
        parts.append(cloud_body.replace("__FOLDER_NUM__", folder_num))
    else:
        parts.append(
            """\
# %% [markdown]
# ## 🧠 Intuition
#
# Introduce the core mental model with one concrete picture before equations.

# %%
xs = np.linspace(-2.0, 2.0, 100)
fig, ax = plt.subplots(figsize=(6, 3))
ax.plot(xs, xs**2, label="$f(x) = x^2$")
ax.set_title("Core Intuition")
ax.legend()
plt.show()

# %% [markdown]
# **What to notice:** interpret the figure quantitatively.
#
# ## 🔮 Predict
#
# Write down what outcome you expect before running the from-scratch build.

# %%
prediction = "Write your hypothesis here"

# %% [markdown]
# ## 🛠️ Build it from scratch
#
# Implement the algorithm step-by-step in NumPy.

# %%
def reference_fn(values: np.ndarray) -> float:
    arr = np.asarray(values, dtype=float)
    return float(np.mean(arr**2))


sample = rng.normal(size=64)
score = reference_fn(sample)
print(f"From-scratch score: {score:.6f}")

# %% [markdown]
# ## 🔬 Verify against the library
#
# Prove numerical parity against the reference library.

# %%
from sklearn.metrics import mean_squared_error

learnkit.assert_close(score, mean_squared_error(np.zeros_like(sample), sample), rtol=1e-12, name="parity")

# %% [markdown]
# ## 🎛️ Play
#
# Run a static parameter sweep (plus optional interactive slider).

# %%
for scale in (0.25, 0.5, 1.0, 2.0):
    print(f"scale={scale:.2f} -> {reference_fn(sample * scale):.4f}")

# %% [markdown]
# ## 💥 Break-it lab
#
# Trigger a realistic failure mode, diagnose it, and fix it.

# %% tags=["raises-exception"]
mean_squared_error(sample, sample[:-1])

# %% [markdown]
# **Diagnosis & fix:** align array shapes before scoring.

# %%
with learnkit.expect_failure(ValueError, match="inconsistent numbers of samples"):
    mean_squared_error(sample, sample[:-1])

# %% [markdown]
# ## 🏭 Where this shows up in production AI systems
#
# Connect the mechanism to production ML/LLM systems.
#
# ### Key takeaways
#
# - Takeaway 1 grounded in the experiment above.
# - Takeaway 2.
#
# ## ✅ Self-check
#
# 1. What breaks when input assumptions are violated?
# 2. How did we verify numerical parity?
# 3. How does `FAST_MODE` trade speed for sample size?
#
# **Challenges** (see `challenges/solutions/`):
#
# - 🧩 **Challenge 1:** extend the from-scratch function.
# - 🧩 **Challenge 2:** benchmark on an additional slice.
#
# ## 📚 Go deeper
#
# | Resource | Why read it |
# | :--- | :--- |
# | [scikit-learn User Guide](https://scikit-learn.org/stable/user_guide.html) | Reference implementation details |"""
        )
    return "\n".join(parts).rstrip() + "\n"


def _is_comment_only_license_cell(cell: nbformat.NotebookNode) -> bool:
    if cell.cell_type != "code":
        return False
    if "license" in cell.metadata.get("tags", []):
        return True
    src = "".join(cell.source) if isinstance(cell.source, list) else str(cell.source)
    if not src.strip() or any(ln.strip() and not ln.lstrip().startswith("#") for ln in src.splitlines()):
        return False
    return "Copyright" in src or "Apache License" in src


def _load_py2nb_module(repo_root: Path):
    cand = repo_root / "learning" / "shared" / "tools" / "py2nb.py"
    if not cand.is_file():
        cand = _detect_repo_root() / "learning" / "shared" / "tools" / "py2nb.py"
    spec = importlib.util.spec_from_file_location("_scaffold_py2nb_mod", cand)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load py2nb from {cand}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_workshop_notebook(
    *,
    profile: str,
    nb_name: str,
    rel_repo_path: str,
    title: str,
    packages: list[str],
    bigquery_studio: bool,
    repo_slug: str,
) -> nbformat.NotebookNode:
    is_ws, ws_name, rel_lesson = _classify_workshop_path(rel_repo_path)
    is_cloud = profile == "workshop-gcp"
    _, tier_bq, _, default_loc, tier_extras = _workshop_tier_settings(
        ws_name if is_ws else "",
        explicit_cloud=is_cloud,
        explicit_bq=bigquery_studio,
    )
    use_bq = bigquery_studio or (is_cloud and tier_bq)
    include_gcp = is_cloud

    nb = new_notebook()
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nb.metadata["language_info"] = {"name": "python"}
    nb.metadata["colab"] = {"name": nb_name, "toc_visible": True}

    lic_cell = new_code_cell(LICENSE_CELL_SOURCE, metadata={"tags": ["license"], "cellView": "form"})
    badges = build_badge_table(rel_repo_path, cloud=is_cloud, bigquery_studio=use_bq, repo_slug=repo_slug)
    header_cell = new_markdown_cell(
        f"# {title}\n\n"
        f"{badges}\n\n"
        f"{AUTHOR_MARKDOWN}\n\n"
        "> **Overview:** Hands-on interactive notebook for `gcp-ai-engineering`.\n\n"
        "### Learning Objectives\n"
        "1. Understand the architectural pattern and core API primitives.\n"
        "2. Implement and validate a reproducible workflow.\n"
        "3. Apply production security, FinOps, and governance best practices."
    )

    default_pkgs = (
        ["google-genai", "google-cloud-bigquery"] if is_cloud else ["numpy", "pandas", "matplotlib", "scikit-learn"]
    )
    extras = list(dict.fromkeys([*tier_extras, *(packages or default_pkgs)]))
    setup_src = _build_workshop_setup_source(
        ws_name=ws_name if is_ws else "",
        rel_lesson_dir=rel_lesson if is_ws else ".",
        include_gcp_preflight=include_gcp,
        default_location=default_loc,
        extra_packages=extras,
        repo_slug=repo_slug,
    )
    setup_cell = new_code_cell(setup_src, metadata={"tags": ["setup"]})

    cells = [
        lic_cell,
        header_cell,
        setup_cell,
        new_markdown_cell("## 1. Core Implementation\n\nAdd step-by-step cells and quantitative verification below."),
        new_code_cell('# Implementation cell\nresult = {"status": "ok"}\nprint(result)'),
        new_markdown_cell(
            "## 2. Cleanup & Official Documentation\n\n- [Google Cloud Documentation](https://cloud.google.com/docs)"
        ),
    ]
    if is_cloud:
        cells.append(
            new_code_cell('# Cleanup temporary cloud resources\nprint("Cleanup complete.")', metadata={"tags": ["cleanup"]})
        )

    nb.cells = cells
    _normalize_cell_ids(nb, rel_repo_path)
    nbformat.validate(nb)
    return nb


def upgrade_existing_notebook(
    nb_path: Path,
    *,
    repo_root: Path,
    cloud: bool | None = None,
    bigquery_studio: bool = False,
    preserve_outputs: bool = False,
    repo_slug: str = DEFAULT_REPO_SLUG,
) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        nb = nbformat.read(nb_path, as_version=4)
    rel_repo_path = _resolve_rel_repo_path(nb_path, repo_root)
    is_ws, ws_name, rel_lesson = _classify_workshop_path(rel_repo_path)

    if is_ws:
        use_cloud, use_bq, include_gcp, default_loc, extras = _workshop_tier_settings(
            ws_name,
            explicit_cloud=cloud,
            explicit_bq=bigquery_studio,
        )
    else:
        use_cloud = (cloud or bigquery_studio) if cloud is not None else ("scale_on_gcp" in nb_path.name or bigquery_studio)
        use_bq = bigquery_studio
        include_gcp, default_loc, extras = use_cloud, "us-central1", []

    nb.metadata.setdefault("colab", {"name": nb_path.name, "toc_visible": True})
    default_title = nb_path.stem.replace("_", " ").replace("-", " ").title() or "Notebook"

    lic_cell = new_code_cell(LICENSE_CELL_SOURCE, metadata={"tags": ["license"], "cellView": "form"})
    if nb.cells and _is_comment_only_license_cell(nb.cells[0]):
        if nb.cells[0].get("id"):
            lic_cell["id"] = nb.cells[0]["id"]
        nb.cells[0] = lic_cell
    else:
        nb.cells.insert(0, lic_cell)

    if len(nb.cells) < 2 or nb.cells[1].cell_type != "markdown":
        nb.cells.insert(1, new_markdown_cell(f"# {default_title}"))

    badges = build_badge_table(
        rel_repo_path,
        cloud=use_cloud,
        bigquery_studio=use_bq,
        repo_slug=repo_slug,
    )
    nb.cells[1].source = _clean_header_markdown(nb.cells[1].source, badges, default_title=default_title)

    if is_ws:
        keep_outputs = preserve_outputs or (ws_name in PRESERVE_EXECUTED_OUTPUTS_WORKSHOPS)
        setup_src = _build_workshop_setup_source(
            ws_name=ws_name,
            rel_lesson_dir=rel_lesson,
            include_gcp_preflight=include_gcp,
            default_location=default_loc,
            extra_packages=extras,
            repo_slug=repo_slug,
        )
        setup_cell = new_code_cell(setup_src, metadata={"tags": ["setup"]})
        if len(nb.cells) > 2 and nb.cells[2].cell_type == "code" and "setup" in nb.cells[2].metadata.get("tags", []):
            if nb.cells[2].get("id"):
                setup_cell["id"] = nb.cells[2]["id"]
            if keep_outputs:
                setup_cell.outputs = list(nb.cells[2].get("outputs", []))
                setup_cell.execution_count = nb.cells[2].get("execution_count")
            nb.cells[2] = setup_cell
        else:
            nb.cells.insert(2, setup_cell)
        if len(nb.cells) < 4:
            nb.cells.append(new_code_cell('# Implementation cell\nprint("Ready")'))

        if not keep_outputs:
            for cell in nb.cells:
                if cell.cell_type == "code":
                    cell.outputs = []
                    cell.execution_count = None
        else:
            nb.cells[0].outputs = []
            nb.cells[0].execution_count = None
    elif rel_repo_path.startswith("learning/"):
        if len(nb.cells) > 2 and nb.cells[2].cell_type == "code":
            tags = list(nb.cells[2].metadata.get("tags", []))
            if "setup" not in tags:
                nb.cells[2].metadata["tags"] = ["setup", *tags]
            c2_src = "".join(nb.cells[2].source) if isinstance(nb.cells[2].source, list) else str(nb.cells[2].source)
            if "/content/_gcp_ai_eng" in c2_src:
                rel_parts = [p for p in rel_repo_path.strip("/").split("/") if p]
                fallback_folder = rel_parts[1] if len(rel_parts) >= 3 else nb_path.parent.name
                fallback_groups = list(nb.metadata.get("learning", {}).get("groups", []))
                m_colab = re.search(
                    r'learnkit\.colab_setup\(\s*folder\s*=\s*["\']([^"\']+)["\']\s*,\s*groups\s*=\s*(\[[^\]]*\])\s*\)',
                    c2_src,
                )
                if m_colab:
                    parsed_folder = m_colab.group(1)
                    try:
                        parsed_groups = json.loads(m_colab.group(2).replace("'", '"'))
                    except ValueError:
                        parsed_groups = fallback_groups
                    suffix = c2_src[m_colab.end() :]
                else:
                    parsed_folder = fallback_folder
                    parsed_groups = fallback_groups
                    suffix = ""
                nb.cells[2].source = (
                    _build_learning_colab_bootstrap(parsed_folder, parsed_groups, repo_slug, repo_root=repo_root)
                    + suffix
                )
        nb.cells[0].outputs = []
        nb.cells[0].execution_count = None
    elif rel_repo_path.startswith("demos/"):
        setup_src = _build_workshop_setup_source(
            ws_name="",
            rel_lesson_dir=".",
            include_gcp_preflight=include_gcp,
            default_location=default_loc,
            extra_packages=extras,
            repo_slug=repo_slug,
        )
        setup_cell = new_code_cell(setup_src, metadata={"tags": ["setup"]})
        if len(nb.cells) > 2 and nb.cells[2].cell_type == "code" and "setup" in nb.cells[2].metadata.get("tags", []):
            if nb.cells[2].get("id"):
                setup_cell["id"] = nb.cells[2]["id"]
            if preserve_outputs:
                setup_cell.outputs = list(nb.cells[2].get("outputs", []))
                setup_cell.execution_count = nb.cells[2].get("execution_count")
            nb.cells[2] = setup_cell
        else:
            nb.cells.insert(2, setup_cell)
        if len(nb.cells) < 4:
            nb.cells.append(new_code_cell('# Demo cell\nprint("Ready")'))
        nb.cells[0].outputs = []
        nb.cells[0].execution_count = None
    else:
        if len(nb.cells) > 2 and nb.cells[2].cell_type == "code":
            tags = list(nb.cells[2].metadata.get("tags", []))
            if "setup" not in tags:
                nb.cells[2].metadata["tags"] = ["setup", *tags]
        else:
            setup_src = _build_workshop_setup_source(
                ws_name="",
                rel_lesson_dir=".",
                include_gcp_preflight=include_gcp,
                default_location=default_loc,
                extra_packages=extras,
                repo_slug=repo_slug,
            )
            nb.cells.insert(2, new_code_cell(setup_src, metadata={"tags": ["setup"]}))
        nb.cells[0].outputs = []
        nb.cells[0].execution_count = None

    _normalize_cell_ids(nb, rel_repo_path)
    nbformat.validate(nb)
    nbformat.write(nb, nb_path)

    if rel_repo_path.startswith("learning/"):
        rel_parts = [p for p in rel_repo_path.strip("/").split("/") if p]
        if len(rel_parts) >= 3 and rel_parts[1] != "shared" and len(nb_path.parents) >= 2:
            authoring_path = nb_path.parents[1] / ".authoring" / rel_parts[1] / f"{nb_path.stem}.py"
            if authoring_path.is_file():
                py2nb_mod = _load_py2nb_module(repo_root)
                authoring_path.write_text(py2nb_mod.notebook_to_py(nb), encoding="utf-8")


def _run_verification(
    nb_path: Path,
    repo_root: Path,
    *,
    repo_slug: str = DEFAULT_REPO_SLUG,
    preserve_outputs: bool = False,
) -> None:
    learning_root = repo_root / "learning"
    fallback_learning = _detect_repo_root() / "learning"
    tools_dir = learning_root / "shared" / "tools"
    if not (tools_dir / "lint_notebooks.py").is_file():
        tools_dir = fallback_learning / "shared" / "tools"
    if nb_path.resolve().is_relative_to(learning_root.resolve()):
        if (tools_dir / "lint_notebooks.py").is_file():
            subprocess.run(  # noqa: S603, RUF100
                [sys.executable, str(tools_dir / "lint_notebooks.py"), "--allow-unexecuted", str(nb_path)],
                check=True,
            )
    elif repo_slug == DEFAULT_REPO_SLUG:
        check_nb_script = repo_root / "tools" / "check_notebooks.py"
        if not check_nb_script.is_file():
            check_nb_script = _detect_repo_root() / "tools" / "check_notebooks.py"
        if check_nb_script.is_file():
            rel_repo_path = _resolve_rel_repo_path(nb_path, repo_root)
            is_ws, ws_name, _ = _classify_workshop_path(rel_repo_path)
            allow_out = (not is_ws) or (preserve_outputs and ws_name not in PRESERVE_EXECUTED_OUTPUTS_WORKSHOPS)
            extra_flags = ["--allow-outputs"] if allow_out else []
            subprocess.run(  # noqa: S603, RUF100
                [sys.executable, str(check_nb_script), *extra_flags, str(nb_path)],
                check=True,
            )
    if (tools_dir / "check_links.py").is_file():
        subprocess.run(  # noqa: S603, RUF100
            [sys.executable, str(tools_dir / "check_links.py"), str(nb_path)],
            check=True,
        )
    ruff_bin = learning_root / ".venv" / "bin" / "ruff"
    pyproject_cfg = learning_root / "pyproject.toml"
    if not ruff_bin.is_file():
        ruff_bin = fallback_learning / ".venv" / "bin" / "ruff"
    if not pyproject_cfg.is_file():
        pyproject_cfg = fallback_learning / "pyproject.toml"
    if ruff_bin.is_file():
        cfg_args = ["--config", str(pyproject_cfg)] if pyproject_cfg.is_file() else []
        subprocess.run(  # noqa: S603, RUF100
            [str(ruff_bin), "check", *cfg_args, str(nb_path)],
            check=True,
        )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=PROFILES, help="notebook template profile")
    ap.add_argument("--upgrade-boilerplate", action="store_true", help="upgrade Cell 0 + Cell 1 (+ Cell 2 on workshops)")
    ap.add_argument("--path", type=Path, default=None, help="target .ipynb file or directory path")
    ap.add_argument("positional_path", nargs="?", type=Path, default=None, help=argparse.SUPPRESS)
    ap.add_argument("--title", default="Untitled Notebook", help="H1 notebook title (without NN prefix)")
    ap.add_argument("--groups", default="", help="comma-separated uv dependency groups (learning-* profiles)")
    ap.add_argument("--packages", default="", help="comma-separated pip packages for remote setup (workshop-* profiles)")
    ap.add_argument("--minutes", type=int, default=45, help="estimated reading + lab minutes")
    ap.add_argument("--bigquery-studio", action="store_true", help="include Open in BigQuery Studio badge")
    ap.add_argument("--cloud-badges", action="store_true", help="with --upgrade-boilerplate: emit 4 GCP badges")
    ap.add_argument(
        "--preserve-outputs",
        action="store_true",
        help="preserve existing Cell 1+ outputs during --upgrade-boilerplate",
    )
    ap.add_argument("--repo-root", type=Path, default=None, help="override repository root path")
    ap.add_argument("--repo-slug", default=DEFAULT_REPO_SLUG, help="GitHub owner/repo slug for launch badges")
    ap.add_argument("--overwrite", action="store_true", help="overwrite existing target when scaffolding")
    ap.add_argument("--verify", action="store_true", help="run lint_notebooks, check_links, and ruff on output")
    args = ap.parse_args(argv)

    target_arg = args.path or args.positional_path
    if target_arg is None:
        ap.error("the following arguments are required: --path")

    repo_root = (args.repo_root or _detect_repo_root()).resolve()
    nb_path = (target_arg if target_arg.is_absolute() else (repo_root / target_arg)).resolve()

    if args.upgrade_boilerplate:
        if nb_path.is_dir():
            skip_parts = {".git", ".venv", "__pycache__", ".ipynb_checkpoints", ".agents", ".terraform"}
            targets = [
                p
                for p in sorted(nb_path.rglob("*.ipynb"))
                if not any(part in skip_parts for part in p.parts)
            ]
        elif nb_path.is_file():
            targets = [nb_path]
        else:
            ap.error(f"--upgrade-boilerplate target does not exist: {nb_path}")
        for target in targets:
            upgrade_existing_notebook(
                target,
                repo_root=repo_root,
                cloud=True if args.cloud_badges else None,
                bigquery_studio=args.bigquery_studio,
                preserve_outputs=args.preserve_outputs,
                repo_slug=args.repo_slug,
            )
            print(f"Upgraded boilerplate in {target}")
            if args.verify:
                _run_verification(
                    target,
                    repo_root,
                    repo_slug=args.repo_slug,
                    preserve_outputs=args.preserve_outputs,
                )
        return 0

    if not args.profile:
        ap.error("--profile is required unless --upgrade-boilerplate is set")
    if nb_path.exists() and not args.overwrite:
        ap.error(f"Target already exists (pass --overwrite to replace): {nb_path}")

    rel_repo_path = _resolve_rel_repo_path(nb_path, repo_root)
    groups = [g.strip() for g in args.groups.split(",") if g.strip()]
    packages = [p.strip() for p in args.packages.split(",") if p.strip()]

    nb_path.parent.mkdir(parents=True, exist_ok=True)

    if args.profile.startswith("learning-"):
        if args.profile == "learning-cloud" and "scale_on_gcp" not in nb_path.name:
            ap.error("learning-cloud notebooks must include 'scale_on_gcp' in the file name")
        m_num = re.match(r"^(\d{2})_", nb_path.name)
        if not m_num:
            ap.error("learning-* notebook file names must start with NN_snake_case.ipynb")
        nb_number = int(m_num.group(1))
        folder_name = nb_path.parent.name
        learning_root = nb_path.parents[1]

        percent_src = _build_learning_percent_source(
            profile=args.profile,
            rel_repo_path=rel_repo_path,
            folder_name=folder_name,
            nb_number=nb_number,
            title=args.title,
            groups=groups,
            minutes=args.minutes,
            bigquery_studio=args.bigquery_studio,
            repo_slug=args.repo_slug,
            repo_root=repo_root,
        )
        py2nb_mod = _load_py2nb_module(repo_root)
        nb = py2nb_mod.py_to_notebook(percent_src, name=nb_path.name)
        authoring_path = learning_root / ".authoring" / folder_name / f"{nb_path.stem}.py"
        authoring_path.parent.mkdir(parents=True, exist_ok=True)
        authoring_path.write_text(py2nb_mod.notebook_to_py(nb), encoding="utf-8")
        _normalize_cell_ids(nb, rel_repo_path)
        nbformat.write(nb, nb_path)
        print(f"Scaffolded {authoring_path} -> {nb_path}")
    else:
        nb = _build_workshop_notebook(
            profile=args.profile,
            nb_name=nb_path.name,
            rel_repo_path=rel_repo_path,
            title=args.title,
            packages=packages,
            bigquery_studio=args.bigquery_studio,
            repo_slug=args.repo_slug,
        )
        nbformat.write(nb, nb_path)
        print(f"Scaffolded {nb_path}")

    if args.verify:
        _run_verification(nb_path, repo_root, repo_slug=args.repo_slug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
