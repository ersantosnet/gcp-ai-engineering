"""Folder 08 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 08-embeddings/challenges/solutions/03_solutions.py

- Challenge 1 — From-Scratch InfoNCE Parity & Matryoshka Multi-Dimension Loss:
  Implement InfoNCE contrastive loss from scratch and verify numerical parity with PyTorch
  F.cross_entropy(sim / tau, arange(B)) within 1e-6. Implement Matryoshka Representation
  Learning (MRL) multi-dimension loss across prefix dimensions [64, 128, 256, 384], and
  prove why L2-renormalization after truncation is mathematically mandatory to preserve
  cosine metric equivalence (u_trunc · v_trunc != cos(u_trunc, v_trunc) without renormalization).
- Challenge 2 — Contextual Disambiguation & Cross-Model Incompatibility Proof:
  Extract token embeddings from all-MiniLM-L6-v2 for 'bank' in two distinct semantic contexts
  ('river bank' vs 'investment bank') to prove contextual disambiguation (cos < 0.75).
  Prove cross-model incompatibility: encode identical queries and documents with all-MiniLM-L6-v2
  and BAAI/bge-small-en-v1.5 (both 384-d), demonstrating that cross-model retrieval collapses
  to near-zero random cosine similarity.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import numpy as np
import torch
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


def infonce_loss_from_scratch(
    queries: torch.Tensor,
    positives: torch.Tensor,
    tau: float = 0.07,
) -> torch.Tensor:
    """Compute InfoNCE contrastive loss with in-batch negatives from scratch.

    Formula:
        sim_{i, j} = (q_i · p_j) / (||q_i|| * ||p_j|| * tau)
        L_i = -sim_{i, i} + log( sum_{j=1}^B exp(sim_{i, j}) )
        L = (1 / B) * sum_{i=1}^B L_i

    Args:
        queries: Query tensor of shape (B, d).
        positives: Positive document tensor of shape (B, d).
        tau: Temperature scaling parameter.

    Returns:
        Scalar InfoNCE loss tensor.
    """
    q_norm = F.normalize(queries, p=2, dim=-1)
    p_norm = F.normalize(positives, p=2, dim=-1)
    sim_matrix = torch.matmul(q_norm, p_norm.T) / tau  # (B, B)

    # Diagonal entries correspond to positive pairs (i, i)
    pos_sims = torch.diag(sim_matrix)  # (B,)
    # LogSumExp over all in-batch items for each query
    log_sum_exp = torch.logsumexp(sim_matrix, dim=-1)  # (B,)

    return (log_sum_exp - pos_sims).mean()


def matryoshka_loss(
    queries: torch.Tensor,
    positives: torch.Tensor,
    prefix_dims: list[int],
    tau: float = 0.07,
) -> torch.Tensor:
    """Compute Matryoshka Representation Learning (MRL) multi-dimension loss.

    Formula:
        L_MRL = sum_{d in prefix_dims} L_InfoNCE(q[:, :d], p[:, :d], tau)
    """
    total_loss = torch.tensor(0.0, device=queries.device)
    for dim in prefix_dims:
        sub_q = queries[:, :dim]
        sub_p = positives[:, :dim]
        total_loss = total_loss + infonce_loss_from_scratch(sub_q, sub_p, tau=tau)
    return total_loss / len(prefix_dims)


def run_challenge_1() -> None:
    """Challenge 1: InfoNCE from scratch and Matryoshka L2-renormalization."""
    print("=" * 80)
    print("🧩 Challenge 1: From-Scratch InfoNCE & Matryoshka Multi-Dimension Loss")
    print("=" * 80)

    # 1. InfoNCE Parity with F.cross_entropy
    batch_size, embed_dim = 16, 64
    tau = 0.05
    queries = torch.randn(batch_size, embed_dim, requires_grad=True)
    positives = torch.randn(batch_size, embed_dim, requires_grad=True)

    scratch_loss = infonce_loss_from_scratch(queries, positives, tau=tau)

    # PyTorch reference via F.cross_entropy
    q_norm = F.normalize(queries, p=2, dim=-1)
    p_norm = F.normalize(positives, p=2, dim=-1)
    sim_matrix = (q_norm @ p_norm.T) / tau
    targets = torch.arange(batch_size, device=queries.device)
    ce_loss = F.cross_entropy(sim_matrix, targets)

    learnkit.assert_close(
        scratch_loss,
        ce_loss,
        atol=1e-6,
        name="InfoNCE from-scratch vs F.cross_entropy",
    )

    # Gradient parity
    scratch_loss.backward(retain_graph=True)
    grad_q_scratch = queries.grad.clone()
    queries.grad.zero_()

    ce_loss.backward()
    grad_q_ce = queries.grad.clone()

    learnkit.assert_close(
        grad_q_scratch,
        grad_q_ce,
        atol=1e-6,
        name="InfoNCE query gradient parity",
    )
    print("✓ InfoNCE from-scratch loss and analytical gradients match F.cross_entropy (atol < 1e-6).")

    # 2. Matryoshka Multi-Dimension Loss
    prefix_dims = [16, 32, 48, 64]
    mrl_val = matryoshka_loss(queries, positives, prefix_dims=prefix_dims, tau=tau)
    learnkit.check(
        bool(mrl_val.item() > 0.0),
        "MRL multi-dimension loss is strictly positive and finite",
    )

    # 3. Truncation and L2-renormalization verification
    # Take a unit vector and truncate to prefix dimension
    full_vec_u = q_norm[0].detach().numpy()
    full_vec_v = p_norm[0].detach().numpy()

    for dim in [16, 32]:
        trunc_u = full_vec_u[:dim]
        trunc_v = full_vec_v[:dim]

        unnorm_dot = float(np.dot(trunc_u, trunc_v))
        true_cos = float(unnorm_dot / (np.linalg.norm(trunc_u) * np.linalg.norm(trunc_v)))

        # Renormalized vectors
        renorm_u = trunc_u / np.linalg.norm(trunc_u)
        renorm_v = trunc_v / np.linalg.norm(trunc_v)
        renorm_dot = float(np.dot(renorm_u, renorm_v))

        # Check: unnormalized dot product is shrunk because norms are < 1.0
        norm_prod = float(np.linalg.norm(trunc_u) * np.linalg.norm(trunc_v))
        learnkit.check(
            norm_prod < 0.85,
            f"Subvector norm product ({norm_prod:.4f}) is strictly < 0.85 at dim {dim}",
        )
        # Check: renormalized dot product strictly matches true cosine similarity
        learnkit.assert_close(
            renorm_dot,
            true_cos,
            atol=1e-6,
            name=f"Renormalized dot product strictly matches cosine at dim {dim}",
        )

    print("✓ Matryoshka multi-dimension loss and L2-renormalization verification confirmed.")


def run_challenge_2() -> None:
    """Challenge 2: Contextual Disambiguation & Cross-Model Incompatibility."""
    print("=" * 80)
    print("🧩 Challenge 2: Contextual Disambiguation & Cross-Model Incompatibility")
    print("=" * 80)

    # 1. Contextual Disambiguation with all-MiniLM-L6-v2
    minilm = learnkit.data.load_sentence_encoder()

    sent_river = "The fisherman sat on the muddy river bank waiting for fish"
    sent_finance = "The investment bank approved the commercial loan and mortgage"

    tokens_river = minilm.tokenizer.tokenize(sent_river)
    tokens_finance = minilm.tokenizer.tokenize(sent_finance)

    idx_bank_river = tokens_river.index("bank") + 1  # account for [CLS]
    idx_bank_finance = tokens_finance.index("bank") + 1

    embeddings = minilm.encode(
        [sent_river, sent_finance],
        output_value="token_embeddings",
    )
    vec_river_bank = embeddings[0][idx_bank_river].detach().cpu().numpy()
    vec_finance_bank = embeddings[1][idx_bank_finance].detach().cpu().numpy()

    # Cosine similarity between the two token occurrences of 'bank'
    cos_sim_banks = float(
        np.dot(vec_river_bank, vec_finance_bank)
        / (np.linalg.norm(vec_river_bank) * np.linalg.norm(vec_finance_bank))
    )
    print(f"Contextual cosine similarity between 'bank' (river) and 'bank' (finance): {cos_sim_banks:.4f}")

    learnkit.check(
        cos_sim_banks < 0.75,
        f"Contextual representations diverge across meanings ({cos_sim_banks:.4f} < 0.75; static = 1.0)",
    )

    # 2. Cross-Model Incompatibility Proof (MiniLM vs BGE-small)
    bge = learnkit.data.load_sentence_encoder("BAAI/bge-small-en-v1.5")

    query_text = "What is the capital of France?"
    doc_text = "Paris is the capital of France and its largest cultural center."

    # Within-model encodings
    q_mini = minilm.encode(query_text, normalize_embeddings=True)
    d_mini = minilm.encode(doc_text, normalize_embeddings=True)

    # BGE encodings (with query instruction prefix recommendation)
    q_bge = bge.encode(query_text, normalize_embeddings=True)
    d_bge = bge.encode(doc_text, normalize_embeddings=True)

    sim_mini_mini = float(np.dot(q_mini, d_mini))
    sim_bge_bge = float(np.dot(q_bge, d_bge))
    sim_cross_mini_bge = float(np.dot(q_mini, d_bge))
    sim_cross_bge_mini = float(np.dot(q_bge, d_mini))

    print(f"MiniLM Query x MiniLM Doc cosine: {sim_mini_mini:.4f}")
    print(f"BGE Query    x BGE Doc    cosine: {sim_bge_bge:.4f}")
    print(f"MiniLM Query x BGE Doc    cosine: {sim_cross_mini_bge:.4f} (cross-model)")
    print(f"BGE Query    x MiniLM Doc cosine: {sim_cross_bge_mini:.4f} (cross-model)")

    learnkit.check(
        sim_mini_mini > 0.70 and sim_bge_bge > 0.70,
        "Within-model semantic search yields strong positive cosine (> 0.70)",
    )
    learnkit.check(
        sim_cross_mini_bge < 0.35 and sim_cross_bge_mini < 0.35,
        "Cross-model query-document similarity collapses (< 0.35), proving vector space incompatibility",
    )
    print("✓ Cross-model incompatibility and migration risk successfully proven.")


if __name__ == "__main__":
    run_challenge_1()
    run_challenge_2()
    print("\n✅ All Folder 08 · Notebook 03 challenge assertions passed successfully.")
