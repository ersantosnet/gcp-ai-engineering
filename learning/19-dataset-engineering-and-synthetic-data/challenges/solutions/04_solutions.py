"""Folder 19 · Notebook 04 — Reference solutions to the two challenges.

Run from `learning/`:
    uv run python 19-dataset-engineering-and-synthetic-data/challenges/solutions/04_solutions.py

- Challenge 1: Incremental MinHash LSH index using band partitioning (b bands of r rows) for O(1) candidate lookup.
- Challenge 2: Bidirectional decontamination scanner auditing questions and ground truth answers with weighted semantic scoring.
"""

from __future__ import annotations

import collections
import hashlib
import re
import string
from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib
from datasketch import MinHash

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Shared Primitives
# =====================================================================
def normalize_text(text: str) -> str:
    """Normalize text by lowercasing, stripping punctuation, and collapsing whitespace."""
    text = text.lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text).strip()


def compute_minhash(text: str, num_perm: int = 64) -> MinHash:
    """Compute MinHash sketch over normalized word tokens."""
    words = normalize_text(text).split()
    m = MinHash(num_perm=num_perm, seed=42)
    for word in words:
        m.update(word.encode("utf-8"))
    return m


# =====================================================================
# Challenge 1: Incremental MinHash LSH Band Index
# =====================================================================
class BandedMinHashLSH:
    """Incremental MinHash LSH index using b bands of r rows."""

    def __init__(self, num_perm: int = 64, num_bands: int = 16):
        if num_perm % num_bands != 0:
            raise ValueError(f"num_perm ({num_perm}) must be divisible by num_bands ({num_bands})")
        self.num_perm = num_perm
        self.num_bands = num_bands
        self.rows_per_band = num_perm // num_bands

        # Hash tables: band_idx -> {bucket_hash -> list[doc_id]}
        self.tables: list[dict[str, list[str]]] = [collections.defaultdict(list) for _ in range(num_bands)]
        self.signatures: dict[str, MinHash] = {}

    def insert(self, doc_id: str, minhash: MinHash) -> None:
        """Insert a MinHash signature into the band hash tables."""
        self.signatures[doc_id] = minhash
        sig = minhash.hashvalues

        for b in range(self.num_bands):
            start = b * self.rows_per_band
            band_slice = sig[start : start + self.rows_per_band]
            # Hash band slice into a bucket key
            bucket_key = hashlib.sha256(band_slice.tobytes()).hexdigest()[:16]
            self.tables[b][bucket_key].append(doc_id)

    def query_candidates(self, minhash: MinHash) -> set[str]:
        """Find candidate duplicate document IDs sharing at least one band bucket."""
        sig = minhash.hashvalues
        candidates: set[str] = set()

        for b in range(self.num_bands):
            start = b * self.rows_per_band
            band_slice = sig[start : start + self.rows_per_band]
            bucket_key = hashlib.sha256(band_slice.tobytes()).hexdigest()[:16]
            candidates.update(self.tables[b].get(bucket_key, []))

        return candidates


# =====================================================================
# Challenge 2: Bidirectional Decontamination Scanner
# =====================================================================
@dataclass
class BenchmarkItem:
    item_id: str
    query: str
    ground_truth: str


class BidirectionalDecontaminationScanner:
    """Scans training documents for overlap against both benchmark questions and reference answers."""

    def __init__(
        self,
        benchmarks: list[BenchmarkItem],
        question_weight: float = 0.6,
        answer_weight: float = 0.4,
        contamination_threshold: float = 0.75,
    ):
        self.benchmarks = benchmarks
        self.q_weight = question_weight
        self.a_weight = answer_weight
        self.threshold = contamination_threshold

    def _jaccard(self, text_a: str, text_b: str) -> float:
        set_a = set(normalize_text(text_a).split())
        set_b = set(normalize_text(text_b).split())
        if not set_a or not set_b:
            return 0.0
        return len(set_a & set_b) / len(set_a | set_b)

    def audit_document(self, text: str) -> tuple[bool, float, str]:
        """Returns (is_contaminated, composite_score, matched_benchmark_id)."""
        max_score = 0.0
        matched_id = ""

        for b in self.benchmarks:
            q_sim = self._jaccard(text, b.query)
            a_sim = self._jaccard(text, b.ground_truth)
            composite = self.q_weight * q_sim + self.a_weight * a_sim

            if composite > max_score:
                max_score = composite
                matched_id = b.item_id

        is_contaminated = max_score >= self.threshold
        return is_contaminated, max_score, matched_id


def main():
    print("Running Challenge 1: Banded MinHash LSH Index...")
    lsh = BandedMinHashLSH(num_perm=64, num_bands=16)

    doc_a = "BigQuery vector search enables enterprise retrieval-augmented generation using cosine distance."
    doc_near_a = "BigQuery vector search allows enterprise retrieval-augmented generation using cosine distance!"
    doc_b = "Apache Spark MLlib provides scalable distributed machine learning pipelines on Dataproc clusters."

    mh_a = compute_minhash(doc_a)
    mh_near_a = compute_minhash(doc_near_a)
    mh_b = compute_minhash(doc_b)

    lsh.insert("doc_a", mh_a)
    lsh.insert("doc_b", mh_b)

    candidates = lsh.query_candidates(mh_near_a)
    print(f"Candidates for near duplicate of doc_a: {candidates}")
    assert "doc_a" in candidates, "LSH failed to retrieve candidate doc_a"
    assert "doc_b" not in candidates, "LSH incorrectly returned unrelated doc_b"
    print("✅ Challenge 1 passed: Banded MinHash LSH retrieved candidates in O(1) bucket lookups.")

    print("\nRunning Challenge 2: Bidirectional Decontamination Scanner...")
    benchmarks = [
        BenchmarkItem(
            item_id="math_01",
            query="Calculate the derivative of x squared plus 3x with respect to x.",
            ground_truth="The derivative is 2x plus 3.",
        ),
    ]

    scanner = BidirectionalDecontaminationScanner(
        benchmarks,
        question_weight=0.5,
        answer_weight=0.5,
        contamination_threshold=0.40,
    )

    clean_text = "Linear algebra provides vector spaces and matrix transformations for deep learning."
    leaked_answer = "According to calculus rules, calculate the derivative of x squared plus 3x: the derivative is 2x plus 3."

    is_clean_leaked, clean_score, _ = scanner.audit_document(clean_text)
    is_bad_leaked, bad_score, matched = scanner.audit_document(leaked_answer)

    print(f"Clean text composite score: {clean_score:.3f} (Leaked: {is_clean_leaked})")
    print(f"Leaked text composite score: {bad_score:.3f} (Leaked: {is_bad_leaked}, Matched: {matched})")

    assert not is_clean_leaked, "Clean document falsely flagged as leaked"
    assert is_bad_leaked, "Contaminated document failed to be intercepted"
    assert matched == "math_01"
    print("✅ Challenge 2 passed: Bidirectional scanner flagged answer-and-question contamination.")


if __name__ == "__main__":
    main()
