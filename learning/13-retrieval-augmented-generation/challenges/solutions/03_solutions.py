"""Folder 13 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 13-retrieval-augmented-generation/challenges/solutions/03_solutions.py

- Challenge 1: Dynamic RRF k-Parameter Benchmark Optimizer.
- Challenge 2: Partitioned Category Sub-Matrix Pre-Filtering Index.
"""


import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Dynamic RRF k-Parameter Benchmark
# =====================================================================
class DynamicRRFBenchmark:
    """Evaluates the impact of varying RRF smoothing constant k on top-1 agreement."""

    def __init__(self, k_values: list[int] | None = None) -> None:
        self.k_values = k_values or [10, 30, 60, 100]

    def evaluate_fusion(
        self,
        ranked_list_a: list[int],
        ranked_list_b: list[int],
    ) -> dict[int, int]:
        """Returns top-1 document ID for each candidate k."""
        results = {}
        for k in self.k_values:
            scores: dict[int, float] = {}
            for rank, doc_id in enumerate(ranked_list_a, start=1):
                scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
            for rank, doc_id in enumerate(ranked_list_b, start=1):
                scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
            top_doc = sorted(scores.items(), key=lambda x: x[1], reverse=True)[0][0]
            results[k] = top_doc
        return results


# =====================================================================
# Challenge 2: Partitioned Category Sub-Matrix Pre-Filtering Index
# =====================================================================
class PartitionedCategoryVectorIndex:
    """Pre-filters candidate vectors by maintaining segregated sub-matrices per category."""

    def __init__(self) -> None:
        self.partitions: dict[str, list[tuple[str, np.ndarray]]] = {}

    def add_document(self, doc_id: str, category: str, embedding: np.ndarray) -> None:
        if category not in self.partitions:
            self.partitions[category] = []
        self.partitions[category].append((doc_id, embedding))

    def search(
        self,
        query_embedding: np.ndarray,
        category: str,
        top_k: int = 3,
    ) -> list[tuple[str, float]]:
        """Executes vector search strictly over the targeted category partition (Pre-Filtering)."""
        if category not in self.partitions or not self.partitions[category]:
            return []

        doc_ids, embeddings = zip(*self.partitions[category], strict=False)
        matrix = np.array(embeddings)
        scores = np.dot(matrix, query_embedding)
        top_indices = np.argsort(scores)[::-1][:top_k]

        return [(doc_ids[i], float(scores[i])) for i in top_indices]


def main() -> None:
    print("Testing Challenge 1: DynamicRRFBenchmark...")
    bench = DynamicRRFBenchmark()
    # List A prioritizes doc 10, List B prioritizes doc 20, but both rank doc 30 at rank 2
    list_a = [10, 30, 40]
    list_b = [20, 30, 50]
    top_picks = bench.evaluate_fusion(list_a, list_b)
    print("Top Picks across k:", top_picks)
    # At k=60, joint agreement on doc 30 (1/62 + 1/62 = 2/62 = 0.0322) beats single rank 1 (1/61 = 0.0163)
    learnkit.check(top_picks[60] == 30, "k=60 must promote consensus document 30 to Rank 1")

    print("\nTesting Challenge 2: PartitionedCategoryVectorIndex...")
    index = PartitionedCategoryVectorIndex()
    # Insert 10 workshops and 2 demos
    v_demo_1 = np.array([1.0, 0.0, 0.0])
    v_demo_2 = np.array([0.9, 0.1, 0.0])
    v_ws_1 = np.array([0.0, 1.0, 0.0])

    index.add_document("demo_01", "demo", v_demo_1)
    index.add_document("demo_02", "demo", v_demo_2)
    index.add_document("ws_01", "workshop", v_ws_1)

    query_v = np.array([1.0, 0.0, 0.0])
    demo_hits = index.search(query_v, category="demo", top_k=2)
    print("Pre-Filtered Demo Hits:", demo_hits)

    learnkit.check(len(demo_hits) == 2, "Must return all demo candidates without dilution from workshops")
    learnkit.check(demo_hits[0][0] == "demo_01", "Top match must be demo_01")

    print("\n✅ All Challenge 1 & 2 solutions verified successfully.")


if __name__ == "__main__":
    main()
