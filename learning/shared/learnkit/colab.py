"""Remote notebook runtime bootstrap helper for ``learning/`` notebooks.

Locally (when :func:`is_remote_notebook_runtime` is ``False``), :func:`colab_setup` is an instant
``0.00 ms`` no-op that performs zero I/O, zero subprocess calls, and zero stdout writes.

Inside Google Colab, Colab Enterprise, BigQuery Studio, or Vertex AI Workbench (after the
notebook's guarded sparse-checkout cell fetches ``learning/shared`` and ``learning/<folder>``),
:func:`colab_setup`:

1. Re-points :mod:`learnkit.paths` at the sparse-cloned ``learning/`` directory so offline
   LLM fixtures (``shared/fixtures/``) and cache directories resolve seamlessly.
2. Switches ``cwd`` to ``learning/<folder>`` when present so relative ``assets/`` paths work.
3. Reads ``[project].dependencies`` and the requested ``[dependency-groups]`` from
   ``learning/pyproject.toml`` using stdlib :mod:`tomllib` and installs only missing packages
   (never overwriting pre-installed GPU/TPU ``torch`` or ``jax`` builds).
"""

from __future__ import annotations

import importlib.metadata
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path

from learnkit import paths

__all__ = [
    "COLAB_DEFAULT_REPO_DIR",
    "REMOTE_VERTEX_PRODUCTS",
    "colab_setup",
    "is_remote_notebook_runtime",
    "missing_requirements",
    "resolve_pyproject_requirements",
]

COLAB_DEFAULT_REPO_DIR = Path(tempfile.gettempdir()) / "_gcp_ai_eng"
REMOTE_VERTEX_PRODUCTS: frozenset[str] = frozenset({"COLAB_ENTERPRISE", "WORKBENCH_INSTANCE"})
_REQ_SPLIT_RE = re.compile(r"[<>=!~;\[\s]")
_MIN_VER_RE = re.compile(r">=\s*(\d+)(?:\.(\d+))?")
# Pre-installed accelerator stacks in Colab whose CUDA/TPU wheels should not be replaced.
_KEEP_PREINSTALLED_ACCELERATORS = frozenset({"torch", "torchvision", "jax", "jaxlib"})
# Desktop-only packages not needed when executing inside an existing Colab kernel.
_SKIP_IN_COLAB = frozenset({"ipykernel", "jupyterlab"})


def is_remote_notebook_runtime() -> bool:
    """Return ``True`` on Consumer Colab, Colab Enterprise, BigQuery Studio, or Vertex AI Workbench."""
    return (
        "google.colab" in sys.modules
        or os.environ.get("VERTEX_PRODUCT", "").strip() in REMOTE_VERTEX_PRODUCTS
        or bool(os.environ.get("DL_ANACONDA_HOME", "").strip())
    )


def _normalize_dist_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _dist_name(req_spec: str) -> str:
    head = _REQ_SPLIT_RE.split(req_spec.strip(), maxsplit=1)[0]
    return _normalize_dist_name(head)


def _version_tuple(version_str: str) -> tuple[int, int]:
    nums = re.findall(r"\d+", version_str)
    major = int(nums[0]) if len(nums) >= 1 else 0
    minor = int(nums[1]) if len(nums) >= 2 else 0
    return (major, minor)


def resolve_pyproject_requirements(
    pyproject_path: Path,
    groups: Sequence[str] | None = None,
    *,
    include_base: bool = True,
) -> list[str]:
    """Return deduplicated PEP 508 requirement strings from ``pyproject.toml``."""
    if not pyproject_path.is_file():
        return []
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    specs: list[str] = []
    if include_base:
        specs.extend(str(item) for item in data.get("project", {}).get("dependencies", []))
    dep_groups = data.get("dependency-groups", {})

    visited_groups: set[str] = set()

    def _collect_group(group_name: str) -> None:
        if group_name in visited_groups:
            return
        visited_groups.add(group_name)
        for entry in dep_groups.get(group_name, []):
            if isinstance(entry, str):
                specs.append(entry)
            elif isinstance(entry, dict) and "include-group" in entry:
                _collect_group(str(entry["include-group"]))

    for group in groups or ():
        _collect_group(group)

    deduped: list[str] = []
    seen: set[str] = set()
    for spec in specs:
        dist = _dist_name(spec)
        if not dist or dist in _SKIP_IN_COLAB or dist in seen:
            continue
        seen.add(dist)
        deduped.append(spec)
    return deduped


def _is_satisfied(req_spec: str) -> bool:
    dist = _dist_name(req_spec)
    try:
        installed_ver = importlib.metadata.version(dist)
    except importlib.metadata.PackageNotFoundError:
        return False
    if dist in _KEEP_PREINSTALLED_ACCELERATORS:
        return True
    m = _MIN_VER_RE.search(req_spec)
    if not m:
        return True
    req_major = int(m.group(1))
    req_minor = int(m.group(2) or 0)
    return _version_tuple(installed_ver) >= (req_major, req_minor)


def missing_requirements(specs: Sequence[str]) -> list[str]:
    """Filter ``specs`` down to distributions that are missing or older than ``>=X.Y``."""
    return [spec for spec in specs if not _is_satisfied(spec)]


def colab_setup(
    folder: str = "",
    groups: Sequence[str] | None = None,
    *,
    colab_repo_dir: Path | str = COLAB_DEFAULT_REPO_DIR,
    quiet: bool = True,
) -> bool:
    """Configure ``learnkit`` paths and install missing group dependencies on remote runtimes.

    Returns ``False`` immediately on local workstations (`0.00 ms` local no-op).
    Returns ``True`` when :func:`is_remote_notebook_runtime` is ``True``.
    """
    if not is_remote_notebook_runtime():
        return False

    repo_dir = Path(colab_repo_dir)
    learning_dir = repo_dir / "learning"
    if (learning_dir / "shared" / "learnkit").is_dir():
        paths.reconfigure_root(learning_dir)
    else:
        learning_dir = paths.LEARNING_ROOT

    if folder and not folder.startswith("NN"):
        folder_dir = learning_dir / folder
        if not folder_dir.is_dir() and (repo_dir / ".git").is_dir():
            git_bin = shutil.which("git") or "/usr/bin/git"
            subprocess.run(  # noqa: S603
                [git_bin, "-C", str(repo_dir), "sparse-checkout", "add", f"learning/{folder}"],
                check=False,
            )
        if folder_dir.is_dir() and Path.cwd().resolve() != folder_dir.resolve():
            os.chdir(folder_dir)

    specs = resolve_pyproject_requirements(learning_dir / "pyproject.toml", groups=groups)
    to_install = missing_requirements(specs)
    if to_install:
        cmd = [sys.executable, "-m", "pip", "install"]
        if quiet:
            cmd.append("--quiet")
        cmd.extend(to_install)
        subprocess.run(cmd, check=True)  # noqa: S603
    return True
