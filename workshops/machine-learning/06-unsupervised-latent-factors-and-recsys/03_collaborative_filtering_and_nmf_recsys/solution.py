"""
Lesson 06.3 Reference Solution: Collaborative Filtering & NMF Recommendation Engines
====================================================================================
Complete runnable reference implementation passing all verification assertions.
"""

import numpy as np
from sklearn.decomposition import NMF
from sklearn.neighbors import NearestNeighbors


def nmf_top_k_recommendations(R_train: np.ndarray, n_components: int = 4, k: int = 5) -> tuple[np.ndarray, np.ndarray]:
    """
    Fit NMF, reconstruct R_hat, mask seen items (`R_train > 0`) with `-np.inf`,
    and return `(top_k_indices, H)`.
    """
    nmf = NMF(n_components=n_components, init="nndsvda", max_iter=400, random_state=42)
    W = nmf.fit_transform(R_train)
    H = nmf.components_
    R_hat = W @ H
    R_hat[R_train > 0] = -np.inf
    top_k_indices = np.argsort(R_hat, axis=1)[:, ::-1][:, :k]
    return top_k_indices, H


def find_similar_items_cosine(H: np.ndarray, item_id: int, k: int = 4) -> np.ndarray:
    """
    Fit a `NearestNeighbors(n_neighbors=k + 1, metric='cosine')` on `H.T`
    and return the 1D array of `k` nearest item indices for `item_id` (excluding `item_id` itself).
    """
    item_matrix = H.T
    knn = NearestNeighbors(n_neighbors=k + 1, metric="cosine", algorithm="brute").fit(item_matrix)
    _, indices = knn.kneighbors(item_matrix[[item_id]])
    neighbors = [idx for idx in indices[0] if idx != item_id][:k]
    return np.array(neighbors, dtype=int)


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    n_users, n_items = 300, 80
    item_genres = np.repeat([0, 1, 2, 3], 20)
    true_H = np.array([np.where(item_genres == g, 2.5, 0.05) for g in range(4)])
    user_pref = rng.integers(0, 4, size=n_users)
    true_W = np.array([[2.0 if g == user_pref[u] else 0.05 for g in range(4)] for u in range(n_users)])
    R_full = true_W @ true_H + rng.uniform(0, 0.15, size=(n_users, n_items))

    obs_mask = rng.uniform(size=(n_users, n_items)) < 0.20
    R_train = np.where(obs_mask, R_full, 0.0)

    top_k, H_learned = nmf_top_k_recommendations(R_train, n_components=4, k=5)
    assert top_k.shape == (n_users, 5), f"Expected shape {(n_users, 5)}, got {top_k.shape}"

    # Verify no already-seen items were recommended
    for u in range(n_users):
        assert all(R_train[u, idx] == 0.0 for idx in top_k[u]), f"User {u} was recommended an already-seen item!"

    # Verify genre alignment accuracy of Top-5 recommendations
    genre_matches = np.mean([np.mean(item_genres[top_k[u]] == user_pref[u]) for u in range(n_users)])
    print(f"NMF Top-5 Unseen Recommendation Genre Match Rate: {genre_matches*100:.2f}%")
    assert genre_matches > 0.85, f"Expected >85% genre match rate, got {genre_matches*100:.2f}%"

    # Verify Cosine Item-to-Item NearestNeighbors
    sim_items = find_similar_items_cosine(H_learned, item_id=0, k=4)
    assert len(sim_items) == 4 and 0 not in sim_items, "Must return 4 neighbor items excluding item 0 itself!"
    assert np.all(item_genres[sim_items] == item_genres[0]), "Similar items must belong to the same latent genre!"
    print(f"Item 0 (Genre {item_genres[0]}) Top-4 Cosine Neighbors: {sim_items.tolist()} (Genres: {item_genres[sim_items].tolist()})")
    print("\n✅ All Lesson 06.3 Solution assertions passed!")
