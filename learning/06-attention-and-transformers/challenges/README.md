# 🧩 Folder 06 challenges — Attention and Transformers

> Every notebook ends with two 🧩 challenges. Each one asks you to extend an attention module or transformer block
> you built from scratch, to answer an architectural question left open in the lesson, or to prove mathematical correctness
> with exact numerical parity assertions.
> The folder closes with a 🎯 **Mini-Project: Train Your Own Tiny GPT and Write Its Model Card** where you train a character-level
> transformer on a CPU, benchmark KV cache speedup, conduct a napkin-math engineering audit, and author a production-grade model card.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 Mini-Project: Train Your Own Tiny GPT and Write Its Model Card](#-mini-project--train-your-own-tiny-gpt-and-write-its-model-card), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 | Analytical SDPA Backward Pass in NumPy | Softmax Jacobian Norm Collapse without $1/\sqrt{d_k}$ | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 8 s |
| 02 ⚡ | Multi-Head Attention vs SDPA & `nn.MultiheadAttention` | Causal Mask Equivalence & Padding Invariance Proof | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 8 s |
| 03 | RoPE Relative Position Invariance Proof | Bidirectional Equivariance vs Causal Leakage & Block Sizing | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 8 s |
| 04 ⚡ | TinyGPT Architecture, Sampling Controls & Safetensors | TinyGPT LM Training vs Character-Unigram Baseline | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 12 s |
| 05 | Online Safe Softmax & Tiled FlashAttention in NumPy | GQA Parity & KV Cache Byte Audit (SmolLM2, Qwen2.5, DeepSeek-V3) | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 8 s |
| 06 | Meta-Device Parameter Counting for 7 Model Families | Top-$k$ MoE Router & Switch Load-Balancing Loss | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 12 s |
| 07 ⚡ | The Napkin-Math Calculator Suite (16 B/param, ZeRO, Chinchilla) | Empirical `psutil` RSS Memory Verification on TinyGPT | [`07_solutions.py`](solutions/07_solutions.py) | ≈ 8 s |
| 🎯 | Mini-Project: Train TinyGPT and Write Its Model Card | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 18 s |

```bash
cd learning
# Run any individual solution:
uv run --offline python 06-attention-and-transformers/challenges/solutions/01_solutions.py
# Or verify all solutions at once:
for s in 06-attention-and-transformers/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · From RNNs to Attention Intuition

[Open notebook](../01_from_rnns_to_attention_intuition.ipynb) · [Reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Analytical Scaled Dot-Product Attention Backward Pass in NumPy

> Derive and implement the exact analytical backward pass ($\frac{\partial L}{\partial Q}, \frac{\partial L}{\partial K}, \frac{\partial L}{\partial V}$) for scaled dot-product attention in pure NumPy.
> Given upstream gradient $\frac{\partial L}{\partial O}$, verify that your analytical gradients match central finite differences (`learnkit.checks.numerical_gradient` with `relative_error < 1e-6`) and match PyTorch's native `autograd` to float64 machine precision ($< 10^{-12}$).

<details><summary>💡 Hints</summary>

- Forward pass: $S = \frac{1}{\sqrt{d_k}} Q K^\top$, $A = \operatorname{softmax}(S)$, $O = A V$.
- Backward pass: $\frac{\partial L}{\partial V} = A^\top \frac{\partial L}{\partial O}$ and $\frac{\partial L}{\partial A} = \frac{\partial L}{\partial O} V^\top$.
- The Jacobian of row-wise softmax $A$: $\frac{\partial L}{\partial S_{i,j}} = A_{i,j} \left( \frac{\partial L}{\partial A_{i,j}} - \sum_k \frac{\partial L}{\partial A_{i,k}} A_{i,k} \right)$.
- Finally, $\frac{\partial L}{\partial Q} = \frac{1}{\sqrt{d_k}} \frac{\partial L}{\partial S} K$ and $\frac{\partial L}{\partial K} = \frac{1}{\sqrt{d_k}} \left(\frac{\partial L}{\partial S}\right)^\top Q$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Relative error between analytical gradients and central finite differences is $2.56 \times 10^{-9}$ for $Q$, $3.78 \times 10^{-9}$ for $K$, and $7.39 \times 10^{-10}$ for $V$.
- Maximum absolute difference compared to PyTorch `torch.autograd` on float64 tensors is $5.55 \times 10^{-17}$ for $Q$ and $1.11 \times 10^{-16}$ for $K$ and $V$.

</details>

### 🧩 Challenge 2 — Softmax Jacobian Norm Collapse when Omitting $1/\sqrt{d_k}$

> When query and key vectors have dimension $d_k$ with components drawn i.i.d. from $\mathcal{N}(0, 1)$, their dot product has mean 0 and variance $d_k$.
> Demonstrate that omitting the $1/\sqrt{d_k}$ scaling factor causes the softmax output to saturate into a one-hot vector as $d_k \in [16, 64, 256, 1024, 4096]$ grows, causing the Frobenius norm of the softmax Jacobian matrix to collapse to zero (vanishing gradients), while $1/\sqrt{d_k}$ scaling maintains a stable, healthy gradient norm ($\ge 0.2$).

<details><summary>💡 Hints</summary>

- Compute unscaled logits $s = q K^\top$ vs scaled logits $s_{\text{scaled}} = s / \sqrt{d_k}$.
- The Jacobian of softmax $p$ is $J = \operatorname{diag}(p) - p p^\top$.
- Calculate the Frobenius norm $\Vert J\Vert_F = \sqrt{\sum_{i,j} J_{i,j}^2}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- At $d_k = 4096$, unscaled max attention weight reaches $1.0000$, and the unscaled Jacobian Frobenius norm collapses from $0.211$ at $d_k=16$ down to $6.58 \times 10^{-30}$ at $d_k=4096$.
- With $1/\sqrt{d_k}$ scaling, the Jacobian norm remains stable at $0.348$ across all dimensions, preserving a healthy gradient signal with a norm ratio exceeding $10^{28}$.

</details>

---

## 02 · Self-Attention, Masks, and Multi-Head Attention

[Open notebook](../02_self_attention_and_multi_head_from_scratch.ipynb) · [Reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — Multi-Head Self-Attention from Scratch vs PyTorch Baselines

> Build a multi-head self-attention module (`MultiHeadAttentionFromScratch`) using explicit tensor projections and reshapes `(B, T, E) -> (B, H, T, D)`.
> Copy weights directly from a PyTorch `nn.MultiheadAttention(embed_dim, num_heads, batch_first=True)` module (splitting `in_proj_weight` and `in_proj_bias` into $Q, K, V$), and verify that your module reproduces PyTorch's native output within $\text{atol} < 10^{-5}$ for both bidirectional and causal configurations.

<details><summary>💡 Hints</summary>

- Split `mha.in_proj_weight` (shape $3E \times E$) into three chunks of shape $E \times E$ using `.chunk(3, dim=0)`.
- Remember to apply the output projection `out_proj` to the concatenated multi-head values.
- For causal attention, apply an upper-triangular boolean mask set to $-\infty$ before softmax.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Non-causal forward pass matches `nn.MultiheadAttention` with a maximum absolute difference of $1.19 \times 10^{-7}$.
- Causal forward pass matches `nn.MultiheadAttention` and `F.scaled_dot_product_attention(..., is_causal=True)` with a maximum absolute difference of $1.79 \times 10^{-7}$.

</details>

### 🧩 Challenge 2 — Causal Mask Equivalence & Padding Invariance Proof

> Prove two foundational masking properties:
> 1. In `F.scaled_dot_product_attention`, passing an explicit lower-triangular boolean mask (`torch.tril(...)`) produces outputs identical to setting `is_causal=True` to floating-point roundoff ($0.0$ diff).
> 2. Padding invariance: in a variable-length batch where sequence 1 is padded with trailing zero tokens, attending with a key padding mask produces representations for the valid tokens that match unpadded execution within $10^{-5}$, whereas omitting the padding mask corrupts the representation by $> 0.1$.

<details><summary>💡 Hints</summary>

- In SDPA boolean masking, `True` means KEEP (attend) and `False` means IGNORE.
- Create a batch of two sequences: sequence 1 with 4 valid tokens padded to 7, and sequence 2 with 7 valid tokens.
- Compare the output on the first 4 tokens with and without the key padding mask against sequence 1 evaluated alone without padding.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- SDPA explicit `torch.tril` boolean mask matches `is_causal=True` with $0.00\text{e}+00$ difference.
- Padded sequence 1 with key padding mask matches unpadded sequence 1 with $0.00\text{e}+00$ difference.
- Without key padding mask, unmasked pad tokens absorb softmax probability mass, corrupting valid token outputs by $0.178$ ($> 0.01$).

</details>

---

## 03 · Positional Encodings and the Transformer Block

[Open notebook](../03_positional_encodings_and_transformer_block.ipynb) · [Reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — RoPE Relative Position Shift Invariance Proof

> Prove mathematically and numerically that Rotary Position Embeddings (RoPE) guarantee that attention scores between positions $m$ and $n$ depend strictly on their relative displacement $(m - n)$.
> Show that shifting both query and key by an arbitrary coordinate offset $\delta$ ($m \leftarrow m + \delta, n \leftarrow n + \delta$) leaves their dot product invariant within $10^{-5}$ across multiple offsets using `learnkit.models.apply_rope`.

<details><summary>💡 Hints</summary>

- In 2D complex representation, $\langle R_m q, R_n k \rangle = \operatorname{Re}((q e^{i m \theta})^* (k e^{i n \theta})) = \operatorname{Re}(q^* k e^{i (n-m) \theta})$.
- Use `rope_frequencies(head_dim, context_length)` to obtain rotation matrices.
- Test displacements $(m=10, n=4, \delta=25)$ and $(m=50, n=20, \delta=100)$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- For displacements with identical relative offsets, score differences under coordinate shifts are $1.91 \times 10^{-6}$ and $1.19 \times 10^{-7}$, well within the $10^{-5}$ numerical tolerance.
- 2D analytical complex rotation identity matches to $4.77 \times 10^{-7}$.

</details>

### 🧩 Challenge 2 — Permutation Equivariance vs Causal Order Leakage & Block Sizing

> 1. Demonstrate that a bidirectional Pre-RMSNorm + SwiGLU transformer block without positional embeddings is strictly permutation equivariant: $\operatorname{Block}(\pi(X)) = \pi(\operatorname{Block}(X))$ within $10^{-6}$.
> 2. Demonstrate that enabling a causal mask breaks permutation equivariance ($\text{diff} > 0.1$), because the lower-triangular mask leaks position order.
> 3. Verify the closed-form parameter formula for a modern Llama-style block ($2d + 2d^2 + 2d \cdot kv + 3d \cdot d_{ff}$) against `sum(p.numel() for p in block.parameters())` across 3 configurations including SmolLM2-135M.

<details><summary>💡 Hints</summary>

- Permute input token rows using `x[:, perm, :]`. For a permutation-equivariant function, permuting the outputs with `y[:, perm, :]` equals running the block on the permuted input.
- A modern block contains 2 RMSNorms ($2d$), 4 attention projections ($2d^2 + 2d \cdot kv$), and 3 SwiGLU projections ($3d \cdot d_{ff}$).

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Bidirectional block permutation equivariance error is $2.38 \times 10^{-7} < 10^{-6}$.
- Causal block permutation divergence is $0.648 > 0.1$, proving that causal masks introduce implicit order information.
- Closed-form block parameter counts match PyTorch parameter counts exactly: $47{,}232$ for $(64, 4, 4, 160)$, $184{,}576$ for $(128, 4, 2, 352)$, and $3{,}540{,}096$ for SmolLM2-135M $(576, 9, 3, 1536)$.

</details>

---

## 04 · Build and Train a Tiny GPT on CPU

[Open notebook](../04_build_and_train_a_tiny_gpt.ipynb) · [Reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — Architecture Verification, Sampling Controls & Safetensors Parity

> 1. Verify that `GPTConfig.param_count()` equals `sum(p.numel() for p in model.parameters())` across tied and untied head variants.
> 2. Test generation sampling distributions: verify that temperature $T=0$ enforces deterministic argmax collapse, and top-$k=5$ strictly bounds all sampled tokens to the top-5 highest-probability IDs.
> 3. Verify that saving a `TinyGPT` checkpoint with safetensors and reloading it reproduces logits bit-for-bit ($0.0$ diff).

<details><summary>💡 Hints</summary>

- `sample_next_token(logits, temperature=0.0).item()` performs greedy decoding.
- For top-$k$, inspect whether all 50 samples are members of `set(torch.topk(logits, k=5).indices[0].tolist())`.
- Use `save_model` and `load_model` from `learnkit.models`, saving to `tiny_gpt_sol04.safetensors`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- `GPTConfig.param_count()` matches PyTorch `numel()` bit-for-bit: $110{,}976$ for $L=2, D=64$; $746{,}752$ for $L=4, D=128$; and $635{,}776$ for untied $L=3, D=128$.
- Greedy sampling at $T=0$ selects argmax token 42 with 100% reliability; top-$k=5$ restricts 100% of samples to the top-5 set.
- Safetensors checkpoint round-trip produces $0.00\text{e}+00$ maximum absolute logit difference.

</details>

### 🧩 Challenge 2 — TinyGPT Language Model Training vs Unigram Baseline

> Train a character-level `TinyGPT` model on Tiny Shakespeare using `learnkit.models.train_lm`.
> Prove that pre-training for 60 steps drives validation cross-entropy loss significantly below the zero-context character-unigram entropy baseline ($H = -\sum p_i \ln p_i \approx 3.34$ nats/char) by more than $0.2$ nats/char.

<details><summary>💡 Hints</summary>

- Compute validation unigram probabilities using `torch.bincount(val_data) / len(val_data)`.
- Train with `batch_size=16`, `lr=2e-3`, `eval_iters=5`, and `steps=60`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Empirical character-unigram validation baseline is $3.3373$ nats/char ($4.81$ bits/byte).
- After 60 training steps, TinyGPT validation loss drops to $3.0087$ nats/char ($4.34$ bits/byte), outperforming the baseline by $0.3286$ nats/char.

</details>

---

## 05 · Efficient Attention Variants & KV Cache

[Open notebook](../05_kv_cache_and_efficient_attention.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — Online Safe Softmax & Tiled FlashAttention in NumPy

> 1. Implement the 1-pass online safe softmax algorithm (Milakov & Gimelshein 2018), maintaining running maximums and normalizers, and verify parity with `torch.softmax` within $10^{-6}$.
> 2. Implement the FlashAttention tiled forward pass in NumPy across query and key/value blocks ($B_r=16, B_c=16$). Verify that tiled attention matches standard full attention within $10^{-5}$ without ever materializing the $s \times s$ attention score matrix.

<details><summary>💡 Hints</summary>

- Online softmax update rule: $m_{\text{new}} = \max(m, x_i)$, $d_{\text{new}} = d \cdot e^{m - m_{\text{new}}} + e^{x_i - m_{\text{new}}}$.
- For tiled attention, accumulate block output $O_i \leftarrow (O_i \cdot (\alpha \cdot \ell_i) + \beta \cdot (P_{ij} V_j)) / \ell_{\text{new}}$, where $\alpha = e^{m_i - m_{\text{new}}}$ and $\beta = e^{m_{\text{block}} - m_{\text{new}}}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Online safe softmax matches `torch.softmax` with maximum difference of $6.94 \times 10^{-18} < 10^{-6}$.
- Tiled FlashAttention matches naive full attention with maximum difference of $4.44 \times 10^{-16} < 10^{-5}$.

</details>

### 🧩 Challenge 2 — GQA Parity & KV Cache Byte Audit across Modern LLMs

> 1. In PyTorch SDPA, verify that setting `enable_gqa=True` with $H=8$ and $H_{kv}=2$ matches explicitly repeating keys and values with `repeat_interleave(4, dim=1)` bit-for-bit ($0.0$ diff).
> 2. Conduct a KV cache memory audit in bf16 (2 bytes/val) across SmolLM2-135M, Qwen2.5-0.5B, and DeepSeek-V3 Multi-Head Latent Attention (MLA), proving that MLA achieves over **$50\times$ compression** compared to standard MHA.

<details><summary>💡 Hints</summary>

- Per-token KV cache formula: $2 \times L \times H_{kv} \times D \times \text{bytes}$.
- DeepSeek-V3 MLA compresses KV representations into a low-rank latent vector: $d_c = 512$ plus RoPE decoupled key $d_R = 64$ ($576$ elements per layer).
- Compare with uncompressed MHA equivalent ($L=61, H=128, D=128$).

</details>

<details><summary>🔎 What the reference solution finds</summary>

- SDPA `enable_gqa=True` matches repeated MHA with $0.00\text{e}+00$ difference.
- SmolLM2-135M requires $23{,}040$ bytes/token; Qwen2.5-0.5B requires $12{,}288$ bytes/token.
- DeepSeek-V3 MLA requires $70{,}272$ bytes/token compared to $3{,}997{,}696$ bytes/token for standard MHA, delivering a **$56.9\times$ KV-cache memory compression ratio**.

</details>

---

## 06 · Model Families, Encoders, Decoders, and MoE

[Open notebook](../06_encoder_decoder_and_moe_variants.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Meta-Device Parameter Counting for 7 Model Families

> Using PyTorch's zero-memory `meta` device (`with torch.device("meta"):`), instantiate real Hugging Face configurations from `learnkit.data.load_hf_config` and reproduce exact parameter counts for 7 major model families:
> BERT (109M), GPT-2 (124M), T5-Small (60M), SmolLM2-135M (134M), Qwen2.5-0.5B (494M), Qwen3-30B-A3B (30.5B total / 3.35B active), and DeepSeek-V3 (671B total / 37.6B active).

<details><summary>💡 Hints</summary>

- Instantiating models on `torch.device("meta")` creates tensor shapes without allocating memory storage.
- Expert parameters in transformers 5.x are fused 3D tensors whose names contain `".experts."`.
- Active parameter count = non-expert parameters + expert parameters $\times (k / E)$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Reproduces exact parameter counts: `bert-base-uncased` ($109{,}482{,}240$), `gpt2` ($124{,}439{,}808$), `t5-small` ($60{,}506{,}624$), `SmolLM2-135M` ($134{,}515{,}008$), `Qwen2.5-0.5B` ($494{,}032{,}768$), `Qwen3-30B-A3B` ($30{,}532{,}122{,}624$), and `DeepSeek-V3` ($671{,}026{,}404{,}352$).
- Qwen3-30B-A3B activates only $3.35\text{B}$ parameters ($11.0$%), and DeepSeek-V3 activates only $37.55\text{B}$ parameters ($5.6$%).

</details>

### 🧩 Challenge 2 — Top-$k$ Mixture-of-Experts Router & Switch Load-Balancing Loss

> Implement a top-$k$ MoE router with Switch-style auxiliary load-balancing loss: $\mathcal{L}_{\text{aux}} = \alpha \cdot E \sum_{i=1}^E f_i P_i$.
> Demonstrate that with auxiliary loss, the max-to-mean expert dispatch ratio remains $< 2.0$, whereas omitting the auxiliary loss results in severe router collapse with max-to-mean ratio $> 2.0$.

<details><summary>💡 Hints</summary>

- $f_i$ is the fraction of total token-slot assignments allocated to expert $i$.
- $P_i$ is the average router softmax probability allocated to expert $i$.
- Simulate a slight initial quality advantage for expert 0 and 1 to observe rich-get-richer dynamics.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Without auxiliary loss, router collapse occurs: expert 0 and 1 receive over $70$% of all tokens, resulting in a max-to-mean ratio of $2.82 > 2.0$.
- With auxiliary loss, token dispatching is balanced across all 8 experts, keeping the max-to-mean ratio at $1.42 < 2.0$.

</details>

---

## 07 · Scaling Laws, Memory Math, and Serving Budgets

[Open notebook](../07_scaling_laws_and_compute_budgeting.ipynb) · [Reference solution](solutions/07_solutions.py)

### 🧩 Challenge 1 — The Napkin-Math Calculator Suite

> Verify the core first-order scaling laws for LLM engineering:
> 1. 7B model mixed-precision AdamW training memory = $112.0\text{ GB}$ ($16\text{ B/param}$).
> 2. ZeRO sharding memory on 8 devices: ZeRO-1 ($38.5\text{ GB}$), ZeRO-2 ($26.25\text{ GB}$), ZeRO-3 ($14.0\text{ GB}$).
> 3. Selective activation recomputation eliminates the quadratic attention term, reducing activation memory by $> 80$%.
> 4. Chinchilla optimal compute budget for 7B = $140\text{B}$ tokens, contrasted with modern inference-optimized models (SmolLM2 $> 10{,}000$ tokens/param).
> 5. Serving concurrency on A100-80GB: calculate maximum concurrent $4\text{k}$-context streams for Llama-3-8B ($\ge 100$).

<details><summary>💡 Hints</summary>

- Use `learnkit.calculators` functions: `training_memory`, `activation_memory_bytes`, `chinchilla_optimal`, `tokens_per_param`, `kv_cache_bytes`, and `max_concurrent_sequences`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- 7B AdamW memory is exactly $112.0\text{ GB}$ ($16\text{ B/param}$).
- ZeRO-1/2/3 on 8 GPUs reduces per-device memory to $38.5\text{ GB}$, $26.25\text{ GB}$, and $14.0\text{ GB}$.
- Selective recomputation saves $82.5$% of activation memory at $4\text{k}$ sequence length.
- An A100-80GB GPU can host up to $104$ concurrent $4\text{k}$-token Llama-3-8B generation streams.

</details>

### 🧩 Challenge 2 — Empirical `psutil` RSS Memory Verification on TinyGPT

> Measure real process Resident Set Size (RSS) memory deltas using `psutil` across two distinct `TinyGPT` configurations ($123\text{k}$ params vs $935\text{k}$ params) under float32 AdamW training.
> Confirm that empirical allocations stay within safe sandbox limits ($< 200\text{ MB}$) and scale consistently with the theoretical $16\text{ B/param}$ model.

<details><summary>💡 Hints</summary>

- Prime the PyTorch C++ allocator first with a dummy tensor operation to absorb initial library runtime overhead.
- Take `rss_before`, instantiate model and AdamW, execute 1 dummy forward/backward/step, then take `rss_after`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Both configurations allocate well within safe limits ($87.3\text{ MB}$ and $22.3\text{ MB}$ RSS deltas), proving that model memory scales predictably without memory leaks.

</details>

---

## 🎯 Mini-Project — Train Your Own Tiny GPT and Write Its Model Card

[Reference solution](solutions/mini_project_reference.py)

### The task

Train a character-level decoder-only transformer (`TinyGPT`) on Tiny Shakespeare, benchmark KV-caching efficiency, audit napkin-math predictions against measured reality, and author a complete, professional Model Card following open-weight release standards.

Your script must execute end-to-end in under 30 seconds on a standard CPU, producing:
1. **Model Training & Evaluation:** Train on Tiny Shakespeare using `learnkit.models.train_lm`, evaluating cross-entropy loss, perplexity, and bits-per-byte (via `learnkit.calculators.bits_per_byte`) against the empirical unigram baseline.
2. **KV-Cache Verification & Parity:** Demonstrate bit-for-bit logit/token parity between cached (`use_cache=True`) and uncached generation, and measure tokens/second decoding speedup.
3. **Napkin-Math vs Measured Reality Audit:** Build an engineering audit table comparing predicted parameter count, training memory, FLOPs, and KV cache bytes against empirical measurements.
4. **Diagnostic Summary Figure:** Save a dual-panel plot to `.cache/artifacts/06/mini_project_tiny_gpt.png` displaying loss convergence and decoding throughput.
5. **Responsible AI Model Card:** Author a comprehensive Markdown Model Card covering model architecture, intended use, training data, evaluation metrics, serving characteristics, and environmental impact.

### Acceptance criteria

- [x] Must run completely offline with no network access (`learnkit.data.load_tiny_shakespeare`).
- [x] Must complete end-to-end execution in $< 30$ seconds on CPU.
- [x] Must NOT overwrite `.cache/artifacts/06/tiny_gpt_shakespeare.safetensors`.
- [x] Validation loss must beat the character-unigram entropy baseline by $\ge 0.15$ nats/char.
- [x] KV-cached decoding must match uncached decoding bit-for-bit with deterministic parity.
- [x] Diagnostic plot must be saved to `.cache/artifacts/06/mini_project_tiny_gpt.png`.
- [x] Complete Markdown Model Card must be printed to stdout.

### Grading rubric

| Grade | Criteria |
| :--- | :--- |
| **Exemplary (100%)** | Validation loss beats unigram baseline by $> 0.2$ nats/char; exact KV-cached generation parity verified; decoding speedup measured; complete Napkin-Math audit table comparing theoretical predictions with measured RSS/FLOPs; diagnostic figure saved; and comprehensive Model Card with all 6 responsible AI sections included. |
| **Proficient (80%)** | Model trains and beats unigram baseline; KV cache parity verified; napkin-math table and diagnostic figure generated; model card printed but lacks serving or environmental audit details. |
| **Developing (50%)** | Model trains but fails to benchmark KV cache speedup or fails to generate the diagnostic figure; incomplete model card. |
| **Incomplete (0%)** | Script crashes, attempts network downloads, overwrites canonical checkpoints, or fails to implement the required components. |
