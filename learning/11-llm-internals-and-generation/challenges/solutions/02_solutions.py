"""Folder 11 · Notebook 02 — Reference solutions to challenges.

Run from `learning/`: uv run python 11-llm-internals-and-generation/challenges/solutions/02_solutions.py

- Challenge 1 — Logit Lens Vector Cosine Convergence & Early Exit Entropy:
  Measure the geometric alignment between intermediate residual states h^(l) and the final
  representation h^(L), and analyze entropy collapse across layers.
- Challenge 2 — Perplexity & Token Surprisal Diagnostics:
  Compute sequence perplexity and rank tokens by surprisal (-log2 p(x)) to isolate anomalies
  and measure model uncertainty.
"""

import learnkit  # noqa: I001 (deliberately first)

import matplotlib
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Residual Stream Cosine Similarity & Entropy Across Layers
# ---------------------------------------------------------------------------------------------------------------------
def run_challenge_1(model: AutoModelForCausalLM, tokenizer: AutoTokenizer) -> None:
    print("=== Challenge 1: Residual Stream Cosine Convergence & Entropy ===")

    prompt = "The capital of France is"
    inputs = tokenizer(prompt, return_tensors="pt")

    with torch.no_grad():
        outputs = model(**inputs, output_hidden_states=True)

    hidden_states = outputs.hidden_states  # 31 tensors
    num_layers = len(hidden_states)
    final_h = hidden_states[-1][:, -1, :]  # shape: (1, hidden_size)

    cosine_sims = []
    layer_entropies = []

    norm = model.model.norm
    head = model.lm_head

    for l_idx in range(num_layers):
        h = hidden_states[l_idx][:, -1, :]
        # Cosine similarity with final layer representation
        cos = F.cosine_similarity(h, final_h, dim=-1).item()
        cosine_sims.append(cos)

        # Logit projection with RMSNorm
        h_normed = norm(h) if l_idx < num_layers - 1 else h
        logits = head(h_normed)[0]
        probs = F.softmax(logits, dim=-1)
        log_probs = F.log_softmax(logits, dim=-1)
        entropy = -torch.sum(probs * (log_probs / np.log(2))).item()
        layer_entropies.append(entropy)

    df = pd.DataFrame({
        "Layer": list(range(num_layers)),
        "Cosine Sim to Final": [round(c, 4) for c in cosine_sims],
        "Entropy (bits)": [round(e, 2) for e in layer_entropies],
    })

    print(df.iloc[[0, 5, 10, 15, 20, 25, 30]].to_string(index=False))

    # Adjacent layer cosine similarities
    adjacent_sims = []
    for l_idx in range(num_layers - 1):
        c_adj = F.cosine_similarity(hidden_states[l_idx][:, -1, :], hidden_states[l_idx + 1][:, -1, :], dim=-1).item()
        adjacent_sims.append(c_adj)

    # Assertions: Cosine similarity at final layer must be 1.0
    assert abs(cosine_sims[-1] - 1.0) < 1e-5, f"Final layer cosine must be 1.0, got {cosine_sims[-1]}"
    # Adjacent layer similarity should remain high (smooth residual stream highway)
    mean_adj_sim = np.mean(adjacent_sims)
    assert mean_adj_sim > 0.70, f"Expected smooth residual updates >0.70, got {mean_adj_sim:.3f}"
    print(f"✅ Mean adjacent-layer cosine similarity: {mean_adj_sim:.4f} (> 0.70)")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Perplexity & Token Surprisal Diagnostics
# ---------------------------------------------------------------------------------------------------------------------
def run_challenge_2(model: AutoModelForCausalLM, tokenizer: AutoTokenizer) -> None:
    print("=== Challenge 2: Token Surprisal & Perplexity Diagnostics ===")

    text = "Artificial intelligence models learn by minimizing cross entropy on large corpora of text."
    inputs = tokenizer(text, return_tensors="pt")
    input_ids = inputs["input_ids"]

    with torch.no_grad():
        outputs = model(input_ids, labels=input_ids)

    logits = outputs.logits  # (1, seq_len, vocab_size)
    shift_logits = logits[:, :-1, :].contiguous()
    shift_labels = input_ids[:, 1:].contiguous()

    # Per-token loss and surprisal
    loss_fct = torch.nn.CrossEntropyLoss(reduction="none")
    token_losses = loss_fct(shift_logits.view(-1, shift_logits.size(-1)), shift_labels.view(-1))
    token_surprisals = (token_losses / np.log(2)).tolist()  # bits of surprisal

    tokens = [tokenizer.decode([tid]) for tid in shift_labels[0]]

    surprisal_data = []
    for tok, s_bits in zip(tokens, token_surprisals, strict=False):
        surprisal_data.append({"Token": repr(tok), "Surprisal (bits)": round(s_bits, 2)})

    df_surprisal = pd.DataFrame(surprisal_data)
    df_sorted = df_surprisal.sort_values(by="Surprisal (bits)", ascending=False)

    print("Top 5 Highest Surprisal (Most Unexpected) Tokens:")
    print(df_sorted.head(5).to_string(index=False))

    mean_loss = token_losses.mean().item()
    ppl = np.exp(mean_loss)
    print(f"\nSequence Cross-Entropy Loss: {mean_loss:.4f}")
    print(f"Sequence Perplexity:         {ppl:.2f}")

    assert ppl > 1.0, "Perplexity must be strictly greater than 1.0"
    assert outputs.loss.item() > 0.0, "Loss must be positive"
    assert abs(mean_loss - outputs.loss.item()) < 1e-5, "Loss parity mismatch"
    print("✅ Perplexity and token surprisal diagnostics verified!")


if __name__ == "__main__":
    model_id = "HuggingFaceTB/SmolLM2-135M-Instruct"
    tokenizer = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(model_id, dtype=torch.float32, local_files_only=True)
    model.eval()

    run_challenge_1(model, tokenizer)
    run_challenge_2(model, tokenizer)
    print("All Challenge 02 solutions completed successfully.")
