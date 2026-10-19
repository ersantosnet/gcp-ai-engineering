"""Filesystem layout and environment defaults for the learning/ notebooks.

Everything a notebook downloads or produces lives under ``learning/.cache/``:

* ``.cache/downloads/`` — public datasets and model weights (safe to delete; re-downloaded on demand)
* ``.cache/artifacts/`` — files produced by notebooks (checkpoints, indexes, LLM response cache)

Both locations can be overridden with ``LEARNKIT_DOWNLOADS_DIR`` / ``LEARNKIT_ARTIFACTS_DIR``.
The ⚡ standalone check (quality gate Q17) points ``LEARNKIT_ARTIFACTS_DIR`` at an empty
temporary directory to prove a notebook never depends on another notebook's files.
"""

from __future__ import annotations

import os
from pathlib import Path

__all__ = [
    "LEARNING_ROOT",
    "CACHE_DIR",
    "DOWNLOADS_DIR",
    "ARTIFACTS_DIR",
    "FIXTURES_DIR",
    "LIBRARY_CACHE_SUBDIRS",
    "artifact_path",
    "download_path",
    "configure_environment",
    "fast_mode",
    "load_dotenv",
]


def _find_learning_root() -> Path:
    """Locate ``learning/`` (the directory that contains ``shared/learnkit``)."""
    override = os.environ.get("LEARNING_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    here = Path(__file__).resolve()
    candidate = here.parents[2]  # shared/learnkit/paths.py -> learning/
    if (candidate / "shared" / "learnkit").is_dir():
        return candidate
    # Fallback (e.g. a non-editable install): walk up from the working directory.
    for parent in [Path.cwd(), *Path.cwd().parents]:
        if (parent / "shared" / "learnkit").is_dir():
            return parent
    return Path.cwd()


LEARNING_ROOT: Path = _find_learning_root()
CACHE_DIR: Path = Path(os.environ.get("LEARNKIT_CACHE_DIR", LEARNING_ROOT / ".cache")).resolve()
DOWNLOADS_DIR: Path = Path(os.environ.get("LEARNKIT_DOWNLOADS_DIR", CACHE_DIR / "downloads")).resolve()
ARTIFACTS_DIR: Path = Path(os.environ.get("LEARNKIT_ARTIFACTS_DIR", CACHE_DIR / "artifacts")).resolve()
FIXTURES_DIR: Path = LEARNING_ROOT / "shared" / "fixtures"
# Library cache variables → sub-directory of DOWNLOADS_DIR (shared/tools/_common.py mirrors this).
LIBRARY_CACHE_SUBDIRS: dict[str, str] = {
    "HF_HOME": "huggingface",
    "TORCH_HOME": "torch",
    "TIKTOKEN_CACHE_DIR": "tiktoken",
    "KERAS_HOME": "keras",
    "SCIKIT_LEARN_DATA": "scikit_learn_data",
    "SKB_DATA_DIRECTORY": "skrub_data",
    "SEABORN_DATA": "seaborn_data",
    "NLTK_DATA": "nltk_data",
}


def artifact_path(*parts: str, mkdir: bool = True) -> Path:
    """Path for a file *produced* by a notebook, e.g. ``artifact_path("06", "tiny_gpt.safetensors")``.

    The parent directory is created unless ``mkdir=False``.
    """
    path = ARTIFACTS_DIR.joinpath(*parts)
    if mkdir:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path


def download_path(*parts: str, mkdir: bool = True) -> Path:
    """Path for a public file that can always be re-downloaded."""
    path = DOWNLOADS_DIR.joinpath(*parts)
    if mkdir:
        path.parent.mkdir(parents=True, exist_ok=True)
    return path


def fast_mode() -> bool:
    """``FAST_MODE=1`` (the default) subsamples data and shortens training runs."""
    return os.environ.get("FAST_MODE", "1").strip() == "1"


def load_dotenv(path: Path | None = None, *, override: bool = False) -> dict[str, str]:
    """Load ``KEY=VALUE`` pairs from ``learning/.env`` into ``os.environ``.

    A tiny, dependency-free parser: ``#`` comments, blank lines, optional ``export``
    prefixes and single/double quotes are supported. Existing variables win unless
    ``override=True``. Values are never printed.
    """
    env_file = path or (LEARNING_ROOT / ".env")
    loaded: dict[str, str] = {}
    if not env_file.is_file():
        return loaded
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :]
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if not key:
            continue
        if override or key not in os.environ:
            os.environ[key] = value
            loaded[key] = value
    return loaded


def configure_environment() -> None:
    """Point every library cache at ``learning/.cache`` (defaults only — never overrides).

    Called automatically by ``import learnkit``. Libraries such as ``transformers`` read
    these variables at import time, so import ``learnkit`` *before* them.
    """
    load_dotenv()
    defaults = {var: DOWNLOADS_DIR / sub for var, sub in LIBRARY_CACHE_SUBDIRS.items()}
    defaults.update({
        "MPLCONFIGDIR": CACHE_DIR / "matplotlib",
        "IPYTHONDIR": CACHE_DIR / "ipython",
        "JUPYTER_RUNTIME_DIR": CACHE_DIR / "jupyter" / "runtime",
    })
    for key, value in defaults.items():
        if key not in os.environ:
            Path(value).mkdir(parents=True, exist_ok=True)
            os.environ[key] = str(value)
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("KERAS_BACKEND", "torch")
