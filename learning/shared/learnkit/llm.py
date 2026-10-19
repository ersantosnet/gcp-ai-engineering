"""``llm()`` — one tiny interface over three backends so core notebooks run anywhere.

* ``fixture`` (default): replays recorded responses from ``shared/fixtures/llm/*.jsonl``.
  Works offline, in CI and without credentials. Missing prompts raise :class:`FixtureNotFoundError`.
* ``local``: a small Hugging Face chat model on CPU (``LEARNKIT_LOCAL_MODEL``, default
  ``HuggingFaceTB/SmolLM2-135M-Instruct``, Apache-2.0).
* ``gemini``: the Gemini API through ``google-genai``; the model comes **only** from ``GEMINI_MODEL``
  in ``learning/.env`` (never hard-coded). Vertex AI vs API-key mode follows the standard
  ``GOOGLE_GENAI_USE_VERTEXAI`` / ``GOOGLE_CLOUD_PROJECT`` / ``GOOGLE_CLOUD_LOCATION`` variables.

Choose with ``backend=`` or ``LEARNKIT_LLM_BACKEND``. Responses from ``local`` and ``gemini`` are
cached on disk (``learning/.cache/artifacts/llm_cache``); set ``LEARNKIT_RECORD_FIXTURES=1`` to also
append Gemini responses to ``shared/fixtures/llm/recorded.jsonl`` (review before committing).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import types
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from learnkit.meters import approx_tokens
from learnkit.paths import ARTIFACTS_DIR, FIXTURES_DIR

__all__ = ["FixtureNotFoundError", "LLMResponse", "add_fixture", "fixture_key", "llm"]

BACKENDS = ("fixture", "local", "gemini")
DEFAULT_LOCAL_MODEL = "HuggingFaceTB/SmolLM2-135M-Instruct"
_FIXTURE_INDEX: dict[str, dict] | None = None
_LOCAL_MODELS: dict[str, tuple[Any, Any]] = {}


class FixtureNotFoundError(KeyError):
    """No recorded response exists for this prompt in ``shared/fixtures/llm``."""


@dataclass
class LLMResponse:
    text: str
    backend: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    cached_input_tokens: int = 0
    from_cache: bool = False
    approx_tokens: bool = False
    raw: Any = field(default=None, repr=False)

    def json(self) -> Any:
        """Parse ``text`` as JSON (tolerates a surrounding Markdown code fence)."""
        text = self.text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text
            text = text.rsplit("```", 1)[0]
        return json.loads(text)

    def __str__(self) -> str:
        return self.text


def fixture_key(prompt: str, system: str | None = None) -> str:
    """Stable key for a (system, prompt) pair — independent of model and sampling settings."""
    payload = json.dumps({"system": (system or "").strip(), "prompt": prompt.strip()}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _fixture_dir() -> Path:
    return Path(os.environ.get("LEARNKIT_FIXTURES_DIR", FIXTURES_DIR)) / "llm"


def _load_fixture_index() -> dict[str, dict]:
    global _FIXTURE_INDEX
    if _FIXTURE_INDEX is None:
        index: dict[str, dict] = {}
        directory = _fixture_dir()
        if directory.is_dir():
            for path in sorted(directory.glob("*.jsonl")):
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        record = json.loads(line)
                        if "key" in record:
                            index[record["key"]] = record
        _FIXTURE_INDEX = index
    return _FIXTURE_INDEX


def add_fixture(
    prompt: str,
    response: str,
    *,
    system: str | None = None,
    fixture_set: str = "default",
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    latency_s: float | None = None,
    model: str = "synthetic",
    note: str = "synthetic response written for offline teaching",
) -> str:
    """Append (or replace) a recorded response in ``shared/fixtures/llm/<fixture_set>.jsonl``; returns its key."""
    global _FIXTURE_INDEX
    key = fixture_key(prompt, system)
    directory = _fixture_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{fixture_set}.jsonl"
    records = []
    if path.exists():
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        records = [r for r in records if r["key"] != key]
    records.append({
        "key": key,
        "system": system,
        "prompt": prompt,
        "response": response,
        "input_tokens": input_tokens if input_tokens is not None else approx_tokens((system or "") + prompt),
        "output_tokens": output_tokens if output_tokens is not None else approx_tokens(response),
        "latency_s": latency_s if latency_s is not None else 0.0,
        "model": model,
        "note": note,
    })
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    _FIXTURE_INDEX = None
    return key


def _cache_path(key: str) -> Path:
    return ARTIFACTS_DIR / "llm_cache" / key[:2] / f"{key}.json"


def llm(
    prompt: str,
    *,
    system: str | None = None,
    backend: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    max_output_tokens: int = 512,
    json_schema: dict | None = None,
    use_cache: bool = True,
    fixture_set: str = "recorded",
) -> LLMResponse:
    """Generate a response for ``prompt`` with the selected backend (see module docstring)."""
    backend = (backend or os.environ.get("LEARNKIT_LLM_BACKEND") or "fixture").strip().lower()
    if backend not in BACKENDS:
        raise ValueError(f"backend must be one of {BACKENDS}, got {backend!r}")

    if backend == "fixture":
        record = _load_fixture_index().get(fixture_key(prompt, system))
        if record is None:
            raise FixtureNotFoundError(
                f"No fixture for prompt {prompt[:60]!r}... (key {fixture_key(prompt, system)[:12]}). "
                "Record it with backend='gemini' and LEARNKIT_RECORD_FIXTURES=1, or add one with "
                "learnkit.llm.add_fixture(prompt, response, system=...)."
            )
        return LLMResponse(
            text=record["response"], backend="fixture", model=record.get("model", "synthetic"),
            input_tokens=int(record.get("input_tokens", 0)), output_tokens=int(record.get("output_tokens", 0)),
            latency_s=float(record.get("latency_s", 0.0)), approx_tokens=record.get("model") == "synthetic",
        )

    if backend == "local":
        model_name = model or os.environ.get("LEARNKIT_LOCAL_MODEL") or DEFAULT_LOCAL_MODEL
    else:
        model_name = model or os.environ.get("GEMINI_MODEL", "")
        if not model_name:
            raise RuntimeError("Set GEMINI_MODEL in learning/.env (see .env.example); model IDs are never hard-coded.")

    key = hashlib.sha256(json.dumps(
        {"backend": backend, "model": model_name, "system": system, "prompt": prompt,
         "temperature": temperature, "max_output_tokens": max_output_tokens, "json_schema": json_schema},
        sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()
    cache_file = _cache_path(key)
    if use_cache and cache_file.exists():
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        data["from_cache"] = True
        return LLMResponse(**data)

    if backend == "local":
        response = _local_generate(model_name, prompt, system, temperature, max_output_tokens)
    else:
        response = _gemini_generate(model_name, prompt, system, temperature, max_output_tokens, json_schema)

    if use_cache:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(response)
        payload.pop("raw", None)
        cache_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    if backend == "gemini" and os.environ.get("LEARNKIT_RECORD_FIXTURES") == "1":
        add_fixture(prompt, response.text, system=system, fixture_set=fixture_set,
                    input_tokens=response.input_tokens, output_tokens=response.output_tokens,
                    latency_s=response.latency_s, model=f"recorded:{model_name}", note="recorded from the Gemini API")
    return response


def _local_generate(model_name: str, prompt: str, system: str | None, temperature: float | None, max_output_tokens: int) -> LLMResponse:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if model_name not in _LOCAL_MODELS:
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        mdl = AutoModelForCausalLM.from_pretrained(model_name)
        mdl.eval()
        _LOCAL_MODELS[model_name] = (tokenizer, mdl)
    tokenizer, mdl = _LOCAL_MODELS[model_name]
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    text_prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text_prompt, return_tensors="pt")
    do_sample = bool(temperature) and temperature > 0
    gen_kwargs: dict[str, Any] = {"max_new_tokens": max_output_tokens, "do_sample": do_sample}
    if do_sample:
        gen_kwargs["temperature"] = float(temperature)
    if tokenizer.pad_token_id is None:
        gen_kwargs["pad_token_id"] = tokenizer.eos_token_id
    start = time.perf_counter()
    with torch.no_grad():
        out = mdl.generate(**inputs, **gen_kwargs)
    latency = time.perf_counter() - start
    new_tokens = out[0, inputs["input_ids"].shape[1]:]
    text = tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
    return LLMResponse(text=text, backend="local", model=model_name, input_tokens=int(inputs["input_ids"].shape[1]),
                       output_tokens=int(new_tokens.shape[0]), latency_s=latency)


def _gemini_generate(model_name: str, prompt: str, system: str | None, temperature: float | None,
                     max_output_tokens: int, json_schema: dict | None) -> LLMResponse:
    from google import genai
    from google.genai import types

    client = genai.Client()
    config_kwargs: dict[str, Any] = {"max_output_tokens": max_output_tokens}
    if system:
        config_kwargs["system_instruction"] = system
    if temperature is not None:
        config_kwargs["temperature"] = temperature
    if json_schema is not None:
        config_kwargs["response_mime_type"] = "application/json"
        config_kwargs["response_schema"] = json_schema
    start = time.perf_counter()
    result = client.models.generate_content(model=model_name, contents=prompt, config=types.GenerateContentConfig(**config_kwargs))
    latency = time.perf_counter() - start
    usage = getattr(result, "usage_metadata", None)
    return LLMResponse(
        text=result.text or "", backend="gemini", model=model_name,
        input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
        output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
        cached_input_tokens=int(getattr(usage, "cached_content_token_count", 0) or 0),
        latency_s=latency, raw=result,
    )


class _CallableModule(types.ModuleType):
    """Lets notebooks write ``learnkit.llm("...")`` while ``learnkit.llm.add_fixture`` still works."""

    def __call__(self, *args: Any, **kwargs: Any) -> LLMResponse:
        return llm(*args, **kwargs)


sys.modules[__name__].__class__ = _CallableModule
