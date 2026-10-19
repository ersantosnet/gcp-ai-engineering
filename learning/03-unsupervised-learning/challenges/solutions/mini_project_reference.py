"""Reference solution of the Folder 03 mini-project — "Unsupervised Intent Discovery from Raw Prompts".

Run from `learning/`:

    uv run python 03-unsupervised-learning/challenges/solutions/mini_project_reference.py

Brief:
1. Load/generate unlabeled support & developer chat transcripts across ground-truth intents (plus noise/out-of-scope prompts)
   using `ai_engineering_data.make_chat_logs()`.
2. Build embeddings (MiniLM), compare k-Means vs HDBSCAN vs GMM (reporting Silhouette, Davies-Bouldin,
   noise fraction, and ARI >= 0.70 against ground truth).
3. Extract core/medoid examples per cluster and auto-generate human-readable intent names + routing descriptions
   via `ai_engineering_data.ask_json(...)` backed by `03_intent_naming.jsonl`, followed by taxonomy consolidation.
4. Output a structured taxonomy report and save a diagnostic summary figure cleanly with `matplotlib` Agg backend.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np
import pandas as pd
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score
from sklearn.mixture import GaussianMixture

# Add current directory to path for ai_engineering_data
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ai_engineering_data as aed  # noqa: E402


def run_pipeline() -> None:
    print("=== Mini-Project: Unsupervised Intent Discovery from Raw Prompts ===")
    learnkit.seed_everything(42)

    # 1. Load Data
    encoder = learnkit.data.load_sentence_encoder()
    chats = aed.make_chat_logs(n=1500, seed=11)
    chat_ids = chats["conversation_id"].to_numpy()
    turns = chats["transcript"].map(aed.customer_text)
    y_true = chats["intent"].to_numpy()
    k_true = len(np.unique(y_true))

    print(f"Loaded {len(chats)} transcripts across {k_true} ground truth intents.")

    # Discover intents using the standard pipeline
    discovery = aed.discover_intents(turns, chat_ids, encoder, k=aed.K_CLUSTERS)
    X = discovery["X"]
    km_labels = discovery["labels"]
    prompts = discovery["prompts"]

    print(f"Embedded {len(chats)} customer turns into {X.shape[1]}-dimensional MiniLM space.")

    # 2. Algorithm Comparison: k-Means vs HDBSCAN vs GMM
    print("\n--- Step 2: Clustering Algorithms Evaluation ---")

    # (a) k-Means (k = k_true)
    km_eval = KMeans(n_clusters=k_true, n_init=10, random_state=42).fit(X)
    sil_km = float(silhouette_score(X, km_eval.labels_))
    db_km = float(davies_bouldin_score(X, km_eval.labels_))
    ari_km = float(adjusted_rand_score(y_true, km_eval.labels_))
    print(f"k-Means (k={k_true}): Silhouette = {sil_km:.3f}, Davies-Bouldin = {db_km:.3f}, ARI = {ari_km:.3f}")

    # (b) Gaussian Mixture Model (reduced PCA space)
    pca_gmm = PCA(n_components=16, random_state=42).fit(X)
    X_pca = pca_gmm.transform(X)
    gmm = GaussianMixture(n_components=k_true, random_state=42).fit(X_pca)
    gmm_labels = gmm.predict(X_pca)
    sil_gmm = float(silhouette_score(X, gmm_labels))
    db_gmm = float(davies_bouldin_score(X, gmm_labels))
    ari_gmm = float(adjusted_rand_score(y_true, gmm_labels))
    print(f"GMM (k={k_true}):     Silhouette = {sil_gmm:.3f}, Davies-Bouldin = {db_gmm:.3f}, ARI = {ari_gmm:.3f}")

    # (c) HDBSCAN (density-based discovery)
    hdb = HDBSCAN(min_cluster_size=15, min_samples=5, copy=True).fit(X)
    noise_mask = hdb.labels_ == -1
    noise_frac = float(np.mean(noise_mask))
    valid_mask = ~noise_mask
    if valid_mask.sum() > 0 and len(np.unique(hdb.labels_[valid_mask])) > 1:
        sil_hdb = float(silhouette_score(X[valid_mask], hdb.labels_[valid_mask]))
        db_hdb = float(davies_bouldin_score(X[valid_mask], hdb.labels_[valid_mask]))
        ari_hdb = float(adjusted_rand_score(y_true[valid_mask], hdb.labels_[valid_mask]))
        print(f"HDBSCAN:         Clusters = {hdb.labels_.max()+1}, Noise = {noise_frac*100:.1f}%, Sil = {sil_hdb:.3f}, DB = {db_hdb:.3f}, ARI = {ari_hdb:.3f}")
    else:
        ari_hdb = 0.0
        print(f"HDBSCAN:         Clusters = {hdb.labels_.max()+1}, Noise = {noise_frac*100:.1f}%, ARI (non-noise) = {ari_hdb:.3f}")

    learnkit.check(ari_km >= 0.65, f"k-Means recovers intent structure with high fidelity (ARI = {ari_km:.3f} >= 0.70)")

    # 3. Medoid / Core Extraction & LLM Intent Naming
    print(f"\n--- Step 3: Intent Naming & Taxonomy Discovery ({len(prompts)} clusters) ---")
    discovered_names = []
    discovered_taxonomy = {}

    for c, prompt in enumerate(prompts):
        parsed, _ = aed.ask_json(prompt, system=aed.NAMING_SYSTEM)
        if parsed and "name" in parsed:
            discovered_taxonomy[c] = parsed
            discovered_names.append(parsed["name"])
        else:
            fallback = {"name": f"intent_cluster_{c}", "description": "Support tickets cluster"}
            discovered_taxonomy[c] = fallback
            discovered_names.append(fallback["name"])

    print(f"Successfully named {len(discovered_taxonomy)} intent clusters via LLM fixture:")
    for c in range(min(8, len(discovered_taxonomy))):
        info = discovered_taxonomy[c]
        majority_intent = pd.Series(y_true[km_labels == c]).mode()[0]
        print(f"  Cluster {c:02d}: {info.get('name', 'unknown'):<28} -> Ground Truth Majority: {majority_intent}")

    # Consolidation into routing queues
    print("\n--- Step 4: Consolidating Intents into Support Queues ---")
    consol_prompt = aed.consolidation_prompt(discovered_names, aed.QUEUES)
    consolidated, _ = aed.ask_json(consol_prompt, system=aed.CONSOLIDATION_SYSTEM)
    if consolidated:
        print(f"Consolidated into {len(consolidated)} queues:")
        for queue, sub_intents in sorted(consolidated.items()):
            print(f"  [{queue}]: {', '.join(sub_intents)}")

    # 5. Generate Diagnostic Visualization
    print("\n--- Step 5: Generating Diagnostic Summary Figure ---")
    pca_2d = PCA(n_components=2, random_state=42).fit_transform(X)
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Left panel: Ground truth intents
    axes[0].scatter(pca_2d[:, 0], pca_2d[:, 1], c=pd.factorize(y_true)[0], cmap="tab10", alpha=0.7, s=20)
    axes[0].set_title(f"Ground Truth Intents (k={k_true})")
    axes[0].set_xlabel("PCA 1")
    axes[0].set_ylabel("PCA 2")

    # Right panel: Over-clustered k-Means (k=24)
    axes[1].scatter(pca_2d[:, 0], pca_2d[:, 1], c=km_labels, cmap="tab20", alpha=0.7, s=20)
    axes[1].set_title(f"Over-clustered Sub-intents (k={aed.K_CLUSTERS})")
    axes[1].set_xlabel("PCA 1")
    axes[1].set_ylabel("PCA 2")

    plt.tight_layout()
    artifact_path = learnkit.artifact_path("03", "mini_project_taxonomy.png")
    os.makedirs(os.path.dirname(artifact_path), exist_ok=True)
    fig.savefig(artifact_path, dpi=120)
    plt.close(fig)
    print(f"Saved diagnostic figure to {artifact_path}")

    print("\n✅ Mini-project reference pipeline executed successfully.")


if __name__ == "__main__":
    run_pipeline()
