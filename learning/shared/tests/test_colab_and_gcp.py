"""Unit tests for learnkit.colab, learnkit.gcp, and paths location/root helpers."""

from __future__ import annotations

import importlib.metadata
import os
import subprocess
import sys
import tempfile
import types
from pathlib import Path

import learnkit
import pytest
from learnkit import colab, gcp, paths


def _clean_runtime_and_gcp_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, "google.colab", raising=False)
    monkeypatch.delitem(sys.modules, "google.colab.userdata", raising=False)
    for key in (
        "VERTEX_PRODUCT",
        "DL_ANACONDA_HOME",
        "GOOGLE_CLOUD_PROJECT",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "GOOGLE_CLOUD_LOCATION",
        "GOOGLE_CLOUD_REGION",
    ):
        monkeypatch.delenv(key, raising=False)


def test_colab_setup_is_instant_noop_outside_colab(monkeypatch, capsys):
    _clean_runtime_and_gcp_env(monkeypatch)
    called: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: called.append(list(a[0])))
    assert learnkit.colab_setup(folder="01-exploratory-data-analysis", groups=["eda"]) is False
    assert called == []
    assert capsys.readouterr().out == ""


def test_colab_default_repo_dir_and_remote_runtime_detection(monkeypatch):
    _clean_runtime_and_gcp_env(monkeypatch)
    assert colab.COLAB_DEFAULT_REPO_DIR == Path(tempfile.gettempdir()) / "_gcp_ai_eng"
    assert colab.REMOTE_VERTEX_PRODUCTS == frozenset({"COLAB_ENTERPRISE", "WORKBENCH_INSTANCE"})
    assert colab.is_remote_notebook_runtime() is False

    monkeypatch.setenv("VERTEX_PRODUCT", "COLAB_ENTERPRISE")
    assert colab.is_remote_notebook_runtime() is True

    monkeypatch.setenv("VERTEX_PRODUCT", "WORKBENCH_INSTANCE")
    assert colab.is_remote_notebook_runtime() is True

    monkeypatch.setenv("VERTEX_PRODUCT", "UNRELATED_PRODUCT")
    assert colab.is_remote_notebook_runtime() is False

    monkeypatch.delenv("VERTEX_PRODUCT", raising=False)
    monkeypatch.setenv("DL_ANACONDA_HOME", "/opt/conda")
    assert colab.is_remote_notebook_runtime() is True

    monkeypatch.setenv("DL_ANACONDA_HOME", "   ")
    assert colab.is_remote_notebook_runtime() is False

    monkeypatch.delenv("DL_ANACONDA_HOME", raising=False)
    monkeypatch.setitem(sys.modules, "google.colab", types.ModuleType("google.colab"))
    assert colab.is_remote_notebook_runtime() is True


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
        "numpy": "2.1.0",  # satisfies >=1.9 -> skipped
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


@pytest.mark.parametrize(
    ("runtime_mode", "env_key", "env_val"),
    [
        ("consumer_colab", "", ""),
        ("colab_enterprise", "VERTEX_PRODUCT", "COLAB_ENTERPRISE"),
        ("workbench_vertex", "VERTEX_PRODUCT", "WORKBENCH_INSTANCE"),
        ("workbench_conda", "DL_ANACONDA_HOME", "/opt/conda"),
    ],
)
def test_colab_setup_inside_remote_runtimes_rebinds_root_chdir_and_installs_missing(
    tmp_path, monkeypatch, runtime_mode, env_key, env_val
):
    orig_root = paths.LEARNING_ROOT
    orig_cwd = Path.cwd()
    _clean_runtime_and_gcp_env(monkeypatch)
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

    if runtime_mode == "consumer_colab":
        fake_google = types.ModuleType("google")
        fake_colab = types.ModuleType("google.colab")
        monkeypatch.setitem(sys.modules, "google", fake_google)
        monkeypatch.setitem(sys.modules, "google.colab", fake_colab)
    else:
        monkeypatch.setenv(env_key, env_val)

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
    _clean_runtime_and_gcp_env(monkeypatch)

    assert gcp.is_placeholder_project("my-gcp-project-id") is True
    assert gcp.is_placeholder_project("your-gcp-project-id") is True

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
    assert "GOOGLE_CLOUD_PROJECT" not in os.environ
    assert "GCP_PROJECT_ID" not in os.environ

    # 2. Explicit real project ID -> masked in stdout (Q10 safe!) and synced to both env vars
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
    assert os.environ["GCP_PROJECT_ID"] == secret_proj
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "us-east4"
    assert os.environ["GOOGLE_CLOUD_REGION"] == "us-east4"


def test_gcp_preflight_reads_colab_userdata_fallback(monkeypatch):
    monkeypatch.setattr(paths, "load_dotenv", lambda *a, **kw: {})
    _clean_runtime_and_gcp_env(monkeypatch)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "my-project-id")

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
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "colab-secret-proj-42"
    assert os.environ["GCP_PROJECT_ID"] == "colab-secret-proj-42"

    # Also resolves GCP_PROJECT_ID from Colab userdata when GOOGLE_CLOUD_PROJECT is a placeholder
    _clean_runtime_and_gcp_env(monkeypatch)
    secrets.clear()
    secrets["GCP_PROJECT_ID"] = "colab-alt-secret-77"
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.colab", fake_colab)
    monkeypatch.setitem(sys.modules, "google.colab.userdata", fake_userdata)

    cfg_alt = gcp.preflight(folder="07", project_id="my-gcp-project-id", quiet=True)
    assert cfg_alt.project_id == "colab-alt-secret-77"
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "colab-alt-secret-77"
    assert os.environ["GCP_PROJECT_ID"] == "colab-alt-secret-77"


def test_gcp_preflight_remote_cloudsdk_and_adc_fallbacks_are_gated_by_runtime(monkeypatch, capsys):
    monkeypatch.setattr(paths, "load_dotenv", lambda *a, **kw: {})
    _clean_runtime_and_gcp_env(monkeypatch)

    # Local mode ignores ambient CLOUDSDK_CORE_PROJECT and ADC so offline local runs stay safe
    monkeypatch.setenv("CLOUDSDK_CORE_PROJECT", "ambient-gcloud-proj-11")
    monkeypatch.setattr(gcp, "_adc_default_project", lambda: "ambient-adc-proj-22")
    cfg_local_placeholder = gcp.preflight(folder="01", project_id="your-gcp-project-id", quiet=True)
    assert cfg_local_placeholder.is_placeholder is True
    assert cfg_local_placeholder.project_id == "my-project-id"

    # Local mode DOES honor explicit GCP_PROJECT_ID from .env / environment
    monkeypatch.setenv("GCP_PROJECT_ID", "dotenv-gcp-proj-33")
    cfg_local_env = gcp.preflight(folder="01", project_id="my-gcp-project-id")
    out_local = capsys.readouterr().out
    assert cfg_local_env.project_id == "dotenv-gcp-proj-33"
    assert "dotenv-gcp-proj-33" not in out_local
    assert "dot***33" in out_local
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "dotenv-gcp-proj-33"
    assert os.environ["GCP_PROJECT_ID"] == "dotenv-gcp-proj-33"

    # Remote Colab Enterprise resolves CLOUDSDK_CORE_PROJECT before ADC
    _clean_runtime_and_gcp_env(monkeypatch)
    monkeypatch.setenv("VERTEX_PRODUCT", "COLAB_ENTERPRISE")
    monkeypatch.setenv("CLOUDSDK_CORE_PROJECT", "enterprise-sdk-proj-44")
    monkeypatch.setattr(gcp, "_adc_default_project", lambda: "enterprise-adc-proj-55")
    cfg_ce = gcp.preflight(folder="03", project_id="[your-project-id]")
    out_ce = capsys.readouterr().out
    assert cfg_ce.project_id == "enterprise-sdk-proj-44"
    assert "enterprise-sdk-proj-44" not in out_ce
    assert "ent***44" in out_ce
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "enterprise-sdk-proj-44"
    assert os.environ["GCP_PROJECT_ID"] == "enterprise-sdk-proj-44"

def test_gcp_preflight_workbench_adc_default_fallback(monkeypatch, capsys):
    monkeypatch.setattr(paths, "load_dotenv", lambda *a, **kw: {})
    _clean_runtime_and_gcp_env(monkeypatch)
    monkeypatch.setenv("VERTEX_PRODUCT", "WORKBENCH_INSTANCE")
    fake_auth = types.ModuleType("google.auth")
    fake_auth.default = lambda: (object(), "workbench-adc-proj-66")  # type: ignore[attr-defined]
    fake_google_pkg = types.ModuleType("google")
    fake_google_pkg.auth = fake_auth  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google", fake_google_pkg)
    monkeypatch.setitem(sys.modules, "google.auth", fake_auth)

    cfg_wb = gcp.preflight(folder="05", project_id="your-gcp-project-id")
    out_wb = capsys.readouterr().out
    assert cfg_wb.project_id == "workbench-adc-proj-66"
    assert "workbench-adc-proj-66" not in out_wb
    assert "wor***66" in out_wb
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "workbench-adc-proj-66"
    assert os.environ["GCP_PROJECT_ID"] == "workbench-adc-proj-66"

    # Also handles google.auth.default() exceptions gracefully by falling back to placeholder
    _clean_runtime_and_gcp_env(monkeypatch)
    monkeypatch.setenv("VERTEX_PRODUCT", "WORKBENCH_INSTANCE")

    def boom():
        raise RuntimeError("no metadata server")

    fake_auth.default = boom  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google", fake_google_pkg)
    monkeypatch.setitem(sys.modules, "google.auth", fake_auth)
    cfg_err = gcp.preflight(folder="05", project_id="your-gcp-project-id", quiet=True)
    assert cfg_err.is_placeholder is True
    assert cfg_err.project_id == "my-project-id"


def test_gcp_preflight_location_placeholder_does_not_shadow_region_in_env_or_userdata(monkeypatch):
    monkeypatch.setattr(paths, "load_dotenv", lambda *a, **kw: {})
    _clean_runtime_and_gcp_env(monkeypatch)

    userdata_calls: list[str] = []
    secrets = {
        "GOOGLE_CLOUD_PROJECT": "colab-secret-proj-42",
        "GOOGLE_CLOUD_LOCATION": "[your-gcp-location]",
        "GOOGLE_CLOUD_REGION": "europe-west4",
    }

    def fake_get(key: str) -> str | None:
        userdata_calls.append(key)
        return secrets.get(key)

    fake_google = types.ModuleType("google")
    fake_colab = types.ModuleType("google.colab")
    fake_userdata = types.ModuleType("google.colab.userdata")
    fake_userdata.get = fake_get  # type: ignore[attr-defined]
    fake_colab.userdata = fake_userdata  # type: ignore[attr-defined]
    fake_google.colab = fake_colab  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.colab", fake_colab)
    monkeypatch.setitem(sys.modules, "google.colab.userdata", fake_userdata)

    # 1. Placeholder GOOGLE_CLOUD_LOCATION in userdata does not shadow GOOGLE_CLOUD_REGION
    cfg = gcp.preflight(folder="07", project_id="[your-project-id]", location="[your-gcp-location]", quiet=True)
    assert cfg.project_id == "colab-secret-proj-42"
    assert cfg.location == "europe-west4"
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "europe-west4"
    assert os.environ["GOOGLE_CLOUD_REGION"] == "europe-west4"

    # 2. Placeholder GOOGLE_CLOUD_LOCATION in os.environ does not shadow GOOGLE_CLOUD_REGION, and skips userdata
    userdata_calls.clear()
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "[your-gcp-location]")
    monkeypatch.setenv("GOOGLE_CLOUD_REGION", "asia-northeast1")
    cfg_env = gcp.preflight(folder="07", project_id="erisantos-secret-prod-98765", location="[your-gcp-location]", quiet=True)
    assert cfg_env.location == "asia-northeast1"
    assert userdata_calls == []

    # 3. Valid GOOGLE_CLOUD_LOCATION in userdata lazily skips querying GOOGLE_CLOUD_REGION
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_REGION", raising=False)
    secrets["GOOGLE_CLOUD_LOCATION"] = "us-west1"
    userdata_calls.clear()
    cfg_lazy = gcp.preflight(folder="07", project_id="erisantos-secret-prod-98765", location="[your-gcp-location]", quiet=True)
    assert cfg_lazy.location == "us-west1"
    assert userdata_calls == ["GOOGLE_CLOUD_LOCATION"]


def test_cell2_bootstrap_real_git_cone_mode_and_warm_coexistence(tmp_path: Path) -> None:
    """Unmocked real-git regression test for cone-mode sparse-checkout (C1) and warm coexistence (C2)."""
    import importlib.util
    import json
    import shutil

    repo_root = Path(__file__).resolve().parents[3]
    common_spec = importlib.util.spec_from_file_location(
        "_learning_common_test", repo_root / "learning" / "shared" / "tools" / "_common.py"
    )
    assert common_spec and common_spec.loader
    common_mod = importlib.util.module_from_spec(common_spec)
    common_spec.loader.exec_module(common_mod)

    scaf_spec = importlib.util.spec_from_file_location(
        "_scaf_test", repo_root / ".gemini" / "skills" / "repo-notebook-creator" / "scripts" / "scaffold_notebook.py"
    )
    assert scaf_spec and scaf_spec.loader
    scaf_mod = importlib.util.module_from_spec(scaf_spec)
    scaf_spec.loader.exec_module(scaf_mod)

    origin = tmp_path / "origin"
    origin.mkdir()
    (origin / "README.md").write_text("# root\n", encoding="utf-8")
    (origin / "learning").mkdir()
    shutil.copy2(repo_root / "learning" / "pyproject.toml", origin / "learning" / "pyproject.toml")
    shutil.copy2(repo_root / "learning" / ".env.example", origin / "learning" / ".env.example")
    shutil.copytree(
        repo_root / "learning" / "shared" / "learnkit",
        origin / "learning" / "shared" / "learnkit",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    for folder in ("01-exploratory-data-analysis", "02-supervised-learning", "04-gradient-descent"):
        (origin / "learning" / folder).mkdir(parents=True)
        (origin / "learning" / folder / "marker.txt").write_text(folder, encoding="utf-8")
    (origin / "workshops" / "bigquery-graph" / "01_mod").mkdir(parents=True)
    (origin / "workshops" / "bigquery-graph" / "pyproject.toml").write_text(
        '[project]\nname="ws"\nversion="0.1.0"\ndependencies=[]\n', encoding="utf-8"
    )
    (origin / "workshops" / "bigquery-graph" / "01_mod" / "helper.py").write_text("X = 1\n", encoding="utf-8")

    git_bin = shutil.which("git") or "/usr/bin/git"
    for cmd in (
        [git_bin, "init", "-q", "-b", "main"],
        [git_bin, "config", "user.email", "test@example.com"],
        [git_bin, "config", "user.name", "Test"],
        [git_bin, "config", "uploadpack.allowFilter", "true"],
        [git_bin, "add", "."],
        [git_bin, "commit", "-q", "-m", "init"],
    ):
        subprocess.run(cmd, cwd=origin, check=True)  # noqa: S603
    origin_url = f"file://{origin}"
    editable_shared = str(repo_root / "learning" / "shared")

    def run_learning_snip(folder: str, groups: list[str], sim_tmp: Path, *, extra_code: str = "") -> list[dict]:
        start_cwd = sim_tmp / "_cwd"
        start_cwd.mkdir(exist_ok=True)
        snip = common_mod.build_colab_bootstrap_snippet(folder, groups).replace(
            "https://github.com/ersantosnet/gcp-ai-engineering.git", origin_url
        )
        driver = (
            "import importlib, importlib.util as _ilu, json as _j, subprocess, sys\n"
            f"sys.path[:] = [p for p in sys.path if p != {editable_shared!r}]\n"
            "importlib.invalidate_caches()\n"
            "assert _ilu.find_spec('learnkit') is None\n"
            "_real = subprocess.run\n"
            "_calls = []\n"
            "def _spy(cmd, *a, **kw):\n"
            "    r = _real(cmd, *a, **kw)\n"
            "    _calls.append({'cmd': [str(x) for x in cmd], 'rc': r.returncode})\n"
            "    return r\n"
            "subprocess.run = _spy\n"
            f"{snip}\n"
            f"{extra_code}\n"
            "print('CALLS:' + _j.dumps(_calls))\n"
        )
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(tmp_path),
            "TMPDIR": str(sim_tmp),
            "TEMP": str(sim_tmp),
            "TMP": str(sim_tmp),
            "VERTEX_PRODUCT": "WORKBENCH_INSTANCE",
            "GIT_PROTOCOL": "version=2",
        }
        proc = subprocess.run(  # noqa: S603
            [sys.executable, "-c", driver], cwd=start_cwd, env=env, capture_output=True, text=True
        )
        assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
        line = next(ln for ln in proc.stdout.splitlines() if ln.startswith("CALLS:"))
        return json.loads(line.removeprefix("CALLS:"))

    def run_workshop_snip(sim_tmp: Path) -> None:
        start_cwd = sim_tmp / "_ws_cwd"
        start_cwd.mkdir(exist_ok=True)
        ws_src = scaf_mod._build_workshop_setup_source(
            ws_name="bigquery-graph",
            rel_lesson_dir="01_mod",
            include_gcp_preflight=False,
        ).replace("https://github.com/ersantosnet/gcp-ai-engineering.git", origin_url)
        ws_src = "SEED = 42\n" + "\n".join(ln for ln in ws_src.splitlines() if not ln.lstrip().startswith("%"))
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(tmp_path),
            "TMPDIR": str(sim_tmp),
            "TEMP": str(sim_tmp),
            "TMP": str(sim_tmp),
            "VERTEX_PRODUCT": "WORKBENCH_INSTANCE",
            "GIT_PROTOCOL": "version=2",
        }
        proc = subprocess.run(  # noqa: S603
            [sys.executable, "-c", ws_src], cwd=start_cwd, env=env, capture_output=True, text=True
        )
        assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"

    # (a) Cold learning/01 -> (b) Warm learning/04 + idempotent repeat + same-kernel switch to 02
    sim_ab = tmp_path / "sim_ab"
    sim_ab.mkdir()
    calls_a = run_learning_snip("01-exploratory-data-analysis", ["eda"], sim_ab)
    assert [c["rc"] for c in calls_a] == [0, 0]
    cloned = sim_ab / "_gcp_ai_eng"
    assert (cloned / "learning" / "pyproject.toml").is_file()
    assert (cloned / "learning" / ".env.example").is_file()
    assert (cloned / "learning" / "shared" / "learnkit" / "__init__.py").is_file()
    assert (cloned / "learning" / "01-exploratory-data-analysis" / "marker.txt").is_file()
    assert not (cloned / "learning" / "02-supervised-learning").exists()

    calls_b1 = run_learning_snip("04-gradient-descent", [], sim_ab)
    assert [c["rc"] for c in calls_b1] == [0]
    assert (cloned / "learning" / "01-exploratory-data-analysis" / "marker.txt").is_file()
    assert (cloned / "learning" / "04-gradient-descent" / "marker.txt").is_file()
    assert run_learning_snip("04-gradient-descent", [], sim_ab) == []

    # Same-kernel multi-folder switch (find_spec('learnkit') already non-None when colab_setup runs again)
    calls_same_kernel = run_learning_snip(
        "04-gradient-descent",
        [],
        sim_ab,
        extra_code='learnkit.colab_setup(folder="02-supervised-learning", groups=[])',
    )
    assert [c["rc"] for c in calls_same_kernel] == [0]
    assert (cloned / "learning" / "02-supervised-learning" / "marker.txt").is_file()

    # (c) Both cross-curriculum orderings: workshops -> learning AND learning -> workshops
    sim_wl = tmp_path / "sim_wl"
    sim_wl.mkdir()
    run_workshop_snip(sim_wl)
    assert [c["rc"] for c in run_learning_snip("01-exploratory-data-analysis", ["eda"], sim_wl)] == [0]
    assert (sim_wl / "_gcp_ai_eng" / "workshops" / "bigquery-graph" / "01_mod" / "helper.py").is_file()
    assert (sim_wl / "_gcp_ai_eng" / "learning" / "01-exploratory-data-analysis" / "marker.txt").is_file()

    sim_lw = tmp_path / "sim_lw"
    sim_lw.mkdir()
    run_learning_snip("01-exploratory-data-analysis", ["eda"], sim_lw)
    run_workshop_snip(sim_lw)
    assert (sim_lw / "_gcp_ai_eng" / "learning" / "01-exploratory-data-analysis" / "marker.txt").is_file()
    assert (sim_lw / "_gcp_ai_eng" / "workshops" / "bigquery-graph" / "01_mod" / "helper.py").is_file()


def test_adv_gcp_preflight_reloads_edited_dotenv_after_placeholder_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_runtime_and_gcp_env(monkeypatch)
    fake_learning = tmp_path / "learning"
    (fake_learning / "shared" / "learnkit").mkdir(parents=True)
    env_file = fake_learning / ".env"
    env_file.write_text("GOOGLE_CLOUD_PROJECT=my-project-id\nGOOGLE_CLOUD_LOCATION=us-central1\n", encoding="utf-8")
    monkeypatch.setattr(paths, "LEARNING_ROOT", fake_learning)

    paths.load_dotenv()
    cfg1 = gcp.preflight(
        folder="01-exploratory-data-analysis",
        project_id="[your-project-id]",
        location="[your-gcp-location]",
        quiet=True,
    )
    assert cfg1.is_placeholder is True

    env_file.write_text(
        "GOOGLE_CLOUD_PROJECT=erisantos-real-prod-42\nGOOGLE_CLOUD_LOCATION=europe-west4\n",
        encoding="utf-8",
    )
    cfg2 = gcp.preflight(
        folder="01-exploratory-data-analysis",
        project_id="[your-project-id]",
        location="[your-gcp-location]",
        quiet=True,
    )
    assert cfg2.is_placeholder is False
    assert cfg2.project_id == "erisantos-real-prod-42"
    assert cfg2.location == "europe-west4"
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "erisantos-real-prod-42"
    assert os.environ["GCP_PROJECT_ID"] == "erisantos-real-prod-42"


def test_adv_gcp_preflight_dotenv_overrides_ambient_placeholder_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_runtime_and_gcp_env(monkeypatch)
    fake_learning = tmp_path / "learning"
    fake_learning.mkdir(parents=True)
    (fake_learning / ".env").write_text(
        "GOOGLE_CLOUD_PROJECT=erisantos-real-prod-42\nGOOGLE_CLOUD_LOCATION=europe-west4\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(paths, "LEARNING_ROOT", fake_learning)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "[your-project-id]")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "[your-gcp-location]")

    cfg = gcp.preflight(folder="02", project_id="[your-project-id]", location="[your-gcp-location]", quiet=True)
    assert cfg.is_placeholder is False
    assert cfg.project_id == "erisantos-real-prod-42"
    assert cfg.location == "europe-west4"


def test_adv_load_dotenv_strips_quotes_when_inline_comment_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LK_QUOTED_COMMENT", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text('LK_QUOTED_COMMENT="erisantos-prod-42" # inline comment\n', encoding="utf-8")
    try:
        loaded = paths.load_dotenv(env_file)
        assert loaded["LK_QUOTED_COMMENT"] == "erisantos-prod-42"
        assert os.environ["LK_QUOTED_COMMENT"] == "erisantos-prod-42"
    finally:
        os.environ.pop("LK_QUOTED_COMMENT", None)


def test_adv_mask_project_id_short_ids_never_leak_characters() -> None:
    assert gcp.mask_project_id("gcp123") == "***"
    assert gcp.mask_project_id("ab") == "***"
    assert gcp.mask_project_id(None) == "my-project-id"
    assert gcp.is_placeholder_project(None) is True
    assert gcp.is_placeholder_location(None) is True


def test_adv_gcp_preflight_handles_colab_userdata_secret_not_found_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(paths, "load_dotenv", lambda *a, **kw: {})
    _clean_runtime_and_gcp_env(monkeypatch)

    class SecretNotFoundError(Exception):
        pass

    def raising_get(key: str) -> str:
        if key == "GCP_PROJECT_ID":
            return "colab-fallback-after-exc-88"
        raise SecretNotFoundError(key)

    fg = types.ModuleType("google")
    fc = types.ModuleType("google.colab")
    fu = types.ModuleType("google.colab.userdata")
    fu.get = raising_get  # type: ignore[attr-defined]
    fc.userdata = fu  # type: ignore[attr-defined]
    fg.colab = fc  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google", fg)
    monkeypatch.setitem(sys.modules, "google.colab", fc)
    monkeypatch.setitem(sys.modules, "google.colab.userdata", fu)

    cfg = gcp.preflight(folder="07", project_id="[your-project-id]", location="[your-gcp-location]", quiet=True)
    assert cfg.project_id == "colab-fallback-after-exc-88"


def test_adv_colab_missing_requirements_installed_unpinned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert colab.resolve_pyproject_requirements(tmp_path / "missing_pyproject.toml") == []

    cyc_toml = tmp_path / "pyproject.toml"
    cyc_toml.write_text(
        '[project]\nname = "t"\ndependencies = ["pytest"]\n'
        '[dependency-groups]\na = [{include-group = "b"}, "nbformat"]\nb = [{include-group = "a"}]\n',
        encoding="utf-8",
    )
    resolved = colab.resolve_pyproject_requirements(cyc_toml, groups=["a"])
    assert resolved == ["pytest", "nbformat"]
    assert colab.missing_requirements(["pytest", "nonexistent-pkg-xyz-999"]) == ["nonexistent-pkg-xyz-999"]

    _clean_runtime_and_gcp_env(monkeypatch)
    monkeypatch.setenv("VERTEX_PRODUCT", "COLAB_ENTERPRISE")
    fake_learning = tmp_path / "fallback_learning"
    fake_learning.mkdir(parents=True)
    (fake_learning / "pyproject.toml").write_text('[project]\nname = "x"\ndependencies = ["pytest"]\n', encoding="utf-8")
    monkeypatch.setattr(paths, "LEARNING_ROOT", fake_learning)
    assert colab.colab_setup(folder="", groups=[], colab_repo_dir=tmp_path / "no_clone") is True
