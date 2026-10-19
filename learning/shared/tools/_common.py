"""Shared helpers for the learning/ notebook tools (py2nb, execute, lint, links)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

LEARNING_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = LEARNING_ROOT / ".cache"
DOWNLOADS_DIR = CACHE_DIR / "downloads"
FOLDER_RE = re.compile(r"^(\d{2})-[a-z0-9-]+$")
CLOUD_MARKER = "scale_on_gcp"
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
