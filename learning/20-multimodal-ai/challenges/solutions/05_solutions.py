"""Folder 20 · Notebook 05 — Reference solutions to the two challenges.

Run from `learning/`:
    uv run python 20-multimodal-ai/challenges/solutions/05_solutions.py

- Challenge 1: Symmetric int8 scalar quantization for ColPali patch vectors preserving MaxSim rankings with 4x memory compression.
- Challenge 2: Two-stage cascaded retrieval pipeline (fast dense pooling filter -> ColPali MaxSim late-interaction rerank).
"""

from __future__ import annotations

import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Symmetric Int8 Scalar Quantization for ColPali MaxSim
# =====================================================================
def quantize_embeddings_int8(
    vectors: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Symmetric int8 per-vector quantization.

    Maps float32 vectors to int8 range [-127, 127].
    Returns (quantized_int8, scales_float32).
    """
    max_vals = np.max(np.abs(vectors), axis=-1, keepdims=True)
    scales = np.maximum(max_vals / 127.0, 1e-12)
    quantized = np.clip(np.round(vectors / scales), -127, 127).astype(np.int8)
    return quantized, scales.squeeze(axis=-1)


def dequantize_embeddings_int8(
    quantized: np.ndarray,
    scales: np.ndarray,
) -> np.ndarray:
    """Reconstruct float32 embeddings from int8 and scale vectors."""
    return (quantized.astype(np.float32) * scales[..., np.newaxis])


def quantized_colpali_maxsim(
    q_tokens_fp32: np.ndarray,
    doc_patches_int8: np.ndarray,
    doc_scales: np.ndarray,
) -> float:
    """Compute ColPali MaxSim score using int8 quantized document patches."""
    # Dequantize or compute via integer matrix product
    # Sim(Q, D) = Q @ (D_int8 * scale)^T = (Q @ D_int8.T) * scale
    int_sims = np.dot(q_tokens_fp32, doc_patches_int8.T)  # (N_q, N_p)
    float_sims = int_sims * doc_scales[np.newaxis, :]
    max_sims = np.max(float_sims, axis=1)
    return float(np.sum(max_sims))


# =====================================================================
# Challenge 2: Two-Stage Cascaded Reranker (Dense Filter -> ColPali Rerank)
# =====================================================================
class CascadedMultimodalRetriever:
    """Two-stage retrieval pipeline:
    Stage 1: Fast single-vector cosine similarity on mean-pooled embeddings to prune corpus down to Top-K candidates.
    Stage 2: ColPali multi-vector MaxSim reranking on Top-K candidates to select final Top-1.
    """

    def __init__(self, doc_patches: list[np.ndarray]):
        self.doc_patches = doc_patches
        # Stage 1 index: Mean-pooled single vector per document
        self.dense_index = np.array([
            p.mean(axis=0) / (np.linalg.norm(p.mean(axis=0)) + 1e-12)
            for p in doc_patches
        ])

    def search(
        self,
        query_tokens: np.ndarray,
        stage1_top_k: int = 5,
    ) -> tuple[int, list[int], float, float]:
        """Execute two-stage search.

        Returns (best_doc_id, candidate_ids, stage1_score, stage2_score).
        """
        # Stage 1: Single-vector fast prune
        q_mean = query_tokens.mean(axis=0)
        q_mean = q_mean / (np.linalg.norm(q_mean) + 1e-12)
        stage1_sims = np.dot(self.dense_index, q_mean)
        candidates = np.argsort(stage1_sims)[::-1][:stage1_top_k].tolist()

        # Stage 2: ColPali MaxSim rerank on candidates only
        best_candidate = candidates[0]
        best_maxsim = -1e9

        for c_id in candidates:
            score = quantized_colpali_maxsim(
                query_tokens,
                *quantize_embeddings_int8(self.doc_patches[c_id]),
            )
            if score > best_maxsim:
                best_maxsim = score
                best_candidate = c_id

        return best_candidate, candidates, float(stage1_sims[best_candidate]), best_maxsim


# =====================================================================
# Verification and Demonstration Runner
# =====================================================================
def main() -> None:
    print("=== Folder 20 · Notebook 05 Challenge Solutions ===")
    N_q, N_p, D = 4, 16, 64

    # Synthesize query and document patch embeddings
    local_rng = np.random.default_rng(42)
    q_tokens = local_rng.standard_normal((N_q, D)).astype(np.float32)
    q_tokens /= np.linalg.norm(q_tokens, axis=-1, keepdims=True)

    d_patches = local_rng.standard_normal((N_p, D)).astype(np.float32)
    d_patches /= np.linalg.norm(d_patches, axis=-1, keepdims=True)

    # Test Challenge 1: int8 quantization
    q_int8, scales = quantize_embeddings_int8(d_patches)
    assert q_int8.dtype == np.int8
    assert q_int8.nbytes == d_patches.nbytes // 4, f"Expected 4x compression: {q_int8.nbytes} vs {d_patches.nbytes}"

    reconstructed_patches = dequantize_embeddings_int8(q_int8, scales)
    reconstruction_mae = np.mean(np.abs(d_patches - reconstructed_patches))
    print(f"✅ Challenge 1 (int8 Quantization): 4x compression achieved · Reconstruction MAE = {reconstruction_mae:.6f}")
    assert reconstruction_mae < 0.015, f"Quantization error too high: {reconstruction_mae}"

    # Verify MaxSim ranking preservation
    original_maxsim = float(np.sum(np.max(np.dot(q_tokens, d_patches.T), axis=1)))
    quant_maxsim = quantized_colpali_maxsim(q_tokens, q_int8, scales)
    maxsim_err = abs(original_maxsim - quant_maxsim)
    print(f"   Original MaxSim: {original_maxsim:.4f} · Quantized MaxSim: {quant_maxsim:.4f} (Error: {maxsim_err:.5f})")
    assert maxsim_err < 0.05, f"MaxSim score drift too high under int8: {maxsim_err}"

    # Test Challenge 2: Two-stage cascaded retriever
    # Create 10 synthetic documents where doc 7 contains a targeted needle patch in quadrant 2
    corpus_patches = [
        local_rng.standard_normal((N_p, D)).astype(np.float32)
        for _ in range(10)
    ]
    for p in corpus_patches:
        p /= np.linalg.norm(p, axis=-1, keepdims=True)

    # Insert needle in doc 7: make patch 5 highly aligned with query token 0
    corpus_patches[7][5] = q_tokens[0] + 0.05 * local_rng.standard_normal(D)
    corpus_patches[7][5] /= np.linalg.norm(corpus_patches[7][5])

    retriever = CascadedMultimodalRetriever(corpus_patches)
    best_id, candidates, s1_score, s2_score = retriever.search(q_tokens, stage1_top_k=5)

    print(f"✅ Challenge 2 (Two-Stage Pipeline): Retrieved Doc {best_id} (Candidates: {candidates})")
    print(f"   Stage 1 Dense Score: {s1_score:.4f} · Stage 2 MaxSim Score: {s2_score:.4f}")
    assert 7 in candidates, f"Target document 7 was dropped during Stage 1 filtering! Candidates: {candidates}"
    assert best_id == 7, f"Stage 2 ColPali reranker failed to pick document 7! Picked: {best_id}"

    print("✅ All Notebook 05 Challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
