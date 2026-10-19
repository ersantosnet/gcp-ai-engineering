# 06 · Attention and Transformers

> **Core question:** *How does attention let every token look at every other token — and how do stacked transformer blocks become a language model you can train on a laptop?*

**Status:** ✅ Complete — 8 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §5](../roadmap.md#folder-06-attention-and-transformers)

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder
> was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during
> planning; everything else falls back to Tier 2 (official documentation and papers, linked inline) and
> Tier 3 (pre-training memory, checked by executable assertions in the notebooks). Run `notebooklm login`
> to restore Tier 1 grounding.

## The idea in 60 seconds

Recurrent neural networks (RNNs and GRUs) force all past context into a single fixed-dimensional hidden vector $h_t$. As sequences grow past a few dozen tokens, this recurrent bottleneck causes catastrophic forgetting.

The **Transformer** solves this by replacing recurrence with **attention**:
1. Every token projects into three vectors: a **Query** $Q$ (*what am I looking for?*), a **Key** $K$ (*what do I contain?*), and a **Value** $V$ (*what information do I transmit?*).
2. The attention matrix $A = \operatorname{softmax}\left(\frac{Q K^\top}{\sqrt{d_k}}\right)$ computes pairwise compatibility between every query and key simultaneously in parallel.
3. Scaling by $1/\sqrt{d_k}$ preserves unit variance of the dot products, preventing the softmax from saturating into one-hot vectors with near-zero Jacobian gradients.
4. Modern decoder-only LLMs stack these blocks with **Rotary Position Embeddings (RoPE)**, **Pre-RMSNorm**, **SwiGLU** non-linearities, and residual connections.
5. During autoregressive generation, past Keys and Values are cached in GPU VRAM (**KV Cache**), transforming quadratic inference recomputation into an $O(1)$ constant-time token generation step.

In this folder, you build every piece of this architecture from scratch:
- Experience the recurrent bottleneck on a sequence copy task and derive scaled dot-product attention in NumPy.
- Implement causal and key padding masks, reshape tensors for multi-head attention, and prove parity with PyTorch `nn.MultiheadAttention` and `F.scaled_dot_product_attention`.
- Master Rotary Position Embeddings (RoPE) and assemble a modern Pre-RMSNorm + SwiGLU transformer block.
- Build and train **`TinyGPT`** on Tiny Shakespeare, verify logit parity, and serialize weights with safetensors.
- Implement online safe softmax, tiled FlashAttention without materializing $s \times s$ score matrices, and Grouped-Query Attention (GQA).
- Audit parameter counts across 7 major model families on PyTorch's `meta` device, and build a Mixture-of-Experts (MoE) router with Switch load-balancing loss.
- Master napkin-math scaling laws for training memory, ZeRO sharding, activation recomputation, and serving concurrency.
- Scale custom training to Google Cloud using Vertex AI `CustomJob`, multi-GPU DDP with `torchrun`, and worker pools.

## Concept map

```mermaid
flowchart LR
    A["01 RNN Bottleneck & Attention Intuition<br/>(GRU copy failure, NumPy SDPA, √d scaling)"] --> B["02 ⚡ Self-Attention & Multi-Head<br/>(Causal & padding masks, SDPA parity)"]
    B --> C["03 Positional Encodings & Blocks<br/>(RoPE invariance, RMSNorm, SwiGLU)"]
    C --> D["04 ⚡ Build & Train TinyGPT<br/>(Character LM, temperature/top-k, safetensors)"]
    D --> E["05 KV Cache & Efficient Attention<br/>(GQA, online softmax, tiled FlashAttention)"]
    E --> F["06 Model Families & MoE<br/>(BERT vs GPT vs T5, MoE top-k router, Switch aux loss)"]
    F --> G["07 ⚡ Scaling Laws & Memory Math<br/>(16 B/param, ZeRO-1/2/3, Chinchilla, KV capacity)"]
    G --> H["08 ☁️ Scale on GCP Training<br/>(Vertex AI CustomJob, torchrun DDP, worker pools)"]
    D --> I["🎯 Mini-Project: Train TinyGPT & Model Card<br/>(End-to-end training, KV speedup, engineering audit)"]
    G --> I
```

## Why an AI engineer cares

1. **Every modern LLM is an autoregressive transformer.**
   - Understanding attention, KV caching, positional encodings, and normalization is required to diagnose generation latency, context-length memory limits, and prompt engineering trade-offs.
2. **Attention is quadratic in sequence length ($O(s^2)$ FLOPs and memory).**
   - Naive attention materializes an $s \times s$ attention matrix per head, quickly causing Out-Of-Memory (OOM) errors at $32\text{k}+$ contexts.
   - **FlashAttention** tiles computation in SRAM using an online normalizer, eliminating quadratic memory allocation and making long-context LLMs practical.
3. **The KV Cache dictates serving capacity and cloud infrastructure cost.**
   - In 16-bit precision, the KV cache requires $2 \times 2 \times L \times b \times s \times n_{\text{kv}} \times d_{\text{head}}$ bytes.
   - For an 8B model with 32 query heads, standard MHA demands 131 KB per token per sequence, choking concurrent serving throughput.
   - Grouped-Query Attention (**GQA**, e.g., Llama 3 sharing 8 KV heads across 32 query heads) and Multi-Head Latent Attention (**MLA**, DeepSeek-V3 compressing KV cache by **$56.9\times$**) exist specifically to slash serving memory and maximize request concurrency.
4. **Mixture-of-Experts (MoE) decouples total model capacity from active inference compute.**
   - DeepSeek-V3 houses 671B total parameters but activates only 37.6B parameters per token via top-8 expert routing.
   - Without an auxiliary load-balancing loss, MoE models suffer from **router collapse**, where a few experts handle 100% of tokens while the rest remain idle.
5. **Back-of-the-envelope napkin math prevents expensive cluster failures.**
   - Mixed-precision AdamW requires **16 bytes per parameter** (112 GB for a 7B model) before activations or dataset buffers are allocated.
   - Knowing when to apply ZeRO-1/2/3, tensor parallelism, or activation recomputation saves weeks of engineering time and thousands of dollars in GPU cluster bills.

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 02 → 04 → 07, ~90 min):** Covers the core mechanical implementation of multi-head self-attention, training `TinyGPT` from scratch on a CPU, and mastering back-of-the-envelope memory and scaling calculations.
- **Full Track (Notebooks 01–08 + Mini-Project, ~6 hours):** Comprehensive deep dive from RNN memory collapse and mathematical gradient derivations to FlashAttention online softmax, meta-device parameter counting on 671B models, MoE router balancing, and distributed multi-GPU training on Vertex AI.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | [`01_from_rnns_to_attention_intuition.ipynb`](01_from_rnns_to_attention_intuition.ipynb) | Why fixed-size recurrent states fail on long sequences (GRU copy task); attention as a soft dictionary lookup; NumPy scaled dot-product attention forward and analytical backward pass; softmax Jacobian norm collapse proof when $1/\sqrt{d_k}$ scaling is omitted | 45 min | ≈ 20 s | Python, basic linear algebra |
| 2 ⚡ | [`02_self_attention_and_multi_head_from_scratch.ipynb`](02_self_attention_and_multi_head_from_scratch.ipynb) | Multi-head self-attention from scratch via tensor reshapes; causal and padding masks; exact numerical parity with `F.scaled_dot_product_attention` and `nn.MultiheadAttention` (`atol < 1e-5`); padding invariance proof | 50 min | ≈ 25 s | Notebook 01, PyTorch fundamentals |
| 3 | [`03_positional_encodings_and_transformer_block.ipynb`](03_positional_encodings_and_transformer_block.ipynb) | Sinusoidal vs learned vs Rotary Position Embeddings (RoPE); relative-position shift invariance proof; Pre-RMSNorm + SwiGLU ($8/3 \cdot d$) transformer block; bidirectional permutation equivariance vs causal order leakage | 60 min | ≈ 30 s | Notebook 02, modern LLM architectures |
| 4 ⚡ | [`04_build_and_train_a_tiny_gpt.ipynb`](04_build_and_train_a_tiny_gpt.ipynb) | Stack transformer blocks into character-level `TinyGPT` on Tiny Shakespeare; training loop with AdamW, cosine decay, and gradient clipping; sampling with temperature, top-$k$, and nucleus top-$p$; safetensors weight serialization | 60 min | ≈ 3 min | Notebook 03, PyTorch training loops |
| 5 | [`05_kv_cache_and_efficient_attention.ipynb`](05_kv_cache_and_efficient_attention.ipynb) | MHA vs MQA vs GQA vs MLA; GQA parity via `enable_gqa=True`; 1-pass online safe softmax matching `torch.softmax`; tiled FlashAttention in NumPy without materializing $s \times s$ matrices; KV cache byte audits across SmolLM2, Qwen2.5, and DeepSeek-V3 | 60 min | ≈ 35 s | Notebooks 02 & 04 |
| 6 | [`06_encoder_decoder_and_moe_variants.ipynb`](06_encoder_decoder_and_moe_variants.ipynb) | Architectural taxonomy (BERT, GPT, T5); exact parameter counts on PyTorch `meta` device across 7 model families (BERT up to 671B DeepSeek-V3); Mixture-of-Experts from scratch with top-$k$ router and Switch load-balancing loss preventing router collapse | 60 min | ≈ 40 s | Notebooks 03 & 04 |
| 7 ⚡ | [`07_scaling_laws_and_compute_budgeting.ipynb`](07_scaling_laws_and_compute_budgeting.ipynb) | Napkin-math calculator suite: 16 B/param AdamW training memory, ZeRO-1/2/3 stage sharding, activation memory with selective/full recomputation, Chinchilla $20N$ vs inference-aware token budgets, KV-cache serving concurrency; empirical `psutil` RSS verification | 50 min | ≈ 25 s | Notebooks 04 & 05 |
| 8 ☁️ | [`08_scale_on_gcp_distributed_training.ipynb`](08_scale_on_gcp_distributed_training.ipynb) | Distributed transformer training on Google Cloud: packaging trainer into Vertex AI `CustomJob`, multi-GPU DDP via `torchrun` and worker pools, Reduction Server, managed TensorBoard, FSDP, and GPU telemetry with DCGM | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — "Train your own tiny GPT and write its model card":** Train a character-level `TinyGPT` model on Tiny Shakespeare, evaluate cross-entropy loss, perplexity, and bits-per-byte against the empirical unigram baseline, verify KV-cached generation parity and benchmark tokens/sec speedup, produce a one-page Napkin-Math vs Measured Reality audit, save diagnostic loss and throughput plots to `.cache/artifacts/06/mini_project_tiny_gpt.png`, and author a complete, responsible AI Markdown Model Card. Full brief and grading rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group deep-learning
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify parity:

```bash
for s in 06-attention-and-transformers/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

## Glossary

| Term | Meaning with Concrete Evidence | Notebook |
| :--- | :--- | :---: |
| **Scaled Dot-Product Attention** | Attention mechanism $A = \operatorname{softmax}(Q K^\top / \sqrt{d_k}) V$. Scaling by $1/\sqrt{d_k}$ prevents logit variance from scaling with $d_k$, avoiding softmax saturation and gradient collapse. | 01, 02 |
| **Rotary Position Embedding (RoPE)** | Multiplicative relative position encoding rotating queries and keys by position-dependent angles. Attention scores depend strictly on relative displacement $(m - n)$ with zero trainable position parameters. | 03 |
| **Pre-RMSNorm** | Root Mean Square Normalization applied before attention and MLP sub-layers: $x / \sqrt{\frac{1}{d} \sum x_i^2 + \epsilon} \odot \gamma$. Eliminates mean centering for faster computation while stabilizing deep residual gradients. | 03, 04 |
| **SwiGLU** | Gated Linear Unit activation: $\operatorname{SwiGLU}(x) = (x W_{\text{gate}} \odot \operatorname{SiLU}(x W_{\text{up}})) W_{\text{down}}$. intermediate dimension $d_{ff} \approx \frac{8}{3} d$ preserves parameter parity with standard $4d$ MLPs. | 03, 04 |
| **KV Cache** | Retaining computed Key and Value tensors across autoregressive decoding steps. Reduces per-token decoding complexity from $O(T)$ forward recomputation to $O(1)$ constant-time matrix-vector operations. | 04, 05 |
| **Grouped-Query Attention (GQA)** | Attention variant where multiple Query heads share a single Key/Value head ($H_{kv} < H$). Preserves model expressivity while shrinking serving KV cache memory by $4\times$ to $8\times$. | 05 |
| **Multi-Head Latent Attention (MLA)** | DeepSeek-V3 attention architecture compressing Key and Value states into low-rank latent vectors ($d_c=512$), achieving a **$56.9\times$ reduction in KV cache memory** over MHA. | 05 |
| **FlashAttention Tiling** | Reorganizing attention into block-wise SRAM tiles using 1-pass online softmax updates. Scales memory linearly with sequence length ($O(s)$ instead of $O(s^2)$) without materializing full attention matrices. | 05 |
| **Router Collapse** | Failure mode in Mixture-of-Experts where a small subset of experts receive all token allocations while others remain unutilized. Mitigated via Switch auxiliary load-balancing loss ($\alpha \cdot E \sum f_i P_i$). | 06 |
| **ZeRO (Zero Redundancy Optimizer)** | Memory optimization sharding optimizer states (Stage 1), gradients (Stage 2), and model weights (Stage 3) across data-parallel devices, enabling 70B+ models to train without tensor parallelism. | 07, 08 |

## Common Misconceptions

- ❌ **"Attention mechanism scaling $1/\sqrt{d_k}$ is just a cosmetic heuristic."**
  → ✅ Scaling is mathematically essential. If $q_i, k_j \sim \mathcal{N}(0, 1)$, their inner product $q^\top k$ has mean 0 and variance $d_k$. For large dimensions ($d_k=4096$), unscaled logits span tens of standard deviations, driving softmax output to a one-hot vector where all non-maximal weights equal 0 and the softmax Jacobian Frobenius norm collapses from $0.35$ to $10^{-30}$ (complete vanishing gradient, proven in Notebook 01).
- ❌ **"Positional encodings add significant parameter overhead to modern LLMs."**
  → ✅ Modern architectures use **RoPE (Rotary Position Embeddings)**, which rotates existing Query and Key representations using fixed sinusoidal frequency tensors ($\theta = 10{,}000$). RoPE introduces **0 additional learnable parameters**, unlike legacy learned positional embeddings (e.g. GPT-2's 1024 learned position vectors).
- ❌ **"KV caching changes the generated tokens compared to full autoregressive recomputation."**
  → ✅ KV caching is a mathematically exact algebraic equivalence. Because causal attention prevents future tokens from attending backward to unseen positions, past keys and values are strictly invariant to subsequent token generations. Cached and uncached decoding produce **bit-for-bit identical logits and token IDs** (proven in Notebooks 04, 05, and Mini-Project).
- ❌ **"Training memory is dominated by model weights."**
  → ✅ In standard 16-bit mixed-precision AdamW training, model weights require only **2 bytes/param** out of the **16 bytes/param** total. Gradients require 2 bytes, fp32 master weights require 4 bytes, and Adam momentum and variance states require 8 bytes. Model weights constitute only 12.5% of total static training state (derived in Notebook 07).

## Data and Model Licenses

| Asset | Source / Creator | License | Terms & Use |
| :--- | :--- | :--- | :--- |
| **Tiny Shakespeare** | Andrej Karpathy (`char-rnn` repository) | MIT License / Public Domain | Public Elizabethan English text dataset for character-level language modeling benchmarks. |
| **`google-bert/bert-base-uncased`** | Google Research / Hugging Face | Apache-2.0 | Configuration and architecture specifications for bidirectional encoder models. |
| **`openai-community/gpt2`** | OpenAI / Hugging Face | MIT License | Configuration and architecture specifications for causal decoder models. |
| **`google-t5/t5-small`** | Google Research / Hugging Face | Apache-2.0 | Configuration specifications for sequence-to-sequence encoder-decoder models. |
| **`HuggingFaceTB/SmolLM2-135M`** | Hugging Face | Apache-2.0 | Modern compact Llama-style decoder configuration and training specifications. |
| **`Qwen/Qwen2.5-0.5B` & `Qwen3-30B-A3B`** | Alibaba Cloud / Qwen Team | Apache-2.0 | Dense and Mixture-of-Experts transformer configurations. |
| **`deepseek-ai/DeepSeek-V3`** | DeepSeek AI | MIT (Code) / DeepSeek Model License | Configuration specifications for 671B Mixture-of-Experts and Multi-Head Latent Attention. |

## Official Documentation Links

| Topic | Official Documentation / Primary Paper |
| :--- | :--- |
| **PyTorch Scaled Dot-Product Attention** | [PyTorch SDPA Documentation](https://pytorch.org/docs/stable/generated/torch.nn.functional.scaled_dot_product_attention.html) · `torch.nn.functional.scaled_dot_product_attention`, backends, and `enable_gqa` |
| **PyTorch MultiheadAttention** | [PyTorch MultiheadAttention Documentation](https://pytorch.org/docs/stable/generated/torch.nn.MultiheadAttention.html) · `torch.nn.MultiheadAttention`, projection weights, and masking conventions |
| **Hugging Face Safetensors** | [Hugging Face Safetensors Documentation](https://huggingface.co/docs/safetensors) · Fast, secure zero-copy tensor serialization |
| **Transformers AutoConfig** | [Hugging Face AutoConfig Documentation](https://huggingface.co/docs/transformers/model_doc/auto#transformers.AutoConfig) · Reading model configuration metadata without allocating weights |
| **Vertex AI Custom Training** | [Google Cloud Vertex AI CustomJob Documentation](https://cloud.google.com/vertex-ai/docs/training/create-custom-job) · `CustomJob.from_local_script`, worker pool specs, and distributed PyTorch |
| **Attention Is All You Need** | Vaswani et al. (2017), [*Attention Is All You Need*](https://arxiv.org/abs/1706.03762) · Original Transformer architecture |
| **Rotary Position Embedding (RoPE)** | Su et al. (2021), [*RoFormer: Enhanced Transformer with Rotary Position Embedding*](https://arxiv.org/abs/2104.09864) · Rotary relative position formulation |
| **FlashAttention** | Dao et al. (2022), [*FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness*](https://arxiv.org/abs/2205.14135) · Tiled SRAM attention |
| **Online Normalizer Calculation for Softmax** | Milakov & Gimelshein (2018), [*Online Normalizer Calculation for Softmax*](https://arxiv.org/abs/1805.02867) · 1-pass streaming softmax |
| **Grouped-Query Attention (GQA)** | Ainslie et al. (2023), [*GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints*](https://arxiv.org/abs/2305.13245) |
| **DeepSeek-V2 / DeepSeek-V3 MLA** | DeepSeek-AI (2024), [*DeepSeek-V2: A Strong, Economical, and Efficient MoE Language Model*](https://arxiv.org/abs/2405.04434) · Multi-Head Latent Attention |
| **Switch Transformers (MoE)** | Fedus et al. (2021), [*Switch Transformers: Scaling to Trillion Parameter Models with Simple and Efficient Sparsity*](https://arxiv.org/abs/2101.03961) |
| **Chinchilla Scaling Laws** | Hoffmann et al. (2022), [*Training Compute-Optimal Large Language Models*](https://arxiv.org/abs/2203.15556) · Compute-optimal $D \approx 20N$ |
| **Ultra-Scale Playbook** | Hugging Face (2025), [*The Ultra-Scale Playbook: Training LLMs on GPU Clusters*](https://huggingface.co/spaces/nanotron/ultrascale-playbook) · Memory anatomy, 3D parallelism, and ZeRO |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | `Building LLMs` (`ac67d8d6-58c1-4a3c-b4f9-44d2281de43c`) | Ultra-Scale Playbook memory anatomy (16 B/param mixed-precision AdamW, 20 with fp32 grad accumulation), parameter formula $N \approx 12 \cdot L \cdot h^2$, activation memory $L \cdot s \cdot b \cdot h \cdot (34 + 5 \cdot a \cdot s / h)$, full vs selective recomputation, ZeRO-1/2/3 sharding, FlashAttention SRAM tiling and online softmax, attention FLOPs $4 \cdot B \cdot s^2 \cdot h$, GQA / MLA KV-cache formulas, RoPE relative displacement, SwiGLU $8/3 \cdot h$ sizing, MoE top-$k$ routing and Switch auxiliary load-balancing loss |
| **Tier 1** | `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Vertex AI `CustomJob.from_local_script`, `worker_pool_specs`, Reduction Server, Experiments, managed TensorBoard (`AIP_TENSORBOARD_LOG_DIR`), Spot VMs, and cleanup workflows |
| **Tier 2** | Official Docs & Primary Research Papers | PyTorch `torch.nn.functional.scaled_dot_product_attention`, `torch.nn.MultiheadAttention`, `torch.nn.RMSNorm`, Safetensors, Hugging Face `AutoConfig`, Vaswani et al. (Attention), Su et al. (RoPE), Dao et al. (FlashAttention), Milakov & Gimelshein (Online Softmax), Ainslie et al. (GQA), DeepSeek-AI (MLA), Fedus et al. (Switch MoE), Hoffmann et al. (Chinchilla) |
| **Tier 3** | Pre-training Memory | General software engineering design patterns, instructional scaffolding, and pedagogical visualization layouts |

## Go deeper in this repository

- [`learning/04-gradient-descent/`](../04-gradient-descent/) — Autodiff engines, AdamW mechanics, learning rate schedules, and optimization stability.
- [`learning/05-deep-learning/`](../05-deep-learning/) — Neural network foundations, backpropagation, normalization, and ONNX deployment.
- [`learning/07-tokenization/`](../07-tokenization/) — Byte-Pair Encoding (BPE), SentencePiece, TikToken, and tokenizer compression audits.
- [`workshops/agent-platform-mlops/`](../../workshops/agent-platform-mlops/) — Production MLOps, model registries, and automated hyperparameter tuning on Google Cloud.
