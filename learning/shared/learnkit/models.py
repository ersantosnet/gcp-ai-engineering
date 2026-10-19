"""A small, readable GPT (decoder-only transformer) shared by the notebooks that train or serve one.

Notebook 06/04 builds this architecture step by step and checks it against this module; Folders 07
(tokenizer comparison), 09 (DPO, GRPO), 12 (KV cache), 14 (SFT) and 16 (latency, speculative decoding)
then import it instead of re-implementing it. ``learnkit`` does not import this module by default
(it imports PyTorch), so import it explicitly::

    from learnkit.models import CharTokenizer, GPTConfig, TinyGPT, train_lm

    tok = CharTokenizer.from_text(text)
    data = torch.tensor(tok.encode(text))
    model = TinyGPT(GPTConfig(vocab_size=tok.vocab_size, context_length=128), seed=42)
    history = train_lm(model, data[:n_train], val_data=data[n_train:], steps=500)
    out = model.generate(torch.tensor([tok.encode("ROMEO:")]), max_new_tokens=200, temperature=0.8, top_k=40)
    print(tok.decode(out[0].tolist()))

Architecture (a modern "Llama-style" pre-norm block)::

    token embedding → L × [ x + Attention(RMSNorm(x)) ; x + SwiGLU(RMSNorm(x)) ] → RMSNorm → LM head (tied)

Conventions
-----------
* Shapes: ``B`` batch, ``T`` sequence length, ``C`` = ``d_model``, ``H`` query heads, ``H_kv`` key/value
  heads (``H_kv = H`` is multi-head attention, ``1`` is multi-query, anything in between is grouped-query),
  ``D = d_model // H`` head dimension.
* RoPE uses the "rotate-half" pairing of GPT-NeoX and Hugging Face Llama: feature ``i`` rotates together
  with feature ``i + D/2`` by the angle ``position · θ^(−2i/D)``. There are no position parameters.
* Loss targets equal to ``-100`` are ignored (prompt masking for SFT, padding).
* Parameter count: :meth:`GPTConfig.param_count` is the closed form, and it equals
  ``sum(p.numel() for p in model.parameters())`` exactly (a unit test checks it).
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from torch import nn

__all__ = [
    "CharTokenizer",
    "GPTConfig",
    "KVCache",
    "TinyGPT",
    "apply_rope",
    "estimate_loss",
    "get_batch",
    "load_model",
    "rope_frequencies",
    "sample_next_token",
    "save_model",
    "train_lm",
]

IGNORE_INDEX = -100


# --- configuration -----------------------------------------------------------------------------------------
@dataclass
class GPTConfig:
    """Hyperparameters of :class:`TinyGPT`.

    ``d_ff=None`` sizes the SwiGLU hidden layer at ≈ ``8/3 · d_model`` rounded up to a multiple of
    ``ff_multiple_of``; with three matrices that keeps the MLP at ≈ ``8 · d_model²`` parameters, the same
    as a classic ``4 · d_model`` two-matrix MLP. ``n_kv_head=None`` means ``n_kv_head = n_head``.
    """

    vocab_size: int
    context_length: int = 128
    n_layer: int = 4
    n_head: int = 4
    n_kv_head: int | None = None
    d_model: int = 128
    d_ff: int | None = None
    ff_multiple_of: int = 32
    rope_theta: float = 10_000.0
    norm_eps: float = 1e-5
    dropout: float = 0.0
    bias: bool = False
    tie_embeddings: bool = True

    def __post_init__(self) -> None:
        if self.n_kv_head is None:
            self.n_kv_head = self.n_head
        if self.vocab_size < 1 or self.context_length < 1 or self.n_layer < 1:
            raise ValueError("vocab_size, context_length and n_layer must be positive")
        if self.d_model % self.n_head:
            raise ValueError(f"d_model={self.d_model} is not divisible by n_head={self.n_head}")
        if self.n_head % self.n_kv_head:
            raise ValueError(f"n_head={self.n_head} is not a multiple of n_kv_head={self.n_kv_head}")
        if self.head_dim % 2:
            raise ValueError(f"RoPE needs an even head dimension, got {self.head_dim}")
        if self.d_ff is None:
            self.d_ff = self.ff_multiple_of * math.ceil(int(8 * self.d_model / 3) / self.ff_multiple_of)

    @property
    def head_dim(self) -> int:
        return self.d_model // self.n_head

    def param_count(self, *, non_embedding: bool = False) -> int:
        """Closed-form parameter count.

        Per layer: attention ``2·C² + 2·C·(H_kv·D)`` (Q, O and the smaller K, V), SwiGLU ``3·C·d_ff``,
        two RMSNorm weight vectors ``2·C`` (+ biases if ``bias``); plus the token embedding ``V·C``, the
        final norm ``C`` and, if untied, the LM head ``V·C``. ``non_embedding=True`` drops the embedding
        and LM-head matrices (the convention of scaling-law papers).
        """
        c, kv, ff, b = self.d_model, self.n_kv_head * self.head_dim, self.d_ff, int(self.bias)
        attention = (c * c + b * c) + 2 * (c * kv + b * kv) + (c * c + b * c)
        mlp = 2 * (c * ff + b * ff) + (ff * c + b * c)
        per_layer = attention + mlp + 2 * c
        embedding = self.vocab_size * c
        head = 0 if self.tie_embeddings else self.vocab_size * c
        total = embedding + self.n_layer * per_layer + c + head
        return total - embedding - head if non_embedding else total

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GPTConfig:
        return cls(**data)


# --- rotary position embeddings ----------------------------------------------------------------------------
def rope_frequencies(head_dim: int, context_length: int, theta: float = 10_000.0,
                     dtype: torch.dtype = torch.float32) -> tuple[torch.Tensor, torch.Tensor]:
    """``(cos, sin)`` tables of shape ``(context_length, head_dim)`` in the rotate-half layout."""
    inv_freq = 1.0 / theta ** (torch.arange(0, head_dim, 2, dtype=torch.float64) / head_dim)  # (D/2,)
    angles = torch.outer(torch.arange(context_length, dtype=torch.float64), inv_freq)  # (T, D/2)
    angles = torch.cat([angles, angles], dim=-1)  # (T, D): feature i and i + D/2 share an angle
    return angles.cos().to(dtype), angles.sin().to(dtype)


def _rotate_half(x: torch.Tensor) -> torch.Tensor:
    x1, x2 = x.chunk(2, dim=-1)
    return torch.cat([-x2, x1], dim=-1)


def apply_rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """Rotate ``x`` of shape ``(..., T, D)`` by the per-position angles in ``cos``/``sin`` (shape ``(T, D)``)."""
    return x * cos + _rotate_half(x) * sin


# --- key/value cache ----------------------------------------------------------------------------------------
class KVCache:
    """Keys and values of every layer for incremental decoding (``k[layer]``: ``(B, H_kv, T_cached, D)``).

    Concatenation keeps the code readable; production servers pre-allocate or page this memory.
    """

    def __init__(self, n_layer: int) -> None:
        self.k: list[torch.Tensor | None] = [None] * n_layer
        self.v: list[torch.Tensor | None] = [None] * n_layer

    def length(self, layer: int = 0) -> int:
        k = self.k[layer]
        return 0 if k is None else int(k.shape[2])

    def update(self, layer: int, k: torch.Tensor, v: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        if self.k[layer] is not None:
            k = torch.cat([self.k[layer], k], dim=2)
            v = torch.cat([self.v[layer], v], dim=2)
        self.k[layer], self.v[layer] = k, v
        return k, v

    def nbytes(self) -> int:
        """Bytes currently held: ``2 · L · B · H_kv · T · D · bytes_per_element``."""
        return sum(t.numel() * t.element_size() for t in (*self.k, *self.v) if t is not None)


# --- layers -------------------------------------------------------------------------------------------------
class CausalSelfAttention(nn.Module):
    """Multi-head / grouped-query causal self-attention with RoPE, on top of PyTorch SDPA."""

    def __init__(self, cfg: GPTConfig) -> None:
        super().__init__()
        self.n_head, self.n_kv_head, self.head_dim = cfg.n_head, cfg.n_kv_head, cfg.head_dim
        self.dropout = cfg.dropout
        self.q_proj = nn.Linear(cfg.d_model, cfg.n_head * cfg.head_dim, bias=cfg.bias)
        self.k_proj = nn.Linear(cfg.d_model, cfg.n_kv_head * cfg.head_dim, bias=cfg.bias)
        self.v_proj = nn.Linear(cfg.d_model, cfg.n_kv_head * cfg.head_dim, bias=cfg.bias)
        self.o_proj = nn.Linear(cfg.n_head * cfg.head_dim, cfg.d_model, bias=cfg.bias)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor,
                cache: KVCache | None = None, layer: int = 0) -> torch.Tensor:
        b, t, c = x.shape
        q = self.q_proj(x).view(b, t, self.n_head, self.head_dim).transpose(1, 2)  # (B, H, T, D)
        k = self.k_proj(x).view(b, t, self.n_kv_head, self.head_dim).transpose(1, 2)  # (B, H_kv, T, D)
        v = self.v_proj(x).view(b, t, self.n_kv_head, self.head_dim).transpose(1, 2)
        q, k = apply_rope(q, cos, sin), apply_rope(k, cos, sin)
        past = 0
        if cache is not None:
            past = cache.length(layer)
            k, v = cache.update(layer, k, v)
        kwargs: dict[str, Any] = {"dropout_p": self.dropout if self.training else 0.0,
                                  "enable_gqa": self.n_kv_head != self.n_head}
        if past == 0:
            y = F.scaled_dot_product_attention(q, k, v, is_causal=t > 1, **kwargs)
        elif t == 1:  # one new query may look at every cached key
            y = F.scaled_dot_product_attention(q, k, v, **kwargs)
        else:  # chunked prefill on top of a cache: query i sits at absolute position past + i
            mask = torch.ones(t, k.shape[2], dtype=torch.bool, device=x.device).tril(diagonal=past)
            y = F.scaled_dot_product_attention(q, k, v, attn_mask=mask, **kwargs)
        return self.o_proj(y.transpose(1, 2).reshape(b, t, c))


class SwiGLU(nn.Module):
    """``W_down( SiLU(W_gate x) ⊙ W_up x )``."""

    def __init__(self, cfg: GPTConfig) -> None:
        super().__init__()
        self.w_gate = nn.Linear(cfg.d_model, cfg.d_ff, bias=cfg.bias)
        self.w_up = nn.Linear(cfg.d_model, cfg.d_ff, bias=cfg.bias)
        self.w_down = nn.Linear(cfg.d_ff, cfg.d_model, bias=cfg.bias)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.w_down(F.silu(self.w_gate(x)) * self.w_up(x))


class Block(nn.Module):
    """Pre-norm transformer block: ``x + Attn(RMSNorm(x))`` then ``x + MLP(RMSNorm(x))``."""

    def __init__(self, cfg: GPTConfig) -> None:
        super().__init__()
        self.norm1 = nn.RMSNorm(cfg.d_model, eps=cfg.norm_eps)
        self.attn = CausalSelfAttention(cfg)
        self.norm2 = nn.RMSNorm(cfg.d_model, eps=cfg.norm_eps)
        self.mlp = SwiGLU(cfg)
        self.drop = nn.Dropout(cfg.dropout)

    def forward(self, x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor,
                cache: KVCache | None = None, layer: int = 0) -> torch.Tensor:
        x = x + self.drop(self.attn(self.norm1(x), cos, sin, cache, layer))
        return x + self.drop(self.mlp(self.norm2(x)))


# --- the model ----------------------------------------------------------------------------------------------
class TinyGPT(nn.Module):
    """Decoder-only language model. ``forward(idx, targets)`` returns ``(logits, loss)``.

    ``seed`` makes the initialization reproducible without touching the global RNG. Weights start from
    ``N(0, 0.02)``; the two residual output projections of each block (``o_proj``, ``w_down``) use
    ``0.02 / sqrt(2 · n_layer)`` so the residual stream does not grow with depth (GPT-2's recipe).
    """

    def __init__(self, config: GPTConfig, *, seed: int | None = None) -> None:
        super().__init__()
        self.config = config
        if seed is None:
            self._build()
        else:  # module constructors draw default inits from the global RNG too: fork it for the whole build
            with torch.random.fork_rng(devices=[]):
                torch.manual_seed(seed)
                self._build()

    def _build(self) -> None:
        config = self.config
        self.tok_emb = nn.Embedding(config.vocab_size, config.d_model)
        self.drop = nn.Dropout(config.dropout)
        self.blocks = nn.ModuleList(Block(config) for _ in range(config.n_layer))
        self.norm_f = nn.RMSNorm(config.d_model, eps=config.norm_eps)
        self.lm_head = nn.Linear(config.d_model, config.vocab_size, bias=False)
        if config.tie_embeddings:
            self.lm_head.weight = self.tok_emb.weight
        cos, sin = rope_frequencies(config.head_dim, config.context_length, config.rope_theta)
        self.register_buffer("rope_cos", cos, persistent=False)
        self.register_buffer("rope_sin", sin, persistent=False)
        self._init_weights()

    def _init_weights(self) -> None:
        residual_std = 0.02 / math.sqrt(2 * self.config.n_layer)
        for name, module in self.named_modules():
            if isinstance(module, nn.Linear):
                std = residual_std if name.endswith(("o_proj", "w_down")) else 0.02
                nn.init.normal_(module.weight, mean=0.0, std=std)
                if module.bias is not None:
                    nn.init.zeros_(module.bias)
            elif isinstance(module, nn.Embedding):
                nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def num_params(self, *, non_embedding: bool = False) -> int:
        """Counted parameters (shared tensors once); ``non_embedding`` drops the embedding/head matrices."""
        total = sum(p.numel() for p in self.parameters())
        if non_embedding:
            total -= self.tok_emb.weight.numel()
            if not self.config.tie_embeddings:
                total -= self.lm_head.weight.numel()
        return total

    def forward(self, idx: torch.Tensor, targets: torch.Tensor | None = None, *,
                cache: KVCache | None = None) -> tuple[torch.Tensor, torch.Tensor | None]:
        _, t = idx.shape
        past = cache.length() if cache is not None else 0
        if past + t > self.config.context_length:
            raise ValueError(f"{past + t} positions exceed context_length={self.config.context_length}")
        x = self.drop(self.tok_emb(idx))
        cos, sin = self.rope_cos[past:past + t], self.rope_sin[past:past + t]
        for layer, block in enumerate(self.blocks):
            x = block(x, cos, sin, cache, layer)
        logits = self.lm_head(self.norm_f(x))
        loss = None
        if targets is not None:
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)).float(), targets.reshape(-1),
                                   ignore_index=IGNORE_INDEX)
        return logits, loss

    @torch.no_grad()
    def generate(self, idx: torch.Tensor, max_new_tokens: int, *, temperature: float = 1.0,
                 top_k: int | None = None, top_p: float | None = None, eos_id: int | None = None,
                 use_cache: bool = True, generator: torch.Generator | None = None) -> torch.Tensor:
        """Append ``max_new_tokens`` sampled tokens to ``idx`` (``(B, T)``) and return the whole sequence.

        ``temperature=0`` is greedy decoding. With ``use_cache`` the prompt is processed once (prefill)
        and each new token costs one position (decode); once the window is full the model slides it and
        re-prefills, so cached and uncached generation return identical tokens.
        """
        was_training = self.training
        self.eval()
        ctx = self.config.context_length
        cache = KVCache(self.config.n_layer) if use_cache else None
        step_input = idx[:, -ctx:]
        for _ in range(max_new_tokens):
            if cache is None:
                logits, _ = self(idx[:, -ctx:])
            else:
                if cache.length() + step_input.shape[1] > ctx:  # window full: slide and re-prefill
                    cache = KVCache(self.config.n_layer)
                    step_input = idx[:, -ctx:]
                logits, _ = self(step_input, cache=cache)
            next_id = sample_next_token(logits[:, -1, :], temperature=temperature, top_k=top_k, top_p=top_p,
                                        generator=generator)
            idx = torch.cat([idx, next_id], dim=1)
            step_input = next_id
            if eos_id is not None and bool((next_id == eos_id).all()):
                break
        self.train(was_training)
        return idx


def sample_next_token(logits: torch.Tensor, *, temperature: float = 1.0, top_k: int | None = None,
                      top_p: float | None = None, generator: torch.Generator | None = None) -> torch.Tensor:
    """Sample one token id per row from ``logits`` (``(B, V)``) → ``(B, 1)``.

    ``temperature`` rescales the logits (0 = argmax), ``top_k`` keeps the k most likely tokens and
    ``top_p`` keeps the smallest set whose probability reaches ``p`` (nucleus sampling).
    """
    logits = logits.float()
    if temperature <= 0:
        return logits.argmax(dim=-1, keepdim=True)
    logits = logits / temperature
    if top_k is not None and top_k < logits.size(-1):
        kth = torch.topk(logits, top_k, dim=-1).values[:, -1:]
        logits = logits.masked_fill(logits < kth, float("-inf"))
    if top_p is not None and top_p < 1.0:
        sorted_logits, order = torch.sort(logits, dim=-1, descending=True)
        probs = sorted_logits.softmax(dim=-1)
        drop = probs.cumsum(dim=-1) - probs > top_p  # tokens fully beyond the nucleus (the top token never drops)
        logits = logits.masked_fill(drop.scatter(-1, order, drop), float("-inf"))
    return torch.multinomial(logits.softmax(dim=-1), num_samples=1, generator=generator)


# --- character tokenizer ------------------------------------------------------------------------------------
class CharTokenizer:
    """One token per character (Folder 07 replaces it with BPE). ``encode`` → ids, ``decode`` → text."""

    def __init__(self, chars: Iterable[str]) -> None:
        self.chars: list[str] = sorted(set(chars))
        if any(len(ch) != 1 for ch in self.chars):
            raise ValueError("CharTokenizer expects single characters")
        self.stoi = {ch: i for i, ch in enumerate(self.chars)}

    @classmethod
    def from_text(cls, text: str) -> CharTokenizer:
        return cls(text)

    @property
    def vocab_size(self) -> int:
        return len(self.chars)

    def encode(self, text: str) -> list[int]:
        try:
            return [self.stoi[ch] for ch in text]
        except KeyError as err:
            raise KeyError(f"character {err.args[0]!r} is not in the vocabulary ({self.vocab_size} chars)") from None

    def decode(self, ids: Iterable[int]) -> str:
        return "".join(self.chars[int(i)] for i in ids)

    def to_dict(self) -> dict[str, Any]:
        return {"type": "char", "chars": self.chars}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CharTokenizer:
        return cls(data["chars"])


# --- persistence (safetensors: tensors only, no pickle) ------------------------------------------------------
def save_model(model: TinyGPT, path: str | Path, *, tokenizer: CharTokenizer | None = None,
               extra: dict[str, Any] | None = None) -> Path:
    """Save weights with ``safetensors`` (tied weights stored once) and the config/tokenizer as metadata."""
    from safetensors.torch import save_model as _save_model

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {"format": "learnkit.models.TinyGPT", "config": json.dumps(model.config.to_dict())}
    if tokenizer is not None:
        metadata["tokenizer"] = json.dumps(tokenizer.to_dict())
    if extra:
        metadata["extra"] = json.dumps(extra)
    _save_model(model, str(path), metadata=metadata)
    return path


def load_model(path: str | Path, *, device: str = "cpu") -> tuple[TinyGPT, CharTokenizer | None, dict[str, Any]]:
    """Rebuild a model saved by :func:`save_model`; returns ``(model, tokenizer_or_None, extra)``."""
    from safetensors import safe_open
    from safetensors.torch import load_model as _load_model

    with safe_open(str(path), framework="pt") as f:
        metadata = f.metadata() or {}
    if metadata.get("format") != "learnkit.models.TinyGPT":
        raise ValueError(f"{path} was not written by learnkit.models.save_model")
    model = TinyGPT(GPTConfig.from_dict(json.loads(metadata["config"])))
    _load_model(model, str(path), strict=True, device=device)
    tokenizer = CharTokenizer.from_dict(json.loads(metadata["tokenizer"])) if "tokenizer" in metadata else None
    return model.to(device), tokenizer, json.loads(metadata.get("extra", "{}"))


# --- data and training ----------------------------------------------------------------------------------------
def get_batch(data: torch.Tensor, batch_size: int, context_length: int, *,
              generator: torch.Generator | None = None) -> tuple[torch.Tensor, torch.Tensor]:
    """Random windows from a 1-D token tensor: inputs ``x`` and next-token targets ``y`` (both ``(B, T)``)."""
    if len(data) <= context_length:
        raise ValueError(f"need more than context_length={context_length} tokens, got {len(data)}")
    starts = torch.randint(len(data) - context_length, (batch_size,), generator=generator)
    x = torch.stack([data[i:i + context_length] for i in starts.tolist()])
    y = torch.stack([data[i + 1:i + 1 + context_length] for i in starts.tolist()])
    return x, y


@torch.no_grad()
def estimate_loss(model: TinyGPT, data: torch.Tensor, *, batch_size: int = 32, iters: int = 20,
                  context_length: int | None = None, seed: int = 0) -> float:
    """Mean next-token loss (nats/token) over ``iters`` random batches drawn with a fixed seed."""
    was_training = model.training
    model.eval()
    ctx = context_length or model.config.context_length
    gen = torch.Generator().manual_seed(seed)
    losses = [model(*get_batch(data, batch_size, ctx, generator=gen))[1].item() for _ in range(iters)]
    model.train(was_training)
    return float(sum(losses) / len(losses))


def train_lm(model: TinyGPT, train_data: torch.Tensor, *, steps: int, batch_size: int = 32, lr: float = 3e-3,
             weight_decay: float = 0.1, betas: tuple[float, float] = (0.9, 0.95), warmup_steps: int | None = None,
             min_lr_ratio: float = 0.1, grad_clip: float | None = 1.0, val_data: torch.Tensor | None = None,
             eval_every: int | None = None, eval_iters: int = 10, seed: int = 0, log_every: int = 0) -> dict[str, Any]:
    """A compact, reproducible pre-training loop: AdamW, linear warmup + cosine decay, gradient clipping.

    Batches come from a ``torch.Generator`` seeded with ``seed``, so two calls on identically initialized
    models give identical loss curves (dropout, if enabled, uses the global RNG: seed it too). Weight decay
    applies to matrices only (not to norms or biases). Returns a history dict with ``train_loss`` per step,
    ``val_step``/``val_loss`` (when ``val_data`` is given), ``lr``, ``seconds`` and ``tokens``.
    """
    warmup = max(1, steps // 10) if warmup_steps is None else warmup_steps
    decay = [p for p in model.parameters() if p.requires_grad and p.dim() >= 2]
    no_decay = [p for p in model.parameters() if p.requires_grad and p.dim() < 2]
    optimizer = torch.optim.AdamW([{"params": decay, "weight_decay": weight_decay},
                                   {"params": no_decay, "weight_decay": 0.0}], lr=lr, betas=betas)

    def lr_factor(step: int) -> float:
        if step < warmup:
            return (step + 1) / warmup
        progress = min(1.0, (step - warmup) / max(1, steps - warmup))
        return min_lr_ratio + (1 - min_lr_ratio) * 0.5 * (1 + math.cos(math.pi * progress))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    gen = torch.Generator().manual_seed(seed)
    ctx = model.config.context_length
    every = eval_every or max(1, steps // 10)
    history: dict[str, Any] = {"step": [], "train_loss": [], "lr": [], "val_step": [], "val_loss": []}
    model.train()
    start = time.perf_counter()
    for step in range(steps):
        x, y = get_batch(train_data, batch_size, ctx, generator=gen)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        if grad_clip is not None:
            torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
        history["lr"].append(optimizer.param_groups[0]["lr"])
        optimizer.step()
        scheduler.step()
        history["step"].append(step)
        history["train_loss"].append(loss.item())
        last = step == steps - 1
        if val_data is not None and ((step + 1) % every == 0 or last):
            history["val_step"].append(step)
            history["val_loss"].append(estimate_loss(model, val_data, batch_size=batch_size, iters=eval_iters))
        if log_every and ((step + 1) % log_every == 0 or last):
            val = f" · val {history['val_loss'][-1]:.3f}" if history["val_loss"] else ""
            print(f"step {step + 1:>5}/{steps} · train {loss.item():.3f}{val}", flush=True)
    history["seconds"] = time.perf_counter() - start
    history["tokens"] = steps * batch_size * ctx
    return history
