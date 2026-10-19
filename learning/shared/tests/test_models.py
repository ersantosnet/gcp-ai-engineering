"""Tests for learnkit.models — the shared TinyGPT used by Folders 06, 07, 09, 12, 14 and 16.

Every property the notebooks rely on is pinned here: the closed-form parameter count, causality, the
KV cache (logits and generated tokens identical to the uncached model, also past the context window),
RoPE's relative-position property, safetensors persistence with tied weights, and reproducible training.
"""

from __future__ import annotations

import math

import pytest
import torch
from learnkit.models import (
    CharTokenizer,
    GPTConfig,
    KVCache,
    TinyGPT,
    apply_rope,
    estimate_loss,
    get_batch,
    load_model,
    rope_frequencies,
    sample_next_token,
    save_model,
    train_lm,
)

TINY = {"vocab_size": 23, "context_length": 16, "n_layer": 2, "n_head": 4, "d_model": 32}


def tiny(**overrides) -> GPTConfig:
    return GPTConfig(**{**TINY, **overrides})


# --- configuration and parameter count ---------------------------------------------------------------------
def test_config_defaults_and_validation():
    cfg = GPTConfig(vocab_size=65)
    assert cfg.n_kv_head == cfg.n_head == 4
    assert cfg.head_dim == 32
    assert cfg.d_ff == 352  # 8/3 · 128 = 341.3 → rounded up to a multiple of 32
    assert GPTConfig.from_dict(cfg.to_dict()) == cfg
    with pytest.raises(ValueError, match="divisible"):
        GPTConfig(vocab_size=10, d_model=30, n_head=4)
    with pytest.raises(ValueError, match="multiple of n_kv_head"):
        GPTConfig(vocab_size=10, n_head=4, n_kv_head=3)
    with pytest.raises(ValueError, match="even head dimension"):
        GPTConfig(vocab_size=10, d_model=12, n_head=4)
    with pytest.raises(ValueError, match="positive"):
        GPTConfig(vocab_size=0)


@pytest.mark.parametrize(
    "overrides",
    [
        {},  # multi-head attention, tied embeddings
        {"n_kv_head": 2},  # grouped-query attention
        {"n_kv_head": 1},  # multi-query attention
        {"tie_embeddings": False},
        {"bias": True, "d_ff": 48},
    ],
    ids=["mha", "gqa", "mqa", "untied", "bias"],
)
def test_param_count_closed_form_equals_modules(overrides):
    cfg = tiny(**overrides)
    model = TinyGPT(cfg, seed=0)
    assert cfg.param_count() == model.num_params() == sum(p.numel() for p in model.parameters())
    assert cfg.param_count(non_embedding=True) == model.num_params(non_embedding=True)
    assert (model.lm_head.weight is model.tok_emb.weight) == cfg.tie_embeddings


def test_param_count_matches_smollm2_135m():
    """SmolLM2-135M (Llama architecture, GQA 9/3, tied embeddings) has 134,515,008 parameters."""
    cfg = GPTConfig(vocab_size=49_152, context_length=8_192, n_layer=30, n_head=9, n_kv_head=3, d_model=576,
                    d_ff=1_536, rope_theta=100_000.0)
    assert cfg.param_count() == 134_515_008
    with torch.device("meta"):  # build it without allocating memory and count the real modules
        model = TinyGPT(cfg)
    assert model.num_params() == 134_515_008


# --- forward pass -------------------------------------------------------------------------------------------
def test_forward_shapes_and_initial_loss_is_near_uniform():
    cfg = tiny()
    model = TinyGPT(cfg, seed=0)
    gen = torch.Generator().manual_seed(0)
    idx = torch.randint(cfg.vocab_size, (3, cfg.context_length), generator=gen)
    targets = torch.randint(cfg.vocab_size, (3, cfg.context_length), generator=gen)
    logits, loss = model(idx, targets)
    assert logits.shape == (3, cfg.context_length, cfg.vocab_size)
    assert abs(loss.item() - math.log(cfg.vocab_size)) < 0.1  # small init → close to log(V)
    assert model(idx)[1] is None
    # Tied embeddings make an untrained model favour repeating its input token (logit ∝ e·e > e·e'):
    assert model(idx, idx)[1].item() < loss.item()


def test_seed_gives_identical_weights_and_leaves_global_rng_alone():
    torch.manual_seed(123)
    before = torch.rand(1)
    torch.manual_seed(123)
    a = TinyGPT(tiny(), seed=7)
    after = torch.rand(1)
    b = TinyGPT(tiny(), seed=7)
    assert torch.equal(before, after)
    for pa, pb in zip(a.parameters(), b.parameters(), strict=True):
        assert torch.equal(pa, pb)


def test_residual_projections_use_scaled_init():
    cfg = tiny(n_layer=8, d_model=64)
    model = TinyGPT(cfg, seed=0)
    expected = 0.02 / math.sqrt(2 * cfg.n_layer)
    stds = [b.attn.o_proj.weight.std().item() for b in model.blocks]
    assert all(abs(s - expected) / expected < 0.15 for s in stds)
    assert abs(model.blocks[0].attn.q_proj.weight.std().item() - 0.02) < 0.003


def test_model_is_causal():
    cfg = tiny()
    model = TinyGPT(cfg, seed=0).double().eval()
    idx = torch.randint(cfg.vocab_size, (2, 12), generator=torch.Generator().manual_seed(1))
    changed = idx.clone()
    changed[:, 7] = (changed[:, 7] + 1) % cfg.vocab_size
    a, _ = model(idx)
    b, _ = model(changed)
    assert torch.equal(a[:, :7], b[:, :7])  # the past never sees the future
    assert not torch.allclose(a[:, 7:], b[:, 7:])


def test_context_length_guard():
    model = TinyGPT(tiny(), seed=0)
    with pytest.raises(ValueError, match="exceed context_length"):
        model(torch.zeros(1, 17, dtype=torch.long))


def test_ignore_index_masks_targets():
    cfg = tiny()
    model = TinyGPT(cfg, seed=0).eval()
    gen = torch.Generator().manual_seed(2)
    idx = torch.randint(cfg.vocab_size, (2, 10), generator=gen)
    targets = torch.randint(cfg.vocab_size, (2, 10), generator=gen)
    masked = targets.clone()
    masked[:, :6] = -100  # e.g. prompt tokens in supervised fine-tuning
    logits, loss = model(idx, masked)
    manual = torch.nn.functional.cross_entropy(logits[:, 6:].reshape(-1, cfg.vocab_size), targets[:, 6:].reshape(-1))
    assert torch.allclose(loss, manual, atol=1e-6)


# --- rotary position embeddings -----------------------------------------------------------------------------
def test_rope_scores_depend_only_on_relative_position():
    d = 16
    cos, sin = rope_frequencies(d, 64, dtype=torch.float64)
    gen = torch.Generator().manual_seed(0)
    q, k = torch.randn(d, generator=gen, dtype=torch.float64), torch.randn(d, generator=gen, dtype=torch.float64)

    def score(m: int, n: int) -> float:
        return float(apply_rope(q, cos[m], sin[m]) @ apply_rope(k, cos[n], sin[n]))

    assert score(3, 1) == pytest.approx(score(40, 38), abs=1e-12)
    assert score(9, 9) == pytest.approx(float(q @ k), abs=1e-12)  # same position → plain dot product
    assert score(5, 1) != pytest.approx(score(5, 2), abs=1e-6)
    rotated = apply_rope(q, cos[17], sin[17])
    assert rotated.norm().item() == pytest.approx(q.norm().item(), abs=1e-12)  # a rotation keeps the norm


def test_rope_matches_the_complex_number_formulation():
    """Rotate-half RoPE equals multiplying (x_i, x_{i+D/2}) as a complex number by e^{i·pos·θ_i}."""
    d, pos = 8, 5
    cos, sin = rope_frequencies(d, 16, dtype=torch.float64)
    x = torch.arange(1.0, d + 1, dtype=torch.float64)
    as_complex = torch.complex(x[: d // 2], x[d // 2:])
    theta = 1.0 / 10_000 ** (torch.arange(0, d, 2, dtype=torch.float64) / d)
    rotated = as_complex * torch.polar(torch.ones_like(theta), pos * theta)
    expected = torch.cat([rotated.real, rotated.imag])
    assert torch.allclose(apply_rope(x, cos[pos], sin[pos]), expected, atol=1e-12)


# --- KV cache -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("n_kv_head", [4, 2, 1], ids=["mha", "gqa", "mqa"])
def test_kv_cache_decode_matches_full_forward(n_kv_head):
    cfg = tiny(n_kv_head=n_kv_head)
    model = TinyGPT(cfg, seed=0).double().eval()
    idx = torch.randint(cfg.vocab_size, (2, cfg.context_length), generator=torch.Generator().manual_seed(3))
    full, _ = model(idx)
    cache = KVCache(cfg.n_layer)
    with torch.no_grad():
        prefill, _ = model(idx[:, :5], cache=cache)  # prompt in one pass
        steps = [model(idx[:, t:t + 1], cache=cache)[0] for t in range(5, 9)]  # then one token at a time
        chunk, _ = model(idx[:, 9:], cache=cache)  # chunked prefill on top of the cache
    cached = torch.cat([prefill, *steps, chunk], dim=1)
    assert torch.allclose(cached, full, atol=1e-10)
    assert cache.length() == cfg.context_length
    element = torch.finfo(torch.float64).bits // 8
    assert cache.nbytes() == 2 * cfg.n_layer * 2 * n_kv_head * cfg.context_length * cfg.head_dim * element


def test_generate_with_and_without_cache_is_identical_past_the_window():
    cfg = tiny()
    model = TinyGPT(cfg, seed=0).double()
    prompt = torch.randint(cfg.vocab_size, (2, 5), generator=torch.Generator().manual_seed(4))
    n_new = 2 * cfg.context_length  # forces the sliding window and re-prefill
    greedy_cached = model.generate(prompt, n_new, temperature=0.0, use_cache=True)
    greedy_plain = model.generate(prompt, n_new, temperature=0.0, use_cache=False)
    assert greedy_cached.shape == (2, 5 + n_new)
    assert torch.equal(greedy_cached, greedy_plain)
    assert torch.equal(greedy_cached[:, :5], prompt)
    sampled = [model.generate(prompt, n_new, temperature=1.0, top_k=10, top_p=0.9, use_cache=c,
                              generator=torch.Generator().manual_seed(5)) for c in (True, False)]
    assert torch.equal(sampled[0], sampled[1])
    assert model.training  # generate() restores the training flag


def test_generate_stops_at_eos():
    cfg = tiny()
    model = TinyGPT(cfg, seed=0)
    prompt = torch.zeros(1, 3, dtype=torch.long)
    first = int(model.generate(prompt, 1, temperature=0.0)[0, -1])
    out = model.generate(prompt, 10, temperature=0.0, eos_id=first)
    assert out.shape == (1, 4)


def test_sample_next_token_filters():
    logits = torch.tensor([[0.0, 3.0, 1.0, 2.0]])
    gen = torch.Generator().manual_seed(0)
    assert sample_next_token(logits, temperature=0.0).item() == 1
    assert all(sample_next_token(logits, top_k=1, generator=gen).item() == 1 for _ in range(20))
    assert all(sample_next_token(logits, top_p=0.01, generator=gen).item() == 1 for _ in range(20))
    top2 = {sample_next_token(logits, top_k=2, generator=gen).item() for _ in range(200)}
    assert top2 == {1, 3}
    assert sample_next_token(torch.zeros(5, 7), generator=gen).shape == (5, 1)


# --- tokenizer and persistence ------------------------------------------------------------------------------
def test_char_tokenizer_round_trip():
    tok = CharTokenizer.from_text("hello world")
    assert tok.vocab_size == 8
    assert tok.decode(tok.encode("hello")) == "hello"
    assert CharTokenizer.from_dict(tok.to_dict()).chars == tok.chars
    with pytest.raises(KeyError, match="not in the vocabulary"):
        tok.encode("hello!")


@pytest.mark.parametrize("tie", [True, False], ids=["tied", "untied"])
def test_save_load_round_trip(tmp_path, tie):
    tok = CharTokenizer.from_text("abcdefghijklmnopqrstuvw")
    cfg = tiny(vocab_size=tok.vocab_size, tie_embeddings=tie, n_kv_head=2)
    model = TinyGPT(cfg, seed=0).eval()
    path = save_model(model, tmp_path / "nested" / "tiny.safetensors", tokenizer=tok, extra={"step": 7})
    loaded, loaded_tok, extra = load_model(path)
    assert loaded.config == cfg
    assert extra == {"step": 7}
    assert loaded_tok is not None and loaded_tok.chars == tok.chars
    assert (loaded.lm_head.weight is loaded.tok_emb.weight) == tie
    idx = torch.randint(cfg.vocab_size, (2, 9), generator=torch.Generator().manual_seed(6))
    assert torch.equal(model(idx)[0], loaded.eval()(idx)[0])


def test_load_model_rejects_foreign_files(tmp_path):
    from safetensors.torch import save_file

    path = tmp_path / "other.safetensors"
    save_file({"w": torch.zeros(2)}, str(path))
    with pytest.raises(ValueError, match="not written by learnkit"):
        load_model(path)


# --- data and training --------------------------------------------------------------------------------------
def test_get_batch_targets_are_shifted_inputs():
    data = torch.arange(100)
    x, y = get_batch(data, 4, 8, generator=torch.Generator().manual_seed(0))
    assert x.shape == y.shape == (4, 8)
    assert torch.equal(y, x + 1)
    with pytest.raises(ValueError, match="more than context_length"):
        get_batch(torch.arange(8), 2, 8)


def test_train_lm_overfits_one_window():
    cfg = tiny(context_length=12)
    data = torch.randint(cfg.vocab_size, (cfg.context_length + 1,), generator=torch.Generator().manual_seed(7))
    model = TinyGPT(cfg, seed=0)
    history = train_lm(model, data, steps=150, batch_size=2, lr=1e-2, weight_decay=0.0)
    assert history["train_loss"][0] > 2.5
    assert history["train_loss"][-1] < 0.05  # one window is easy to memorize: the loop and gradients work
    assert history["tokens"] == 150 * 2 * cfg.context_length
    assert max(history["lr"]) == pytest.approx(1e-2)
    assert history["lr"][-1] < history["lr"][len(history["lr"]) // 2]  # cosine decay


def test_train_lm_is_reproducible_and_reports_validation():
    cfg = tiny()
    data = torch.randint(cfg.vocab_size, (600,), generator=torch.Generator().manual_seed(8))
    runs = []
    for _ in range(2):
        model = TinyGPT(cfg, seed=1)
        runs.append(train_lm(model, data[:500], val_data=data[500:], steps=20, batch_size=4, eval_every=5,
                             eval_iters=2, seed=3))
    assert runs[0]["train_loss"] == runs[1]["train_loss"]
    assert runs[0]["val_loss"] == runs[1]["val_loss"]
    assert runs[0]["val_step"] == [4, 9, 14, 19]
    assert estimate_loss(model, data[500:], iters=3, seed=0) == estimate_loss(model, data[500:], iters=3, seed=0)
