"""Folder 18 · Notebook 05 — Reference solutions to the two challenges.

Run from `learning/`:
    uv run python 18-guardrails-security-and-llmops/challenges/solutions/05_solutions.py

- Challenge 1: Cumulative Sum (CUSUM) drift detector capturing subtle, persistent performance slippage.
- Challenge 2: DPO preference dataset partitioner with golden holdout isolation and n-gram decontamination.
"""

from __future__ import annotations

from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: CUSUM Continuous Drift Detector
# =====================================================================
class CUSUMDriftDetector:
    """Detects small, persistent shifts in a streaming error signal using CUSUM."""

    def __init__(self, target_mean: float = 0.02, slack: float = 0.01, threshold: float = 3.0) -> None:
        self.target_mean = target_mean
        self.slack = slack
        self.threshold = threshold
        self.s_pos: float = 0.0
        self.drift_detected_at_step: int | None = None
        self.step_count: int = 0

    def update(self, value: float) -> bool:
        """Feed a new observation and return True if threshold is breached."""
        self.step_count += 1
        # Upper CUSUM statistic
        self.s_pos = max(0.0, self.s_pos + (value - self.target_mean - self.slack))

        if self.s_pos > self.threshold and self.drift_detected_at_step is None:
            self.drift_detected_at_step = self.step_count
            return True
        return False

    def reset(self) -> None:
        self.s_pos = 0.0
        self.drift_detected_at_step = None
        self.step_count = 0


# =====================================================================
# Challenge 2: DPO Dataset Partitioner with Decontamination
# =====================================================================
@dataclass
class DPOPair:
    prompt: str
    chosen: str
    rejected: str


class DPODatasetExporter:
    """Partitions preference pairs into Train/Val/Test with lexical n-gram decontamination."""

    @staticmethod
    def _extract_word_ngrams(text: str, n: int = 3) -> set[tuple[str, ...]]:
        tokens = text.lower().split()
        if len(tokens) < n:
            return {tuple(tokens)}
        return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}

    @classmethod
    def jaccard_similarity(cls, text_a: str, text_b: str, n: int = 3) -> float:
        ngrams_a = cls._extract_word_ngrams(text_a, n)
        ngrams_b = cls._extract_word_ngrams(text_b, n)
        union = ngrams_a | ngrams_b
        if not union:
            return 0.0
        return len(ngrams_a & ngrams_b) / len(union)

    @classmethod
    def partition_and_decontaminate(
        cls,
        pairs: list[DPOPair],
        max_overlap_threshold: float = 0.70,
    ) -> dict[str, list[DPOPair]]:
        """Partition into 80% train, 10% val, 10% test, discarding contaminated test prompts."""
        n = len(pairs)
        n_train = int(0.80 * n)
        n_val = int(0.10 * n)

        train_set = pairs[:n_train]
        val_candidate = pairs[n_train : n_train + n_val]
        test_candidate = pairs[n_train + n_val :]

        # Decontaminate test set against training set
        decontaminated_test: list[DPOPair] = []
        for test_pair in test_candidate:
            is_contaminated = any(
                cls.jaccard_similarity(test_pair.prompt, train_pair.prompt) > max_overlap_threshold
                for train_pair in train_set
            )
            if not is_contaminated:
                decontaminated_test.append(test_pair)

        return {
            "train": train_set,
            "val": val_candidate,
            "test": decontaminated_test,
        }


# =====================================================================
# Verification Routine
# =====================================================================
def main() -> None:
    print("Running Challenge 1: CUSUM Drift Detector verification...")
    # Baseline in-control process: error rate ≈ 2%
    detector = CUSUMDriftDetector(target_mean=0.02, slack=0.01, threshold=2.5)

    # First 100 steps: in-control
    in_control_breaches = 0
    for _ in range(100):
        val = 1.0 if rng.random() < 0.02 else 0.0
        if detector.update(val):
            in_control_breaches += 1

    assert in_control_breaches == 0, "CUSUM generated false positive on in-control stream!"
    assert detector.s_pos < detector.threshold

    # Next steps: subtle elevated error rate of 8% (creeping degradation)
    drift_detected = False
    for _ in range(150):
        val = 1.0 if rng.random() < 0.08 else 0.0
        if detector.update(val):
            drift_detected = True
            break

    assert drift_detected, "CUSUM failed to detect persistent 8% error rate shift!"
    print(f"✅ Challenge 1 passed: CUSUM flagged creeping drift at step {detector.drift_detected_at_step}.")

    print("\nRunning Challenge 2: DPO Partitioner & Decontamination verification...")
    sample_pairs = [
        DPOPair(
            prompt=f"Customer query {i} regarding billing dispute and invoice charge {i * 10}",
            chosen="Detailed helpful explanation.",
            rejected="Generic unhelpful refusal.",
        )
        for i in range(50)
    ]
    # Add an intentionally contaminated prompt to the end (test split candidate)
    sample_pairs.append(
        DPOPair(
            prompt="Customer query 0 regarding billing dispute and invoice charge 0",  # Exact duplicate of query 0!
            chosen="Good response",
            rejected="Bad response",
        )
    )

    splits = DPODatasetExporter.partition_and_decontaminate(sample_pairs, max_overlap_threshold=0.70)

    print(f"  • Train split size : {len(splits['train'])}")
    print(f"  • Val split size   : {len(splits['val'])}")
    print(f"  • Test split size  : {len(splits['test'])} (contaminated duplicate removed)")

    # Assert that the exact duplicate was pruned from the test set
    test_prompts = [p.prompt for p in splits["test"]]
    assert "Customer query 0 regarding billing dispute and invoice charge 0" not in test_prompts
    print("✅ Challenge 2 passed: Successfully filtered contaminated prompt from golden test set.")


if __name__ == "__main__":
    main()
