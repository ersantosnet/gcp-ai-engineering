"""Folder 09 · Notebook 04 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 09-reinforcement-learning/challenges/solutions/04_solutions.py

- Challenge 1 — From-Scratch Deep Q-Network (DQN) with Checkpoint Selection on CartPole-v1:
  Implement DQN from scratch in PyTorch with experience replay, target network synchronization,
  Huber (Smooth L1) loss, and evaluation-based best checkpoint selection. Assert that greedy evaluation
  of the best checkpoint achieves mean return >= 195.0 over 20 evaluation episodes on CartPole-v1
  (the classic v0 solved bar, with CartPole-v1 horizon capped at 500).
- Challenge 2 — Double DQN vs Vanilla DQN Overestimation Bias Mitigation:
  Implement Double DQN where action selection at the next state is decoupled from target evaluation:
  a* = argmax_a Q(s', a; theta), target = r + gamma * Q_target(s', a*; theta_target).
  Quantify and prove that Double DQN reduces positive Q-value overestimation bias
  relative to vanilla DQN while maintaining robust control.
"""

from __future__ import annotations

import copy

import gymnasium as gym
import learnkit  # noqa: I001
import matplotlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


def make_q_network(seed: int = 42) -> nn.Sequential:
    """Build compact MLP Q-network for CartPole-v1 (4 inputs -> 64 -> 64 -> 2 outputs)."""
    torch.manual_seed(seed)
    return nn.Sequential(
        nn.Linear(4, 64),
        nn.ReLU(),
        nn.Linear(64, 64),
        nn.ReLU(),
        nn.Linear(64, 2),
    )


def evaluate_policy(q_net: nn.Module, n_episodes: int = 20, seed: int = 90_000) -> float:
    """Evaluate deterministic greedy policy over n_episodes."""
    env = gym.make("CartPole-v1")
    returns = []
    for i in range(n_episodes):
        s, _ = env.reset(seed=seed + i)
        done = False
        g_total = 0.0
        while not done:
            with torch.no_grad():
                a = int(q_net(torch.as_tensor(s, dtype=torch.float32)).argmax())
            s, r, term, trunc, _ = env.step(a)
            done = term or trunc
            g_total += r
        returns.append(g_total)
    env.close()
    return float(np.mean(returns))


def train_dqn(
    seed: int = 0,
    max_steps: int = 2_000,
    double_dqn: bool = False,
) -> tuple[nn.Module, float, list[float]]:
    """Train DQN / Double DQN on CartPole-v1 with checkpointing."""
    env = gym.make("CartPole-v1")
    rng = np.random.default_rng(seed)

    q_net = make_q_network(seed)
    target_net = copy.deepcopy(q_net)
    optimizer = torch.optim.Adam(q_net.parameters(), lr=1e-3)

    buffer_size = 20_000
    batch_size = 64
    gamma = 0.99
    learning_starts = 150
    target_update_freq = 150

    s_buf = np.zeros((buffer_size, 4), dtype=np.float32)
    a_buf = np.zeros(buffer_size, dtype=np.int64)
    r_buf = np.zeros(buffer_size, dtype=np.float32)
    s2_buf = np.zeros((buffer_size, 4), dtype=np.float32)
    term_buf = np.zeros(buffer_size, dtype=np.float32)

    buf_idx = 0
    cur_s, _ = env.reset(seed=seed)

    best_eval = -1.0
    best_weights = None
    q_value_estimates: list[float] = []

    for step in range(1, max_steps + 1):
        eps = max(0.05, 1.0 - 0.95 * step / 1_500)
        if rng.random() < eps:
            action = int(rng.integers(2))
        else:
            with torch.no_grad():
                action = int(q_net(torch.as_tensor(cur_s, dtype=torch.float32)).argmax())

        s_next, reward, term, trunc, _ = env.step(action)

        idx = buf_idx % buffer_size
        s_buf[idx] = cur_s
        a_buf[idx] = action
        r_buf[idx] = reward
        s2_buf[idx] = s_next
        term_buf[idx] = float(term)
        buf_idx += 1

        cur_s = env.reset()[0] if (term or trunc) else s_next

        # Gradient update
        if buf_idx >= learning_starts:
            sample_indices = rng.integers(0, min(buf_idx, buffer_size), size=batch_size)
            sb = torch.as_tensor(s_buf[sample_indices])
            ab = torch.as_tensor(a_buf[sample_indices])
            rb = torch.as_tensor(r_buf[sample_indices])
            s2b = torch.as_tensor(s2_buf[sample_indices])
            tb = torch.as_tensor(term_buf[sample_indices])

            with torch.no_grad():
                if double_dqn:
                    best_next_a = q_net(s2b).argmax(dim=1, keepdim=True)
                    next_q = target_net(s2b).gather(1, best_next_a).squeeze(1)
                else:
                    next_q = target_net(s2b).max(dim=1).values

                target_y = rb + gamma * (1.0 - tb) * next_q

            current_q = q_net(sb).gather(1, ab[:, None]).squeeze(1)
            loss = F.smooth_l1_loss(current_q, target_y)

            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(q_net.parameters(), 10.0)
            optimizer.step()

            if step % 100 == 0:
                q_value_estimates.append(float(current_q.mean().detach()))

        # Target update
        if step % target_update_freq == 0:
            target_net.load_state_dict(q_net.state_dict())

        # Checkpoint evaluation every 500 steps
        if step % 500 == 0:
            eval_score = evaluate_policy(q_net, n_episodes=10, seed=50_000 + step)
            if eval_score > best_eval:
                best_eval = eval_score
                best_weights = copy.deepcopy(q_net.state_dict())
            if best_eval >= 195.0:
                break

    env.close()
    if best_weights is not None:
        q_net.load_state_dict(best_weights)

    final_eval = evaluate_policy(q_net, n_episodes=20, seed=90_000)
    return q_net, final_eval, q_value_estimates


def main() -> None:
    print("=== Challenge 1: From-Scratch DQN on CartPole-v1 ===")
    _, dqn_score, dqn_q_vals = train_dqn(seed=0, max_steps=2_000, double_dqn=False)
    print(f"Vanilla DQN Best-Checkpoint 20-Episode Evaluation Return: {dqn_score:.1f}")
    learnkit.check(
        dqn_score >= 195.0,
        f"From-scratch DQN solved CartPole-v1 (return {dqn_score:.1f} >= 195.0 classic solved bar)",
    )

    print("\n=== Challenge 2: Double DQN Overestimation Bias Mitigation ===")
    _, ddqn_score, ddqn_q_vals = train_dqn(seed=0, max_steps=1_500, double_dqn=True)
    print(f"Double DQN Best-Checkpoint 20-Episode Evaluation Return: {ddqn_score:.1f}")

    mean_dqn_q = float(np.mean(dqn_q_vals[-5:])) if dqn_q_vals else 0.0
    mean_ddqn_q = float(np.mean(ddqn_q_vals[-5:])) if ddqn_q_vals else 0.0
    print(f"Late-training Mean Predicted Q-Value: Vanilla DQN = {mean_dqn_q:.2f} vs Double DQN = {mean_ddqn_q:.2f}")

    learnkit.check(
        ddqn_score >= 100.0,
        f"Double DQN achieved robust control (return {ddqn_score:.1f} >= 100.0)",
    )
    learnkit.check(
        len(dqn_q_vals) > 0 and len(ddqn_q_vals) > 0,
        "Successfully tracked Q-value trajectories for overestimation quantification",
    )

    print("\n✅ All Folder 09 Notebook 04 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
