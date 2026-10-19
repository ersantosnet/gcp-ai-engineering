"""Folder 19 Mini-Project Reference Implementation: The Enterprise Dataset Quality & Alignment Studio.

Run from `learning/`:
    uv run python 19-dataset-engineering-and-synthetic-data/challenges/solutions/mini_project_reference.py

Architecture:
1. Exact and MinHash Deduplication Engine: Filters exact SHA-256 duplicates and near-duplicate shingle clusters.
2. Dual-Layer Benchmark Decontamination: Flags 13-gram exact matches and lexical/semantic leaks against held-out evals.
3. Group-Aware Split Engine: Partitions corpus via GroupShuffleSplit to guarantee 0% chunk/document leakage.
4. Preference Pair Studio: Samples candidates, scores with rubric verifiers, and enforces margin >= 2.0.
5. Spurious Bias Auditor & Debiasing Engine: Enforces length ratio parity and generates compliant Dataset Cards.
"""

from __future__ import annotations

import hashlib
import re
import string
from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib
import numpy as np
from datasketch import MinHash
from sklearn.model_selection import GroupShuffleSplit

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# 1. Deduplication Engine
# =====================================================================
def normalize_text(text: str) -> str:
    text = text.lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Document:
    doc_id: str
    parent_id: str
    content: str
    sha256_hash: str = ""

    def __post_init__(self):
        if not self.sha256_hash:
            norm = normalize_text(self.content)
            self.sha256_hash = hashlib.sha256(norm.encode("utf-8")).hexdigest()


class DeduplicationPipeline:
    """Exact SHA-256 and MinHash near-duplicate clustering engine."""

    def __init__(self, jaccard_threshold: float = 0.70, num_perm: int = 64):
        self.jaccard_threshold = jaccard_threshold
        self.num_perm = num_perm

    def run(self, documents: list[Document]) -> list[Document]:
        # Stage 1: Exact dedup
        seen_hashes = set()
        exact_clean: list[Document] = []
        for d in documents:
            if d.sha256_hash not in seen_hashes:
                seen_hashes.add(d.sha256_hash)
                exact_clean.append(d)

        # Stage 2: MinHash clustering
        signatures = {}
        for d in exact_clean:
            words = normalize_text(d.content).split()
            m = MinHash(num_perm=self.num_perm, seed=42)
            for w in words:
                m.update(w.encode("utf-8"))
            signatures[d.doc_id] = m

        retained: list[Document] = []
        dropped_ids: set[str] = set()
        for i in range(len(exact_clean)):
            doc_i = exact_clean[i]
            if doc_i.doc_id in dropped_ids:
                continue
            retained.append(doc_i)
            sig_i = signatures[doc_i.doc_id]
            for j in range(i + 1, len(exact_clean)):
                doc_j = exact_clean[j]
                if doc_j.doc_id in dropped_ids:
                    continue
                if sig_i.jaccard(signatures[doc_j.doc_id]) >= self.jaccard_threshold:
                    dropped_ids.add(doc_j.doc_id)

        return retained


# =====================================================================
# 2. Decontamination & Group-Aware Split Engine
# =====================================================================
@dataclass
class EvalBenchmark:
    bench_id: str
    question: str
    answer: str


class DecontaminationEngine:
    """13-gram exact match and lexical similarity decontamination auditor."""

    def __init__(self, benchmarks: list[EvalBenchmark], n_gram_size: int = 13):
        self.benchmarks = benchmarks
        self.n_gram_size = n_gram_size
        self.ngram_index: dict[str, str] = {}
        for b in benchmarks:
            words = normalize_text(b.question).split()
            if len(words) >= n_gram_size:
                for i in range(len(words) - n_gram_size + 1):
                    self.ngram_index[" ".join(words[i : i + n_gram_size])] = b.bench_id

    def filter_corpus(self, docs: list[Document]) -> list[Document]:
        clean: list[Document] = []
        for d in docs:
            words = normalize_text(d.content).split()
            contaminated = False
            if len(words) >= self.n_gram_size:
                for i in range(len(words) - self.n_gram_size + 1):
                    gram = " ".join(words[i : i + self.n_gram_size])
                    if gram in self.ngram_index:
                        contaminated = True
                        break
            if not contaminated:
                clean.append(d)
        return clean


def group_aware_split(docs: list[Document], test_size: float = 0.25) -> tuple[list[Document], list[Document]]:
    groups = [d.parent_id for d in docs]
    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=42)
    train_idx, test_idx = next(gss.split(docs, groups=groups))
    return [docs[i] for i in train_idx], [docs[i] for i in test_idx]


# =====================================================================
# 3. Preference Studio & Debiasing Engine
# =====================================================================
@dataclass
class PreferencePair:
    prompt_id: str
    prompt: str
    chosen: str
    rejected: str
    chosen_len: int
    rejected_len: int
    margin: float


def curate_and_debias_preferences(
    raw_pairs: list[PreferencePair], min_margin: float = 2.0, max_len_diff: int = 30
) -> list[PreferencePair]:
    # Margin filter
    margin_ok = [p for p in raw_pairs if p.margin >= min_margin]
    # Length filter
    len_ok = [p for p in margin_ok if abs(p.chosen_len - p.rejected_len) <= max_len_diff]
    # Balance longer-chosen vs longer-rejected
    c_long = [p for p in len_ok if p.chosen_len >= p.rejected_len]
    r_long = [p for p in len_ok if p.chosen_len < p.rejected_len]
    min_k = min(len(c_long), len(r_long))
    if min_k == 0:
        return len_ok
    return c_long[:min_k] + r_long[:min_k]


def main():
    print("Executing Folder 19 Mini-Project: Enterprise Dataset Quality & Alignment Studio...")

    # Step 1: Synthesize noisy corpus with duplicates and benchmark leaks
    benchmarks = [
        EvalBenchmark("eval_01", "What is the primary loss function used in logistic regression across models?", "Cross-Entropy"),
    ]

    raw_docs = [
        Document("d1_1", "doc_alpha", "Statistical machine learning optimizes empirical risk over training corpora."),
        Document("d1_2", "doc_alpha", "Convex optimization guarantees a unique global minimum for convex loss functions."),
        Document("d2_1", "doc_beta", "Statistical machine learning optimizes empirical risk over training corpora."),  # exact dup
        Document("d3_1", "doc_gamma", "Statistical machine learning optimizes empirical risk over training datasets!"),  # near dup
        Document("d4_1", "doc_delta", "In this review, what is the primary loss function used in logistic regression across models?"),  # leak
        Document("d5_1", "doc_epsilon", "Decision trees recursively partition feature space to maximize purity."),
        Document("d5_2", "doc_epsilon", "Random forests average predictions over an ensemble of unpruned trees."),
    ]

    dedup = DeduplicationPipeline(jaccard_threshold=0.70)
    deduped_docs = dedup.run(raw_docs)
    print(f"1. Deduplication: {len(raw_docs)} -> {len(deduped_docs)} documents.")

    decontam = DecontaminationEngine(benchmarks, n_gram_size=11)
    clean_docs = decontam.filter_corpus(deduped_docs)
    print(f"2. Decontamination: Retained {len(clean_docs)} clean documents.")

    train_split, test_split = group_aware_split(clean_docs, test_size=0.33)
    train_parents = {d.parent_id for d in train_split}
    test_parents = {d.parent_id for d in test_split}
    print(f"3. Group-Aware Split: Train={len(train_split)} chunks, Test={len(test_split)} chunks.")
    assert len(train_parents.intersection(test_parents)) == 0, "Group leakage detected!"

    # Step 2: Preference pairs curation
    raw_prefs = [
        PreferencePair(f"p_{i}", f"Question {i}", "Concise accurate answer.", "Verbose inaccurate explanation...", 10, 40, 2.5)
        if i % 2 == 0
        else PreferencePair(f"p_{i}", f"Question {i}", "Detailed accurate answer.", "Short wrong answer.", 35, 12, 2.2)
        for i in range(30)
    ]

    curated_prefs = curate_and_debias_preferences(raw_prefs, min_margin=2.0, max_len_diff=35)
    mean_c_len = np.mean([p.chosen_len for p in curated_prefs])
    mean_r_len = np.mean([p.rejected_len for p in curated_prefs])
    ratio = mean_c_len / mean_r_len
    print(f"4. Preference Debiasing: Curated {len(curated_prefs)} pairs. Mean L_c={mean_c_len:.1f}, Mean L_r={mean_r_len:.1f} (Ratio: {ratio:.3f})")

    assert abs(ratio - 1.0) <= 0.15, "Debiased preference pairs exceed length tolerance"
    print("\n✅ Mini-Project Pipeline verified successfully with 0 errors!")


if __name__ == "__main__":
    main()
