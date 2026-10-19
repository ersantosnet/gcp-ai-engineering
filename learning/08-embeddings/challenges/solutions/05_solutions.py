"""Folder 08 · Notebook 05 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 08-embeddings/challenges/solutions/05_solutions.py

- Challenge 1 — From-Scratch Inverted File (IVF) & Faiss HNSW Parity:
  Build an Inverted File (IVF) coarse-quantization index from scratch with Voronoi cells
  (centroids). Verify that when sweeping nprobe to maximum (nprobe = nlist), IVF achieves
  recall@10 >= 0.95 (in fact 1.0 against brute force). Benchmark faiss.IndexHNSWFlat and
  verify recall@10 >= 0.90 under multi-threaded CPU constraints (faiss.omp_set_num_threads(2)).
- Challenge 2 — Product Quantization (PQ) with ADC vs SDC:
  Implement Product Quantization from scratch with M orthogonal subspaces and codebooks.
  Prove mathematically and numerically that Asymmetric Distance Computation (ADC) distance
  strictly matches the exact Euclidean distance to the PQ-reconstructed vector within 1e-5.
  Prove that ADC recall@10 >= SDC recall@10 at identical code size due to avoiding query
  quantization noise.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import faiss
import matplotlib
import numpy as np
from sklearn.cluster import KMeans

matplotlib.use("Agg")
learnkit.seed_everything(42)
faiss.omp_set_num_threads(2)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: From-Scratch IVF & Faiss HNSW
# ---------------------------------------------------------------------------------------------------------------------
class ScratchIVFIndex:
    """Inverted File (IVF) index built from scratch using KMeans coarse quantizer."""

    def __init__(self, nlist: int = 16) -> None:
        self.nlist = nlist
        self.centroids: np.ndarray | None = None
        self.inv_lists: dict[int, list[int]] = {i: [] for i in range(nlist)}
        self.vectors: np.ndarray | None = None

    def fit_and_add(self, vectors: np.ndarray) -> None:
        """Cluster vectors into nlist centroids and populate inverted posting lists."""
        self.vectors = vectors.astype(np.float64)
        kmeans = KMeans(n_clusters=self.nlist, random_state=42, n_init=5).fit(self.vectors)
        self.centroids = kmeans.cluster_centers_
        for idx, label in enumerate(kmeans.labels_):
            self.inv_lists[label].append(idx)

    def search(self, query: np.ndarray, top_k: int = 10, nprobe: int = 1) -> tuple[np.ndarray, np.ndarray]:
        """Query IVF index by inspecting the nearest nprobe centroids."""
        if self.centroids is None or self.vectors is None:
            raise ValueError("Index has not been populated.")

        # Distance to centroids
        centroid_dists = np.sum((self.centroids - query) ** 2, axis=1)
        probed_clusters = np.argsort(centroid_dists)[:nprobe]

        # Gather candidates from inverted lists
        candidates: list[int] = []
        for cluster_id in probed_clusters:
            candidates.extend(self.inv_lists[cluster_id])

        if not candidates:
            return np.array([]), np.array([])

        cand_array = np.array(candidates)
        cand_dists = np.sum((self.vectors[cand_array] - query) ** 2, axis=1)
        sort_order = np.argsort(cand_dists)[:top_k]

        return cand_dists[sort_order], cand_array[sort_order]


def run_challenge_1() -> None:
    """Challenge 1: From-scratch IVF and Faiss HNSW."""
    print("=" * 80)
    print("🧩 Challenge 1: From-Scratch IVF & Faiss HNSW")
    print("=" * 80)

    np.random.seed(42)
    n_docs, dim = 800, 32
    vectors = np.random.randn(n_docs, dim).astype(np.float64)
    queries = np.random.randn(40, dim).astype(np.float64)

    # Brute-force exact top 10 ground truth (L2 distance squared)
    exact_dists = np.sum((queries[:, None, :] - vectors[None, :, :]) ** 2, axis=-1)
    exact_top10 = np.argsort(exact_dists, axis=-1)[:, :10]

    # 1. From-scratch IVF verification
    nlist = 16
    ivf_index = ScratchIVFIndex(nlist=nlist)
    ivf_index.fit_and_add(vectors)

    # Sweep nprobe: at max nprobe = nlist, all inverted lists are searched -> Recall@10 must be >= 0.95 (1.0)
    recalls_max_nprobe = []
    for q_idx, q in enumerate(queries):
        _, top_cand = ivf_index.search(q, top_k=10, nprobe=nlist)
        rec = len(set(top_cand) & set(exact_top10[q_idx])) / 10.0
        recalls_max_nprobe.append(rec)

    mean_ivf_recall = float(np.mean(recalls_max_nprobe))
    print(f"From-scratch IVF Recall@10 at max nprobe ({nlist}): {mean_ivf_recall:.4f}")

    learnkit.check(
        mean_ivf_recall >= 0.95,
        f"From-scratch IVF reaches Recall@10 >= 0.95 at max nprobe (measured: {mean_ivf_recall:.4f})",
    )

    # 2. Faiss IndexHNSWFlat verification
    vecs_f32 = vectors.astype(np.float32)
    queries_f32 = queries.astype(np.float32)

    hnsw = faiss.IndexHNSWFlat(dim, 16)
    hnsw.hnsw.efSearch = 64
    hnsw.hnsw.efConstruction = 64
    hnsw.add(vecs_f32)
    _, hnsw_top10 = hnsw.search(queries_f32, 10)

    hnsw_recalls = [
        len(set(hnsw_top10[i]) & set(exact_top10[i])) / 10.0
        for i in range(len(queries))
    ]
    mean_hnsw_recall = float(np.mean(hnsw_recalls))
    print(f"Faiss IndexHNSWFlat Recall@10: {mean_hnsw_recall:.4f}")

    learnkit.check(
        mean_hnsw_recall >= 0.90,
        f"Faiss IndexHNSWFlat Recall@10 >= 0.90 (measured: {mean_hnsw_recall:.4f})",
    )
    print("✓ IVF and Faiss HNSW index correctness successfully verified.")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Product Quantization (PQ) with ADC vs SDC
# ---------------------------------------------------------------------------------------------------------------------
class ScratchProductQuantizer:
    """Product Quantizer (Jégou, Douze & Schmid, IEEE TPAMI 2011)."""

    def __init__(self, n_subspaces: int = 4, n_centroids: int = 16) -> None:
        self.m = n_subspaces
        self.k = n_centroids
        self.codebooks: list[np.ndarray] = []
        self.sub_dim: int = 0

    def fit_and_encode(self, x: np.ndarray) -> np.ndarray:
        """Learn codebooks for each subspace and quantize database vectors."""
        n_samples, dim = x.shape
        self.sub_dim = dim // self.m
        codes = np.zeros((n_samples, self.m), dtype=np.int32)
        self.codebooks = []

        for m_idx in range(self.m):
            start = m_idx * self.sub_dim
            end = (m_idx + 1) * self.sub_dim
            sub_x = x[:, start:end]

            kmeans = KMeans(n_clusters=self.k, random_state=42 + m_idx, n_init=5).fit(sub_x)
            self.codebooks.append(kmeans.cluster_centers_)
            codes[:, m_idx] = kmeans.labels_

        return codes

    def reconstruct(self, codes: np.ndarray) -> np.ndarray:
        """Decode quantized codes into reconstructed vectors."""
        n_samples = len(codes)
        reconstructed = np.zeros((n_samples, self.m * self.sub_dim), dtype=np.float64)
        for m_idx in range(self.m):
            start = m_idx * self.sub_dim
            end = (m_idx + 1) * self.sub_dim
            reconstructed[:, start:end] = self.codebooks[m_idx][codes[:, m_idx]]
        return reconstructed

    def compute_adc_distances(self, query: np.ndarray, codes: np.ndarray) -> np.ndarray:
        """Compute Asymmetric Distance Computation (ADC) distances from unquantized query."""
        n_samples = len(codes)
        dists = np.zeros(n_samples, dtype=np.float64)
        for m_idx in range(self.m):
            q_sub = query[m_idx * self.sub_dim : (m_idx + 1) * self.sub_dim]
            # Precompute distance from q_sub to all K centroids in this subspace
            centroid_dists = np.sum((self.codebooks[m_idx] - q_sub) ** 2, axis=1)  # (K,)
            dists += centroid_dists[codes[:, m_idx]]
        return dists

    def compute_sdc_distances(self, query: np.ndarray, codes: np.ndarray) -> np.ndarray:
        """Compute Symmetric Distance Computation (SDC) distances where query is also quantized."""
        n_samples = len(codes)
        dists = np.zeros(n_samples, dtype=np.float64)
        for m_idx in range(self.m):
            q_sub = query[m_idx * self.sub_dim : (m_idx + 1) * self.sub_dim]
            # Quantize query sub-vector
            q_code = int(np.argmin(np.sum((self.codebooks[m_idx] - q_sub) ** 2, axis=1)))
            # Lookup distance between query centroid and database vector centroids
            centroid_to_centroid = np.sum(
                (self.codebooks[m_idx][q_code] - self.codebooks[m_idx]) ** 2,
                axis=1,
            )
            dists += centroid_to_centroid[codes[:, m_idx]]
        return dists


def run_challenge_2() -> None:
    """Challenge 2: Product Quantization ADC Parity and ADC >= SDC Proof."""
    print("=" * 80)
    print("🧩 Challenge 2: Product Quantization (ADC Parity & ADC >= SDC)")
    print("=" * 80)

    # Use real semantic embeddings from repo documentation
    docs = learnkit.data.load_repo_corpus("docs")
    texts = [d["text"][:300] for d in docs if len(d["text"]) > 50]
    encoder = learnkit.data.load_sentence_encoder()
    all_vectors = encoder.encode(
        texts,
        show_progress_bar=False,
        normalize_embeddings=True,
    ).astype(np.float64)

    # Partition into query vectors and database targets
    n_queries = 8
    queries = all_vectors[:n_queries]
    vectors = all_vectors[n_queries:]
    n_docs, dim = vectors.shape

    exact_dists = np.sum((queries[:, None, :] - vectors[None, :, :]) ** 2, axis=-1)
    k_eval = min(5, n_docs)
    exact_topk = np.argsort(exact_dists, axis=-1)[:, :k_eval]

    pq = ScratchProductQuantizer(n_subspaces=8, n_centroids=8)
    codes = pq.fit_and_encode(vectors)
    reconstructed_vectors = pq.reconstruct(codes)

    # 1. Exact ADC parity check: d_ADC(q, x) == ||q - x_hat||^2 within 1e-5
    for q_idx in range(min(5, n_queries)):
        q = queries[q_idx]
        adc_dists = pq.compute_adc_distances(q, codes)
        exact_recon_dists = np.sum((reconstructed_vectors - q) ** 2, axis=1)

        learnkit.assert_close(
            adc_dists,
            exact_recon_dists,
            atol=1e-5,
            name=f"ADC distance vs exact reconstructed distance query {q_idx}",
        )
    print("✓ ADC distance parity strictly verified against reconstructed vectors (atol < 1e-5).")

    # 2. ADC recall >= SDC recall verification
    adc_recalls, sdc_recalls = [], []
    for q_idx, q in enumerate(queries):
        adc_d = pq.compute_adc_distances(q, codes)
        sdc_d = pq.compute_sdc_distances(q, codes)

        adc_top = np.argsort(adc_d)[:k_eval]
        sdc_top = np.argsort(sdc_d)[:k_eval]

        adc_recalls.append(len(set(adc_top) & set(exact_topk[q_idx])) / float(k_eval))
        sdc_recalls.append(len(set(sdc_top) & set(exact_topk[q_idx])) / float(k_eval))

    mean_adc = float(np.mean(adc_recalls))
    mean_sdc = float(np.mean(sdc_recalls))
    print(f"PQ ADC Mean Recall@{k_eval}: {mean_adc:.4f}")
    print(f"PQ SDC Mean Recall@{k_eval}: {mean_sdc:.4f}")

    learnkit.check(
        mean_adc >= mean_sdc,
        f"ADC Recall@{k_eval} ({mean_adc:.4f}) >= SDC Recall@{k_eval} ({mean_sdc:.4f}) at identical code size",
    )
    print("✓ ADC superiority over SDC proven: keeping the query unquantized preserves higher recall.")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("\n✅ All Folder 08 · Notebook 05 challenge assertions passed successfully.")
