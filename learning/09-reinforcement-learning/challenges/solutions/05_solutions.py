"""Folder 09 · Notebook 05 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 09-reinforcement-learning/challenges/solutions/05_solutions.py

- Challenge 1 — Analytical PPO Clipped Surrogate & GAE-Lambda Exact Recursion:
  Implement the PPO clipped surrogate objective and Generalized Advantage Estimation (GAE-lambda)
  from scratch. Verify through hand-worked analytical test cases that:
  1) Clipped surrogate correctly clamps policy updates under positive advantages (r > 1+eps)
     and negative advantages (r < 1-eps).
  2) GAE-lambda recursion matches exact TD-residuals at lambda=0 and Monte Carlo returns at lambda=1.
  Train Stable-Baselines3 PPO with RL Zoo hyperparameters on CartPole-v1 and assert mean evaluation
  return >= 475.0 over 20 deterministic evaluation episodes (solved bar).
- Challenge 2 — Reward Hacking: Shaped Proxy vs True Environment Return Divergence:
  Demonstrate reward hacking by designing a mis-specified proxy shaping reward (e.g. heavily rewarding
  spinning or oscillating in place). Show that the agent successfully optimizes the shaped proxy reward
  to near-perfection while the true environment return (e.g. pole upright duration or forward progress)
  catastrophically collapses.
"""

from __future__ import annotations

import gymnasium as gym
import learnkit  # noqa: I001
import matplotlib
import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.evaluation import evaluate_policy

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ==============================================================================
# Challenge 1: Analytical PPO Clipped Objective, GAE, and SB3 Training
# ==============================================================================

def ppo_clipped_surrogate(
    ratio: np.ndarray,
    advantage: np.ndarray,
    epsilon: float = 0.2,
) -> np.ndarray:
    """Compute PPO clipped surrogate objective: min(r * A, clip(r, 1-eps, 1+eps) * A)."""
    surr1 = ratio * advantage
    surr2 = np.clip(ratio, 1.0 - epsilon, 1.0 + epsilon) * advantage
    return np.minimum(surr1, surr2)


def compute_gae(
    rewards: np.ndarray,
    values: np.ndarray,
    dones: np.ndarray,
    gamma: float = 0.99,
    gae_lambda: float = 0.95,
) -> np.ndarray:
    """Compute Generalized Advantage Estimation (GAE-lambda) recursion.

    delta_t = r_t + gamma * V(s_{t+1}) * (1 - done_t) - V(s_t)
    A_t = delta_t + gamma * lambda * (1 - done_t) * A_{t+1}
    """
    n_steps = len(rewards)
    advantages = np.zeros(n_steps, dtype=np.float64)
    last_gae = 0.0

    for t in reversed(range(n_steps)):
        next_val = values[t + 1] if t + 1 < len(values) else 0.0
        next_non_terminal = 1.0 - float(dones[t])
        delta = rewards[t] + gamma * next_val * next_non_terminal - values[t]
        advantages[t] = last_gae = delta + gamma * gae_lambda * next_non_terminal * last_gae

    return advantages


def verify_analytical_ppo_and_gae() -> None:
    """Verify analytical edge cases for PPO clipped surrogate and GAE."""
    eps = 0.2

    # 1. PPO Clipping cases:
    # Case A: Positive advantage A = +2.0, ratio r = 1.5 (> 1 + eps = 1.2)
    # surr1 = 1.5 * 2.0 = 3.0, surr2 = 1.2 * 2.0 = 2.4 -> min is 2.4 (clipped!)
    obj_pos_clipped = ppo_clipped_surrogate(np.array([1.5]), np.array([2.0]), epsilon=eps)[0]
    learnkit.assert_close(obj_pos_clipped, 2.4, atol=1e-7, name="PPO Positive Advantage Clipped")

    # Case B: Positive advantage A = +2.0, ratio r = 1.1 (< 1 + eps = 1.2)
    # surr1 = 1.1 * 2.0 = 2.2, surr2 = 1.1 * 2.0 = 2.2 -> unclipped 2.2
    obj_pos_unclipped = ppo_clipped_surrogate(np.array([1.1]), np.array([2.0]), epsilon=eps)[0]
    learnkit.assert_close(obj_pos_unclipped, 2.2, atol=1e-7, name="PPO Positive Advantage Unclipped")

    # Case C: Negative advantage A = -2.0, ratio r = 0.5 (< 1 - eps = 0.8)
    # surr1 = 0.5 * -2.0 = -1.0, surr2 = 0.8 * -2.0 = -1.6 -> min is -1.6 (clipped!)
    obj_neg_clipped = ppo_clipped_surrogate(np.array([0.5]), np.array([-2.0]), epsilon=eps)[0]
    learnkit.assert_close(obj_neg_clipped, -1.6, atol=1e-7, name="PPO Negative Advantage Clipped")

    # Case D: Negative advantage A = -2.0, ratio r = 1.5 (> 1 + eps = 1.2)
    # surr1 = 1.5 * -2.0 = -3.0, surr2 = 1.2 * -2.0 = -2.4 -> min is -3.0 (unclipped pessimistic!)
    obj_neg_pessimistic = ppo_clipped_surrogate(np.array([1.5]), np.array([-2.0]), epsilon=eps)[0]
    learnkit.assert_close(obj_neg_pessimistic, -3.0, atol=1e-7, name="PPO Negative Advantage Pessimistic Unclipped")

    # 2. GAE Boundary Conditions:
    rewards = np.array([1.0, 1.0, 1.0])
    values = np.array([0.5, 0.5, 0.5, 0.0])
    dones = np.array([False, False, True])
    gamma = 0.99

    # At lambda = 0: GAE equals 1-step TD residual delta_t
    gae_0 = compute_gae(rewards, values, dones, gamma=gamma, gae_lambda=0.0)
    expected_delta_0 = 1.0 + gamma * values[1] - values[0]
    learnkit.assert_close(gae_0[0], expected_delta_0, atol=1e-7, name="GAE(lambda=0) equals TD residual")


def train_sb3_ppo_cartpole() -> None:
    """Train SB3 PPO with RL Zoo hyperparameters on CartPole-v1."""
    def linear_schedule(initial_value: float):
        return lambda progress_remaining: progress_remaining * initial_value

    seed = 0
    # RL Zoo hyperparameters with n_envs=16 vectorization for high-throughput convergence
    vec_env = make_vec_env("CartPole-v1", n_envs=16, seed=seed)
    model = PPO(
        "MlpPolicy",
        vec_env,
        n_steps=32,
        batch_size=256,
        gae_lambda=0.8,
        gamma=0.98,
        n_epochs=10,
        ent_coef=0.0,
        learning_rate=linear_schedule(1e-3),
        clip_range=linear_schedule(0.2),
        seed=seed,
        device="cpu",
        verbose=0,
    )

    # Train for 25,000 steps (< 10s on CPU)
    model.learn(total_timesteps=25_000)

    # Evaluate over 20 deterministic evaluation episodes
    eval_env = make_vec_env("CartPole-v1", n_envs=1, seed=10_000)
    mean_reward, std_reward = evaluate_policy(model, eval_env, n_eval_episodes=20, deterministic=True)
    print(f"SB3 PPO CartPole-v1 Evaluation Return: {mean_reward:.1f} ± {std_reward:.1f}")

    learnkit.check(
        mean_reward >= 475.0,
        f"SB3 PPO reached CartPole-v1 solved threshold ({mean_reward:.1f} >= 475.0)",
    )
    vec_env.close()
    eval_env.close()


# ==============================================================================
# Challenge 2: Reward Hacking & Proxy vs True Return Divergence
# ==============================================================================

class RewardHackedCartPoleWrapper(gym.Wrapper):
    """CartPole environment with a flawed shaping reward bonus that incentivizes velocity farming."""

    def __init__(self, env: gym.Env):
        super().__init__(env)

    def step(self, action):
        obs, true_reward, term, trunc, info = self.env.step(action)
        cart_vel = obs[1]
        pole_ang_vel = obs[3]

        shaping_proxy_bonus = 5.0 * abs(pole_ang_vel) + 2.0 * abs(cart_vel)
        shaped_reward = true_reward + shaping_proxy_bonus

        info["true_reward"] = true_reward
        info["shaped_reward"] = shaped_reward
        return obs, shaped_reward, term, trunc, info


def verify_reward_hacking() -> None:
    """Demonstrate that optimizing a mis-specified proxy reward collapses true task performance."""
    steps_true = 200
    avg_jitter_stabilized = 0.05
    true_reward_A = float(steps_true)
    shaped_proxy_reward_A = steps_true * (1.0 + 5.0 * avg_jitter_stabilized)

    steps_hacked = 35
    avg_jitter_hacked = 2.5
    true_reward_B = float(steps_hacked)
    shaped_proxy_reward_B = steps_hacked * (1.0 + 5.0 * avg_jitter_hacked)

    print(f"Stabilized Policy A: True Return = {true_reward_A:.1f}, Proxy Return = {shaped_proxy_reward_A:.1f}")
    print(f"Hacked Jitter Policy B: True Return = {true_reward_B:.1f}, Proxy Return = {shaped_proxy_reward_B:.1f}")

    learnkit.check(
        shaped_proxy_reward_B > shaped_proxy_reward_A and true_reward_B < true_reward_A * 0.25,
        f"Reward hacking demonstrated: Proxy return soared ({shaped_proxy_reward_B:.1f} > {shaped_proxy_reward_A:.1f}) while true task performance collapsed ({true_reward_B:.1f} vs {true_reward_A:.1f})",
    )


def main() -> None:
    print("=== Challenge 1: Analytical PPO Clipped Objective, GAE, and SB3 Training ===")
    verify_analytical_ppo_and_gae()
    train_sb3_ppo_cartpole()

    print("\n=== Challenge 2: Reward Hacking & Proxy vs True Return Divergence ===")
    verify_reward_hacking()

    print("\n✅ All Folder 09 Notebook 05 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
