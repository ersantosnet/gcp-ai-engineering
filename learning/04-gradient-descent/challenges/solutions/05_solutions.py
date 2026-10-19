"""Solutions to the two challenges of Folder 04 · Notebook 05 (learning-rate schedules, batch size and stability).

Run from `learning/`:

    uv run python 04-gradient-descent/challenges/solutions/05_solutions.py

Challenge 1 — OneCycleLR from scratch: cosine LR ramp up then down with β₁ cycling the opposite way; exact parity with
`torch.optim.lr_scheduler.OneCycleLR` (LR and β₁ traces), then one CharMLP run against warmup + cosine.
Challenge 2 — online spike detector with automatic rollback to the last confirmed in-memory checkpoint and skipping of
the offending batch, against an unprotected run and a clipped run on a stream with 512× outlier batches.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import io
import math

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

CONTEXT, D_EMB, D_HIDDEN = 8, 16, 128
BATCH, PEAK_LR, EVENT_FACTOR = 64, 1e-2, 512.0


class CharMLP(nn.Module):
    """Tiny character-level language model: the last 8 characters → logits for the next one (as in notebook 05)."""

    def __init__(self, vocab_size: int, context: int = CONTEXT, d_emb: int = D_EMB, d_hidden: int = D_HIDDEN):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d_emb)
        self.fc1 = nn.Linear(context * d_emb, d_hidden)
        self.ln = nn.LayerNorm(d_hidden)
        self.fc2 = nn.Linear(d_hidden, d_hidden)
        self.head = nn.Linear(d_hidden, vocab_size)

    def forward(self, idx: torch.Tensor) -> torch.Tensor:  # idx: (B, context) int64
        h = torch.relu(self.ln(self.fc1(self.emb(idx).flatten(1))))
        h = h + torch.relu(self.fc2(h))
        return self.head(h)


def load_data() -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, int]:
    """Tiny Shakespeare → (train ids, all validation contexts, their targets, vocabulary size)."""
    text = learnkit.data.load_tiny_shakespeare()
    chars = sorted(set(text))
    stoi = {ch: i for i, ch in enumerate(chars)}
    data = torch.tensor([stoi[ch] for ch in text], dtype=torch.long)
    n_train = int(0.9 * len(data))
    train, val = data[:n_train], data[n_train:]
    starts = torch.arange(len(val) - CONTEXT)
    return train, val[starts[:, None] + torch.arange(CONTEXT)], val[starts + CONTEXT], len(chars)


TRAIN, XV, YV, VOCAB = load_data()


def batch_for_step(step: int, seed: int = 42) -> tuple[torch.Tensor, torch.Tensor]:
    """The batch of a given step, reproducible on its own (so a rolled-back run can replay or skip it)."""
    gen = torch.Generator().manual_seed(seed * 100_003 + step)
    ix = torch.randint(0, len(TRAIN) - CONTEXT, (BATCH,), generator=gen)
    return TRAIN[ix[:, None] + torch.arange(CONTEXT)], TRAIN[ix + CONTEXT]


def make_adamw(model: nn.Module, lr: float = PEAK_LR) -> torch.optim.AdamW:
    decay = [p for p in model.parameters() if p.ndim >= 2]
    no_decay = [p for p in model.parameters() if p.ndim < 2]
    groups = [{"params": decay, "weight_decay": 0.1}, {"params": no_decay, "weight_decay": 0.0}]
    return torch.optim.AdamW(groups, lr=lr, betas=(0.9, 0.95), eps=1e-8)


@torch.no_grad()
def val_loss(model: nn.Module) -> float:
    return F.cross_entropy(model(XV), YV).item()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1 — OneCycleLR from scratch
# ---------------------------------------------------------------------------------------------------------------------
def cos_anneal(start: float, end: float, pct: float) -> float:
    """Cosine interpolation from `start` (pct = 0) to `end` (pct = 1)."""
    return end + (start - end) / 2.0 * (math.cos(math.pi * pct) + 1)


def one_cycle(t: int, total: int, max_lr: float, pct_start: float = 0.3, div_factor: float = 25.0,
              final_div_factor: float = 1e4, base_momentum: float = 0.85, max_momentum: float = 0.95) -> tuple[float, float]:
    """(LR, momentum/β₁) at step t of Smith's 1cycle policy, two-phase version (PyTorch's default)."""
    initial_lr = max_lr / div_factor
    min_lr = initial_lr / final_div_factor
    peak_step = pct_start * total - 1  # PyTorch: float(pct_start * total_steps) - 1
    if t <= peak_step:
        pct = t / peak_step
        return cos_anneal(initial_lr, max_lr, pct), cos_anneal(max_momentum, base_momentum, pct)
    pct = (t - peak_step) / (total - 1 - peak_step)
    return cos_anneal(max_lr, min_lr, pct), cos_anneal(base_momentum, max_momentum, pct)


def torch_one_cycle_trace(total: int, max_lr: float) -> tuple[np.ndarray, np.ndarray]:
    """get_last_lr() and β₁ before every step of torch's OneCycleLR on an AdamW optimizer."""
    opt = torch.optim.AdamW([nn.Parameter(torch.zeros(1))], lr=max_lr)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=max_lr, total_steps=total)
    lrs, betas = [], []
    for _ in range(total):
        lrs.append(sched.get_last_lr()[0])
        betas.append(opt.param_groups[0]["betas"][0])
        opt.step()
        sched.step()
    return np.array(lrs), np.array(betas)


def train(schedule, steps: int, seed: int = 42) -> float:
    """CharMLP with LR and β₁ set by `schedule(t) -> (lr, beta1)`; clipping at 1.0; returns the final validation loss."""
    torch.manual_seed(seed)
    model = CharMLP(VOCAB)
    opt = make_adamw(model)
    for t in range(steps):
        lr, beta1 = schedule(t)
        for group in opt.param_groups:
            group["lr"], group["betas"] = lr, (beta1, group["betas"][1])
        x, y = batch_for_step(t, seed)
        loss = F.cross_entropy(model(x), y)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
    return val_loss(model)


def challenge_1() -> None:
    total, max_lr = 1_500, PEAK_LR
    ours = np.array([one_cycle(t, total, max_lr) for t in range(total)])
    lrs, betas = torch_one_cycle_trace(total, max_lr)
    learnkit.assert_close(ours[:, 0], lrs, rtol=1e-9, atol=1e-15, name="1cycle LR trace vs OneCycleLR.get_last_lr()")
    learnkit.assert_close(ours[:, 1], betas, rtol=1e-9, atol=1e-15, name="1cycle β₁ trace vs OneCycleLR (cycle_momentum)")
    peak = int(np.argmax(ours[:, 0]))
    print(f"1cycle: LR {ours[0, 0]:.1e} → {ours[peak, 0]:.1e} at step {peak} → {ours[-1, 0]:.1e}; "
          f"β₁ {ours[0, 1]:.2f} → {ours[peak, 1]:.2f} → {ours[-1, 1]:.2f}")
    learnkit.check(peak == 449 and math.isclose(ours[-1, 0], max_lr / 25 / 1e4), "peak at step 0.3·1500 − 1 = 449, ends at max_lr/2.5e5")

    warmup = total // 20

    def warmup_cosine(t: int) -> tuple[float, float]:
        if t < warmup:
            return PEAK_LR * (0.01 + 0.99 * t / warmup), 0.9
        return PEAK_LR * 0.5 * (1 + math.cos(math.pi * (t - warmup) / (total - warmup))), 0.9

    loss_1cycle = train(lambda t: one_cycle(t, total, max_lr), total)
    loss_cosine = train(warmup_cosine, total)
    print(f"CharMLP, {total} steps, peak {max_lr:g}: 1cycle {loss_1cycle:.4f} vs warmup + cosine {loss_cosine:.4f} nats/char")
    learnkit.check(abs(loss_1cycle - loss_cosine) < 0.1, "1cycle and warmup + cosine land within 0.1 nats/char of each other")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2 — spike detector with automatic rollback
# ---------------------------------------------------------------------------------------------------------------------
STEPS, EVENTS = 900, frozenset(range(150, 900, 150))  # outlier batches: loss × 512 at these steps
WINDOW, FACTOR, CKPT_EVERY = 50, 1.3, 25


def snapshot(model: nn.Module, opt: torch.optim.Optimizer) -> bytes:
    buf = io.BytesIO()
    torch.save({"model": model.state_dict(), "opt": opt.state_dict()}, buf)
    return buf.getvalue()


def load_snapshot(blob: bytes, model: nn.Module, opt: torch.optim.Optimizer) -> None:
    state = torch.load(io.BytesIO(blob), weights_only=True)
    model.load_state_dict(state["model"])
    opt.load_state_dict(state["opt"])


def count_spikes(losses: list[float]) -> int:
    """Steps (outlier steps excluded) whose loss exceeds 1.3 × the median of the previous 50 — notebook 05's metric."""
    return sum(1 for t in range(WINDOW, len(losses)) if t not in EVENTS and losses[t] > FACTOR * np.median(losses[t - WINDOW:t]))


def lr_at(t: int) -> float:
    return PEAK_LR * (0.01 + 0.99 * min(t, 50) / 50)  # 50 warmup steps, then constant (notebook 05, Break-it 2)


def one_step(model, opt, t: int, clip: float, skip: bool) -> tuple[float, float]:
    """Forward/backward/step for step t; returns (loss, pre-clip gradient norm). A skipped batch makes no update."""
    for group in opt.param_groups:
        group["lr"] = lr_at(t)
    x, y = batch_for_step(t)
    loss = F.cross_entropy(model(x), y)
    opt.zero_grad(set_to_none=True)
    (loss * (EVENT_FACTOR if t in EVENTS else 1.0)).backward()
    gnorm = float(torch.nn.utils.clip_grad_norm_(model.parameters(), clip))
    if not skip:
        opt.step()
    return loss.item(), gnorm


def train_plain(clip: float) -> tuple[list[float], float]:
    torch.manual_seed(42)
    model = CharMLP(VOCAB)
    opt = make_adamw(model)
    losses = [one_step(model, opt, t, clip, skip=False)[0] for t in range(STEPS)]
    return losses, val_loss(model)


def train_with_rollback(max_rollbacks: int = 50) -> tuple[list[float], float, list[tuple[int, int, int]], int]:
    """No clipping; on a loss spike, roll back to the last *confirmed* checkpoint and skip the max-grad-norm batch."""
    torch.manual_seed(42)
    model = CharMLP(VOCAB)
    opt = make_adamw(model)
    losses, gnorms, skip, events = [], [], set(), []
    good, pending, t, work = (0, snapshot(model, opt)), None, 0, 0
    while t < STEPS:
        if t % CKPT_EVERY == 0:
            if pending is not None and t - pending[0] >= CKPT_EVERY:
                good = pending  # survived CKPT_EVERY more steps without a spike: promote it
            pending = (t, snapshot(model, opt))
        loss, gnorm = one_step(model, opt, t, clip=math.inf, skip=t in skip)
        work += 1
        if len(losses) >= WINDOW and len(events) < max_rollbacks and loss > FACTOR * np.median(losses[-WINDOW:]):
            back_to = good[0]
            culprit = back_to + int(np.argmax(gnorms[back_to:t]))  # the batch with the largest gradient norm
            skip.add(culprit)
            events.append((t, back_to, culprit))
            load_snapshot(good[1], model, opt)
            del losses[back_to:], gnorms[back_to:]
            t, pending = back_to, None
            continue
        losses.append(loss)
        gnorms.append(0.0 if t in skip else gnorm)  # a skipped batch can never be blamed twice
        t += 1
    return losses, val_loss(model), events, work


def challenge_2() -> None:
    plain, plain_val = train_plain(clip=math.inf)
    clipped, clipped_val = train_plain(clip=1.0)
    guarded, guarded_val, events, work = train_with_rollback()
    for name, losses, val in (("no protection", plain, plain_val), ("clip at 1.0", clipped, clipped_val),
                              ("spike detector + rollback", guarded, guarded_val)):
        print(f"{name:>26}: {count_spikes(losses):3d} spikes · final training loss {np.mean(losses[-50:]):.3f} · validation {val:.4f}")
    for detected, back_to, culprit in events:
        print(f"  spike detected at step {detected}: rolled back to step {back_to}, skipping batch {culprit}")
    print(f"rollback cost: {work} forward/backward passes for {STEPS} accepted steps (+{work / STEPS - 1:.1%})")
    culprits = {c for _, _, c in events}
    learnkit.check(culprits <= EVENTS and len(culprits) >= len(EVENTS) // 2,
                   f"the detector blamed {len(culprits)} batches, all of them injected outliers")
    learnkit.check(count_spikes(guarded) * 3 < count_spikes(plain), "rollback removes most loss spikes of the unprotected run")
    learnkit.check(guarded_val < plain_val - 0.05, f"rollback validation {guarded_val:.4f} beats unprotected {plain_val:.4f}")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ Notebook 05 challenge solutions passed")
