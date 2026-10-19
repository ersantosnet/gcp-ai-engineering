"""Reproducibility: one call seeds Python, NumPy and (if already imported) PyTorch."""

from __future__ import annotations

import os
import random
import sys

import numpy as np

__all__ = ["seed_everything"]


def seed_everything(seed: int = 42, *, torch: str | bool = "auto", deterministic: bool = False) -> np.random.Generator:
    """Seed ``random``, NumPy's legacy global RNG and PyTorch; return a fresh ``np.random.Generator``.

    Parameters
    ----------
    seed:
        The seed (the curriculum always uses 42).
    torch:
        ``"auto"`` seeds PyTorch only if it is already imported (so EDA notebooks do not pay
        the import cost); ``True`` imports and seeds it; ``False`` skips it. Call this function
        *after* your imports.
    deterministic:
        Also ask PyTorch for deterministic kernels (slower; used by resume-parity tests).

    Returns
    -------
    numpy.random.Generator
        Prefer passing this generator around instead of using the global NumPy RNG.
    """
    os.environ.setdefault("PYTHONHASHSEED", str(seed))  # only affects child processes
    random.seed(seed)
    np.random.seed(seed)  # noqa: NPY002 - legacy RNG still used by some libraries
    want_torch = torch is True or (torch == "auto" and "torch" in sys.modules)
    if want_torch:
        try:
            import torch as _torch
        except ImportError:  # pragma: no cover - torch is optional
            pass
        else:
            _torch.manual_seed(seed)
            if deterministic:
                _torch.use_deterministic_algorithms(True, warn_only=True)
    return np.random.default_rng(seed)
