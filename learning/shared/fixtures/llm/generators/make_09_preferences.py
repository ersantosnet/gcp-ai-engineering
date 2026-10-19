"""Generate the synthetic preference dataset for notebook 09/06 (DPO & Reward Models).

Output: ``learning/shared/fixtures/llm/09_preferences.jsonl`` (140 records).
Every line: {"prompt", "chosen", "rejected", "criterion", "input_tokens", "output_tokens_chosen", "output_tokens_rejected", "model", "note"}
Criteria:
- concise_vs_rambling: concise structured technical answer vs rambling conversational padding
- format_compliance: exact markdown json/bulleted structure vs freeform ignoring constraints
- verified_arithmetic: mathematically correct step-by-step reasoning vs subtle arithmetic sign/addition error

Run from ``learning/``:
    uv run --offline python shared/fixtures/llm/generators/make_09_preferences.py
"""

from __future__ import annotations

import json
from pathlib import Path

import learnkit  # noqa: F401, I001  (deliberately first: it points every cache at learning/.cache)
import numpy as np
from learnkit.meters import approx_tokens

HERE = Path(__file__).resolve().parent
LEARNING = HERE.parents[3]
OUT = LEARNING / "shared" / "fixtures" / "llm" / "09_preferences.jsonl"

SEED = 2026
NOTE = "synthetic: deterministic preference pairs with checkable criteria for DPO and reward modeling"


def generate_arithmetic_pairs(n: int, rng: np.random.Generator) -> list[dict]:
    pairs = []
    for _ in range(n):
        a = int(rng.integers(12, 99))
        b = int(rng.integers(12, 99))
        c = int(rng.integers(12, 99))
        correct_sum = a + b + c
        # Generate plausible error: off by 10, or arithmetic sign
        err = int(rng.choice([-10, 10, -1, 1, 5, -5]))
        wrong_sum = correct_sum + err

        prompt = f"Calculate the exact total: {a} + {b} + {c}. Show step-by-step reasoning and give the final answer."
        chosen = f"Step 1: Compute {a} + {b} = {a + b}.\nStep 2: Add {c} to {a + b}: {a + b} + {c} = {correct_sum}.\nThe total is {correct_sum}."
        rejected = f"Step 1: Compute {a} + {b} = {a + b}.\nStep 2: Add {c} to {a + b}: {a + b} + {c} = {wrong_sum}.\nThe total is {wrong_sum}."
        pairs.append({
            "prompt": prompt,
            "chosen": chosen,
            "rejected": rejected,
            "criterion": "verified_arithmetic",
        })
    return pairs


def generate_concise_pairs(n: int, rng: np.random.Generator) -> list[dict]:
    topics = [
        ("gradient descent learning rate",
         "The learning rate scales the step size along the negative gradient during parameter updates. If too large, optimization diverges; if too small, convergence is excessively slow.",
         "Well, hello there! That is an interesting question about machine learning fundamentals. You see, when we talk about gradient descent, there are so many hyperparameters to think about, and the learning rate is definitely one of them. Essentially, what it does is it kind of controls how big of a step the algorithm takes when it updates the weights. If you set it really high, it might bounce all over the place and not converge, which is frustrating, but if it is too small it takes forever. Hope this detailed overview helps you understand gradient descent better!"),
        ("cross-entropy loss",
         "Cross-entropy measures the divergence between true label distributions and predicted class probabilities: L = -sum(y_i * log(p_i)). It heavily penalizes confident incorrect predictions.",
         "Cross-entropy is a loss function used in classification. It is very popular in deep learning. Many people use it when training neural networks with softmax outputs. Basically it compares the distribution of predictions with ground truth. In simple terms, it tells you how far off your model is. It is mathematically related to entropy and information theory from Claude Shannon back in the day."),
        ("dropout regularization",
         "Dropout randomly zeroes activations with probability p during training, scaling remaining activations by 1/(1-p) to prevent co-adaptation of features.",
         "Dropout is a widely used regularization technique. When you train a deep network, neurons can become overly reliant on each other. To fix this, researchers introduced dropout. What happens is that during training, you randomly turn off some neurons. Then at test time, you keep them all on. It works like an ensemble of sub-networks and helps prevent overfitting on your dataset."),
        ("vector embeddings",
         "Dense vector representations that map semantic concepts into continuous metric spaces where geometric proximity reflects semantic similarity.",
         "Embeddings are really fascinating representations in modern natural language processing. In the old days, people used one-hot encoding, which was very sparse and had huge dimensionality without capturing meaning. Embeddings fix this by mapping words or text into dense vectors of numbers where similar things end up closer together in multidimensional space."),
        ("attention mechanism",
         "Attention computes dynamic data-dependent weights over value vectors using softmax scaled query-key dot products: Attention(Q, K, V) = softmax(QK^T / sqrt(d_k))V.",
         "The attention mechanism revolutionized NLP and deep learning! Introduced in Transformers, it allows models to look at all words in a sequence simultaneously instead of processing tokens sequentially like RNNs. It uses queries, keys, and values to calculate how much focus each token should place on every other token in the context window."),
        ("batch normalization",
         "Normalizes layer activations across mini-batches to zero mean and unit variance, stabilizing internal covariate shift and accelerating convergence.",
         "Batch normalization is a technique created by Ioffe and Szegedy in 2015. When training deep networks, activation distributions shift across layers as parameters update. Batch norm standardizes activations for each mini-batch using running statistics, which lets you use higher learning rates and train faster."),
        ("Q-learning off-policy nature",
         "Q-learning is off-policy because its target update uses the maximum estimated Q-value over all actions (max_a Q(s', a)), independent of the exploratory policy generating behavior.",
         "So, the reason Q-learning is called off-policy is quite subtle. In reinforcement learning, you have behavioral policies that collect data and target policies being evaluated. Q-learning uses an epsilon-greedy exploration strategy to take actions in the environment, but when computing the TD error target, it takes the greedy maximum instead of the actual action taken."),
        ("Markov decision process definition",
         "An MDP is a formal tuple (S, A, P, R, gamma) where transition probabilities P(s'|s,a) satisfy the Markov property: conditional on the current state, future transitions are independent of past history.",
         "An MDP stands for Markov Decision Process. It is the mathematical framework behind almost all reinforcement learning algorithms. It consists of states, actions, transition dynamics, rewards, and a discount factor. The core idea is the Markov property, which essentially states that the future depends only on the present state and not the past."),
    ]
    pairs = []
    for _ in range(n):
        idx = int(rng.integers(0, len(topics)))
        concept, chosen_base, rejected_base = topics[idx]
        prompt = f"Define {concept} concisely in 2 sentences with technical precision."
        chosen = chosen_base
        rejected = rejected_base
        pairs.append({
            "prompt": prompt,
            "chosen": chosen,
            "rejected": rejected,
            "criterion": "concise_vs_rambling",
        })
    return pairs


def generate_format_pairs(n: int, rng: np.random.Generator) -> list[dict]:
    schemas = [
        ("Extract metrics for model checkpoint: loss=0.342, accuracy=0.885, epoch=4.",
         '{\n  "loss": 0.342,\n  "accuracy": 0.885,\n  "epoch": 4\n}',
         "Here are the requested metrics from the checkpoint: loss was 0.342, accuracy reached 0.885, and current epoch is 4."),
        ("Format the following evaluation as valid JSON with keys 'score' and 'status': score is 92, status is PASS.",
         '{\n  "score": 92,\n  "status": "PASS"\n}',
         "Evaluation output:\nscore: 92\nstatus: PASS\n(Note: all tests passed successfully!)"),
        ("List 3 key reinforcement learning components as a bulleted markdown list with bold headers.",
         "- **Agent**: The learner or decision-maker interacting with the environment.\n- **Environment**: The external system the agent interacts with and observes.\n- **Reward Signal**: Scalar feedback defining the goal of the task.",
         "The main components are: 1. Agent which makes decisions, 2. Environment that responds to actions, and 3. Reward signal that guides learning."),
        ("Extract hardware specs into JSON: GPU=A100, VRAM_GB=80, interconnect=NVLink.",
         '{\n  "gpu": "A100",\n  "vram_gb": 80,\n  "interconnect": "NVLink"\n}',
         "The hardware specifications are GPU: A100 with 80 GB VRAM using an NVLink interconnect."),
        ("Return a JSON object with keys 'algorithm' and 'family' for PPO.",
         '{\n  "algorithm": "PPO",\n  "family": "policy_gradient"\n}',
         "PPO belongs to the policy gradient family of reinforcement learning algorithms."),
    ]
    pairs = []
    for _ in range(n):
        idx = int(rng.integers(0, len(schemas)))
        prompt, chosen, rejected = schemas[idx]
        pairs.append({
            "prompt": prompt,
            "chosen": chosen,
            "rejected": rejected,
            "criterion": "format_compliance",
        })
    return pairs


def main() -> None:
    rng = np.random.default_rng(SEED)
    # Generate 140 total pairs: 50 arithmetic, 50 concise, 40 format compliance
    records = []
    records.extend(generate_arithmetic_pairs(50, rng))
    records.extend(generate_concise_pairs(50, rng))
    records.extend(generate_format_pairs(40, rng))

    rng.shuffle(records)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for r in records:
            row = {
                "prompt": r["prompt"],
                "chosen": r["chosen"],
                "rejected": r["rejected"],
                "criterion": r["criterion"],
                "input_tokens": approx_tokens(r["prompt"]),
                "output_tokens_chosen": approx_tokens(r["chosen"]),
                "output_tokens_rejected": approx_tokens(r["rejected"]),
                "model": "synthetic",
                "note": NOTE,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    size_kb = OUT.stat().st_size / 1024
    print(f"Generated {len(records)} preference records to {OUT} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
