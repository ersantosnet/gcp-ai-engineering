"""Tests for learnkit.calculators — pinned against published parameter counts and textbook numbers."""

from __future__ import annotations

import math

import pytest
from learnkit import calculators as calc


def test_gpt2_small_parameter_count():
    p = calc.transformer_params(vocab_size=50_257, d_model=768, n_layer=12, n_head=12, d_ff=3_072, gated_mlp=False,
                                norm="layer", bias=True, learned_positions=1_024)
    assert p["total"] == 124_439_808
    assert p["non_embedding"] == 85_056_000  # 12 blocks + final LayerNorm
    assert p["embedding"] + p["positions"] + p["attention"] + p["mlp"] + p["norms"] + p["head"] == p["total"]


def test_llama_style_parameter_counts():
    smol = calc.transformer_params(vocab_size=49_152, d_model=576, n_layer=30, n_head=9, n_kv_head=3, d_ff=1_536)
    assert smol["total"] == 134_515_008  # SmolLM2-135M
    llama3_8b = calc.transformer_params(vocab_size=128_256, d_model=4_096, n_layer=32, n_head=32, n_kv_head=8,
                                        d_ff=14_336, tie_embeddings=False)
    assert llama3_8b["total"] == 8_030_261_248
    qwen = calc.transformer_params(vocab_size=151_936, d_model=896, n_layer=24, n_head=14, n_kv_head=2,
                                   d_ff=4_864, qkv_bias=True)
    assert qwen["total"] == 494_032_768  # Qwen2.5-0.5B


def test_parameter_count_matches_tinygpt_closed_form():
    torch = pytest.importorskip("torch")
    from learnkit.models import GPTConfig, TinyGPT

    cfg = GPTConfig(vocab_size=101, context_length=32, n_layer=3, n_head=4, n_kv_head=2, d_model=64,
                    tie_embeddings=False)
    p = calc.transformer_params(vocab_size=101, d_model=64, n_layer=3, n_head=4, n_kv_head=2, d_ff=cfg.d_ff,
                                tie_embeddings=False)
    with torch.device("meta"):
        model = TinyGPT(cfg)
    assert p["total"] == model.num_params() == cfg.param_count()
    assert p["non_embedding"] == model.num_params(non_embedding=True)


def test_training_memory_recipes():
    assert calc.training_memory(7e9)["total"] == pytest.approx(112e9)  # 16 B/param mixed-precision AdamW
    assert calc.training_memory(7e9, recipe="fp32_adamw")["bytes_per_param"] == 16
    assert calc.training_memory(1e9, recipe="mixed_adamw_fp32_grads")["bytes_per_param"] == 20
    assert calc.training_memory(1e9, recipe="inference_int4")["total"] == pytest.approx(0.5e9)
    zero3 = calc.training_memory(8e9, zero_stage=3, dp=8)
    assert zero3["total"] == pytest.approx(16e9)  # everything sharded 8 ways: 128 GB / 8
    zero1 = calc.training_memory(8e9, zero_stage=1, dp=8)
    assert zero1["total"] == pytest.approx(8e9 * (2 + 2 + 12 / 8))
    lora = calc.training_memory(7e9, trainable_fraction=0.01)
    assert lora["weights"] == pytest.approx(14e9)
    assert lora["total"] == pytest.approx(14e9 + 7e7 * 14)
    with pytest.raises(ValueError, match="unknown recipe"):
        calc.training_memory(1e9, recipe="magic")


def test_activation_memory():
    kwargs = {"seq_len": 2_048, "batch_size": 1, "d_model": 4_096, "n_layer": 32, "n_head": 32}
    none = calc.activation_memory_bytes(**kwargs)
    selective = calc.activation_memory_bytes(**kwargs, recompute="selective")
    full = calc.activation_memory_bytes(**kwargs, recompute="full")
    sbh = 2_048 * 4_096
    assert none == pytest.approx(32 * sbh * (34 + 5 * 32 * 2_048 / 4_096))
    assert selective == 32 * 34 * sbh
    assert full == 32 * 2 * sbh
    assert full < selective < none
    doubled = calc.activation_memory_bytes(**{**kwargs, "seq_len": 4_096})
    assert doubled > 2 * none  # the attention-score term is quadratic in the sequence length


def test_compute_time_and_chinchilla():
    assert calc.training_flops(1e9, 20e9) == pytest.approx(1.2e20)
    with_attention = calc.training_flops(1e9, 20e9, n_layer=24, seq_len=2_048, d_model=2_048)
    assert with_attention > calc.training_flops(1e9, 20e9)
    seconds = calc.wall_clock_seconds(1.2e20, peak_flops=1e15, mfu=0.4, n_devices=8)
    assert seconds == pytest.approx(1.2e20 / (1e15 * 0.4 * 8))
    opt = calc.chinchilla_optimal(1.2e20)
    assert opt["n_params"] == pytest.approx(1e9)
    assert opt["n_tokens"] == pytest.approx(20e9)
    assert calc.tokens_per_param(2e12, 135e6) == pytest.approx(14_814.8, rel=1e-4)
    with pytest.raises(ValueError, match="mfu"):
        calc.wall_clock_seconds(1.0, peak_flops=1.0, mfu=0.0)


def test_language_model_metrics():
    assert calc.perplexity(math.log(50)) == pytest.approx(50)
    assert calc.bits_per_byte(math.log(2), n_tokens=100, n_bytes=100) == pytest.approx(1.0)
    assert calc.bits_per_byte(1.0, n_tokens=250, n_bytes=1_000) == pytest.approx(250 / (1_000 * math.log(2)))


def test_serving_estimates():
    per_token = calc.kv_cache_bytes(n_layer=32, n_kv_head=8, head_dim=128, seq_len=1)
    assert per_token == 131_072  # Llama-3-8B in bf16: 128 KiB per token
    assert calc.kv_cache_bytes(n_layer=32, n_kv_head=8, head_dim=128, seq_len=8_192, batch_size=4) == per_token * 8_192 * 4
    seqs = calc.max_concurrent_sequences(memory_bytes=80e9, weight_bytes=16e9, kv_bytes_per_sequence=per_token * 8_192,
                                         reserve_fraction=0.1)
    assert seqs == math.floor((72e9 - 16e9) / (per_token * 8_192))
    assert calc.max_concurrent_sequences(memory_bytes=10e9, weight_bytes=16e9, kv_bytes_per_sequence=1.0) == 0
    h100 = calc.ACCELERATORS["nvidia-h100-sxm"]
    step = calc.decode_seconds_per_token(weight_bytes=16e9, memory_bandwidth=h100.memory_bandwidth)
    assert 1 / step == pytest.approx(3.35e12 / 16e9)  # ≈ 209 tokens/s ceiling for one 8B bf16 stream
    assert calc.prefill_seconds(n_params=8e9, prompt_tokens=1_000, peak_flops=1e15, mfu=0.5) == pytest.approx(0.032)


def test_accelerator_table_is_consistent():
    for key, acc in calc.ACCELERATORS.items():
        assert acc.bf16_flops > 1e13 and acc.memory_bytes > 1e9 and acc.memory_bandwidth > 1e11, key
        assert acc.source.startswith("https://")


@pytest.mark.parametrize(
    ("value", "binary", "expected"),
    [(512, False, "512 B"), (112e9, False, "112.0 GB"), (112e9, True, "104.3 GiB"), (131_072, True, "128.0 KiB"),
     (3e15, False, "3.0 PB")],
)
def test_human_bytes(value, binary, expected):
    assert calc.human_bytes(value, binary=binary) == expected


def test_human_count():
    assert calc.human_count(134_515_008) == "134.5M"
    assert calc.human_count(8_030_261_248, digits=2) == "8.03B"
    assert calc.human_count(950) == "950"
    assert calc.human_count(1.5e12) == "1.5T"
