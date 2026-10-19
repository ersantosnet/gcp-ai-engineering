"""Tests for learnkit.llm — only the offline paths (fixture backend, validation, caching keys)."""

from __future__ import annotations

import json

import learnkit
import pytest
from learnkit import llm as llm_mod


@pytest.fixture
def fixture_dir(tmp_path, monkeypatch):
    """Point the fixture backend at an empty temporary directory."""
    monkeypatch.setenv("LEARNKIT_FIXTURES_DIR", str(tmp_path))
    monkeypatch.delenv("LEARNKIT_LLM_BACKEND", raising=False)
    monkeypatch.setattr(llm_mod, "_FIXTURE_INDEX", None)
    return tmp_path / "llm"


def test_module_is_callable_and_exposes_helpers():
    assert callable(learnkit.llm)
    assert hasattr(learnkit.llm, "add_fixture")
    assert hasattr(learnkit.llm, "FixtureNotFoundError")


def test_fixture_round_trip(fixture_dir):
    key = learnkit.llm.add_fixture("What is 2+2?", "4", system="Be terse.", fixture_set="unit")
    assert (fixture_dir / "unit.jsonl").is_file()
    response = learnkit.llm("What is 2+2?", system="Be terse.", backend="fixture")
    assert response.text == "4"
    assert str(response) == "4"
    assert response.backend == "fixture"
    assert response.approx_tokens  # synthetic fixtures carry estimated token counts
    assert key == llm_mod.fixture_key("What is 2+2?", "Be terse.")


def test_fixture_is_the_default_backend(fixture_dir):
    llm_mod.add_fixture("ping", "pong", fixture_set="unit")
    assert learnkit.llm("ping").text == "pong"


def test_system_prompt_is_part_of_the_key(fixture_dir):
    llm_mod.add_fixture("hello", "hi", system="A", fixture_set="unit")
    with pytest.raises(llm_mod.FixtureNotFoundError):
        learnkit.llm("hello", system="B")


def test_fixture_key_ignores_surrounding_whitespace():
    assert llm_mod.fixture_key("  hi \n") == llm_mod.fixture_key("hi")
    assert llm_mod.fixture_key("hi", None) == llm_mod.fixture_key("hi", "")


def test_missing_fixture_raises_a_helpful_error(fixture_dir):
    with pytest.raises(llm_mod.FixtureNotFoundError, match="add_fixture"):
        learnkit.llm("never recorded", backend="fixture")


def test_add_fixture_replaces_an_existing_record(fixture_dir):
    llm_mod.add_fixture("q", "old", fixture_set="unit")
    llm_mod.add_fixture("q", "new", fixture_set="unit")
    lines = (fixture_dir / "unit.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["response"] == "new"
    assert learnkit.llm("q").text == "new"


def test_json_helper_tolerates_code_fences():
    response = llm_mod.LLMResponse(text='```json\n{"a": 1}\n```', backend="fixture", model="m",
                                   input_tokens=1, output_tokens=1, latency_s=0.0)
    assert response.json() == {"a": 1}


def test_gemini_backend_requires_the_model_from_env(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_MODEL"):
        learnkit.llm("hello", backend="gemini")


def test_unknown_backend_is_rejected():
    with pytest.raises(ValueError, match="backend"):
        learnkit.llm("hello", backend="not-a-backend")
