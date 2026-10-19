"""Folder 19 · Notebook 01 — Reference Solutions to Challenges.

Run from `learning/`:
    uv run python 19-dataset-engineering-and-synthetic-data/challenges/solutions/01_solutions.py

- Challenge 1 (Automated Curation Pipeline Auditor & Drift Detector):
  Implement an automated statistical auditor that inspects a stream of crawled documents,
  computes stage-by-stage rejection rates across all FineWeb heuristics, and flags distribution
  drift if any rejection category deviates by > 25% relative to an empirical baseline.
- Challenge 2 (Incremental LSH Shingle Streamer):
  Build a memory-bounded streaming MinHash LSH deduplicator that processes documents as an
  iterator/generator, maintains a sliding-window bucket index, and enforces Jaccard thresholding.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass, field

import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Automated Curation Pipeline Auditor & Drift Detector
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class StageRejectionAudit:
    total_documents: int
    low_punctuation_rate: float
    duplicated_lines_rate: float
    short_lines_rate: float
    token_char_ratio_rate: float
    drift_alerts: list[str] = field(default_factory=list)


def evaluate_document_heuristics(text: str) -> dict[str, bool]:
    """Evaluate document against canonical FineWeb heuristic tests."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return {
            "low_punctuation": True,
            "duplicated_lines": True,
            "short_lines": True,
            "abnormal_token_char": True,
        }

    terminal_punct = (".", "!", "?", '"', "'")
    punct_lines = sum(1 for line in lines if line.endswith(terminal_punct))
    punct_ratio = punct_lines / len(lines)

    line_counts: dict[str, int] = {}
    for line in lines:
        line_counts[line] = line_counts.get(line, 0) + 1
    total_chars = sum(len(line) for line in lines)
    dup_chars = sum(len(line) for line, c in line_counts.items() if c > 1) * 2
    dup_chars = min(total_chars, dup_chars)
    dup_char_ratio = dup_chars / max(1, total_chars)

    short_lines = sum(1 for line in lines if len(line) < 30)
    short_line_ratio = short_lines / len(lines)

    words = text.split()
    token_char_ratio = len(words) / max(1, total_chars)

    return {
        "low_punctuation": punct_ratio <= 0.12,
        "duplicated_lines": dup_char_ratio >= 0.10,
        "short_lines": short_line_ratio >= 0.67,
        "abnormal_token_char": token_char_ratio < 0.10 or token_char_ratio > 0.35,
    }


class CurationPipelineAuditor:
    """Audits batch crawl quality distributions and flags statistical drift against baseline."""

    def __init__(self, baseline_rejection_rates: dict[str, float], drift_tolerance: float = 0.25) -> None:
        self.baseline = baseline_rejection_rates
        self.tolerance = drift_tolerance

    def audit_batch(self, documents: list[str]) -> StageRejectionAudit:
        n = len(documents)
        if n == 0:
            return StageRejectionAudit(0, 0.0, 0.0, 0.0, 0.0, ["empty_batch"])

        counts: dict[str, int] = {
            "low_punctuation": 0,
            "duplicated_lines": 0,
            "short_lines": 0,
            "abnormal_token_char": 0,
        }

        for doc in documents:
            results = evaluate_document_heuristics(doc)
            for k, rejected in results.items():
                if rejected:
                    counts[k] += 1

        rates = {k: counts[k] / n for k in counts}
        alerts: list[str] = []

        for category, current_rate in rates.items():
            base_rate = self.baseline.get(category, 0.10)
            relative_diff = abs(current_rate - base_rate) / max(1e-5, base_rate)
            if relative_diff > self.tolerance:
                alerts.append(
                    f"Drift Alert [{category}]: current rate {current_rate:.2%} diverges by {relative_diff:.1%} "
                    f"from baseline {base_rate:.2%}"
                )

        return StageRejectionAudit(
            total_documents=n,
            low_punctuation_rate=rates["low_punctuation"],
            duplicated_lines_rate=rates["duplicated_lines"],
            short_lines_rate=rates["short_lines"],
            token_char_ratio_rate=rates["abnormal_token_char"],
            drift_alerts=alerts,
        )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Incremental LSH Shingle Streamer
# ---------------------------------------------------------------------------------------------------------------------
class StreamingMinHashDeduplicator:
    """Memory-bounded sliding-window MinHash LSH deduplicator for continuous streams."""

    def __init__(
        self,
        window_size: int = 1000,
        num_perm: int = 112,
        num_bands: int = 14,
        k_shingle: int = 5,
    ) -> None:
        self.window_size = window_size
        self.num_perm = num_perm
        self.num_bands = num_bands
        self.rows_per_band = num_perm // num_bands
        self.k_shingle = k_shingle

        # Sliding window queues
        self.history: deque[str] = deque(maxlen=window_size)
        self.band_buckets: list[dict[tuple[int, ...], set[str]]] = [{} for _ in range(num_bands)]
        self.doc_signatures: dict[str, tuple[np.ndarray, list[tuple[int, ...]]]] = {}

        # Universal hash parameters
        seed_rng = np.random.default_rng(42)
        self.a = seed_rng.integers(1, 2**31 - 1, size=num_perm, dtype=np.int64)
        self.b = seed_rng.integers(0, 2**31 - 1, size=num_perm, dtype=np.int64)
        self.prime = 2_147_483_647  # Mersenne prime 2^31 - 1

    def _compute_signature(self, text: str) -> np.ndarray:
        words = re.findall(r"\w+", text.lower())
        if len(words) < self.k_shingle:
            shingles = words or ["empty"]
        else:
            shingles = [" ".join(words[i : i + self.k_shingle]) for i in range(len(words) - self.k_shingle + 1)]

        # Hash shingles to 32-bit integers
        shingle_hashes = np.array([hash(s) & 0x7FFFFFFF for s in shingles], dtype=np.int64)
        # MinHash permutation: (a * x + b) % prime
        h_matrix = (np.outer(self.a, shingle_hashes) + self.b[:, None]) % self.prime
        return np.min(h_matrix, axis=1)

    def process_document(self, doc_id: str, text: str) -> bool:
        """Process document; return True if retained (unique), False if duplicate."""
        sig = self._compute_signature(text)

        # Decompose into band keys
        band_keys: list[tuple[int, ...]] = []
        is_duplicate = False

        for b_idx in range(self.num_bands):
            start = b_idx * self.rows_per_band
            end = start + self.rows_per_band
            band_key = tuple(int(x) for x in sig[start:end])
            band_keys.append(band_key)

            if band_key in self.band_buckets[b_idx] and self.band_buckets[b_idx][band_key]:
                is_duplicate = True

        if is_duplicate:
            return False

        # Evict oldest if window full
        if len(self.history) == self.window_size:
            evicted_id = self.history.popleft()
            if evicted_id in self.doc_signatures:
                _, old_keys = self.doc_signatures.pop(evicted_id)
                for b_idx, key in enumerate(old_keys):
                    self.band_buckets[b_idx].get(key, set()).discard(evicted_id)

        # Insert new unique document
        self.history.append(doc_id)
        self.doc_signatures[doc_id] = (sig, band_keys)
        for b_idx, key in enumerate(band_keys):
            if key not in self.band_buckets[b_idx]:
                self.band_buckets[b_idx][key] = set()
            self.band_buckets[b_idx][key].add(doc_id)

        return True

    def stream_deduplicate(self, stream: Iterator[tuple[str, str]]) -> Iterator[tuple[str, str]]:
        """Yield unique (doc_id, text) pairs from continuous stream."""
        for doc_id, text in stream:
            if self.process_document(doc_id, text):
                yield doc_id, text


# ---------------------------------------------------------------------------------------------------------------------
# Self-Verification Test
# ---------------------------------------------------------------------------------------------------------------------
def main() -> None:
    print("Testing Challenge 1: CurationPipelineAuditor...")
    baseline = {
        "low_punctuation": 0.10,
        "duplicated_lines": 0.08,
        "short_lines": 0.08,
        "abnormal_token_char": 0.05,
    }
    auditor = CurationPipelineAuditor(baseline, drift_tolerance=0.25)

    batch_clean = [
        "Distributed consensus ensures state machine replication across nodes. Raft achieves this via quorum votes.",
        "Query planners estimate index scan cost relative to table sequential scans. Statistics inform join ordering.",
    ]
    audit_res = auditor.audit_batch(batch_clean)
    assert audit_res.total_documents == 2
    print(f"Clean batch audit passed: low_punct={audit_res.low_punctuation_rate:.2%}")

    # Inject drifted batch
    batch_drifted = [
        "token coin btc eth sol ada dot link avax doge shib btc ledger hash block\n" * 5
    ] * 10
    audit_drift = auditor.audit_batch(batch_drifted)
    assert len(audit_drift.drift_alerts) > 0
    print(f"Drift correctly detected: {audit_drift.drift_alerts[0]}")

    print("\nTesting Challenge 2: StreamingMinHashDeduplicator...")
    deduper = StreamingMinHashDeduplicator(window_size=50, num_perm=112, num_bands=14)
    doc_a = "Database isolation levels balance transaction concurrency and avoid anomalies like dirty reads or lost updates."
    doc_b = "Database isolation levels balance transaction concurrency and avoid anomalies like dirty reads or lost updates today."
    doc_c = "Photosynthetic light reactions produce adenosine triphosphate and reduced nicotinamide adenine dinucleotide."

    stream = [("d1", doc_a), ("d2", doc_b), ("d3", doc_c)]
    retained = list(deduper.stream_deduplicate(iter(stream)))
    retained_ids = [r[0] for r in retained]

    assert "d1" in retained_ids, "Original document must be retained"
    assert "d2" not in retained_ids, "Near-duplicate must be dropped"
    assert "d3" in retained_ids, "Orthogonal document must be retained"
    print(f"Streaming deduplication passed: retained {retained_ids} (d2 correctly pruned)")

    print("\nAll Challenge solutions in 01_solutions.py passed successfully!")


if __name__ == "__main__":
    main()
