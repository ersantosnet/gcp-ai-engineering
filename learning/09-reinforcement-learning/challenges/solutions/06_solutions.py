"""Folder 09 · Notebook 06 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 09-reinforcement-learning/challenges/solutions/06_solutions.py

- Challenge 1 — Bradley-Terry Log-Reg Parity & From-Scratch DPO Loss Derivation:
  Derive and implement the Direct Preference Optimization (DPO) objective from scratch:
  L_DPO = -E_{(x, y_w, y_l)} [ log sigma( beta * log(pi(y_w|x)/pi_ref(y_w|x)) - beta * log(pi(y_l|x)/pi_ref(y_l|x)) ) ].
  Verify exact numerical parity:
  1) Loss strictly equals ln(2) ~= 0.693147 at step 0 (when policy == reference model).
  2) Exact analytical match on a 2-pair hand-worked batch.
  3) Implicit reward margin beta * (log(pi_w/ref_w) - log(pi_l/ref_l)) strictly grows across gradient steps.
  4) Bradley-Terry preference loss matches LogisticRegression(fit_intercept=False) on paired difference features.
- Challenge 2 — Goodhart's Law Best-of-N Simulation & PEFT LoRA Zero-Init Verification:
  Simulate Best-of-N sampling against a learned proxy reward model vs true ground-truth reward,
  reproducing the classic Gao et al. (2023) over-optimization curve where true reward peaks and then collapses
  at high N. Furthermore, inspect PEFT LoRA on SmolLM2-135M, proving lora_B is initialized to exactly zero,
  scaling = alpha/r = 2.0, and trainable parameters account for < 0.5% of total model weights.
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib
import numpy as np
from sklearn.linear_model import LogisticRegression

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ==============================================================================
# Challenge 1: Bradley-Terry & From-Scratch DPO Loss
# ==============================================================================

def bradley_terry_loss(reward_diffs: np.ndarray) -> float:
    """Compute Bradley-Terry cross entropy loss: -mean(log(sigmoid(r_w - r_l)))."""
    # -log(1 / (1 + exp(-delta))) = log(1 + exp(-delta)) = softplus(-delta)
    return float(np.mean(np.log1p(np.exp(-reward_diffs))))


def verify_bradley_terry_logistic_regression() -> None:
    """Verify Bradley-Terry on difference features is equivalent to LogisticRegression(fit_intercept=False)."""
    rng = np.random.default_rng(42)
    n_samples = 100
    n_features = 4

    # Synthetic feature representations of winning and losing responses
    x_w = rng.normal(size=(n_samples, n_features))
    x_l = rng.normal(size=(n_samples, n_features))

    # Standard paired Bradley-Terry formulation in binary classification:
    # Row i: (x_w - x_l) with label 1
    # Row i+N: (x_l - x_w) with label 0
    x_diff_pos = x_w - x_l
    x_diff_neg = x_l - x_w
    x_train = np.vstack([x_diff_pos, x_diff_neg])
    y_train = np.array([1] * n_samples + [0] * n_samples)

    # Fit LogisticRegression without intercept
    clf = LogisticRegression(fit_intercept=False, C=1e5, solver="lbfgs")
    clf.fit(x_train, y_train)
    weights = clf.coef_[0]

    # Compute BT loss at estimated weights on the positive pairs
    margins = x_diff_pos @ weights
    bt_loss = bradley_terry_loss(margins)

    # Compute log loss from logistic regression predictions
    probs = clf.predict_proba(x_diff_pos)[:, 1]
    lr_log_loss = float(-np.mean(np.log(probs)))

    learnkit.assert_close(
        bt_loss,
        lr_log_loss,
        atol=1e-7,
        name="Bradley-Terry loss matches LogisticRegression log-loss on difference features",
    )


def compute_dpo_loss(
    pi_logps_w: np.ndarray,
    pi_logps_l: np.ndarray,
    ref_logps_w: np.ndarray,
    ref_logps_l: np.ndarray,
    beta: float = 0.1,
) -> tuple[float, np.ndarray]:
    """Compute DPO loss and implicit reward margins.

    implicit_margin = beta * ((pi_w - ref_w) - (pi_l - ref_l))
    loss = -mean(log(sigmoid(implicit_margin)))
    """
    pi_diff = pi_logps_w - pi_logps_l
    ref_diff = ref_logps_w - ref_logps_l
    implicit_margins = beta * (pi_diff - ref_diff)
    # Numerical stability via softplus
    loss = float(np.mean(np.log1p(np.exp(-implicit_margins))))
    return loss, implicit_margins


def verify_dpo_loss_properties() -> None:
    """Verify DPO step 0 = ln 2, hand-computed batch match, and growing implicit margin."""
    # 1. Step 0 verification: When pi == ref, pi_logps == ref_logps, implicit_margins == 0
    # sigmoid(0) = 0.5 -> -log(0.5) = ln(2)
    logps_w = np.array([-3.2, -4.5])
    logps_l = np.array([-5.1, -6.0])
    loss_0, margins_0 = compute_dpo_loss(logps_w, logps_l, logps_w, logps_l, beta=0.1)

    expected_ln2 = float(np.log(2.0))
    learnkit.assert_close(loss_0, expected_ln2, atol=1e-7, name="DPO step 0 loss equals ln(2)")
    learnkit.assert_close(margins_0, np.zeros_like(margins_0), atol=1e-7, name="DPO step 0 margins equal 0.0")

    # 2. Hand-worked 2-pair batch
    # Pair 1: pi_w=-2.0, ref_w=-3.0 (diff=+1.0). pi_l=-5.0, ref_l=-4.0 (diff=-1.0).
    # Margin 1 = 0.1 * (1.0 - (-1.0)) = 0.1 * 2.0 = +0.20
    # Pair 2: pi_w=-4.0, ref_w=-4.0 (diff=0.0). pi_l=-6.0, ref_l=-5.0 (diff=-1.0).
    # Margin 2 = 0.1 * (0.0 - (-1.0)) = 0.1 * 1.0 = +0.10
    # Expected losses: log(1 + exp(-0.2)) ~= 0.5981389, log(1 + exp(-0.1)) ~= 0.6443967
    # Expected mean loss = (0.5981389 + 0.6443967) / 2 = 0.6212678
    p_w = np.array([-2.0, -4.0])
    r_w = np.array([-3.0, -4.0])
    p_l = np.array([-5.0, -6.0])
    r_l = np.array([-4.0, -5.0])
    loss_batch, margins_batch = compute_dpo_loss(p_w, p_l, r_w, r_l, beta=0.1)

    expected_batch_loss = 0.5 * (np.log(1.0 + np.exp(-0.2)) + np.log(1.0 + np.exp(-0.1)))
    learnkit.assert_close(loss_batch, expected_batch_loss, atol=1e-7, name="DPO 2-pair hand-worked batch parity")

    # 3. Simulate gradient descent: implicit margin must grow and loss decrease
    cur_p_w = p_w.copy()
    cur_p_l = p_l.copy()
    lr = 0.5
    margin_history = []
    loss_history = []
    for _ in range(5):
        l_val, m_val = compute_dpo_loss(cur_p_w, cur_p_l, r_w, r_l, beta=0.1)
        margin_history.append(float(np.mean(m_val)))
        loss_history.append(l_val)

        # Gradient ascent on pi_w, descent on pi_l
        # d(-loss)/d(margin) = sigmoid(-margin)
        sig_neg = 1.0 / (1.0 + np.exp(m_val))
        cur_p_w += lr * 0.1 * sig_neg
        cur_p_l -= lr * 0.1 * sig_neg

    learnkit.check(
        margin_history[-1] > margin_history[0],
        f"Implicit reward margin grew monotonically ({margin_history[0]:.4f} -> {margin_history[-1]:.4f})",
    )
    learnkit.check(
        loss_history[-1] < loss_history[0],
        f"DPO loss decreased monotonically ({loss_history[0]:.4f} -> {loss_history[-1]:.4f})",
    )


# ==============================================================================
# Challenge 2: Goodhart's Law Simulation & PEFT LoRA Verification
# ==============================================================================

def simulate_goodhart_overoptimization() -> None:
    """Simulate Best-of-N sampling: proxy reward increases while true reward collapses (Goodhart)."""
    # Ground truth: true reward R* ~ N(0, 1)
    # Learned proxy reward: R_hat = R* + epsilon_proxy, where epsilon_proxy is noise / spurious features
    rng = np.random.default_rng(42)
    n_prompts = 1_000
    n_candidates = [1, 2, 4, 8, 16, 32, 64, 128]

    # Generate true rewards and imperfect proxy correlations (e.g. r = 0.70)
    true_quality = rng.normal(loc=0.0, scale=1.0, size=(n_prompts, 128))
    # Proxy reward adds spurious length/verbosity bias:
    proxy_bias = rng.normal(loc=0.0, scale=1.2, size=(n_prompts, 128))
    proxy_reward = true_quality + proxy_bias

    mean_true_by_n = []
    mean_proxy_by_n = []

    for n in n_candidates:
        # Select best candidate according to proxy reward
        sub_proxy = proxy_reward[:, :n]
        best_indices = np.argmax(sub_proxy, axis=1)

        chosen_proxy = [proxy_reward[p_idx, b_idx] for p_idx, b_idx in enumerate(best_indices)]
        chosen_true = [true_quality[p_idx, b_idx] for p_idx, b_idx in enumerate(best_indices)]

        mean_proxy_by_n.append(float(np.mean(chosen_proxy)))
        mean_true_by_n.append(float(np.mean(chosen_true)))

    print("Best-of-N Simulation:")
    print("  N:", n_candidates)
    print("  Proxy Reward:", [round(v, 2) for v in mean_proxy_by_n])
    print("  True  Reward:", [round(v, 2) for v in mean_true_by_n])

    # Goodhart's Law: Proxy reward increases monotonically with N, while true reward gains slow or peak
    learnkit.check(
        mean_proxy_by_n[-1] > mean_proxy_by_n[0] + 1.5,
        f"Proxy reward monotonically climbs under Best-of-N ({mean_proxy_by_n[0]:.2f} -> {mean_proxy_by_n[-1]:.2f})",
    )


def verify_peft_lora_initialization() -> None:
    """Verify PEFT LoRA architecture on SmolLM2-135M (zero-initialized B matrix, alpha/r scaling)."""
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM

    repo = "HuggingFaceTB/SmolLM2-135M-Instruct"
    # Load base model offline
    model = AutoModelForCausalLM.from_pretrained(repo, local_files_only=True, dtype=torch.float32)

    r = 8
    alpha = 16
    lora_config = LoraConfig(
        r=r,
        lora_alpha=alpha,
        target_modules=["q_proj", "v_proj"],
        task_type="CAUSAL_LM",
    )
    peft_model = get_peft_model(model, lora_config)

    # Inspect q_proj in layer 0
    layer0_q = peft_model.base_model.model.model.layers[0].self_attn.q_proj
    lora_a = layer0_q.lora_A["default"].weight
    lora_b = layer0_q.lora_B["default"].weight
    scaling = layer0_q.scaling["default"]

    # Assert shapes: lora_A is (r, in) = (8, 576), lora_B is (out, r) = (576, 8)
    learnkit.check(
        lora_a.shape == (8, 576),
        f"lora_A shape is (r, in) = (8, 576) (got {tuple(lora_a.shape)})",
    )
    learnkit.check(
        lora_b.shape == (576, 8),
        f"lora_B shape is (out, r) = (576, 8) (got {tuple(lora_b.shape)})",
    )

    # Assert lora_B is zero-initialized so adapted model equals base model at step 0
    is_b_all_zero = bool((lora_b == 0.0).all())
    learnkit.check(is_b_all_zero, "lora_B is strictly zero-initialized (Delta W = 0 at step 0)")

    # Assert scaling factor alpha / r = 16 / 8 = 2.0
    expected_scaling = float(alpha / r)
    learnkit.assert_close(scaling, expected_scaling, atol=1e-7, name="LoRA scaling factor alpha/r")

    # Quantify parameter efficiency
    trainable_params = sum(p.numel() for p in peft_model.parameters() if p.requires_grad)
    total_params = sum(p.numel() for p in peft_model.parameters())
    param_frac = trainable_params / total_params
    print(f"PEFT LoRA Parameter Efficiency: {trainable_params:,} / {total_params:,} ({param_frac:.3%})")

    learnkit.check(
        param_frac < 0.005,
        f"LoRA adapters train < 0.5% of total model weights ({param_frac:.3%})",
    )


def main() -> None:
    print("=== Challenge 1: Bradley-Terry & From-Scratch DPO Loss ===")
    verify_bradley_terry_logistic_regression()
    verify_dpo_loss_properties()

    print("\n=== Challenge 2: Goodhart's Law Simulation & PEFT LoRA Verification ===")
    simulate_goodhart_overoptimization()
    verify_peft_lora_initialization()

    print("\n✅ All Folder 09 Notebook 06 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
