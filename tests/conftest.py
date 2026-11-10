"""Pytest and unittest bridge configuration ensuring repository root is on sys.path."""

from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from collections.abc import Callable
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_venv_for_unittest() -> None:
    if importlib.util.find_spec("pytest") is not None and importlib.util.find_spec("nbformat") is not None:
        return
    if "unittest" not in sys.modules:
        return
    for venv_rel in ("tools/.venv/bin/python", "learning/.venv/bin/python"):
        venv_py = REPO_ROOT / venv_rel
        if venv_py.is_file() and venv_py.resolve() != Path(sys.executable).resolve():
            os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
            os.execv(str(venv_py), [str(venv_py), "-m", "unittest", *sys.argv[1:]])


_ensure_venv_for_unittest()


def resolve_harness_path(*rel_parts: str, skip_if_missing: bool = False) -> Path:
    """Resolve a harness path from .agents/, .gemini/, or sibling gcp-ai-engineering-harness."""
    for base in (
        REPO_ROOT / ".agents",
        REPO_ROOT / ".gemini",
        REPO_ROOT.parent / "gcp-ai-engineering-harness" / ".agents",
        REPO_ROOT.parent / "gcp-ai-engineering-harness" / ".gemini",
    ):
        cand = base.joinpath(*rel_parts)
        if cand.exists():
            return cand
    fallback = REPO_ROOT / ".gemini" / Path(*rel_parts)
    if skip_if_missing:
        import pytest

        pytest.skip(f"Local AI harness asset not present in clone: {fallback}")
    return fallback


def make_unittest_loader(module_file: str) -> Callable[..., unittest.TestSuite]:
    """Bridge unittest discover to execute pytest test functions in module_file."""

    def _load_tests(
        loader: unittest.TestLoader,
        standard_tests: unittest.TestSuite,
        pattern: str | None,
    ) -> unittest.TestSuite:
        del loader, pattern
        import pytest

        suite = unittest.TestSuite()
        suite.addTests(standard_tests)

        def _run_pytest_module() -> None:
            rc = int(pytest.main([module_file, "-q", "--tb=short"]))
            if rc not in (0, 5):
                raise AssertionError(f"pytest failed for {module_file} (exit code {rc})")

        suite.addTest(unittest.FunctionTestCase(_run_pytest_module, description=Path(module_file).name))
        return suite

    return _load_tests

