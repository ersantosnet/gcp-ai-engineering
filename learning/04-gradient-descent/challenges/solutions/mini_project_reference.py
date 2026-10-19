"""Reference solution of the Folder 04 mini-project — "Optimizer bake-off".

Run from `learning/`:

    uv run --group deep-learning python 04-gradient-descent/challenges/solutions/mini_project_reference.py

The brief (see `challenges/README.md`): train the same tiny model with 4 optimizers × 3 schedules × 3 seeds, report
mean ± 95% CI of the final held-out loss and of the wall-clock time, and recommend a default with evidence.
This reference solution:

1. rebuilds notebook 05's `CharMLP` on Tiny Shakespeare: the first 90% of the text trains, and the last 10% is cut
   into a VALIDATION half (used only to pick learning rates) and a TEST half (used only for the report);
2. rebuilds `torch.optim.Muon` from scratch and proves it bit-identical when its Newton–Schulz runs in bfloat16 like
   the library's, then runs the bake-off with Newton–Schulz in float32 (≈ 7× faster on our CPU, where bfloat16
   matrix products are slow) and measures what that changes: bfloat16 rounding noise in the null space of a low-rank
   mini-batch gradient, amplified by Newton–Schulz;
3. gives every contender a fair shot: ONE peak learning rate per (optimizer, schedule) pair, picked on a 4-point log
   grid with a tuning seed that never appears in the report;
4. trains the 4 × 3 × 3 = 36 report runs — SGD + Nesterov, Adam, AdamW, Muon (+ AdamW for the rest) × constant,
   warmup + cosine, WSD × seeds 42, 43, 44 — where one seed means one initialization and one batch order for all;
5. reports the mean ± 95% Student-t CI of the test loss (nats/char) and of the training time per run, shows why a
   percentile bootstrap over 3 seeds is too narrow, and compares the winner with every other cell by PAIRED
   (same-seed) differences;
6. reruns the winner and asserts a bit-identical learning curve, draws the figure, and prints a decision memo.

The figure is written to `learning/.cache/artifacts/04/` (git-ignored). FAST_MODE=1 (default) trains 800 steps per
run (≈ 4–5 min in total); FAST_MODE=0 trains 3,000 steps per run. Timings depend on the machine; 2 CPU threads.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import math
import textwrap
import time

import matplotlib
import numpy as np
import pandas as pd
import torch
from scipy import stats
from torch import nn

matplotlib.use("Agg")  # headless (repo rule 04): select the backend before pyplot is imported
import matplotlib.pyplot as plt  # noqa: E402

FAST_MODE = learnkit.FAST_MODE
STEPS = 800 if FAST_MODE else 3_000  # optimizer steps per run
BATCH = 64  # windows per step
WARMUP = STEPS // 20  # 5% linear warmup for the two decayed schedules
WSD_DECAY = 0.2  # WSD: the last 20% of the steps decay linearly to 0
CLIP = 1.0  # gradient clipping at 1.0 for every run (notebook 05)
EVAL_EVERY = 100  # learning-curve resolution, on a fixed validation subset
TUNE_SEED, SEEDS = 0, (42, 43, 44)  # the tuning seed is never part of the report
OPTIMIZERS = ("SGD + Nesterov", "Adam", "AdamW", "Muon + AdamW")
SCHEDULES = ("constant", "warmup + cosine", "WSD")
LR_GRIDS = {  # 4-point log grids, ×3 apart, placed so that the best value is inside (checked below)
    "SGD + Nesterov": (0.03, 0.1, 0.3, 1.0),
    "Adam": (3e-3, 1e-2, 3e-2, 1e-1),
    "AdamW": (3e-3, 1e-2, 3e-2, 1e-1),
    "Muon + AdamW": (1e-3, 3e-3, 1e-2, 3e-2),
}
CONTEXT, D_EMB, D_HIDDEN = 8, 16, 128


class CharMLP(nn.Module):
    """Tiny character-level language model: the last 8 characters → logits for the next one (notebook 05)."""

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


def newton_schulz(g: torch.Tensor, dtype: torch.dtype, steps: int = 5, eps: float = 1e-7) -> torch.Tensor:
    """torch.optim.Muon's quintic Newton–Schulz, same op order, in `dtype`: ≈ U·Vᵀ of g = U·S·Vᵀ."""
    a, b, c = 3.4445, -4.7750, 2.0315  # torch.optim.Muon's default coefficients
    tall = g.size(0) > g.size(1)
    x = g.to(dtype).T if tall else g.to(dtype)
    x = x / x.norm().clamp(min=eps)
    for _ in range(steps):
        gram = x @ x.T
        x = torch.addmm(x, torch.addmm(gram, gram, gram, beta=b, alpha=c), x, beta=a)
    return (x.T if tall else x).to(g.dtype)


class CpuMuon(torch.optim.Optimizer):
    """torch.optim.Muon (PyTorch 2.14) from scratch, with the Newton–Schulz precision as a parameter.

    EMA momentum and Nesterov via lerp, Newton–Schulz on the update, learning rate × 0.2·sqrt(max(rows, cols))
    ("match_rms_adamw"), decoupled weight decay. ns_dtype=torch.bfloat16 reproduces the library bit for bit.
    """

    def __init__(self, params, lr: float, weight_decay: float = 0.1, momentum: float = 0.95,
                 ns_dtype: torch.dtype = torch.float32):
        super().__init__(params, {"lr": lr, "weight_decay": weight_decay, "momentum": momentum})
        self.ns_dtype = ns_dtype

    @torch.no_grad()
    def step(self) -> None:
        for group in self.param_groups:
            for p in (p for p in group["params"] if p.grad is not None):
                buf = self.state[p].setdefault("momentum_buffer", torch.zeros_like(p))
                buf.lerp_(p.grad, 1 - group["momentum"])
                update = newton_schulz(p.grad.lerp(buf, group["momentum"]), self.ns_dtype)  # Nesterov, then NS
                p.mul_(1 - group["lr"] * group["weight_decay"])
                p.add_(update, alpha=-group["lr"] * 0.2 * math.sqrt(max(p.shape)))


def all_windows(data: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Every window of CONTEXT characters in `data` and the character that follows it."""
    windows = data[torch.arange(len(data) - CONTEXT)[:, None] + torch.arange(CONTEXT + 1)]
    return windows[:, :CONTEXT], windows[:, CONTEXT]


def lr_factor(schedule: str, step: int) -> float:
    """Multiplier of the peak learning rate at `step` (0-based): constant, warmup + cosine to 0, or WSD."""
    if schedule == "constant":
        return 1.0
    if step < WARMUP:
        return (step + 1) / WARMUP
    if schedule == "warmup + cosine":
        return 0.5 * (1.0 + math.cos(math.pi * (step - WARMUP) / (STEPS - WARMUP)))
    decay_start = int((1 - WSD_DECAY) * STEPS)  # WSD: stable at the peak, then a short linear decay to 0
    return 1.0 if step < decay_start else (STEPS - step) / (STEPS - decay_start)


def make_optimizers(name: str, model: CharMLP, lr: float, muon: str = "float32") -> list[torch.optim.Optimizer]:
    """The four contenders. Decoupled weight decay 0.1 on matrices only — never on biases or LayerNorm."""
    if name == "SGD + Nesterov":
        return [torch.optim.SGD(model.parameters(), lr=lr, momentum=0.9, nesterov=True)]
    if name == "Adam":
        return [torch.optim.Adam(model.parameters(), lr=lr, betas=(0.9, 0.95))]
    hidden = [model.fc1.weight, model.fc2.weight] if name == "Muon + AdamW" else []
    matrices = [p for p in model.parameters() if p.ndim >= 2 and all(p is not h for h in hidden)]
    vectors = [p for p in model.parameters() if p.ndim < 2]
    adamw = torch.optim.AdamW([{"params": matrices, "weight_decay": 0.1}, {"params": vectors, "weight_decay": 0.0}],
                              lr=lr, betas=(0.9, 0.95))
    if not hidden:
        return [adamw]
    if muon == "torch":  # the library version, with the same learning-rate convention
        return [torch.optim.Muon(hidden, lr=lr, weight_decay=0.1, adjust_lr_fn="match_rms_adamw"), adamw]
    return [CpuMuon(hidden, lr=lr, weight_decay=0.1, ns_dtype=getattr(torch, muon)), adamw]


class Bakeoff:
    """Data, fixed evaluation sets and one `train()` method shared by every run."""

    def __init__(self) -> None:
        text = learnkit.data.load_tiny_shakespeare()
        self.vocab = sorted(set(text))
        stoi = {ch: i for i, ch in enumerate(self.vocab)}
        data = torch.tensor([stoi[ch] for ch in text], dtype=torch.long)
        split = int(0.9 * len(data))  # notebook 05's split: first 90% train, last 10% held out, by position
        self.train_data, held_out = data[:split], data[split:]
        half = len(held_out) // 2
        self.x_val, self.y_val = all_windows(held_out[:half])  # picks learning rates
        self.x_test, self.y_test = all_windows(held_out[half:])  # reports results
        curve_rows = torch.randperm(len(self.y_val), generator=torch.Generator().manual_seed(0))[:4096]
        self.x_curve, self.y_curve = self.x_val[curve_rows], self.y_val[curve_rows]
        counts = torch.bincount(self.train_data, minlength=len(self.vocab)).double() + 1  # add-one unigram model
        self.unigram_test = float(-torch.log(counts / counts.sum())[self.y_test].mean())

    @torch.no_grad()
    def loss(self, model: nn.Module, x: torch.Tensor, y: torch.Tensor) -> float:
        return nn.functional.cross_entropy(model(x), y).item()

    def train(self, optimizer: str, schedule: str, lr: float, seed: int, steps: int = STEPS,
              muon: str = "float32") -> dict:
        """One run: seeded init and batch order, clipping at 1.0; returns losses, time and the learning curve."""
        torch.manual_seed(seed)
        model = CharMLP(len(self.vocab))
        opts = make_optimizers(optimizer, model, lr, muon)
        gen = torch.Generator().manual_seed(seed)
        curve, seconds = [], 0.0
        for step in range(steps):
            tick = time.perf_counter()
            for opt in opts:
                for group in opt.param_groups:
                    group["lr"] = lr * lr_factor(schedule, step)
            starts = torch.randint(0, len(self.train_data) - CONTEXT - 1, (BATCH,), generator=gen)
            windows = self.train_data[starts[:, None] + torch.arange(CONTEXT + 1)]
            loss = nn.functional.cross_entropy(model(windows[:, :CONTEXT]), windows[:, CONTEXT])
            if not torch.isfinite(loss):  # diverged: no point in training on
                return {"val": math.inf, "test": math.inf, "seconds": math.nan, "curve": curve, "diverged": True,
                        "model": model}
            for opt in opts:
                opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), CLIP)
            for opt in opts:
                opt.step()
            seconds += time.perf_counter() - tick
            if (step + 1) % EVAL_EVERY == 0:
                curve.append(self.loss(model, self.x_curve, self.y_curve))
        return {"val": self.loss(model, self.x_val, self.y_val), "test": self.loss(model, self.x_test, self.y_test),
                "seconds": seconds, "curve": curve, "diverged": False, "model": model}


def t_interval(values: np.ndarray, confidence: float = 0.95) -> tuple[float, float, float]:
    """Mean and Student-t confidence interval: the honest interval for a handful of seeds."""
    values = np.asarray(values, dtype=float)
    half = stats.t.ppf(0.5 + confidence / 2, len(values) - 1) * values.std(ddof=1) / math.sqrt(len(values))
    return float(values.mean()), float(values.mean() - half), float(values.mean() + half)


def check_muon(bake: Bakeoff, steps: int = 50) -> dict:
    """CpuMuon vs torch.optim.Muon on identical runs, and where float32 and bfloat16 Newton–Schulz differ."""
    out = {m: bake.train("Muon + AdamW", "constant", 1e-2, TUNE_SEED, steps=steps, muon=m)
           for m in ("torch", "bfloat16", "float32")}
    weights = {m: torch.cat([r["model"].fc1.weight.detach().flatten(), r["model"].fc2.weight.detach().flatten()])
               for m, r in out.items()}
    learnkit.assert_equal(weights["bfloat16"].numpy(), weights["torch"].numpy(),
                          name=f"CpuMuon(bfloat16) == torch.optim.Muon after {steps} steps (fc1 + fc2 weights)")
    torch.manual_seed(TUNE_SEED)  # the same initialization and first batch as every run with this seed
    model = CharMLP(len(bake.vocab))
    w0 = torch.cat([model.fc1.weight.detach().flatten(), model.fc2.weight.detach().flatten()])
    starts = torch.randint(0, len(bake.train_data) - CONTEXT - 1, (BATCH,), generator=torch.Generator().manual_seed(TUNE_SEED))
    windows = bake.train_data[starts[:, None] + torch.arange(CONTEXT + 1)]
    nn.functional.cross_entropy(model(windows[:, :CONTEXT]), windows[:, CONTEXT]).backward()
    grad = model.fc1.weight.grad.double()  # a mini-batch gradient: a sum of BATCH outer products
    rank = int(torch.linalg.matrix_rank(model.fc1.weight.grad))  # float32 tolerance: smaller σ are rounding noise
    v_null = torch.linalg.svd(grad).Vh[rank:]  # directions of the input space the gradient does not touch
    share = {dt: float((newton_schulz(grad, getattr(torch, dt)) @ v_null.T).norm()
                       / newton_schulz(grad, getattr(torch, dt)).norm()) for dt in ("float32", "bfloat16")}
    return {"gap": float((weights["float32"] - weights["torch"]).norm() / (weights["torch"] - w0).norm()),
            "rank": rank, "shape": tuple(grad.shape), "null share": share, "steps": steps,
            "ms": {m: 1000 * r["seconds"] / steps for m, r in out.items()}}


def tune(bake: Bakeoff) -> tuple[dict, pd.DataFrame]:
    """One peak LR per (optimizer, schedule): the lowest VALIDATION loss on the grid, with the tuning seed."""
    rows = [{"optimizer": o, "schedule": s, "lr": lr, "val": bake.train(o, s, lr, TUNE_SEED)["val"]}
            for o in OPTIMIZERS for s in SCHEDULES for lr in LR_GRIDS[o]]
    grid = pd.DataFrame(rows)
    best = grid.loc[grid.groupby(["optimizer", "schedule"], sort=False)["val"].idxmin()]
    return {(r.optimizer, r.schedule): r.lr for r in best.itertuples()}, grid


def report_table(runs: pd.DataFrame) -> pd.DataFrame:
    """Mean ± 95% t-interval of test loss and training time for each of the 12 cells, best first."""
    rows = []
    for (opt, sched), cell in runs.groupby(["optimizer", "schedule"], sort=False):
        loss, loss_lo, loss_hi = t_interval(cell["test"].to_numpy())
        sec, sec_lo, sec_hi = t_interval(cell["seconds"].to_numpy())
        rows.append({"optimizer": opt, "schedule": sched, "peak lr": cell["lr"].iloc[0], "test loss": loss,
                     "loss CI low": loss_lo, "loss CI high": loss_hi, "seconds": sec, "s CI low": sec_lo,
                     "s CI high": sec_hi, "ms/step": 1000 * sec / STEPS})
    return pd.DataFrame(rows).sort_values("test loss").reset_index(drop=True)


def paired_gaps(runs: pd.DataFrame, winner: tuple[str, str]) -> pd.DataFrame:
    """Every other cell minus the winner, seed by seed (same init, same batches): mean and t-interval."""
    pivot = runs.pivot_table(index="seed", columns=["optimizer", "schedule"], values="test")
    rows = []
    for cell in pivot.columns:
        if cell != winner:
            mean, low, high = t_interval((pivot[cell] - pivot[winner]).to_numpy())
            rows.append({"optimizer": cell[0], "schedule": cell[1], "gap vs winner": mean, "CI low": low,
                         "CI high": high, "beyond noise": bool(low > 0)})
    return pd.DataFrame(rows).sort_values("gap vs winner").reset_index(drop=True)


def draw(table: pd.DataFrame, runs: pd.DataFrame, path) -> None:
    """Left: mean test loss ± 95% CI per cell. Right: mean validation curves of each optimizer's best schedule."""
    fig, (ax_cells, ax_curves) = plt.subplots(1, 2, figsize=(13, 4.6))
    palette = learnkit.plots.PALETTE
    cells = table.set_index(["optimizer", "schedule"])
    for j, sched in enumerate(SCHEDULES):
        part = cells.xs(sched, level="schedule").loc[list(OPTIMIZERS)]
        x = np.arange(len(OPTIMIZERS)) + (j - 1) * 0.22
        err = np.vstack([part["test loss"] - part["loss CI low"], part["loss CI high"] - part["test loss"]])
        ax_cells.errorbar(x, part["test loss"], yerr=err, fmt="o", capsize=4, color=palette[j], label=sched)
    ax_cells.set_xticks(np.arange(len(OPTIMIZERS)), OPTIMIZERS)
    ax_cells.set(ylabel="test loss (nats/char)", title=f"Final test loss, mean ± 95% t-CI over {len(SEEDS)} seeds")
    ax_cells.legend(title="schedule")
    steps = np.arange(1, STEPS // EVAL_EVERY + 1) * EVAL_EVERY
    for i, opt in enumerate(OPTIMIZERS):
        sched = table[table["optimizer"] == opt].iloc[0]["schedule"]  # its best schedule (table is sorted by loss)
        cell = runs[(runs["optimizer"] == opt) & (runs["schedule"] == sched)]
        ax_curves.plot(steps, np.mean(np.vstack(cell["curve"].to_list()), axis=0), "o-", ms=3, color=palette[i],
                       label=f"{opt} · {sched}")
    ax_curves.set(xlabel="optimizer step", ylabel="validation loss (nats/char, 4,096 windows)",
                  title="Each optimizer with its best schedule (mean over seeds)")
    ax_curves.legend(fontsize=8)
    fig.savefig(path, dpi=110)  # learnkit's style already uses constrained layout
    plt.close(fig)


def main() -> None:
    start = time.perf_counter()
    bake = Bakeoff()
    print(f"Tiny Shakespeare: {len(bake.train_data):,} training characters · {len(bake.y_val):,} validation and "
          f"{len(bake.y_test):,} test windows · vocabulary {len(bake.vocab)} · {STEPS} steps × {BATCH} per run")
    print(f"baselines: uniform guessing ln {len(bake.vocab)} = {math.log(len(bake.vocab)):.3f} nats/char · "
          f"add-one unigram model on the test half = {bake.unigram_test:.3f} nats/char")

    # --- 1. Which Muon? -------------------------------------------------------------------------------------
    muon = check_muon(bake)
    ms_muon, share = muon["ms"], muon["null share"]
    print(f"\n1) MUON CHECK ({muon['steps']} identical steps): time per step torch.optim.Muon "
          f"{ms_muon['torch']:.1f} ms · CpuMuon(bfloat16) {ms_muon['bfloat16']:.1f} ms · CpuMuon(float32) "
          f"{ms_muon['float32']:.1f} ms")
    print(f"   float32 vs library weights: ‖W_fp32 − W_torch‖ / ‖W_torch − W_0‖ = {muon['gap']:.3f}. Why so large? "
          f"The first fc1 gradient {muon['shape']} has rank {muon['rank']} (≤ batch {BATCH}); the share of the "
          f"Newton–Schulz output inside its null space is {share['float32']:.1e} in float32 but "
          f"{share['bfloat16']:.3f} in bfloat16: rounding noise there is amplified ≈ 3.44× per iteration")
    assert muon["rank"] <= BATCH and share["float32"] < 1e-3 < 1e-2 < share["bfloat16"]
    print("✅ same algorithm as torch.optim.Muon; float32 Newton–Schulz keeps the null space clean — the bake-off "
          "uses it")

    # --- 2. Fair tuning: one peak learning rate per (optimizer, schedule) ------------------------------------
    best_lr, grid = tune(bake)
    print(f"\n2) LEARNING-RATE TUNING (seed {TUNE_SEED}, validation half) — validation loss per peak LR")
    print(grid.pivot_table(index=["optimizer", "schedule"], columns="lr", values="val", sort=False)
          .sort_index(axis=1).round(4).to_string(na_rep="—"))
    low_edge = [cell for cell, lr in best_lr.items() if lr == LR_GRIDS[cell[0]][0]]
    assert not low_edge, f"best LR on the low edge of the grid for {low_edge}: widen the grid"
    print("✅ no best learning rate sits on the low edge of its grid (top-edge winners are flagged in the memo)")

    # --- 3. The 36 report runs -----------------------------------------------------------------------------
    rows = []
    for opt in OPTIMIZERS:
        for sched in SCHEDULES:
            for seed in SEEDS:
                out = bake.train(opt, sched, best_lr[opt, sched], seed)
                out.pop("model")
                rows.append({"optimizer": opt, "schedule": sched, "lr": best_lr[opt, sched], "seed": seed, **out})
    runs = pd.DataFrame(rows)
    assert len(runs) == len(OPTIMIZERS) * len(SCHEDULES) * len(SEEDS) and not runs["diverged"].any(), \
        "every report run must finish with a finite loss"
    assert (runs["test"] < bake.unigram_test).all(), "every run must beat the unigram baseline"
    print(f"\n✅ {len(runs)} report runs finished, all finite, all below the unigram baseline "
          f"({bake.unigram_test:.3f} nats/char)")

    table = report_table(runs)
    print("\n3) REPORT — test loss (nats/char) and training time per run, mean and 95% t-interval over seeds "
          f"{', '.join(map(str, SEEDS))}")
    print(table.round({"test loss": 4, "loss CI low": 4, "loss CI high": 4, "seconds": 2, "s CI low": 2,
                       "s CI high": 2, "ms/step": 2}).to_string(index=False))

    winner_row = table.iloc[0]
    winner = (winner_row["optimizer"], winner_row["schedule"])
    win_losses = runs[(runs["optimizer"] == winner[0]) & (runs["schedule"] == winner[1])]["test"].to_numpy()
    boot = learnkit.stats.bootstrap_ci(np.mean, win_losses)
    print(f"\n   why a t-interval: over {len(SEEDS)} seeds the percentile bootstrap of the winner's mean is "
          f"[{boot.low:.4f}, {boot.high:.4f}]. It can never leave [min, max] = [{win_losses.min():.4f}, "
          f"{win_losses.max():.4f}], so its true coverage is at most 1 − 2·(1/2)³ = 75%; the t-interval is "
          f"[{winner_row['loss CI low']:.4f}, {winner_row['loss CI high']:.4f}]")
    assert win_losses.min() - 1e-12 <= boot.low and boot.high <= win_losses.max() + 1e-12
    assert winner_row["loss CI low"] < boot.low and boot.high < winner_row["loss CI high"]

    gaps = paired_gaps(runs, winner)
    print(f"\n   PAIRED GAPS — every cell minus the winner ({winner[0]} · {winner[1]}), seed by seed")
    print(gaps.round(4).to_string(index=False))

    # --- 4. Reproducibility, schedules, robustness and cost -------------------------------------------------
    first = runs[(runs["optimizer"] == winner[0]) & (runs["schedule"] == winner[1])].iloc[0]
    again = bake.train(winner[0], winner[1], first["lr"], int(first["seed"]))
    learnkit.assert_equal(np.array(again["curve"]), np.array(first["curve"]), name="rerun of the winner: curve")
    learnkit.assert_equal(again["test"], first["test"], name="rerun of the winner: final test loss")

    by_cell = table.set_index(["optimizer", "schedule"])["test loss"]
    decay_gain = {opt: by_cell[opt, "constant"] - min(by_cell[opt, "warmup + cosine"], by_cell[opt, "WSD"])
                  for opt in OPTIMIZERS}
    print("\n4) DECAY GAIN — constant minus the better decayed schedule (nats/char):",
          {k: round(float(v), 4) for k, v in decay_gain.items()})
    assert all(v > 0 for v in decay_gain.values()), "a decayed schedule should beat a constant LR for every optimizer"
    print("✅ for every optimizer, a decayed schedule (cosine or WSD) beats the constant learning rate")
    sweep = grid[(grid["optimizer"] == winner[0]) & (grid["schedule"] == winner[1])].set_index("lr")["val"]
    lrs = list(sweep.index)
    k = lrs.index(winner_row["peak lr"])
    neighbours = {lr: sweep[lr] - sweep[lrs[k]] for lr in lrs[max(0, k - 1):k + 2] if lr != lrs[k]}
    print("   robustness of the winner: validation-loss penalty for one grid step off its best LR:",
          {f"{lr:g}": round(float(v), 4) for lr, v in neighbours.items()})
    ms = table.groupby("optimizer", sort=False)["ms/step"].mean().reindex(list(OPTIMIZERS))
    print("   training time per step (ms, mean over schedules and seeds):", ms.round(2).to_dict())

    figure = learnkit.artifact_path("04", "optimizer_bakeoff.png")
    draw(table, runs, figure)
    assert figure.exists() and figure.stat().st_size > 10_000

    # --- 5. The decision memo -------------------------------------------------------------------------------
    runner = gaps.iloc[0]
    beyond = int(gaps["beyond noise"].sum())
    ties = [f"{o} · {s}" for o, s, b in zip(gaps["optimizer"], gaps["schedule"], gaps["beyond noise"], strict=True)
            if not b]
    top_edge = [f"{o} · {s}" for (o, s), lr in best_lr.items() if lr == LR_GRIDS[o][-1]]
    memo = {
        "Recommendation": f"default to {winner[0]} with a {winner[1]} schedule at peak LR {winner_row['peak lr']:g} "
                          f"(clip 1.0, batch {BATCH}, {STEPS} steps): mean test loss {winner_row['test loss']:.4f} "
                          f"nats/char (95% CI {winner_row['loss CI low']:.4f}–{winner_row['loss CI high']:.4f}).",
        "Evidence": f"paired over the same seeds, it beats {beyond} of the {len(gaps)} other cells beyond noise. The "
                    f"runner-up, {runner['optimizer']} · {runner['schedule']}, trails by {runner['gap vs winner']:+.4f} "
                    f"(CI {runner['CI low']:+.4f} to {runner['CI high']:+.4f}). Statistical ties with the winner: "
                    f"{', '.join(ties) or 'none'}.",
        "Schedules": "for every optimizer the better decayed schedule beats a constant LR, by "
                     f"{min(decay_gain.values()):.3f}–{max(decay_gain.values()):.3f} nats/char. WSD keeps one "
                     "advantage these numbers do not show: it can be extended mid-run (notebook 05).",
        "Robustness": "one grid step (×3) off the winner's best LR costs "
                      + ", ".join(f"{v:+.3f} at {lr:g}" for lr, v in neighbours.items())
                      + " nats/char on validation: tune the LR before you tune anything else.",
        "Cost": "time per step: " + ", ".join(f"{k} {v:.2f} ms" for k, v in ms.items())
                + f". Newton–Schulz costs ≈ T·m/B of the forward + backward FLOPs of the matrices it updates (T = 5 "
                f"iterations, width m = {D_HIDDEN}, B = {BATCH} examples per batch): {5 * D_HIDDEN / BATCH:.0f}× here, "
                "but ≈ 0.7% at NanoGPT-speedrun shapes (m = 768, B ≈ 524k tokens; Jordan, 2024), so the gap closes at "
                f"scale. The library runs it in bfloat16: {ms_muon['torch']:.0f} ms/step on this CPU. Equal steps are "
                f"not equal time: {winner[0]} costs {ms[winner[0]] / ms.min():.1f}× the cheapest optimizer per step "
                "here, so a time-matched rerun is the fair test when wall-clock is the budget. Optimizer state "
                "per parameter: SGD-momentum 1, Adam/AdamW 2, Muon 1 on its matrices.",
        "Caveats": f"one tiny model, one dataset, {STEPS} steps, {len(SEEDS)} seeds, a 4-point LR grid"
                   + (f" (best LR on the top edge for {', '.join(top_edge)}: widen the grid before trusting those "
                      "cells)" if top_edge else "")
                   + ". Re-run the bake-off at the scale you will ship before turning it into a team default.",
    }
    print(f"\n5) DECISION MEMO — optimizer bake-off (figure: {figure})")
    for heading, text in memo.items():
        print(textwrap.fill(f"{heading}: {text}", width=112, initial_indent="   • ", subsequent_indent="     "))
    print(f"\nruntime {time.perf_counter() - start:.1f} s")


if __name__ == "__main__":
    learnkit.setup()
    torch.set_num_threads(2)  # small matrices: more threads cost more than they save, and the CPU is shared
    main()
    print("✅ Mini-project reference solution passed")
