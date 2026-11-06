"""Shared helpers for the learning/ notebook tools (py2nb, execute, lint, links)."""

from __future__ import annotations

import json
import os
import re
import urllib.parse
from collections.abc import Sequence
from pathlib import Path

LEARNING_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = LEARNING_ROOT.parent
CACHE_DIR = LEARNING_ROOT / ".cache"
DOWNLOADS_DIR = CACHE_DIR / "downloads"
FOLDER_RE = re.compile(r"^(\d{2})-[a-z0-9-]+$")
CLOUD_MARKER = "scale_on_gcp"

REPO_GITHUB_SLUG = "ersantosnet/gcp-ai-engineering"
REPO_BRANCH = "main"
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


def build_badge_table(
    rel_repo_path: str,
    *,
    cloud: bool = False,
    bigquery_studio: bool = False,
    repo_slug: str = REPO_GITHUB_SLUG,
    branch: str = REPO_BRANCH,
) -> str:
    """Build the non-floating HTML launch badge bar for ``rel_repo_path``."""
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

    cells_html = []
    for href, icon, alt, label in items:
        cells_html.append(
            '    <td style="text-align: center">\n'
            f'      <a href="{href}">\n'
            f'        <img width="32px" src="{icon}" alt="{alt}"><br>{label}\n'
            "      </a>\n"
            "    </td>"
        )
    return "<table>\n  <tr>\n" + "\n".join(cells_html) + "\n  </tr>\n</table>"


def build_colab_bootstrap_snippet(
    folder_name: str,
    groups: Sequence[str] | None = None,
    *,
    repo_slug: str = REPO_GITHUB_SLUG,
) -> str:
    """Build the ruff-clean guarded remote sparse-checkout + ``colab_setup`` block."""
    sparse_dirs = ['"learning/shared"']
    if folder_name and not folder_name.startswith("NN"):
        sparse_dirs.append(f'"learning/{folder_name}"')
    sparse_expr = (
        f"({sparse_dirs[0]},)" if len(sparse_dirs) == 1 else f"({', '.join(sparse_dirs)})"
    )
    groups_repr = json.dumps(list(groups or []))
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


# Library cache variables → sub-directory of the downloads dir (kept in sync with learnkit.paths;
# a unit test checks that the two mappings agree).
LIBRARY_CACHE_SUBDIRS = {
    "HF_HOME": "huggingface",
    "TORCH_HOME": "torch",
    "TIKTOKEN_CACHE_DIR": "tiktoken",
    "KERAS_HOME": "keras",
    "SCIKIT_LEARN_DATA": "scikit_learn_data",
    "SKB_DATA_DIRECTORY": "skrub_data",
    "SEABORN_DATA": "seaborn_data",
    "NLTK_DATA": "nltk_data",
}


def kernel_env(*, fast_mode: bool = True, threads: int = 2, artifacts_dir: Path | None = None,
               downloads_dir: Path | None = None, learning_root: Path | None = None) -> dict[str, str]:
    """Environment for headless kernels: writable Jupyter/IPython/matplotlib dirs inside .cache,
    library caches under the downloads dir, capped thread pools (so parallel runs do not
    oversubscribe the CPU) and FAST_MODE.

    When ``downloads_dir`` is given, ``LEARNKIT_DOWNLOADS_DIR`` and every library cache variable
    are *forced* to it (used by the Q17 standalone check); otherwise existing values win.
    """
    env = dict(os.environ)
    runtime = CACHE_DIR / "jupyter" / "runtime"
    ipython = CACHE_DIR / "ipython"
    mpl = CACHE_DIR / "matplotlib"
    for d in (runtime, ipython, mpl):
        d.mkdir(parents=True, exist_ok=True)
    env.update({
        "JUPYTER_RUNTIME_DIR": str(runtime),
        "IPYTHONDIR": str(ipython),
        "MPLCONFIGDIR": str(mpl),
        "FAST_MODE": "1" if fast_mode else "0",
        "PYTHONHASHSEED": "0",
        "TOKENIZERS_PARALLELISM": "false",
        "PYDEVD_DISABLE_FILE_VALIDATION": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "KERAS_BACKEND": env.get("KERAS_BACKEND", "torch"),
    })
    for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        env[var] = str(threads)
    env.pop("MPLBACKEND", None)  # let ipykernel use the inline backend so figures are captured
    if downloads_dir is not None:
        downloads = Path(downloads_dir)
        env["LEARNKIT_DOWNLOADS_DIR"] = str(downloads)
        for var, sub in LIBRARY_CACHE_SUBDIRS.items():
            env[var] = str(downloads / sub)
            (downloads / sub).mkdir(parents=True, exist_ok=True)
    else:
        downloads = Path(env.get("LEARNKIT_DOWNLOADS_DIR", DOWNLOADS_DIR))
        for var, sub in LIBRARY_CACHE_SUBDIRS.items():
            if var not in env:  # existing values (e.g. a user's own HF_HOME) win
                env[var] = str(downloads / sub)
                (downloads / sub).mkdir(parents=True, exist_ok=True)
    if artifacts_dir is not None:
        env["LEARNKIT_ARTIFACTS_DIR"] = str(artifacts_dir)
    if learning_root is not None:
        env["LEARNING_ROOT"] = str(learning_root)
    return env


_ALWAYS_SKIPPED = {".ipynb_checkpoints", ".cache", ".authoring", ".venv", "node_modules", ".git",
                   "__pycache__", ".pytest_cache", ".ruff_cache"}


def walk_files(root: Path, suffixes: set[str], *, skip_dirs: set[str] = _ALWAYS_SKIPPED) -> list[Path]:
    """Files under ``root`` with one of ``suffixes``, never descending into ``skip_dirs``.

    Uses ``os.walk`` with pruning so huge folders such as ``.venv`` are never traversed.
    """
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        found += [Path(dirpath) / f for f in filenames if Path(f).suffix in suffixes]
    return sorted(found)


def find_notebooks(paths: list[str], *, include_cloud: bool = True, include_templates: bool = False) -> list[Path]:
    """Expand files/folders into a sorted list of .ipynb files.

    A file given explicitly is always kept (except ☁️ notebooks when ``include_cloud`` is False).
    When a folder is expanded, notebooks *below* it inside checkpoint/cache/authoring/venv folders
    are skipped, and so are ``templates/`` folders unless ``include_templates`` is set — so
    ``lint learning/`` ignores the template while ``lint learning/shared/templates`` checks it.
    """
    found: list[Path] = []
    skip = set(_ALWAYS_SKIPPED) | (set() if include_templates else {"templates"})
    for raw in paths:
        p = Path(raw).resolve()
        candidates = [p] if p.is_file() else walk_files(p, {".ipynb"}, skip_dirs=skip)
        for nb in candidates:
            if not include_cloud and CLOUD_MARKER in nb.name:
                continue
            found.append(nb)
    return sorted(dict.fromkeys(found))


def notebook_learning_meta(nb_path: Path) -> dict:
    """The ``metadata.learning`` block of a notebook (express/cloud/folder flags)."""
    data = json.loads(nb_path.read_text(encoding="utf-8"))
    return data.get("metadata", {}).get("learning", {})


def folder_number(path: Path) -> str | None:
    """'05' for anything inside learning/05-deep-learning/, else None."""
    for part in path.resolve().parts:
        m = FOLDER_RE.match(part)
        if m:
            return m.group(1)
    return None
