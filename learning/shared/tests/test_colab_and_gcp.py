"""Unit tests for learnkit.colab, learnkit.gcp, and paths location/root helpers."""

from __future__ import annotations

import importlib.metadata
import os
import subprocess
import sys
import types
from pathlib import Path

import learnkit
from learnkit import colab, gcp, paths


def test_colab_setup_is_instant_noop_outside_colab(monkeypatch, capsys):
    monkeypatch.delitem(sys.modules, "google.colab", raising=False)
    called: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: called.append(list(a[0])))
    assert learnkit.colab_setup(folder="01-exploratory-data-analysis", groups=["eda"]) is False
    assert called == []
    assert capsys.readouterr().out == ""


def test_resolve_pyproject_requirements_parses_base_and_nested_groups(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[project]\n'
        'dependencies = ["numpy>=2.0", "ipykernel>=6.29", "scikit-learn>=1.9"]\n'
        '[dependency-groups]\n'
        'base-extra = ["polars"]\n'
        'eda = [{include-group = "base-extra"}, "skrub", "numpy>=2.0"]\n',
        encoding="utf-8",
    )
    specs = colab.resolve_pyproject_requirements(pyproject, groups=["eda"])
    assert specs == ["numpy>=2.0", "scikit-learn>=1.9", "polars", "skrub"]


def test_missing_requirements_respects_accelerators_and_version_floors(monkeypatch):
    versions = {
        "torch": "2.4.0+cu121",  # older than >=2.9, but accelerator build is preserved in Colab
        "scikit-learn": "1.5.2",  # older than >=1.9 -> should be upgraded
        "numpy": "2.1.0",  # satisfies >=2.0 -> skipped
    }

    def fake_version(dist: str) -> str:
        if dist in versions:
            return versions[dist]
        raise importlib.metadata.PackageNotFoundError(dist)

    monkeypatch.setattr(importlib.metadata, "version", fake_version)
    missing = colab.missing_requirements(
        ["torch>=2.9", "scikit-learn>=1.9", "numpy>=2.0", "skrub"]
    )
    assert missing == ["scikit-learn>=1.9", "skrub"]


def test_colab_setup_inside_mocked_colab_rebinds_root_chdir_and_installs_missing(tmp_path, monkeypatch):
    orig_root = paths.LEARNING_ROOT
    orig_cwd = Path.cwd()
    monkeypatch.delenv("LEARNKIT_CACHE_DIR", raising=False)
    monkeypatch.delenv("LEARNKIT_DOWNLOADS_DIR", raising=False)
    monkeypatch.delenv("LEARNKIT_ARTIFACTS_DIR", raising=False)

    fake_repo = tmp_path / "_gcp_ai_eng"
    fake_learning = fake_repo / "learning"
    (fake_learning / "shared" / "learnkit").mkdir(parents=True)
    (fake_learning / "01-exploratory-data-analysis" / "assets").mkdir(parents=True)
    (fake_learning / "pyproject.toml").write_text(
        '[project]\ndependencies = ["numpy>=2.0"]\n'
        '[dependency-groups]\neda = ["nonexistent-test-pkg-xyz>=0.1"]\n',
        encoding="utf-8",
    )

    fake_google = types.ModuleType("google")
    fake_colab = types.ModuleType("google.colab")
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.colab", fake_colab)

    pip_calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        pip_calls.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)

    try:
        ran = learnkit.colab_setup(
            folder="01-exploratory-data-analysis",
            groups=["eda"],
            colab_repo_dir=fake_repo,
        )
        assert ran is True
        assert paths.LEARNING_ROOT == fake_learning.resolve()
        assert learnkit.LEARNING_ROOT == fake_learning.resolve()
        assert Path.cwd().resolve() == (fake_learning / "01-exploratory-data-analysis").resolve()
        assert len(pip_calls) == 1
        assert "nonexistent-test-pkg-xyz>=0.1" in pip_calls[0]
        assert "--quiet" in pip_calls[0]
    finally:
        os.chdir(orig_cwd)
        paths.reconfigure_root(orig_root)


def test_sync_gcp_location_env_bidirectional(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "europe-west4")
    monkeypatch.delenv("GOOGLE_CLOUD_REGION", raising=False)
    paths.sync_gcp_location_env()
    assert os.environ["GOOGLE_CLOUD_REGION"] == "europe-west4"

    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_REGION", "asia-northeast1")
    paths.sync_gcp_location_env()
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "asia-northeast1"


def test_gcp_preflight_masks_real_project_and_syncs_env(monkeypatch, capsys):
    monkeypatch.setattr(paths, "load_dotenv", lambda *a, **kw: {})
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_REGION", raising=False)

    # 1. Placeholder default mode
    cfg_default = gcp.preflight(
        folder="01-exploratory-data-analysis",
        project_id="[your-project-id]",
        location="[your-gcp-location]",
    )
    out_default = capsys.readouterr().out
    assert cfg_default.is_placeholder is True
    assert cfg_default.project_id == "my-project-id"
    assert cfg_default.location == "us-central1"
    assert cfg_default.labels == {"learning-folder": "01", "managed-by": "learnkit"}
    assert "ready=False" in out_default

    # 2. Explicit real project ID -> masked in stdout (Q10 safe!)
    secret_proj = "erisantos-secret-prod-98765"
    cfg_real = gcp.preflight(
        folder="12",
        project_id=secret_proj,
        location="us-east4",
    )
    out_real = capsys.readouterr().out
    assert cfg_real.is_placeholder is False
    assert cfg_real.project_id == secret_proj
    assert secret_proj not in cfg_real.masked_project
    assert secret_proj not in out_real
    assert cfg_real.masked_project == "eri***65"
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == secret_proj
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "us-east4"
    assert os.environ["GOOGLE_CLOUD_REGION"] == "us-east4"


def test_gcp_preflight_reads_colab_userdata_fallback(monkeypatch):
    monkeypatch.setattr(paths, "load_dotenv", lambda *a, **kw: {})
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_REGION", raising=False)

    fake_google = types.ModuleType("google")
    fake_colab = types.ModuleType("google.colab")
    fake_userdata = types.ModuleType("google.colab.userdata")
    secrets = {"GOOGLE_CLOUD_PROJECT": "colab-secret-proj-42", "GOOGLE_CLOUD_LOCATION": "us-west1"}
    fake_userdata.get = lambda key: secrets.get(key)  # type: ignore[attr-defined]
    fake_colab.userdata = fake_userdata  # type: ignore[attr-defined]
    fake_google.colab = fake_colab  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.colab", fake_colab)
    monkeypatch.setitem(sys.modules, "google.colab.userdata", fake_userdata)

    cfg = gcp.preflight(folder="07", project_id="[your-project-id]", location="[your-gcp-location]", quiet=True)
    assert cfg.project_id == "colab-secret-proj-42"
    assert cfg.location == "us-west1"
    assert cfg.is_placeholder is False
    assert cfg.masked_project == "col***42"
