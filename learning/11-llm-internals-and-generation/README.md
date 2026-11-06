# 11 · LLM Internals and Generation

> **Core question:** *What happens between "prompt in" and "tokens out" — and which architectural knobs control generation quality, latency, and cost?*

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §6](../roadmap.md#suggested-folder-11-llm-internals-and-generation-priority-a)

## The idea in 60 seconds

To most software engineers, an LLM appears to be a magical text-in, text-out API. But foundation models are
**autoregressive next-token predictors** operating over high-dimensional vector spaces. Every single generated token
involves:
1. Embedding input tokens into dense vectors.
2. Passing them through transformer blocks (self-attention, MLP, RMSNorm, RoPE).
3. Projecting the final hidden state through a language modeling head to produce vocabulary logits $\mathbf{z} \in \mathbb{R}^{|\mathcal{V}|}$.
4. Applying temperature, top-$p$, top-$k$, or min-$p$ decoding strategies.
5. Managing Key-Value (KV) cache memory to avoid recomputing past tokens during prefill vs decode phases.

When applications require structured data (JSON schemas, SQL, Pydantic objects), naive prompting fails intermittently
with syntax errors or invalid enums. By implementing **grammar-constrained logit masking** directly in the decoding loop,
we mathematically guarantee 100% schema conformance on the very first try, eliminating expensive retry loops.
And as context windows stretch to 128k+ tokens, we confront the realities of **Lost in the Middle**, **context rot**,
and **Rotary Position Embedding (RoPE) extrapolation limits**.

## Concept map

```mermaid
flowchart LR
    A["01 Anatomy of a Small LLM<br>(Gemma 3 270M / SmolLM2)"] --> B["02 Next-Token Prediction<br>& Logits"]
    B --> C["03 ⚡ Decoding Strategies<br>(Greedy, Top-P, Min-P)"]
    C --> D["04 ⚡ KV Cache & Generation Speed<br>(Prefill vs Decode, GQA)"]
    D --> E["05 ⚡ Structured & Constrained Gen<br>(Grammar Masking, Pydantic)"]
    E --> F["06 Long Context & Its Limits<br>(Lost in the Middle, RoPE)"]
    F --> G["07 ☁️ Scale on GCP<br>(Gemini Generation Controls)"]
    E --> H["🎯 Mini-Project<br>Incident Investigation Studio"]
    F --> H
```

## Why an AI engineer cares

1. **Eliminating the 3x Latency and Token Tax of Retry Loops:**
   - In production microservices, querying an LLM for structured JSON with unconstrained prompting fails between 5% and 20% of the time due to markdown code fences (` ```json\n `), unclosed braces, or hallucinated enum values.
   - A client-side retry loop doubles or triples end-to-end latency (500 ms $\to$ 1500 ms) and burns 2–3× token costs on discarded responses.
   - In notebook 05, finite-state grammar masking zeroes out invalid token logits ($z \to -\infty$), guaranteeing **100% schema validation pass rates** (50/50 trials) with sub-millisecond overhead.
2. **Diagnosing and Overcoming "Lost in the Middle":**
   - As demonstrated by Liu et al. (2023) and reproduced in notebook 06, placing critical retrieval facts in the middle of a long prompt (40%–60% depth) causes retrieval accuracy to degrade from 97% down to 36% due to primacy/recency attention bias.
   - Simply reordering retrieved document chunks to place high-relevance passages at the recency and primacy boundaries restores retrieval accuracy without altering model weights.
3. **Preventing Context Extrapolation Collapse:**
   - Naively evaluating a model trained on context length $L_{\text{train}}$ at $4\times$ context length without position scaling causes RoPE phase angles to oscillate out of distribution, causing attention entropy to explode and retrieval accuracy to collapse to $< 10$%.
   - Implementing **Position Interpolation (PI)** or **NTK-Aware RoPE Scaling** stabilizes the attention kernel and restores high-accuracy retrieval across extended sequences.
4. **Calibrating Production Cloud Runtimes:**
   - Modern reasoning models (Gemini 2.5 and Gemini 3) are trained via reinforcement learning (RLVR) under the assumption that sampling temperature is kept at `1.0`. Forcing `temperature=0.0` or truncating `max_output_tokens` below the internal reasoning budget causes chain-of-thought starvation and degraded problem-solving performance.

---

## Notebooks

| Number | Notebook | Status | Core Concept | 💥 Break-it Lab | Key APIs |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 01 | `01_anatomy_of_a_small_llm.ipynb` | ✅ Verified | Inspecting weights, embeddings, and LM heads | Parameter count mismatch when embeddings are tied | PyTorch, `transformers` |
| 02 | `02_next_token_prediction_and_logits.ipynb` | ✅ Verified | Logit lens, softmax distribution, perplexity | High-entropy text vs low-entropy structured data | PyTorch, `torch.softmax` |
| 03 ⚡ | `03_decoding_strategies.ipynb` | ✅ Verified | Greedy, temperature, top-k, top-p, min-p, repetition penalties | Low-temperature repetition loops | PyTorch sampling |
| 04 ⚡ | `04_kv_cache_and_generation_speed.ipynb` | ✅ Verified | KV cache, prefill vs decode, TTFT vs TPOT, GQA memory savings | O(N²) quadratic generation without KV cache | PyTorch tensor ops |
| 05 ⚡ | `05_structured_and_constrained_generation.ipynb` | ✅ Verified | Grammar-constrained logit masking, Pydantic `response_schema` | Unconstrained noisy logits fail Pydantic validation | `pydantic.BaseModel`, PyTorch |
| 06 | `06_long_context_and_its_limits.ipynb` | ✅ Verified | Needle-in-a-Haystack, Lost in the Middle, RoPE Position Interpolation & NTK scaling | Naive RoPE extrapolation collapses at 4x context | PyTorch, RoPE math |
| 07 ☁️ | `07_scale_on_gcp_gemini_generation_controls.ipynb` | ☁️ Drafted | Gemini `GenerateContentConfig`, `ThinkingConfig`, `response_schema`, token logprobs | Thinking budget starvation with max_output_tokens < budget | `google.genai`, Vertex AI |

---

## Challenges and Reference Solutions

Every notebook ends with two hands-on challenges. Runnable reference solutions are in [`challenges/solutions/`](challenges/solutions/):

```bash
cd learning
# Run reference solution scripts
uv run --offline python 11-llm-internals-and-generation/challenges/solutions/05_solutions.py
uv run --offline python 11-llm-internals-and-generation/challenges/solutions/06_solutions.py
uv run --offline python 11-llm-internals-and-generation/challenges/solutions/mini_project_reference.py
```

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference Script |
| :---: | :--- | :--- | :--- |
| 05 ⚡ | `NestedSchemaMasker` with sub-objects | `RegexConstrainedDecoder` (`^[A-Z]{3}-\d{4}$`) | [`05_solutions.py`](challenges/solutions/05_solutions.py) |
| 06 | YaRN (Yet another RoPE extensioN) | `optimize_prompt_layout()` boundary placer | [`06_solutions.py`](challenges/solutions/06_solutions.py) |
| 🎯 | Mini-Project: Incident Investigation Studio | | [`mini_project_reference.py`](challenges/solutions/mini_project_reference.py) |

---

## Official Documentation Links

| Topic | Official Documentation | Notebook |
| :--- | :--- | :---: |
| PyTorch Tensors & Sampling | [PyTorch torch.multinomial](https://pytorch.org/docs/stable/generated/torch.multinomial.html) · [torch.softmax](https://pytorch.org/docs/stable/generated/torch.nn.functional.softmax.html) | 02, 03, 05 |
| Pydantic JSON Schema | [Pydantic JSON Schema Concepts](https://docs.pydantic.dev/latest/concepts/json_schema/) · [model_validate_json](https://docs.pydantic.dev/latest/concepts/models/) | 05 |
| Guided / Constrained Generation | [Outlines Guided Generation](https://github.com/dottxt-ai/outlines) · [Willard & Louf (2023) Paper](https://arxiv.org/abs/2307.09702) | 05 |
| Long Context & Attention Limits | [Lost in the Middle (Liu et al., 2023)](https://arxiv.org/abs/2307.03172) · [Attention Sinks (Xiao et al., 2023)](https://arxiv.org/abs/2309.17453) | 06 |
| Rotary Position Embeddings (RoPE) | [RoFormer Paper (Su et al., 2021)](https://arxiv.org/abs/2104.09864) · [Position Interpolation (Chen et al., 2023)](https://arxiv.org/abs/2306.15595) · [YaRN (Peng et al., 2023)](https://arxiv.org/abs/2309.00071) | 06 |
| Google GenAI SDK Generation Controls | [Google Cloud GenAI Python SDK](https://cloud.google.com/vertex-ai/generative-ai/docs/reference/python/genai) · [GenerateContentConfig](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/content-generation-parameters) | 07 |
| Gemini Structured Outputs | [Control Generated Output with response_schema](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/control-generated-output) | 05, 07 |
| Gemini Thinking & Reasoning Controls | [Thinking and Reasoning in Gemini](https://cloud.google.com/vertex-ai/generative-ai/docs/thinking-models) | 07 |
| Vertex AI Context Caching | [Context Caching Overview](https://cloud.google.com/vertex-ai/generative-ai/docs/context-cache/context-cache-overview) | 06, 07 |

---

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | NotebookLM `Building LLMs` (`ac67d8d6-58c1-4a3c-b4f9-44d2281de43c`) | The Transformer autoregressive decoding loop: prefill vs decode phases, KV cache memory footprint ($2 \cdot L \cdot H \cdot D \cdot B \cdot \text{bytes}$), GQA memory savings, logit lens over intermediate layers, and perplexity evaluation. |
| **Tier 1** | NotebookLM `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Production Gemini generation knobs: `temperature` recommendation (keeping $\tau=1.0$ on reasoning models rather than $0.0$), `ThinkingConfig` budget allocation and thought signatures, server-side constrained decoding with `response_schema` and `response_mime_type="application/json"`. |
| **Tier 1** | NotebookLM `Google ADK + AI Engineering` (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Architectural trade-offs of structured outputs: prompt-only vs retry loops vs constrained decoding. Context window economics: quadratic attention costs, TTFT vs TPOT latency budgeting, and context caching discounts (75%–90%). |
| **Tier 2** | Official Documentation (table above) and installed library source | Verified against installed PyTorch, Pydantic 2.x, NumPy, Matplotlib, and `google-genai` 1.x SDK source. Empirical findings from Liu et al. (2023) "Lost in the Middle", Su et al. (2021) "RoFormer", Chen et al. (2023) "Position Interpolation", and Peng et al. (2023) "YaRN". |
| **Tier 3** | Pre-Training Memory | Mathematical derivations of softmax logit invariance under masking, Givens 2D rotation matrix formulations, and educational analogies for the Break-it labs. All numbers and benchmarks are executed and asserted locally. |

---

## Go deeper in this repository

- [`../12-prompt-and-context-engineering/`](../12-prompt-and-context-engineering/) — The next folder. Prompts as versioned code, few-shot patterns, and context window budgeting.
- [`../17-inference-optimization-and-serving/`](../17-inference-optimization-and-serving/) — Advanced serving systems: speculative decoding, vLLM continuous batching, FP8/INT4 quantization, and TPOT optimization.
- [`workshops/google-adk-basics/`](../../workshops/google-adk-basics/) — Building structured, stateful agents with Google ADK.
- [`demos/adk-context-caching/`](../../demos/adk-context-caching/) — Production context caching with Gemini to minimize TTFT and token cost.
