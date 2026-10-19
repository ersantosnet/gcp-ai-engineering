"""Folder 10 · Notebook 06 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 10-nlp-foundations/challenges/solutions/06_solutions.py

- Challenge 1 — Temperature Scaling Calibration & Expected Calibration Error (ECE):
  Implement post-hoc temperature scaling on validation logits using L-BFGS to minimize
  Negative Log Likelihood. Implement an ECE (Expected Calibration Error) calculator with 10 bins.
  Verify that temperature scaling strictly reduces ECE without altering model classification accuracy.
- Challenge 2 — Rule-Augmented Adaptive Cascade with Critical Keyword Bypass:
  Build a hybrid router where incoming queries containing high-risk keywords ("lawsuit", "subpoena",
  "emergency", "fraud") immediately bypass the student encoder and route to the LLM teacher,
  regardless of confidence score. Verify that 100% of high-risk queries are escalated while
  routine high-confidence queries remain on the fast, cheap encoder path.
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Expected Calibration Error (ECE) and Temperature Scaling
# ---------------------------------------------------------------------------------------------------------------------
def compute_ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    """Compute Expected Calibration Error (ECE) across M equally spaced probability bins."""
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == labels).astype(float)

    bin_boundaries = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0

    for i in range(n_bins):
        bin_lower = bin_boundaries[i]
        bin_upper = bin_boundaries[i + 1]

        # Samples within this confidence bin
        in_bin = (confidences > bin_lower) & (confidences <= bin_upper)
        prop_in_bin = np.mean(in_bin)

        if prop_in_bin > 0:
            bin_acc = np.mean(accuracies[in_bin])
            bin_conf = np.mean(confidences[in_bin])
            ece += prop_in_bin * np.abs(bin_acc - bin_conf)

    return float(ece)


def fit_temperature_scaling(val_logits: torch.Tensor, val_labels: torch.Tensor) -> float:
    """Fit a single scalar temperature T > 0 using L-BFGS to minimize NLL on validation set."""
    temperature = nn.Parameter(torch.ones(1) * 1.5)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.LBFGS([temperature], lr=0.01, max_iter=50)

    def closure():
        optimizer.zero_grad()
        loss = criterion(val_logits / temperature, val_labels)
        loss.backward()
        return loss

    optimizer.step(closure)
    return float(temperature.item())


print("--- Challenge 1: Temperature Scaling & ECE ---")
# Synthesize validation logits: overconfident classifier with saturated logits
torch.manual_seed(42)
N_VAL = 200
true_labels = torch.randint(0, 3, (N_VAL,))
# Overconfident logits: scaled by 5.0 to simulate model overconfidence
raw_logits = torch.randn(N_VAL, 3) * 5.0
# Bias the correct class to maintain ~80% accuracy
for i in range(N_VAL):
    if torch.rand(1).item() < 0.80:
        raw_logits[i, true_labels[i]] += 4.0

uncal_probs = F.softmax(raw_logits, dim=-1).numpy()
uncal_ece = compute_ece(uncal_probs, true_labels.numpy())
uncal_acc = float(np.mean(np.argmax(uncal_probs, axis=1) == true_labels.numpy()))

print(f"Uncalibrated Model -> Accuracy: {uncal_acc:.1%}, ECE: {uncal_ece:.4f}")

# Fit temperature scaling
t_opt = fit_temperature_scaling(raw_logits, true_labels)
print(f"Optimal Temperature T: {t_opt:.3f}")

cal_logits = raw_logits / t_opt
cal_probs = F.softmax(cal_logits, dim=-1).numpy()
cal_ece = compute_ece(cal_probs, true_labels.numpy())
cal_acc = float(np.mean(np.argmax(cal_probs, axis=1) == true_labels.numpy()))

print(f"Calibrated Model   -> Accuracy: {cal_acc:.1%}, ECE: {cal_ece:.4f}")

# Assertions
learnkit.check(abs(uncal_acc - cal_acc) < 1e-5, "Temperature scaling must preserve argmax accuracy exactly")
learnkit.check(cal_ece < uncal_ece, f"Temperature scaling must strictly decrease ECE ({cal_ece:.4f} < {uncal_ece:.4f})")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Adaptive Cascade with Critical Keyword Bypass
# ---------------------------------------------------------------------------------------------------------------------
CRITICAL_BYPASS_KEYWORDS = {
    "lawsuit", "subpoena", "legal action", "court",
    "emergency", "life threatening", "suicide", "danger",
    "fraud", "stolen", "hacked", "identity theft",
}


def adaptive_cascade_route(
    query: str,
    encoder_probs: np.ndarray,
    threshold: float = 0.85,
) -> dict[str, str | float]:
    """Routes query through rule bypass first, then confidence threshold cascade."""
    query_lower = query.lower()

    # Rule 1: Check for critical bypass keywords
    matched_keyword = next((kw for kw in CRITICAL_BYPASS_KEYWORDS if kw in query_lower), None)
    if matched_keyword is not None:
        return {
            "query": query,
            "route": "LLM_DIRECT_BYPASS",
            "reason": f"Matched critical keyword: '{matched_keyword}'",
            "confidence": 1.0,
            "cost": 0.00100,
        }

    # Rule 2: Evaluate encoder confidence
    max_conf = float(np.max(encoder_probs))
    if max_conf >= threshold:
        return {
            "query": query,
            "route": "ENCODER_FAST_PATH",
            "reason": f"High encoder confidence ({max_conf:.2f} >= {threshold:.2f})",
            "confidence": max_conf,
            "cost": 0.00004,
        }
    else:
        return {
            "query": query,
            "route": "LLM_CONFIDENCE_ESCALATION",
            "reason": f"Low encoder confidence ({max_conf:.2f} < {threshold:.2f})",
            "confidence": max_conf,
            "cost": 0.00104,
        }


print("\n--- Challenge 2: Adaptive Cascade Routing ---")
test_cases = [
    ("How do I update my monthly billing credit card?", np.array([0.94, 0.03, 0.03])),
    ("Our company received a legal lawsuit subpoena regarding compliance.", np.array([0.96, 0.02, 0.02])),  # Even with high conf, must bypass!
    ("Payment gateway timeout occurred during checkout.", np.array([0.55, 0.40, 0.05])),                   # Low conf -> escalate
    ("My account was hacked and unauthorized funds were stolen via fraud.", np.array([0.92, 0.04, 0.04])),   # Fraud bypass!
]

for q, p in test_cases:
    decision = adaptive_cascade_route(q, p, threshold=0.85)
    print(f"Query:  {q[:50]}...")
    print(f"Route:  {decision['route']} ({decision['reason']})\n")

# Verify bypass logic
dec_routine = adaptive_cascade_route(test_cases[0][0], test_cases[0][1])
dec_lawsuit = adaptive_cascade_route(test_cases[1][0], test_cases[1][1])
dec_low_conf = adaptive_cascade_route(test_cases[2][0], test_cases[2][1])
dec_fraud = adaptive_cascade_route(test_cases[3][0], test_cases[3][1])

learnkit.check(dec_routine["route"] == "ENCODER_FAST_PATH", "Routine high-conf must take encoder fast path")
learnkit.check(dec_lawsuit["route"] == "LLM_DIRECT_BYPASS", "Lawsuit must trigger LLM direct bypass")
learnkit.check(dec_low_conf["route"] == "LLM_CONFIDENCE_ESCALATION", "Low conf must trigger confidence escalation")
learnkit.check(dec_fraud["route"] == "LLM_DIRECT_BYPASS", "Fraud must trigger LLM direct bypass")

print("✅ All Challenge solutions for Notebook 06 passed cleanly.")
