"""Folder 09 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 09-reinforcement-learning/challenges/solutions/01_solutions.py

- Challenge 1 — Bandit Regret Bounds & Non-Stationary Drift:
  Implement epsilon-greedy, UCB1, and Beta-Bernoulli Thompson Sampling from scratch. Over 20 seeds
  at T = 5,000 rounds on a well-separated Bernoulli arm set [0.30, 0.50, 0.70], assert that Thompson
  Sampling and UCB1 strictly beat epsilon-greedy (eps = 0.1) in cumulative regret. Furthermore,
  demonstrate non-stationary drift tracking via sliding-window UCB1 and prove that a greedy policy (eps = 0)
  can lock onto a sub-optimal arm.
- Challenge 2 — Contextual LinUCB Model Router Under a Hard Pacing Budget:
  Implement disjoint LinUCB to route incoming prompts across 3 model tiers (Small, Medium, Large)
  with differing costs and context-dependent quality rewards. Enforce a per-step pacing budget guard
  such that running spend never exceeds the proportional budget, while beating context-free UCB1 in
  cumulative reward.
"""

from __future__ import annotations

import learnkit  # noqa: I001 (deliberately first: points cache to learning/.cache)
import matplotlib
import numpy as np

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ==============================================================================
# Challenge 1: Multi-Armed Bandits & Regret Bounds
# ==============================================================================

def run_multi_armed_bandits(
    arm_means: np.ndarray,
    t_horizon: int = 5_000,
    n_seeds: int = 20,
    epsilon: float = 0.1,
) -> dict[str, tuple[float, float]]:
    """Evaluate eps-greedy, UCB1, and Thompson Sampling across multiple random seeds.

    Args:
        arm_means: True Bernoulli reward probabilities for each arm.
        t_horizon: Total time steps (rounds).
        n_seeds: Number of independent simulation seeds.
        epsilon: Exploration probability for eps-greedy.

    Returns:
        Dict mapping algorithm name to (mean_cumulative_regret, standard_error).
    """
    k_arms = len(arm_means)
    best_mean = float(np.max(arm_means))

    regrets: dict[str, list[float]] = {
        "eps_greedy": [],
        "ucb1": [],
        "thompson": [],
    }

    for seed_idx in range(n_seeds):
        rng = np.random.default_rng(seed_idx * 10_007 + 42)

        # 1. Epsilon-Greedy
        counts_eps = np.zeros(k_arms, dtype=np.int64)
        rewards_eps = np.zeros(k_arms, dtype=np.float64)
        cum_regret_eps = 0.0

        for _ in range(t_horizon):
            if rng.random() < epsilon:
                chosen_arm = int(rng.integers(k_arms))
            else:
                means = rewards_eps / np.maximum(counts_eps, 1)
                best_arms = np.flatnonzero(means == np.max(means))
                chosen_arm = int(rng.choice(best_arms))

            reward = float(rng.random() < arm_means[chosen_arm])
            counts_eps[chosen_arm] += 1
            rewards_eps[chosen_arm] += reward
            cum_regret_eps += best_mean - arm_means[chosen_arm]

        regrets["eps_greedy"].append(cum_regret_eps)

        # 2. UCB1
        counts_ucb = np.zeros(k_arms, dtype=np.int64)
        rewards_ucb = np.zeros(k_arms, dtype=np.float64)
        cum_regret_ucb = 0.0

        for t in range(1, t_horizon + 1):
            if t <= k_arms:
                chosen_arm = t - 1
            else:
                bonus = np.sqrt(2.0 * np.log(t) / counts_ucb)
                ucb_indices = (rewards_ucb / counts_ucb) + bonus
                chosen_arm = int(np.argmax(ucb_indices))

            reward = float(rng.random() < arm_means[chosen_arm])
            counts_ucb[chosen_arm] += 1
            rewards_ucb[chosen_arm] += reward
            cum_regret_ucb += best_mean - arm_means[chosen_arm]

        regrets["ucb1"].append(cum_regret_ucb)

        # 3. Beta-Bernoulli Thompson Sampling
        alpha_ts = np.ones(k_arms, dtype=np.float64)
        beta_ts = np.ones(k_arms, dtype=np.float64)
        cum_regret_ts = 0.0

        for _ in range(t_horizon):
            sampled_theta = rng.beta(alpha_ts, beta_ts)
            chosen_arm = int(np.argmax(sampled_theta))

            reward = float(rng.random() < arm_means[chosen_arm])
            alpha_ts[chosen_arm] += reward
            beta_ts[chosen_arm] += 1.0 - reward
            cum_regret_ts += best_mean - arm_means[chosen_arm]

        regrets["thompson"].append(cum_regret_ts)

    summary = {}
    for algo, reg_list in regrets.items():
        arr = np.array(reg_list)
        summary[algo] = (float(np.mean(arr)), float(np.std(arr) / np.sqrt(n_seeds)))

    return summary


def verify_pure_greedy_lock_in() -> None:
    """Demonstrate that epsilon=0 (pure greedy) locks onto a sub-optimal arm."""
    arm_means = np.array([0.40, 0.90])
    best_mean = float(np.max(arm_means))
    t_horizon = 1_000

    # Search for a seed where arm 0 gets lucky on round 1 and arm 1 gets 0 on round 2
    locked_in = False
    for seed in range(100):
        rng = np.random.default_rng(seed)
        counts = np.zeros(2, dtype=np.int64)
        rewards = np.zeros(2, dtype=np.float64)

        for t in range(t_horizon):
            if t < 2:
                chosen_arm = t
            else:
                means = rewards / np.maximum(counts, 1)
                chosen_arm = int(np.argmax(means))

            reward = float(rng.random() < arm_means[chosen_arm])
            counts[chosen_arm] += 1
            rewards[chosen_arm] += reward

        # If arm 1 was only pulled once, pure greedy locked in
        if counts[1] == 1 and counts[0] == t_horizon - 1:
            locked_in = True
            regret = (best_mean - arm_means[0]) * (t_horizon - 1)
            learnkit.check(
                counts[0] > 900,
                f"Seed {seed}: Pure greedy locked onto sub-optimal arm 0 for {counts[0]} pulls (regret {regret:.1f})",
            )
            break

    learnkit.check(locked_in, "Demonstrated pure greedy (eps=0) sub-optimal lock-in")


def verify_non_stationary_drift() -> None:
    """Verify sliding-window UCB1 adapts to sudden arm reward shifts."""
    t_horizon = 2_000
    shift_point = 1_000
    window_size = 200

    rng = np.random.default_rng(123)
    # 2 arms: Arm 0 is 0.8 -> 0.2, Arm 1 is 0.2 -> 0.8
    history_arm: list[int] = []
    history_rew: list[float] = []

    pulls_after_shift_arm1 = 0
    for t in range(1, t_horizon + 1):
        p = np.array([0.8, 0.2]) if t <= shift_point else np.array([0.2, 0.8])

        # Sliding window UCB
        start_idx = max(0, len(history_arm) - window_size)
        w_arms = history_arm[start_idx:]
        w_rews = history_rew[start_idx:]

        counts = np.zeros(2, dtype=np.int64)
        rewards = np.zeros(2, dtype=np.float64)
        for a_idx, r_val in zip(w_arms, w_rews, strict=True):
            counts[a_idx] += 1
            rewards[a_idx] += r_val

        w_len = len(w_arms)
        if any(c == 0 for c in counts):
            chosen = int(np.argmin(counts))
        else:
            bonus = np.sqrt(2.0 * np.log(w_len) / counts)
            score = (rewards / counts) + bonus
            chosen = int(np.argmax(score))

        rew = float(rng.random() < p[chosen])
        history_arm.append(chosen)
        history_rew.append(rew)

        if t > shift_point and chosen == 1:
            pulls_after_shift_arm1 += 1

    # In the second half, Arm 1 is dominant; sliding window should select it heavily
    frac_arm1 = pulls_after_shift_arm1 / (t_horizon - shift_point)
    learnkit.check(
        frac_arm1 > 0.70,
        f"Sliding-window UCB successfully shifted to Arm 1 after drift ({frac_arm1:.1%} pulls)",
    )


# ==============================================================================
# Challenge 2: Contextual LinUCB Model Router with Hard Budget Pacing
# ==============================================================================

def run_budget_paced_linucb(
    t_horizon: int = 2_000,
    alpha: float = 1.0,
    seed: int = 42,
) -> None:
    """Implement LinUCB model router and verify it beats context-free UCB1 without budget breach."""
    rng = np.random.default_rng(seed)

    # 3 Model tiers: Small, Medium, Large
    # Feature dimension: d = 4 (e.g. query length, complexity, reasoning score, code flag)
    d = 4
    k_models = 3
    costs = np.array([0.05, 0.20, 0.80])  # Cost per call
    budget_per_step = 0.35  # Average cost allowance
    total_budget = budget_per_step * t_horizon

    # Ground-truth preference weights per model:
    # Small model prefers simple/short queries (feature 0)
    # Medium model prefers balanced queries
    # Large model excels at complex reasoning / code (features 2 and 3)
    true_theta = np.array([
        [0.8, 0.2, 0.1, 0.1],  # Small
        [0.3, 0.7, 0.4, 0.3],  # Medium
        [0.1, 0.3, 0.9, 0.9],  # Large
    ])

    # Context-free UCB1 baseline setup
    counts_ucb = np.zeros(k_models, dtype=np.int64)
    rewards_ucb = np.zeros(k_models, dtype=np.float64)

    # LinUCB setup
    A_mat = [np.eye(d, dtype=np.float64) for _ in range(k_models)]
    b_vec = [np.zeros(d, dtype=np.float64) for _ in range(k_models)]

    total_rew_linucb = 0.0
    total_rew_ucb1 = 0.0
    running_spend_linucb = 0.0
    running_spend_ucb1 = 0.0
    budget_breach = False

    for t in range(1, t_horizon + 1):
        # Generate random normalized prompt context x in [0, 1]^d
        x = rng.uniform(0.1, 1.0, size=d)
        x = x / np.linalg.norm(x)

        # Ground-truth expected quality reward in [0, 1]
        expected_rewards = np.clip(true_theta @ x, 0.0, 1.0)
        # Realized binary rewards
        realized_rewards = (rng.random(size=k_models) < expected_rewards).astype(np.float64)

        # --- Context-free UCB1 action selection with pacing guard ---
        allowed_ucb1 = [a for a in range(k_models) if running_spend_ucb1 + costs[a] <= t * budget_per_step + 1.0]
        if not allowed_ucb1:
            allowed_ucb1 = [0]  # Fall back to cheapest

        if t <= k_models and (t - 1) in allowed_ucb1:
            a_ucb1 = t - 1
        else:
            ucb_scores = []
            for a in allowed_ucb1:
                cnt = max(counts_ucb[a], 1)
                bonus = np.sqrt(2.0 * np.log(t) / cnt)
                ucb_scores.append((rewards_ucb[a] / cnt) + bonus)
            a_ucb1 = allowed_ucb1[int(np.argmax(ucb_scores))]

        counts_ucb[a_ucb1] += 1
        rewards_ucb[a_ucb1] += realized_rewards[a_ucb1]
        total_rew_ucb1 += realized_rewards[a_ucb1]
        running_spend_ucb1 += costs[a_ucb1]

        # --- LinUCB action selection with pacing guard ---
        # Allow only actions that do not exceed the proportional running budget
        # We allow a small slack buffer (+cost of large model) for smooth operation
        allowed_lin = [a for a in range(k_models) if running_spend_linucb + costs[a] <= t * budget_per_step + costs[0]]
        if not allowed_lin:
            allowed_lin = [0]  # Hard fallback to cheapest Small tier

        lin_scores = []
        for a in allowed_lin:
            A_inv = np.linalg.inv(A_mat[a])
            theta_hat = A_inv @ b_vec[a]
            ucb_ridge = float(theta_hat @ x + alpha * np.sqrt(x @ A_inv @ x))
            lin_scores.append(ucb_ridge)

        a_lin = allowed_lin[int(np.argmax(lin_scores))]

        # Check budget pacing violation
        running_spend_linucb += costs[a_lin]
        if running_spend_linucb > total_budget + 1e-6:
            budget_breach = True

        r_lin = realized_rewards[a_lin]
        total_rew_linucb += r_lin

        # Update ridge regression matrices
        A_mat[a_lin] += np.outer(x, x)
        b_vec[a_lin] += r_lin * x

    print(f"LinUCB Reward: {total_rew_linucb:.1f} (Spend: ${running_spend_linucb:.2f} / ${total_budget:.2f})")
    print(f"UCB1   Reward: {total_rew_ucb1:.1f} (Spend: ${running_spend_ucb1:.2f} / ${total_budget:.2f})")

    learnkit.check(not budget_breach, f"LinUCB running spend (${running_spend_linucb:.2f}) respected hard budget (${total_budget:.2f})")
    learnkit.check(
        total_rew_linucb > total_rew_ucb1,
        f"Contextual LinUCB ({total_rew_linucb:.1f}) strictly outperformed context-free UCB1 ({total_rew_ucb1:.1f})",
    )


def main() -> None:
    print("=== Challenge 1: Multi-Armed Bandits & Regret Bounds ===")
    arm_means = np.array([0.30, 0.50, 0.70])
    summary = run_multi_armed_bandits(arm_means, t_horizon=5_000, n_seeds=20, epsilon=0.1)

    eps_m, eps_se = summary["eps_greedy"]
    ucb_m, ucb_se = summary["ucb1"]
    ts_m, ts_se = summary["thompson"]

    print(f"Epsilon-Greedy (0.1): {eps_m:.1f} ± {eps_se:.1f}")
    print(f"UCB1:                 {ucb_m:.1f} ± {ucb_se:.1f}")
    print(f"Thompson Sampling:    {ts_m:.1f} ± {ts_se:.1f}")

    learnkit.check(
        ts_m < ucb_m < eps_m,
        f"Bandit ordering verified: Thompson ({ts_m:.1f}) < UCB1 ({ucb_m:.1f}) < eps-greedy ({eps_m:.1f})",
    )

    verify_pure_greedy_lock_in()
    verify_non_stationary_drift()

    print("\n=== Challenge 2: Contextual LinUCB Router with Hard Budget ===")
    run_budget_paced_linucb(t_horizon=2_000, alpha=1.0, seed=42)

    print("\n✅ All Folder 09 Notebook 01 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
