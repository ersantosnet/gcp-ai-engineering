"""
Lesson 06.3 Demo: Collaborative Filtering & Hybrid Recommendation Engines (NMF, SVD, KNN)
=========================================================================================
Demonstrates:
1. Generating a realistic sparse User-Item interaction matrix across 4 latent item genres.
2. Comparing Popularity Baseline, `TruncatedSVD`, and `NMF(init='nndsvda')` on held-out
   masked interactions using Hit-Rate@5, Precision@5, and RMSE.
3. Building a Hybrid Item-to-Item Cosine `NearestNeighbors` retriever combining NMF latent
   factors ($H^T$) with content metadata.
"""

import numpy as np
import pandas as pd
from sklearn.decomposition import NMF, TruncatedSVD
from sklearn.preprocessing import normalize
from sklearn.neighbors import NearestNeighbors


def simulate_recsys_catalog(
    n_users: int = 500, n_items: int = 120, seed: int = 42
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    """
    Create a catalog of 120 items spanning 4 true genres ('SciFi_AI', 'Cloud_Eng', 'FinTech', 'BioMed')
    and simulate a sparse observed User-Item interaction matrix R_obs plus held-out test interactions.
    """
    rng = np.random.default_rng(seed)
    genres = ["SciFi_AI", "Cloud_Eng", "FinTech", "BioMed"]
    item_genres = np.repeat(genres, n_items // 4)

    # True non-negative latent matrices
    true_H = np.zeros((4, n_items))
    for g_idx in range(4):
        mask = item_genres == genres[g_idx]
        true_H[g_idx, mask] = rng.uniform(1.5, 3.2, size=np.sum(mask))
        # Small cross-genre appeal
        true_H[g_idx, ~mask] = rng.uniform(0.0, 0.25, size=np.sum(~mask))

    user_primary_genre = rng.integers(0, 4, size=n_users)
    true_W = rng.uniform(0.05, 0.20, size=(n_users, 4))
    for u in range(n_users):
        true_W[u, user_primary_genre[u]] = rng.uniform(1.4, 2.2)

    R_full = np.clip(true_W @ true_H + rng.normal(0, 0.25, size=(n_users, n_items)), 0.0, 5.0)

    # Observe 18% of interactions in R_train; hold out 2 high-affinity items per user in R_test
    obs_mask = rng.uniform(size=(n_users, n_items)) < 0.18
    R_train = np.where(obs_mask, np.round(R_full, 1), 0.0)
    R_test = np.zeros_like(R_train)

    for u in range(n_users):
        unobserved_candidates = np.where(~obs_mask[u] & (R_full[u] >= 3.2))[0]
        if len(unobserved_candidates) >= 2:
            chosen = rng.choice(unobserved_candidates, size=2, replace=False)
            R_test[u, chosen] = R_full[u, chosen]

    catalog_df = pd.DataFrame({
        "item_id": np.arange(n_items),
        "title": [f"{item_genres[i]}_Course_{i:03d}" for i in range(n_items)],
        "genre": item_genres,
    })
    return R_train, R_test, catalog_df


def evaluate_top_k_recommendations(
    R_scores: np.ndarray, R_train: np.ndarray, R_test: np.ndarray, k: int = 5
) -> dict[str, float]:
    """Evaluate Top-K Hit Rate, Precision@K, and held-out rating RMSE after masking seen items."""
    masked_scores = R_scores.copy()
    masked_scores[R_train > 0] = -np.inf

    hits = 0
    total_precision = 0.0
    valid_users = 0

    for u in range(len(R_train)):
        test_items = set(np.where(R_test[u] > 0)[0])
        if not test_items:
            continue
        valid_users += 1
        top_k_items = set(np.argsort(masked_scores[u])[::-1][:k])
        overlap = len(top_k_items & test_items)
        if overlap > 0:
            hits += 1
        total_precision += overlap / k

    test_mask = R_test > 0
    rmse = float(np.sqrt(np.mean((R_test[test_mask] - R_scores[test_mask]) ** 2)))
    return {
        f"Hit-Rate@{k}": hits / max(valid_users, 1),
        f"Precision@{k}": total_precision / max(valid_users, 1),
        "Held-Out Scale Error": rmse,
    }


def main() -> None:
    print("=" * 90)
    print("🎬 LESSON 06.3: MATRIX FACTORIZATION & RECOMMENDATION ENGINES (NMF, SVD, KNN)")
    print("=" * 90)

    R_train, R_test, catalog_df = simulate_recsys_catalog(n_users=500, n_items=120, seed=42)
    sparsity_pct = (1.0 - np.count_nonzero(R_train) / R_train.size) * 100.0
    print(f"\n[1] Interaction Matrix Profile: {R_train.shape[0]} Users x {R_train.shape[1]} Items "
          f"(Sparsity = {sparsity_pct:.1f}% Zeros)")

    # 1. Baseline: Global Popularity (Mean Item Score)
    item_pop = R_train.mean(axis=0, keepdims=True)
    R_pop = np.repeat(item_pop, len(R_train), axis=0)

    # 2. TruncatedSVD Latent Factor Collaborative Filtering
    tsvd = TruncatedSVD(n_components=4, random_state=42)
    U_svd = tsvd.fit_transform(R_train)
    R_svd = U_svd @ tsvd.components_

    # 3. Non-Negative Matrix Factorization (NMF with NNDSVDA initialization)
    nmf = NMF(n_components=4, init="nndsvda", l1_ratio=0.15, alpha_W=0.01, max_iter=400, random_state=42)
    W_nmf = nmf.fit_transform(R_train)
    H_nmf = nmf.components_
    R_nmf = W_nmf @ H_nmf

    # Rescale reconstructed scores to match observed rating scale for active entries
    obs_scale = R_train[R_train > 0].mean() / max(R_nmf[R_train > 0].mean(), 1e-8)
    R_nmf_scaled = R_nmf * obs_scale
    R_svd_scaled = R_svd * (R_train[R_train > 0].mean() / max(R_svd[R_train > 0].mean(), 1e-8))

    bench_rows = []
    for name, pred_mat in [
        ("Global Popularity Baseline", R_pop),
        ("TruncatedSVD (k=4 Spectral Factors)", R_svd_scaled),
        ("NMF (k=4 Non-Negative Additive Topics)", R_nmf_scaled),
    ]:
        metrics = evaluate_top_k_recommendations(pred_mat, R_train, R_test, k=5)
        bench_rows.append({
            "Recommender Engine": name,
            "Hit-Rate@5": f"{metrics['Hit-Rate@5']*100:.2f}%",
            "Precision@5": f"{metrics['Precision@5']*100:.2f}%",
            "Held-Out Rating RMSE": f"{metrics['Held-Out Scale Error']:.4f}",
        })

    print("\n[2] Offline Top-5 Recommendation Evaluation on Unseen Held-Out Interactions:")
    print(pd.DataFrame(bench_rows).to_string(index=False))

    # 4. Hybrid Item-to-Item Cosine NearestNeighbors Retriever (NMF H.T + One-Hot Genre Content)
    content_ohe = pd.get_dummies(catalog_df["genre"], dtype=float).to_numpy()
    hybrid_item_vectors = np.hstack([
        normalize(H_nmf.T, norm="l2") * 0.75,
        normalize(content_ohe, norm="l2") * 0.25,
    ])
    item_knn = NearestNeighbors(n_neighbors=5, metric="cosine", algorithm="brute").fit(hybrid_item_vectors)

    query_id = 5  # SciFi_AI_Course_005
    dists, indices = item_knn.kneighbors(hybrid_item_vectors[[query_id]])
    rec_df = catalog_df.iloc[indices[0][1:]].copy()
    rec_df["Cosine_Similarity"] = np.round(1.0 - dists[0][1:], 4)

    print(f"\n[3] Hybrid Item-to-Item Cosine Recommendations for '{catalog_df.loc[query_id, 'title']}':")
    print(rec_df.to_string(index=False))
    print("=" * 90)


if __name__ == "__main__":
    main()
