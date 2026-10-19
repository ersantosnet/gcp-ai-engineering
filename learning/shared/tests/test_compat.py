"""Tests for learnkit.compat — the pure-PyTorch stand-in for TRL's Triton log-prob kernel.

The fallback must reproduce the kernel's math exactly (checked against a direct float64 reference, including the
logit scale, soft-capping and temperature transforms), give correct gradients (``gradcheck``), survive the
all-masked micro-batch TRL relies on, and make the real TRL trainers run end to end on CPU.
"""

from __future__ import annotations

import copy

import pytest
import torch
import torch.nn.functional as F
from learnkit.compat import (
    OPTIONAL_OUTPUTS,
    TorchChunkedLogProbFunction,
    chunked_log_probs,
    ensure_trl_cpu_support,
    trl_cpu_shim_active,
)


def _random_problem(n=11, h=6, v=13, *, bias=True, seed=0, dtype=torch.float64):
    g = torch.Generator().manual_seed(seed)
    hidden = torch.randn(n, h, generator=g, dtype=dtype)
    weight = torch.randn(v, h, generator=g, dtype=dtype)
    b = torch.randn(v, generator=g, dtype=dtype) if bias else None
    targets = torch.randint(0, v, (n,), generator=g)
    return hidden, weight, b, targets


def _reference(hidden, weight, bias, targets, temperature, softcap, logit_scale):
    z = F.linear(hidden, weight, bias) * logit_scale
    if softcap is not None:
        z = softcap * torch.tanh(z / softcap)
    z = z / temperature
    log_p = F.log_softmax(z, dim=-1)
    p = log_p.exp()
    return {
        "log_probs": log_p.gather(-1, targets[:, None]).squeeze(-1),
        "entropy": -(p * log_p).sum(-1),
        "log_sum_sq_probs": torch.log((p * p).sum(-1)),
        "mean_logits": z.mean(-1),
        "is_top1": z.argmax(-1) == targets,
    }


@pytest.mark.parametrize(
    ("temperature", "softcap", "logit_scale", "bias", "chunk"),
    [(1.0, None, 1.0, True, 1024), (0.7, None, 1.0, False, 3), (1.3, 5.0, 0.5, True, 4), (1.0, 30.0, 2.0, False, 1)],
)
def test_matches_direct_reference(temperature, softcap, logit_scale, bias, chunk):
    hidden, weight, b, targets = _random_problem(bias=bias)
    got = chunked_log_probs(
        hidden, weight, b, targets, temperature, softcap, logit_scale, OPTIONAL_OUTPUTS, token_chunk_size=chunk
    )
    want = _reference(hidden, weight, b, targets, temperature, softcap, logit_scale)
    for name, value in zip(("log_probs", *OPTIONAL_OUTPUTS), got, strict=True):
        assert value is not None and value.shape == (hidden.shape[0],), name
        if name == "is_top1":
            assert torch.equal(value, want[name])
        else:
            assert value.dtype == torch.float32
            torch.testing.assert_close(value.double(), want[name], rtol=1e-5, atol=1e-5, msg=name)


def test_outputs_subset_and_validation():
    hidden, weight, b, targets = _random_problem()
    log_probs, entropy, lssp, mean_logits, is_top1 = TorchChunkedLogProbFunction.apply(
        hidden, weight, b, targets, 1.0, 32768, None, 1.0, ("log_probs",)
    )
    assert log_probs.shape == (11,)
    assert entropy is lssp is mean_logits is is_top1 is None
    with pytest.raises(ValueError, match="unknown outputs"):
        chunked_log_probs(hidden, weight, b, targets, outputs=("perplexity",))


def test_detached_statistics_and_gradcheck():
    hidden, weight, b, targets = _random_problem(n=5, h=3, v=7, seed=1)
    hidden.requires_grad_(True)
    weight.requires_grad_(True)
    out = chunked_log_probs(hidden, weight, b, targets, 0.9, 4.0, 1.5, OPTIONAL_OUTPUTS, token_chunk_size=2)
    assert out[0].requires_grad and out[1].requires_grad
    assert not out[2].requires_grad and not out[3].requires_grad and out[4].dtype == torch.bool

    def fn(h, w):
        z = F.linear(h, w, b) * 1.5
        z = 4.0 * torch.tanh(z / 4.0) / 0.9
        log_p = z - torch.logsumexp(z, -1, keepdim=True)  # float64 twin of the fallback for gradcheck
        lp = log_p.gather(-1, targets[:, None]).squeeze(-1)
        return lp, -(log_p.exp() * log_p).sum(-1)

    assert torch.autograd.gradcheck(fn, (hidden, weight))
    # the fallback's gradients (computed in float32) agree with the float64 reference
    lp, ent = out[0], out[1]
    (lp.sum() + 0.3 * ent.sum()).backward()
    h2, w2 = hidden.detach().clone().requires_grad_(True), weight.detach().clone().requires_grad_(True)
    ref_lp, ref_ent = fn(h2, w2)
    (ref_lp.sum() + 0.3 * ref_ent.sum()).backward()
    torch.testing.assert_close(hidden.grad, h2.grad, rtol=1e-4, atol=1e-5)
    torch.testing.assert_close(weight.grad, w2.grad, rtol=1e-4, atol=1e-5)


def test_empty_batch_stays_differentiable():
    _, weight, b, _ = _random_problem()
    weight.requires_grad_(True)
    hidden = torch.zeros(0, weight.shape[1], dtype=weight.dtype)
    targets = torch.zeros(0, dtype=torch.long)
    log_probs, entropy, *_ = chunked_log_probs(hidden, weight, b, targets)
    assert log_probs.shape == (0,) and entropy.shape == (0,)
    (log_probs.sum() + entropy.sum()).backward()  # a differentiable zero, as TRL's masked_scatter expects
    assert weight.grad is not None and float(weight.grad.abs().sum()) == 0.0


def test_ensure_trl_cpu_support_is_idempotent():
    utils = pytest.importorskip("trl.trainer.utils")
    first = ensure_trl_cpu_support(verbose=False)
    second = ensure_trl_cpu_support(verbose=False)
    assert first == second
    if first:  # CPU-only PyTorch (this repository's default): the fallback is wired into TRL's fused LM head
        assert trl_cpu_shim_active()
        assert utils._ChunkedLogProbFunction is TorchChunkedLogProbFunction
    else:  # Triton kernel available: TRL is left untouched
        assert utils._ChunkedLogProbFunction is not None


def _tiny_policy_and_tokenizer():
    """A 1-layer random Llama sharing SmolLM2's (cached) tokenizer: fast enough for a unit test."""
    import learnkit
    from transformers import LlamaConfig, LlamaForCausalLM

    try:
        tok = learnkit.data.load_hf_tokenizer("HuggingFaceTB/SmolLM2-135M-Instruct")
    except Exception as err:  # noqa: BLE001 - tokenizer not cached (fresh clone without the Phase-0 prefetch)
        pytest.skip(f"SmolLM2 tokenizer not cached: {type(err).__name__}")
    cfg = LlamaConfig(
        vocab_size=len(tok), hidden_size=16, intermediate_size=32, num_hidden_layers=1, num_attention_heads=2,
        num_key_value_heads=1, max_position_embeddings=128, tie_word_embeddings=True,
        pad_token_id=tok.pad_token_id, eos_token_id=tok.eos_token_id, bos_token_id=tok.bos_token_id,
    )
    torch.manual_seed(0)
    return LlamaForCausalLM(cfg), tok


def _common_args(tmp_path, name):
    return {
        "output_dir": str(tmp_path / name), "max_steps": 1, "per_device_train_batch_size": 2, "logging_steps": 1,
        "report_to": "none", "save_strategy": "no", "use_cpu": True, "bf16": False, "seed": 0,
        "disable_tqdm": True,
    }


def test_trl_trainers_run_on_cpu(tmp_path):
    trl = pytest.importorskip("trl")
    from datasets import Dataset

    ensure_trl_cpu_support(verbose=False)

    model, tok = _tiny_policy_and_tokenizer()
    sft_data = Dataset.from_dict(
        {"messages": [[{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello!"}]] * 2}
    )
    sft = trl.SFTTrainer(
        model=model, args=trl.SFTConfig(max_length=32, **_common_args(tmp_path, "sft")),
        train_dataset=sft_data, processing_class=tok,
    )
    sft.train()
    assert any("loss" in row for row in sft.state.log_history)

    model, tok = _tiny_policy_and_tokenizer()
    prefs = Dataset.from_dict({"prompt": ["2+2?", "Color?"], "chosen": ["4", "Blue."], "rejected": ["5", "No."]})
    # Without PEFT, DPOTrainer re-loads the reference model from `model.config`'s hub id; a model built from a
    # config has none, so pass the frozen reference explicitly (notebooks use LoRA, where the reference is simply
    # the base model with the adapter disabled).
    dpo = trl.DPOTrainer(
        model=model, ref_model=copy.deepcopy(model),
        args=trl.DPOConfig(beta=0.1, max_length=32, **_common_args(tmp_path, "dpo")),
        train_dataset=prefs, processing_class=tok,
    )
    dpo.train()
    assert any("rewards/margins" in row for row in dpo.state.log_history)

    model, tok = _tiny_policy_and_tokenizer()

    def reward_len(completions, **kwargs):
        return [-abs(len(c) - 5) / 5 for c in completions]

    grpo = trl.GRPOTrainer(
        model=model, reward_funcs=reward_len,
        args=trl.GRPOConfig(num_generations=2, max_completion_length=4, **_common_args(tmp_path, "grpo")),
        train_dataset=Dataset.from_dict({"prompt": ["Add 2 and 3.", "Add 4 and 5."]}), processing_class=tok,
    )
    grpo.train()
    assert any("reward" in row for row in grpo.state.log_history)
