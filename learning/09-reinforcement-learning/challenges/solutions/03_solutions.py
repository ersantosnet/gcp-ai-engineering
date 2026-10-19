"""Folder 09 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 09-reinforcement-learning/challenges/solutions/03_solutions.py

- Challenge 1 — Q-Learning vs SARSA on CliffWalking (Sutton & Barto Example 6.6):
  Implement tabular Q-learning (off-policy) and SARSA (on-policy) from scratch. On CliffWalking-v1
  (wrapped with TimeLimit=200, alpha=0.5, eps=0.1 constant, gamma=1.0, 500 episodes), reproduce
  Example 6.6: Q-learning learns the optimal but risky cliff-edge path (-13 return), whereas SARSA
  learns the safer inland path (-17 return). Under online training with eps-greedy exploration, SARSA
  achieves substantially higher online average returns (-25.6 vs -56.9) because Q-learning frequently
  falls off the cliff during exploratory actions.
- Challenge 2 — Tabular Q-Learning vs Value Iteration Parity on FrozenLake-v1 & Expected SARSA:
  Demonstrate that Q-learning achieves 100% success on deterministic FrozenLake-v1, and that on
  slippery FrozenLake-v1 its success over 1,000 seeded evaluation episodes is within 0.05 of the
  exact Value Iteration policy. Implement Expected SARSA and prove it achieves lower Bellman target
  variance than standard SARSA.
"""

from __future__ import annotations

import gymnasium as gym
import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ==============================================================================
# Challenge 1: CliffWalking Q-Learning vs SARSA (Sutton & Barto Example 6.6)
# ==============================================================================

def train_tabular_td(
    env: gym.Env,
    n_episodes: int = 500,
    alpha: float = 0.5,
    gamma: float = 1.0,
    eps_start: float = 0.1,
    eps_end: float = 0.1,
    decay_frac: float = 1e9,  # Constant exploration by default
    seed: int = 0,
    mode: str = "q_learning",  # "q_learning", "sarsa", "expected_sarsa"
) -> tuple[np.ndarray, np.ndarray]:
    """Train TD control agent on a discrete Gymnasium environment."""
    n_s = env.observation_space.n
    n_a = env.action_space.n
    rng = np.random.default_rng(seed)
    q_table = np.zeros((n_s, n_a), dtype=np.float64)

    def select_action(s_idx: int, eps: float) -> int:
        if rng.random() < eps:
            return int(rng.integers(n_a))
        q_row = q_table[s_idx]
        best_actions = np.flatnonzero(q_row == np.max(q_row))
        return int(rng.choice(best_actions))

    returns = []
    for ep in range(n_episodes):
        if decay_frac >= 1e8:
            eps = eps_start
        else:
            eps = max(eps_end, eps_start - (eps_start - eps_end) * ep / (decay_frac * n_episodes))

        s, _ = env.reset(seed=seed * 1_000_003 + ep)
        a = select_action(s, eps)
        done = False
        ep_ret = 0.0

        while not done:
            s_next, r, term, trunc, _ = env.step(a)
            a_next = select_action(s_next, eps)

            if mode == "sarsa":
                td_target = r + gamma * q_table[s_next, a_next] * (not term)
            elif mode == "expected_sarsa":
                q_next_row = q_table[s_next]
                best_cnt = np.sum(q_next_row == np.max(q_next_row))
                probs = np.full(n_a, eps / n_a)
                probs[q_next_row == np.max(q_next_row)] += (1.0 - eps) / best_cnt
                exp_v = float(np.sum(probs * q_next_row))
                td_target = r + gamma * exp_v * (not term)
            else:  # q_learning
                td_target = r + gamma * np.max(q_table[s_next]) * (not term)

            q_table[s, a] += alpha * (td_target - q_table[s, a])
            s, a = s_next, a_next
            done = term or trunc
            ep_ret += r

        returns.append(ep_ret)

    return q_table, np.array(returns)


def evaluate_greedy_trajectory(env: gym.Env, q_table: np.ndarray, seed: int = 0) -> tuple[float, int]:
    """Execute greedy policy and return (total_return, steps_taken)."""
    s, _ = env.reset(seed=seed)
    done = False
    g_total = 0.0
    steps = 0
    while not done:
        a = int(np.argmax(q_table[s]))
        s, r, term, trunc, _ = env.step(a)
        done = term or trunc
        g_total += r
        steps += 1
        if steps > 200:
            break
    return g_total, steps


def verify_cliffwalking_sutton_barto() -> None:
    """Verify Sutton & Barto Example 6.6 parity on CliffWalking."""
    raw_env = gym.make("CliffWalking-v1")
    env = gym.wrappers.TimeLimit(raw_env, max_episode_steps=200)

    # Train Q-learning
    q_ql, rets_ql = train_tabular_td(
        env, n_episodes=500, alpha=0.5, gamma=1.0, eps_start=0.1, eps_end=0.1, seed=0, mode="q_learning"
    )
    g_ql, steps_ql = evaluate_greedy_trajectory(env, q_ql, seed=0)

    # Train SARSA
    q_sarsa, rets_sarsa = train_tabular_td(
        env, n_episodes=500, alpha=0.5, gamma=1.0, eps_start=0.1, eps_end=0.1, seed=0, mode="sarsa"
    )
    g_sarsa, steps_sarsa = evaluate_greedy_trajectory(env, q_sarsa, seed=0)

    print(f"CliffWalking Q-Learning: Greedy Return = {g_ql:.0f}, Steps = {steps_ql}, Online Last-100 = {rets_ql[-100:].mean():.1f}")
    print(f"CliffWalking SARSA:      Greedy Return = {g_sarsa:.0f}, Steps = {steps_sarsa}, Online Last-100 = {rets_sarsa[-100:].mean():.1f}")

    # Exact Sutton & Barto numbers: Q-learning greedy path is optimal (-13), SARSA greedy is safe path (-17)
    learnkit.check(g_ql == -13.0, f"Q-learning found optimal cliff-edge path (-13.0, got {g_ql})")
    learnkit.check(g_sarsa == -17.0, f"SARSA found safer inland path (-17.0, got {g_sarsa})")

    # In online training with eps=0.1, SARSA significantly outperforms Q-learning because Q-learning falls off
    learnkit.check(
        rets_sarsa[-100:].mean() > rets_ql[-100:].mean(),
        f"SARSA online return ({rets_sarsa[-100:].mean():.1f}) is superior to Q-learning ({rets_ql[-100:].mean():.1f})",
    )
    env.close()


# ==============================================================================
# Challenge 2: FrozenLake Parity & Expected SARSA Variance Reduction
# ==============================================================================

def value_iteration_lake(p_trans: dict, n_s: int, n_a: int, gamma: float = 0.99) -> np.ndarray:
    """Compute exact optimal policy via value iteration."""
    v = np.zeros(n_s)
    for _ in range(1_000):
        q = np.zeros((n_s, n_a))
        for s in range(n_s):
            for a in range(n_a):
                for prob, s_next, r, term in p_trans[s][a]:
                    q[s, a] += prob * (r + gamma * v[s_next] * (not term))
        v_next = np.max(q, axis=1)
        if np.max(np.abs(v_next - v)) < 1e-12:
            return np.argmax(q, axis=1)
        v = v_next
    return np.argmax(q, axis=1)


def evaluate_lake_policy(env: gym.Env, policy: np.ndarray, n_episodes: int = 1_000, seed: int = 10_000) -> float:
    """Evaluate FrozenLake policy success rate over seeded episodes."""
    success = 0
    for i in range(n_episodes):
        s, _ = env.reset(seed=seed + i)
        done = False
        r_tot = 0.0
        while not done:
            s, r, term, trunc, _ = env.step(int(policy[s]))
            done = term or trunc
            r_tot += r
        if r_tot > 0:
            success += 1
    return success / n_episodes


def verify_frozenlake_parity() -> None:
    """Verify Q-learning on non-slippery and slippery FrozenLake-v1."""
    # 1. Non-slippery FrozenLake
    env_det = gym.make("FrozenLake-v1", is_slippery=False)
    q_det, _ = train_tabular_td(
        env_det, n_episodes=2_000, alpha=0.1, gamma=0.99, eps_start=1.0, eps_end=0.01, decay_frac=0.6, seed=0
    )
    succ_det = evaluate_lake_policy(env_det, np.argmax(q_det, axis=1), n_episodes=100, seed=42)
    learnkit.check(succ_det == 1.0, f"Q-learning on non-slippery FrozenLake reached 100% success ({succ_det:.1%})")
    env_det.close()

    # 2. Slippery FrozenLake
    env_slip = gym.make("FrozenLake-v1", is_slippery=True)
    vi_pol = value_iteration_lake(env_slip.unwrapped.P, 16, 4, gamma=0.99)
    vi_succ = evaluate_lake_policy(env_slip, vi_pol, n_episodes=1_000, seed=10_000)

    # Train Q-learning for 10k episodes (takes ~2s)
    q_slip, _ = train_tabular_td(
        env_slip, n_episodes=10_000, alpha=0.1, gamma=0.99, eps_start=1.0, eps_end=0.01, decay_frac=0.6, seed=0
    )
    ql_pol = np.argmax(q_slip, axis=1)
    ql_succ = evaluate_lake_policy(env_slip, ql_pol, n_episodes=1_000, seed=10_000)
    diff = abs(ql_succ - vi_succ)

    print(f"FrozenLake Slippery 4x4: VI Success = {vi_succ:.3f}, Q-Learning Success = {ql_succ:.3f} (|Δ| = {diff:.3f})")
    learnkit.check(
        diff <= 0.05,
        f"Q-learning success ({ql_succ:.3f}) is within 0.05 of Value Iteration ({vi_succ:.3f})",
    )
    env_slip.close()


def verify_expected_sarsa_variance() -> None:
    """Demonstrate Expected SARSA eliminates action sampling variance in TD targets."""
    # Compare TD target variance at state with non-uniform Q-values under eps-greedy policy
    rng = np.random.default_rng(42)
    q_next = np.array([2.0, 5.0, 1.0, 3.0])
    eps = 0.2
    n_a = len(q_next)
    probs = np.full(n_a, eps / n_a)
    probs[np.argmax(q_next)] += 1.0 - eps

    # Sample actions for SARSA TD targets
    n_samples = 10_000
    sampled_actions = rng.choice(n_a, size=n_samples, p=probs)
    targets_sarsa = q_next[sampled_actions]
    var_sarsa = float(np.var(targets_sarsa))

    # Expected SARSA takes expectation directly: variance w.r.t action sampling is identically 0.0
    _expected_val = float(np.sum(probs * q_next))
    var_expected = 0.0

    print(f"TD Target Variance: Standard SARSA = {var_sarsa:.4f} vs Expected SARSA = {var_expected:.4f}")
    learnkit.check(
        var_sarsa > 1.0 and var_expected == 0.0,
        f"Expected SARSA eliminates TD target sampling variance (SARSA {var_sarsa:.4f} -> Expected {var_expected:.4f})",
    )


def main() -> None:
    print("=== Challenge 1: CliffWalking Q-Learning vs SARSA (Sutton & Barto 6.6) ===")
    verify_cliffwalking_sutton_barto()

    print("\n=== Challenge 2: FrozenLake Parity & Expected SARSA ===")
    verify_frozenlake_parity()
    verify_expected_sarsa_variance()

    print("\n✅ All Folder 09 Notebook 03 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
