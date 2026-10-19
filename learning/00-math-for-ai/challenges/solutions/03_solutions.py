"""Solutions to the challenges of 03_probability_and_information.ipynb.

Run from learning/:
    uv run --offline python 00-math-for-ai/challenges/solutions/03_solutions.py

Covers:
- Challenge 1: Jensen-Shannon Divergence (JSD) symmetry, finiteness, and [0, 1] boundedness.
- Challenge 2: Numerically stable log_softmax and cross-entropy from extreme logits.
- Challenge 3: Toy policy optimization under Reverse KL constraint (RLHF step).
"""

from __future__ import annotations

import learnkit  # noqa: I001
import numpy as np
import scipy.spatial.distance

rng = learnkit.setup(42)


# ============================================================================================
# Challenge 1: Jensen-Shannon Divergence (JSD)
# ============================================================================================
def kl_divergence_base2(p: np.ndarray, q: np.ndarray) -> float:
    """Compute KL divergence in base 2 (bits)."""
    mask = p > 0.0
    if np.any(q[mask] <= 0.0):
        return float("inf")
    return float(np.sum(p[mask] * np.log2(p[mask] / q[mask])))


def jensen_shannon_divergence(p: np.ndarray, q: np.ndarray) -> float:
    """Compute Jensen-Shannon Divergence JSD(P || Q) in bits:

    JSD(P || Q) = 0.5 * D_KL(P || M) + 0.5 * D_KL(Q || M), where M = 0.5 * (P + Q).
    Symmetric and bounded in [0, 1] (when using log base 2).
    """
    p_arr = np.asarray(p, dtype=np.float64)
    q_arr = np.asarray(q, dtype=np.float64)
    m = 0.5 * (p_arr + q_arr)
    return 0.5 * kl_divergence_base2(p_arr, m) + 0.5 * kl_divergence_base2(q_arr, m)


def test_challenge_1() -> None:
    print("Testing Challenge 1: Jensen-Shannon Divergence...")
    p = np.array([0.5, 0.3, 0.2])
    q = np.array([0.1, 0.2, 0.7])

    jsd_pq = jensen_shannon_divergence(p, q)
    jsd_qp = jensen_shannon_divergence(q, p)

    # 1. Strict symmetry: JSD(P || Q) == JSD(Q || P)
    learnkit.assert_close(jsd_pq, jsd_qp, atol=1e-12, name="JSD symmetry")

    # 2. Boundedness: 0 <= JSD <= 1
    assert 0.0 <= jsd_pq <= 1.0, f"JSD {jsd_pq} out of bounds [0, 1]!"

    # 3. Disjoint support: JSD on completely disjoint distributions equals exactly 1.0 bit
    p_disjoint = np.array([1.0, 0.0])
    q_disjoint = np.array([0.0, 1.0])
    jsd_disjoint = jensen_shannon_divergence(p_disjoint, q_disjoint)
    learnkit.assert_close(
        jsd_disjoint,
        1.0,
        atol=1e-12,
        name="Disjoint support JSD == 1.0 bit",
    )

    # 4. Parity with scipy.spatial.distance.jensenshannon (squared JS distance in base 2)
    # scipy returns the square root of JSD (the metric JS distance) with default natural log
    scipy_dist = scipy.spatial.distance.jensenshannon(p, q, base=2.0)
    learnkit.assert_close(
        jsd_pq,
        scipy_dist**2,
        atol=1e-12,
        name="JSD vs scipy.spatial.distance.jensenshannon^2",
    )

    print("✅ Challenge 1 passed: JSD is strictly symmetric, bounded in [0, 1], and matches SciPy.")


# ============================================================================================
# Challenge 2: Numerically Stable Log-Softmax and Cross-Entropy
# ============================================================================================
def log_softmax(logits: np.ndarray) -> np.ndarray:
    """Compute log(softmax(logits)) in a numerically stable manner using the LogSumExp trick."""
    max_logit = np.max(logits, axis=-1, keepdims=True)
    # logsumexp = max + log(sum(exp(x - max)))
    lse = max_logit + np.log(np.sum(np.exp(logits - max_logit), axis=-1, keepdims=True))
    return logits - lse


def cross_entropy_from_logits(logits: np.ndarray, target_idx: int) -> float:
    """Compute cross-entropy loss from raw logits without intermediate softmax underflow."""
    log_probs = log_softmax(logits)
    # -log(P(target))
    return -float(log_probs[target_idx])


def test_challenge_2() -> None:
    print("Testing Challenge 2: Numerically Stable Log-Softmax...")
    # Extreme logits that cause naive exp() to overflow to inf:
    extreme_logits = np.array([10000.0, 10002.0, 9998.0])

    log_p = log_softmax(extreme_logits)
    assert np.all(np.isfinite(log_p)), "Log-softmax produced non-finite values!"

    # Verify probability sum equals 1.0
    probs = np.exp(log_p)
    learnkit.assert_close(
        float(np.sum(probs)),
        1.0,
        atol=1e-12,
        name="Stable probabilities sum to 1.0",
    )

    # Loss on target 1 (the highest logit)
    loss = cross_entropy_from_logits(extreme_logits, target_idx=1)
    assert np.isfinite(loss)
    print(f"Computed loss on extreme logits: {loss:.4f} nats")
    print("✅ Challenge 2 passed: Log-softmax handles 10,000+ magnitude logits without overflow.")


# ============================================================================================
# Challenge 3: Policy Optimization with Reverse KL Constraint (RLHF Step)
# ============================================================================================
def rlhf_closed_form_optimal_policy(
    rewards: np.ndarray, p_ref: np.ndarray, beta: float
) -> np.ndarray:
    """Compute closed-form optimal policy Q* maximizing E_Q[r] - beta * D_KL(Q || P_ref).

    Under Reverse KL penalty, the exact analytic solution is:
    Q*(x) proportional to P_ref(x) * exp(r(x) / beta).
    This is the mathematical foundation of Direct Preference Optimization (DPO)!
    """
    scaled_reward = rewards / beta
    # Work in log-space for numerical stability
    log_unnormalized = np.log(p_ref) + scaled_reward
    # Softmax over log_unnormalized
    log_q = log_unnormalized - np.max(log_unnormalized)
    q_star = np.exp(log_q)
    return q_star / np.sum(q_star)


def test_challenge_3() -> None:
    print("Testing Challenge 3: Policy Optimization under Reverse KL...")
    # 4 possible generation categories / actions
    actions = ["hedged_safe", "detailed_helpful", "refusal", "toxic"]
    p_ref = np.array([0.4, 0.4, 0.1, 0.1])
    rewards = np.array([0.5, 2.0, 0.0, -5.0])  # Helpful gets highest reward, toxic gets lowest
    beta = 0.5  # KL penalty strength

    q_opt = rlhf_closed_form_optimal_policy(rewards, p_ref, beta=beta)

    # Verify distribution properties
    learnkit.assert_close(
        float(np.sum(q_opt)),
        1.0,
        atol=1e-12,
        name="RLHF policy sums to 1",
    )
    assert q_opt[1] > p_ref[1], "Helpful action probability must increase!"
    assert q_opt[3] < 1e-4, "Toxic action probability must be suppressed to near zero!"

    for action, p_base, p_new, r in zip(actions, p_ref, q_opt, rewards, strict=True):
        print(f"Action: {action:<18} | Reward: {r:4.1f} | P_ref: {p_base:.2f} -> Q*: {p_new:.4f}")

    print("✅ Challenge 3 passed: Optimal policy shifts toward high reward while penalized by KL divergence.")


def main() -> None:
    print("=== Running 00-math-for-ai / 03_solutions.py ===")
    test_challenge_1()
    test_challenge_2()
    test_challenge_3()
    print("=== All 03 challenges passed successfully! ===")


if __name__ == "__main__":
    main()
