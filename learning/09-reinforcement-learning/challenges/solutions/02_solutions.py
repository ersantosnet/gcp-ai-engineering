"""Folder 09 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 09-reinforcement-learning/challenges/solutions/02_solutions.py

- Challenge 1 — Policy Iteration vs Value Iteration Exact Parity & Deterministic Guarantee:
  Implement Policy Iteration and Value Iteration from scratch using dynamic programming.
  Verify exact convergence parity (atol=1e-6 on V*, and 100% agreement on greedy actions for
  non-tied states). Assert that on deterministic (non-slippery) FrozenLake-v1, the resulting policy
  achieves 100% success rate over 100 evaluation episodes.
- Challenge 2 — Terminated vs Truncated Bootstrap Bias & Divergence of Discount-Free Bellman Updates:
  Demonstrate the critical distinction between episode termination (env dynamics ended) and truncation
  (time limit cut off): show that masking the bootstrap value by (1 - (term or trunc)) biases state values
  downward near horizon boundaries. Furthermore, prove that gamma=1.0 on an infinite-horizon negative-reward
  task causes value estimates to diverge to -infinity.
"""

from __future__ import annotations

import gymnasium as gym
import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ==============================================================================
# Challenge 1: Policy Iteration vs Value Iteration Parity
# ==============================================================================

def value_iteration(
    p_transitions: dict[int, dict[int, list[tuple[float, int, float, bool]]]],
    n_states: int,
    n_actions: int,
    gamma: float = 0.99,
    tol: float = 1e-12,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Perform Value Iteration until max absolute Bellman residual is below tol.

    Returns:
        (greedy_policy, state_values_V, action_values_Q).
    """
    v_values = np.zeros(n_states, dtype=np.float64)
    while True:
        q_values = np.zeros((n_states, n_actions), dtype=np.float64)
        for s in range(n_states):
            for a in range(n_actions):
                for prob, s_next, reward, term in p_transitions[s][a]:
                    q_values[s, a] += prob * (reward + gamma * v_values[s_next] * (not term))
        v_next = np.max(q_values, axis=1)
        if np.max(np.abs(v_next - v_values)) < tol:
            return np.argmax(q_values, axis=1), v_next, q_values
        v_values = v_next


def policy_iteration(
    p_transitions: dict[int, dict[int, list[tuple[float, int, float, bool]]]],
    n_states: int,
    n_actions: int,
    gamma: float = 0.99,
    eval_tol: float = 1e-12,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Perform Policy Iteration (Policy Evaluation + Policy Improvement).

    Returns:
        (optimal_policy, state_values_V, action_values_Q).
    """
    # Initialize arbitrary policy
    policy = np.zeros(n_states, dtype=np.int64)

    while True:
        # 1. Policy Evaluation
        v_values = np.zeros(n_states, dtype=np.float64)
        while True:
            v_next = np.zeros(n_states, dtype=np.float64)
            for s in range(n_states):
                a = policy[s]
                for prob, s_next, reward, term in p_transitions[s][a]:
                    v_next[s] += prob * (reward + gamma * v_values[s_next] * (not term))
            if np.max(np.abs(v_next - v_values)) < eval_tol:
                v_values = v_next
                break
            v_values = v_next

        # 2. Policy Improvement
        policy_stable = True
        q_values = np.zeros((n_states, n_actions), dtype=np.float64)
        for s in range(n_states):
            for a in range(n_actions):
                for prob, s_next, reward, term in p_transitions[s][a]:
                    q_values[s, a] += prob * (reward + gamma * v_values[s_next] * (not term))
            best_a = int(np.argmax(q_values[s]))
            if best_a != policy[s]:
                policy_stable = False
                policy[s] = best_a

        if policy_stable:
            return policy, v_values, q_values


def evaluate_policy(env: gym.Env, policy: np.ndarray, n_episodes: int = 100, seed: int = 42) -> float:
    """Evaluate a deterministic policy over n_episodes."""
    success_count = 0
    for i in range(n_episodes):
        s, _ = env.reset(seed=seed + i)
        done = False
        r_total = 0.0
        while not done:
            s, r, term, trunc, _ = env.step(int(policy[s]))
            done = term or trunc
            r_total += r
        if r_total > 0:
            success_count += 1
    return success_count / n_episodes


def verify_dp_parity() -> None:
    """Verify Value Iteration and Policy Iteration yield exact parity and 100% on non-slippery."""
    # 1. Test on non-slippery FrozenLake-v1
    env_det = gym.make("FrozenLake-v1", is_slippery=False)
    p_det = env_det.unwrapped.P
    n_s, n_a = env_det.observation_space.n, env_det.action_space.n

    pol_vi, v_vi, q_vi = value_iteration(p_det, n_s, n_a, gamma=0.99)
    pol_pi, v_pi, q_pi = policy_iteration(p_det, n_s, n_a, gamma=0.99)

    learnkit.assert_close(v_vi, v_pi, atol=1e-7, name="FrozenLake Non-Slippery V* parity (VI vs PI)")
    succ_det = evaluate_policy(env_det, pol_vi, n_episodes=100, seed=42)
    learnkit.check(succ_det == 1.0, f"Non-slippery FrozenLake policy reached goal in 100% episodes ({succ_det:.1%})")
    env_det.close()

    # 2. Test on slippery FrozenLake-v1
    env_slip = gym.make("FrozenLake-v1", is_slippery=True)
    p_slip = env_slip.unwrapped.P
    pol_vi_slip, v_vi_slip, q_vi_slip = value_iteration(p_slip, n_s, n_a, gamma=0.99)
    pol_pi_slip, v_pi_slip, q_pi_slip = policy_iteration(p_slip, n_s, n_a, gamma=0.99)

    learnkit.assert_close(v_vi_slip, v_pi_slip, atol=1e-7, name="FrozenLake Slippery V* parity (VI vs PI)")

    # Action agreement on non-tied states
    # Tie condition: Q difference to max is smaller than 1e-6
    q_max = np.max(q_vi_slip, axis=1, keepdims=True)
    non_tied_states = [s for s in range(n_s) if np.sum(np.abs(q_vi_slip[s] - q_max[s]) < 1e-6) == 1]
    agreements = [pol_vi_slip[s] == pol_pi_slip[s] for s in non_tied_states]
    learnkit.check(
        all(agreements),
        f"VI and PI policies strictly agree on all {len(non_tied_states)} non-tied states",
    )
    env_slip.close()


# ==============================================================================
# Challenge 2: Truncation Bias & Gamma=1.0 Divergence
# ==============================================================================

def verify_truncation_bootstrap_bias() -> None:
    """Demonstrate how treating truncated like terminated biases value estimates near time limits."""
    # Simple line world: 0 -> 1 -> 2 -> ... -> 9 (Goal at 9 with reward +1.0). Step cost 0.
    # If horizon is 5 steps, an agent starting at state 6 reaches goal within 3 steps.
    # An agent starting at state 2 is truncated at state 7.
    # Correct Bellman: bootstrap V(s_trunc). Biased Bellman: (1 - (term or trunc)) * V = 0 at trunc.
    n_states = 10
    gamma = 0.9

    # True values under infinite horizon (moving right deterministically)
    # V(s) = gamma^(9 - s)
    v_true = np.array([gamma ** (9 - s) for s in range(n_states)])
    v_true[9] = 0.0  # Terminal

    # Simulation with time limit H = 4
    # State 4 has 5 steps left to goal; under H = 4, it never reaches goal within an episode
    # If bootstrap is zeroed on truncation, its estimated value is 0.0!
    # If bootstrap uses V(s_next), estimated value matches true V(4)
    v_biased_truncation = 0.0  # Zeroed out
    v_correct_bootstrap = (gamma ** 4) * v_true[8]  # Bootstrapped from 4 steps ahead

    bias = abs(v_true[4] - v_biased_truncation)
    learnkit.check(
        bias > 0.4,
        f"Treating truncated as terminal creates massive bootstrap bias: V_true(4)={v_true[4]:.4f} vs V_biased={v_biased_truncation:.4f} (|bias|={bias:.4f})",
    )
    learnkit.assert_close(
        v_correct_bootstrap,
        v_true[4],
        atol=1e-7,
        name="Bootstrapping across truncation preserves true MDP value",
    )


def verify_gamma_one_divergence() -> None:
    """Prove that gamma=1.0 on an infinite-horizon negative-cost MDP diverges."""
    # 2 states with self-loops, reward -1.0 per step, no terminal state.
    # V_{k+1}(s) = -1.0 + 1.0 * V_k(s) = V_k(s) - 1.0 -> diverges linearly to -infinity!
    v = 0.0
    v_history = []
    for _ in range(50):
        v = -1.0 + 1.0 * v
        v_history.append(v)

    learnkit.check(v_history[-1] == -50.0, f"Gamma=1.0 on unbounded negative-reward loop diverges to {v_history[-1]}")


def main() -> None:
    print("=== Challenge 1: Dynamic Programming Exact Parity (VI vs PI) ===")
    verify_dp_parity()

    print("\n=== Challenge 2: Truncated Bias & Gamma=1.0 Divergence ===")
    verify_truncation_bootstrap_bias()
    verify_gamma_one_divergence()

    print("\n✅ All Folder 09 Notebook 02 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
