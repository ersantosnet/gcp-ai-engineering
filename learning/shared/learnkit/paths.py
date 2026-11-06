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
import sys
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
    "reconfigure_root",
    "sync_gcp_location_env",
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


_DOTENV_MANAGED_ENV: dict[str, str] = {}
_DOTENV_PLACEHOLDERS: frozenset[str] = frozenset({
    "",
    "[your-project-id]",
    "[your-gcp-location]",
    "[your-gcp-region]",
    "my-project",
    "my-project-id",
    "my-gcp-project-id",
    "project-id",
    "your-project",
    "your-project-id",
    "your-gcp-project-id",
    "your-location",
    "your-region",
    "example-project",
})


def _is_dotenv_placeholder(value: str | None) -> bool:
    if value is None:
        return True
    cleaned = value.strip()
    return cleaned in _DOTENV_PLACEHOLDERS or (cleaned.startswith("[") and cleaned.endswith("]"))


def _parse_dotenv_value(raw_value: str) -> str:
    value = raw_value.strip()
    if len(value) >= 2 and value[0] in {"'", '"'}:
        quote = value[0]
        end_idx = value.find(quote, 1)
        if end_idx != -1:
            rest = value[end_idx + 1 :].strip()
            if not rest or rest.startswith("#"):
                return value[1:end_idx]
    if " #" in value:
        return value.split(" #", 1)[0].rstrip()
    return value


def load_dotenv(path: Path | None = None, *, override: bool = False) -> dict[str, str]:
    """Load ``KEY=VALUE`` pairs from ``learning/.env`` into ``os.environ``.

    A tiny, dependency-free parser: ``#`` comments, blank lines, optional ``export``
    prefixes and single/double quotes (with optional trailing ``#`` comments) are supported.
    Explicitly set non-placeholder environment variables win unless ``override=True``, while
    ambient placeholders and prior ``load_dotenv`` values refresh cleanly when ``.env`` is edited.
    Values are never printed.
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
        key, _, raw_val = line.partition("=")
        key = key.strip()
        if not key:
            continue
        value = _parse_dotenv_value(raw_val)
        cur_env = os.environ.get(key)
        is_managed_reload = (
            cur_env is not None
            and key in _DOTENV_MANAGED_ENV
            and cur_env == _DOTENV_MANAGED_ENV[key]
            and (override or not _is_dotenv_placeholder(value) or _is_dotenv_placeholder(cur_env))
        )
        is_placeholder_upgrade = (
            cur_env is not None and _is_dotenv_placeholder(cur_env) and not _is_dotenv_placeholder(value)
        )
        if override or cur_env is None or is_placeholder_upgrade or is_managed_reload:
            os.environ[key] = value
            _DOTENV_MANAGED_ENV[key] = value
            loaded[key] = value
    return loaded


def sync_gcp_location_env() -> None:
    """Bi-directionally mirror ``GOOGLE_CLOUD_LOCATION`` and ``GOOGLE_CLOUD_REGION``.

    ``learning/.env.example`` defines ``GOOGLE_CLOUD_LOCATION``, while several GCP SDKs and
    notebooks read ``GOOGLE_CLOUD_REGION``. Mirroring whichever one is set guarantees both
    resolve identically without overriding an explicit setting.
    """
    loc = os.environ.get("GOOGLE_CLOUD_LOCATION", "").strip()
    reg = os.environ.get("GOOGLE_CLOUD_REGION", "").strip()
    loc_valid = bool(loc) and not _is_dotenv_placeholder(loc)
    reg_valid = bool(reg) and not _is_dotenv_placeholder(reg)
    if loc_valid and not reg:
        os.environ["GOOGLE_CLOUD_REGION"] = loc
        if _DOTENV_MANAGED_ENV.get("GOOGLE_CLOUD_LOCATION") == loc:
            _DOTENV_MANAGED_ENV["GOOGLE_CLOUD_REGION"] = loc
    elif reg_valid and not loc:
        os.environ["GOOGLE_CLOUD_LOCATION"] = reg
        if _DOTENV_MANAGED_ENV.get("GOOGLE_CLOUD_REGION") == reg:
            _DOTENV_MANAGED_ENV["GOOGLE_CLOUD_LOCATION"] = reg


def reconfigure_root(new_root: Path) -> Path:
    """Re-bind ``LEARNING_ROOT`` and derived directories (used by Google Colab sparse checkout)."""
    global ARTIFACTS_DIR, CACHE_DIR, DOWNLOADS_DIR, FIXTURES_DIR, LEARNING_ROOT

    root = Path(new_root).expanduser().resolve()
    LEARNING_ROOT = root
    CACHE_DIR = Path(os.environ.get("LEARNKIT_CACHE_DIR", root / ".cache")).resolve()
    DOWNLOADS_DIR = Path(os.environ.get("LEARNKIT_DOWNLOADS_DIR", CACHE_DIR / "downloads")).resolve()
    ARTIFACTS_DIR = Path(os.environ.get("LEARNKIT_ARTIFACTS_DIR", CACHE_DIR / "artifacts")).resolve()
    FIXTURES_DIR = root / "shared" / "fixtures"
    os.environ["LEARNING_ROOT"] = str(root)
    load_dotenv(root / ".env")
    sync_gcp_location_env()

    pkg = sys.modules.get("learnkit")
    if pkg is not None:
        pkg.LEARNING_ROOT = LEARNING_ROOT  # type: ignore[attr-defined]
        pkg.CACHE_DIR = CACHE_DIR  # type: ignore[attr-defined]
        pkg.DOWNLOADS_DIR = DOWNLOADS_DIR  # type: ignore[attr-defined]
        pkg.ARTIFACTS_DIR = ARTIFACTS_DIR  # type: ignore[attr-defined]
    return root


def configure_environment() -> None:
    """Point every library cache at ``learning/.cache`` (defaults only — never overrides).

    Called automatically by ``import learnkit``. Libraries such as ``transformers`` read
    these variables at import time, so import ``learnkit`` *before* them.
    """
    load_dotenv()
    sync_gcp_location_env()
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
