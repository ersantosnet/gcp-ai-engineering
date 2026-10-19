"""pytest configuration shared by the unit tests (shared/tests) and nbmake notebook runs.

Points Jupyter, IPython and matplotlib at writable directories inside ``learning/.cache`` (home
directories can be read-only on managed machines and CI runners), turns FAST_MODE on by default and
caps the BLAS/OpenMP thread pools of every kernel nbmake starts (kernels inherit this process's
environment). Without the cap, ``pytest -n 4`` starts four kernels that each spin up one thread per
CPU, and the small matrices used in the notebooks run several times slower than single-threaded.
Explicit values in the environment always win.
"""

from __future__ import annotations

import os
from pathlib import Path

_CACHE = Path(__file__).resolve().parent / ".cache"
for _var, _sub in {"JUPYTER_RUNTIME_DIR": "jupyter/runtime", "IPYTHONDIR": "ipython", "MPLCONFIGDIR": "matplotlib"}.items():
    if _var not in os.environ:
        (_CACHE / _sub).mkdir(parents=True, exist_ok=True)
        os.environ[_var] = str(_CACHE / _sub)
os.environ.setdefault("FAST_MODE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# pytest-xdist exports PYTEST_XDIST_WORKER_COUNT before the workers import this file.
_workers = max(1, int(os.environ.get("PYTEST_XDIST_WORKER_COUNT") or 1))
_threads = str(max(1, min(4, (os.cpu_count() or 2) // _workers)))
for _var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
             "VECLIB_MAXIMUM_THREADS", "LOKY_MAX_CPU_COUNT"):
    os.environ.setdefault(_var, _threads)
