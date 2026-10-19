"""Folder 08 · Notebook 06 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 08-embeddings/challenges/solutions/06_solutions.py

- Challenge 1 — Semantic Router with Fallback & Tenant-Isolated Semantic Cache:
  Implement a semantic router that routes prompts to domain-expert subagents based on cosine
  similarity to prototype centroids, falling back to a general-purpose model when confidence
  is below a threshold. Implement a tenant-isolated semantic cache and demonstrate how naive
  unscoped caches cause critical cross-tenant data leakage, while tenant-partitioned keys
  strictly prevent cross-tenant hits.
- Challenge 2 — MinHash LSH vs Dense Embeddings & Procrustes Alignment Migration:
  Demonstrate why MinHash LSH (datasketch) excels at literal near-duplicate detection while
  failing on semantic paraphrases, whereas dense embeddings capture semantic equivalence.
  Implement orthogonal Procrustes alignment (scipy.linalg.orthogonal_procrustes) to map
  legacy vector spaces into new embedding spaces for zero-downtime database migrations.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

from typing import Any

import matplotlib
import numpy as np
import scipy.linalg
from datasketch import MinHash

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Semantic Router & Tenant-Isolated Semantic Cache
# ---------------------------------------------------------------------------------------------------------------------
class SemanticRouter:
    """Route queries to specialized models or subagents based on embedding similarity."""

    def __init__(self, encoder: Any | None = None, confidence_threshold: float = 0.35) -> None:
        self.threshold = confidence_threshold
        self.encoder = encoder or learnkit.data.load_sentence_encoder()
        self.routes: dict[str, np.ndarray] = {}

    def register_route(self, route_name: str, prototype_utterances: list[str]) -> None:
        """Register a destination route with representative prompt examples."""
        embs = self.encoder.encode(
            prototype_utterances,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        # Centroid embedding for the route
        centroid = np.mean(embs, axis=0)
        self.routes[route_name] = centroid / np.linalg.norm(centroid)

    def route(self, query: str) -> tuple[str, float]:
        """Classify query into the best route or return fallback."""
        q_emb = self.encoder.encode(query, normalize_embeddings=True)
        best_route = "fallback_general_llm"
        best_score = -1.0

        for name, centroid in self.routes.items():
            score = float(np.dot(q_emb, centroid))
            if score > best_score:
                best_score = score
                best_route = name

        if best_score < self.threshold:
            return "fallback_general_llm", best_score
        return best_route, best_score


class TenantSemanticCache:
    """Tenant-isolated semantic cache storing past query embeddings and answers."""

    def __init__(self, encoder: Any | None = None, similarity_threshold: float = 0.85) -> None:
        self.threshold = similarity_threshold
        self.encoder = encoder or learnkit.data.load_sentence_encoder()
        # Storage: tenant_id -> list of (query_emb, response_payload)
        self._cache: dict[str, list[tuple[np.ndarray, Any]]] = {}

    def put(self, tenant_id: str, query: str, response: Any) -> None:
        """Cache a query response scoped strictly to the given tenant."""
        q_emb = self.encoder.encode(query, normalize_embeddings=True)
        if tenant_id not in self._cache:
            self._cache[tenant_id] = []
        self._cache[tenant_id].append((q_emb, response))

    def get(self, tenant_id: str, query: str) -> tuple[bool, Any, float]:
        """Look up response in cache scoped to tenant_id."""
        if tenant_id not in self._cache or not self._cache[tenant_id]:
            return False, None, 0.0

        q_emb = self.encoder.encode(query, normalize_embeddings=True)
        best_sim = -1.0
        best_response = None

        for cached_emb, response in self._cache[tenant_id]:
            sim = float(np.dot(q_emb, cached_emb))
            if sim > best_sim:
                best_sim = sim
                best_response = response

        if best_sim >= self.threshold:
            return True, best_response, best_sim
        return False, None, best_sim


def run_challenge_1() -> None:
    """Challenge 1: Semantic Router & Tenant-Isolated Semantic Cache."""
    print("=" * 80)
    print("🧩 Challenge 1: Semantic Router & Tenant-Isolated Semantic Cache")
    print("=" * 80)

    encoder = learnkit.data.load_sentence_encoder()

    # 1. Semantic Router
    router = SemanticRouter(encoder=encoder, confidence_threshold=0.35)
    router.register_route(
        "code_expert",
        [
            "Write a Python function or script to implement algorithms and sort records",
            "How do I write an asynchronous generator or class in Python?",
            "Optimize this SQL query joining three large BigQuery tables",
        ],
    )
    router.register_route(
        "billing_expert",
        [
            "Why was my credit card charged twice for my subscription invoice?",
            "How do I update the VAT number and billing address on my account?",
            "What is the refund policy for unused annual API seat licenses?",
        ],
    )

    r1, s1 = router.route("Write a Python function to sort a list of dictionary records by key")
    r2, s2 = router.route("My monthly invoice shows an unexpected 50 dollar surcharge")
    r3, s3 = router.route("Explain quantum electrodynamics in curved four-dimensional spacetime")

    print(f"Query 1 -> {r1} (confidence: {s1:.3f})")
    print(f"Query 2 -> {r2} (confidence: {s2:.3f})")
    print(f"Query 3 -> {r3} (confidence: {s3:.3f})")

    learnkit.check(r1 == "code_expert", "Query 1 correctly routed to code_expert")
    learnkit.check(r2 == "billing_expert", "Query 2 correctly routed to billing_expert")
    learnkit.check(r3 == "fallback_general_llm", "Out-of-domain Query 3 safely routed to fallback")
    print("✓ Semantic router with confidence threshold verified.")

    # 2. Tenant-Isolated Semantic Cache
    cache = TenantSemanticCache(encoder=encoder, similarity_threshold=0.78)

    tenant_acme = "tenant_acme_corp"
    tenant_initech = "tenant_initech"

    # Acme caches sensitive internal data
    acme_query = "What is our company confidential executive compensation tier?"
    acme_secret_response = {"tier_1": "$450k", "restricted": True}
    cache.put(tenant_acme, acme_query, acme_secret_response)

    # Acme queries again with a close paraphrase -> should HIT
    hit_acme, resp_acme, sim_acme = cache.get(
        tenant_acme,
        "What are our confidential executive compensation bands?",
    )
    print(f"Acme query cache lookup: HIT={hit_acme}, sim={sim_acme:.3f}")
    learnkit.check(hit_acme, "Acme gets valid cache hit on semantic paraphrase")
    learnkit.check(resp_acme == acme_secret_response, "Acme receives correct cached payload")

    # Initech queries the EXACT same prompt -> MUST MISS to prevent cross-tenant data leakage
    hit_initech, resp_initech, sim_initech = cache.get(
        tenant_initech,
        "What is our company confidential executive compensation tier?",
    )
    print(f"Initech query cache lookup: HIT={hit_initech}, sim={sim_initech:.3f}")
    learnkit.check(not hit_initech, "Initech gets cache MISS, preventing cross-tenant leakage")
    learnkit.check(resp_initech is None, "Initech receives no unauthorized cached data")
    print("✓ Tenant-isolated semantic cache successfully prevents cross-tenant data leakage.")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: MinHash LSH vs Dense Embeddings & Procrustes Alignment Migration
# ---------------------------------------------------------------------------------------------------------------------
def run_challenge_2() -> None:
    """Challenge 2: MinHash LSH vs Dense Embeddings & Procrustes Alignment."""
    print("=" * 80)
    print("🧩 Challenge 2: MinHash LSH vs Dense & Procrustes Space Alignment")
    print("=" * 80)

    # 1. MinHash LSH vs Dense Embeddings
    encoder = learnkit.data.load_sentence_encoder()

    text_base = "the quarterly financial report was published on friday afternoon"
    text_near_dup = "the quarterly financial report was published on friday afternoon!"
    text_paraphrase = "our enterprise released its three-month earnings statements at the end of the week"

    # Compute MinHash Jaccard similarities
    def get_minhash(text: str) -> MinHash:
        mh = MinHash(num_perm=128)
        for word in text.lower().split():
            mh.update(word.encode("utf-8"))
        return mh

    mh_base = get_minhash(text_base)
    mh_near_dup = get_minhash(text_near_dup)
    mh_paraphrase = get_minhash(text_paraphrase)

    jaccard_near_dup = float(mh_base.jaccard(mh_near_dup))
    jaccard_paraphrase = float(mh_base.jaccard(mh_paraphrase))

    # Compute Dense Cosine similarities
    embs = encoder.encode(
        [text_base, text_near_dup, text_paraphrase],
        show_progress_bar=False,
        normalize_embeddings=True,
    )
    cos_near_dup = float(np.dot(embs[0], embs[1]))
    cos_paraphrase = float(np.dot(embs[0], embs[2]))

    print(f"Near-Duplicate: MinHash Jaccard = {jaccard_near_dup:.3f}, Dense Cosine = {cos_near_dup:.3f}")
    print(f"Paraphrase:     MinHash Jaccard = {jaccard_paraphrase:.3f}, Dense Cosine = {cos_paraphrase:.3f}")

    learnkit.check(
        jaccard_near_dup > 0.70 and jaccard_paraphrase < 0.15,
        "MinHash discriminates syntactic near-duplicates but misses semantic paraphrases",
    )
    learnkit.check(
        cos_near_dup > 0.90 and cos_paraphrase > 0.55,
        "Dense embeddings successfully detect both near-duplicates and semantic paraphrases",
    )
    print("✓ MinHash syntactic vs Dense semantic deduplication trade-off demonstrated.")

    # 2. Procrustes Orthogonal Alignment for Zero-Downtime Migration
    np.random.seed(42)
    dim = 32
    n_anchors = 150

    # Old embedding space X
    x_old = np.random.randn(n_anchors, dim)
    # Generate rotated new space Y with orthogonal transformation + small noise
    q_rot, _ = np.linalg.qr(np.random.randn(dim, dim))
    y_new = x_old @ q_rot + np.random.randn(n_anchors, dim) * 0.05

    # Fit orthogonal Procrustes: min_R ||X R - Y||_F subject to R^T R = I
    r_matrix, _ = scipy.linalg.orthogonal_procrustes(x_old, y_new)

    # Verify R is strictly orthogonal
    ortho_identity = r_matrix.T @ r_matrix
    learnkit.assert_close(
        ortho_identity,
        np.eye(dim),
        atol=1e-10,
        name="Procrustes transformation matrix R is strictly orthogonal (R^T R = I)",
    )

    # Transform holdout query from old space to new space
    q_old = np.random.randn(20, dim)
    q_new_expected = q_old @ q_rot

    q_aligned = q_old @ r_matrix
    alignment_cos = np.sum(q_aligned * q_new_expected, axis=1) / (
        np.linalg.norm(q_aligned, axis=1) * np.linalg.norm(q_new_expected, axis=1)
    )
    mean_aligned_cos = float(np.mean(alignment_cos))
    print(f"Mean cosine similarity of Procrustes-aligned queries into new space: {mean_aligned_cos:.4f}")

    learnkit.check(
        mean_aligned_cos > 0.95,
        f"Procrustes alignment recovers new space coordinates with fidelity > 0.95 (measured: {mean_aligned_cos:.4f})",
    )
    print("✓ Zero-downtime Procrustes embedding space alignment verified.")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("\n✅ All Folder 08 · Notebook 06 challenge assertions passed successfully.")
