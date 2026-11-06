"""Tests for learnkit.paths: cache layout, overrides and the minimal .env parser."""

from __future__ import annotations

import os
import subprocess
import sys

import learnkit


def test_learning_root_contains_learnkit():
    assert (learnkit.LEARNING_ROOT / "shared" / "learnkit" / "__init__.py").is_file()
    assert learnkit.CACHE_DIR == (learnkit.LEARNING_ROOT / ".cache").resolve() or "LEARNKIT_CACHE_DIR" in os.environ


def test_import_points_library_caches_inside_learning():
    for var in ("HF_HOME", "TORCH_HOME", "TIKTOKEN_CACHE_DIR", "MPLCONFIGDIR", "IPYTHONDIR"):
        assert var in os.environ
    assert os.environ["KERAS_BACKEND"]
    assert os.environ["TOKENIZERS_PARALLELISM"] == "false"


def test_load_dotenv_parses_quotes_comments_and_never_overrides(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\n"
        'export LK_TEST_A="quoted value"\n'
        "LK_TEST_B=plain # trailing comment\n"
        "LK_TEST_C=from-file\n"
        "not a pair\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("LK_TEST_C", "original")
    try:
        loaded = learnkit.paths.load_dotenv(env_file)
        assert os.environ["LK_TEST_A"] == "quoted value"
        assert os.environ["LK_TEST_B"] == "plain"
        assert os.environ["LK_TEST_C"] == "original"
        assert set(loaded) == {"LK_TEST_A", "LK_TEST_B"}
        learnkit.paths.load_dotenv(env_file, override=True)
        assert os.environ["LK_TEST_C"] == "from-file"
    finally:
        for key in ("LK_TEST_A", "LK_TEST_B"):
            os.environ.pop(key, None)


def test_missing_dotenv_is_fine(tmp_path):
    assert learnkit.paths.load_dotenv(tmp_path / "nope.env") == {}


def test_artifact_path_creates_the_parent_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(learnkit.paths, "ARTIFACTS_DIR", tmp_path)
    path = learnkit.paths.artifact_path("06", "model.safetensors")
    assert path == tmp_path / "06" / "model.safetensors"
    assert path.parent.is_dir()
    assert not path.exists()


def test_fast_mode_follows_the_environment(monkeypatch):
    monkeypatch.setenv("FAST_MODE", "0")
    assert not learnkit.fast_mode()
    monkeypatch.setenv("FAST_MODE", "1")
    assert learnkit.fast_mode()
    monkeypatch.delenv("FAST_MODE")
    assert learnkit.fast_mode()  # FAST_MODE is on by default


def test_artifact_and_download_dirs_can_be_overridden(tmp_path):
    code = "import learnkit; print(learnkit.ARTIFACTS_DIR); print(learnkit.DOWNLOADS_DIR)"
    env = dict(os.environ, LEARNKIT_ARTIFACTS_DIR=str(tmp_path / "a"), LEARNKIT_DOWNLOADS_DIR=str(tmp_path / "d"))
    for var in ("HF_HOME", "TORCH_HOME", "TIKTOKEN_CACHE_DIR", "KERAS_HOME"):
        env.pop(var, None)
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    assert out.stdout.split() == [str((tmp_path / "a").resolve()), str((tmp_path / "d").resolve())]
    assert (tmp_path / "d" / "huggingface").is_dir()  # caches follow the downloads override


def test_adv_load_dotenv_inline_comments_and_explicit_env_precedence(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        'LK_ADV_Q="val-1" # inline comment\n'
        "LK_ADV_S='val#hash' # another comment\n"
        "LK_ADV_EXP=from-dotenv\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("LK_ADV_Q", raising=False)
    monkeypatch.delenv("LK_ADV_S", raising=False)
    monkeypatch.setenv("LK_ADV_EXP", "explicit-user-val")
    try:
        loaded = learnkit.paths.load_dotenv(env_file)
        assert loaded["LK_ADV_Q"] == "val-1"
        assert loaded["LK_ADV_S"] == "val#hash"
        assert os.environ["LK_ADV_EXP"] == "explicit-user-val"
    finally:
        for k in ("LK_ADV_Q", "LK_ADV_S"):
            os.environ.pop(k, None)
