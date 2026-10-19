# 17 · Inference Optimization and Serving

> **Core question:** *How do we make large language models fast enough, scalable enough, and economically viable for high-throughput production serving?*

**Status:** ⚡ Express Verified · last verified 2026-10-19 · [roadmap §17](../roadmap.md#suggested-folder-17-inference-optimization-and-serving-priority-b)

> [!WARNING]
> **NotebookLM Grounding Status:** Grounded in Tier 1 (*Gemini Enterprise Agent Platform — P1* `52c2b8dc-d9f0-430a-8db2-00cf11c6a825` and *Installed Google ADK 2.12* source code), Tier 2 (official Vertex AI documentation, vLLM / SGLang / TensorRT-LLM / Hex-LLM technical specifications, linked inline), and Tier 3 (pre-training memory verified by offline executable unit tests).

## The idea in 60 seconds

Large Language Model inference has fundamentally different operational characteristics than traditional web microservices:
1. **The Prefill vs Decode Duality:**
   - **Prefill (Compute-Bound):** Ingests the prompt in parallel. High arithmetic intensity ($O(N)$ FLOPs/byte), saturating GPU tensor cores. Governs **Time-To-First-Token (TTFT)**.
   - **Decode (Memory-Bandwidth Bound):** Generates tokens sequentially, one by one. Low arithmetic intensity ($O(1)$ FLOPs/byte), requiring the entire model weight matrix ($16\text{ GB}$ to $140+\text{ GB}$) to be streamed from HBM for every generated token. Governs **Time-Per-Output-Token (TPOT)**.
2. **Quantization Frontiers (INT8, INT4, FP8):**
   - Compresses weight and KV-cache footprints by $2\times$ to $4\times$, doubling memory-bus token throughput while preserving model perplexity through outlier-aware matrix decomposition (LLM.int8()) and group-wise scaling.
3. **Memory Management (PagedAttention & Continuous Batching):**
   - Naive pre-allocation of maximum sequence context wastes 60–80% of GPU memory to fragmentation.
   - **PagedAttention** (vLLM) introduces virtual memory paging for KV blocks, unlocking near-zero memory waste.
   - **Continuous Batching** operates at the token-iteration boundary, dynamically scheduling ready requests from an admission queue without waiting for long sequences to finish.
4. **Speculative Decoding:**
   - Pairs a small draft model (e.g. 135M) with a large target verifier (e.g. 8B). The draft model proposes $\gamma$ speculative tokens, which the verifier checks in parallel in a single forward pass, achieving $2\times$ to $3\times$ speedups with exact mathematical distribution equality.
5. **Modern Serving Engines & Serving Economics:**
   - **vLLM, SGLang, TensorRT-LLM, Hex-LLM:** Specialization across PagedAttention, Radix tree prefix caching, in-flight batching, and Cloud TPU XLA compilation.
   - **Capacity Planning & FinOps:** Modeling roofline throughput, break-even sustained utilization $u^*$, and hybrid architectures combining self-hosted baseline capacity with elastic PayGo/Batch cloud spillover.

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Latency Anatomy & Roofline<br/>(TTFT vs TPOT, Memory vs Compute)"] --> B["02 ⚡ Quantization from Scratch<br/>(INT8, INT4, Outlier Handling)"]
    B --> C["03 Batching & KV Management<br/>(PagedAttention, Orca Continuous Batching)"]
    C --> D["04 Speculative Decoding<br/>(Draft + Verifier, Acceptance Sampling)"]
    D --> E["05 Serving Engines & Protocols<br/>(vLLM, SGLang, OpenAI SSE, Admission Control)"]
    E --> F["06 ⚡ Serving Economics Simulator<br/>(KV Footprint, Roofline TPS, API Tiers)"]
    F --> G["07 ☁️ Scale on GCP<br/>(Model Garden, Multi-LoRA, DCGM Telemetry)"]
```

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_latency_anatomy_and_roofline.ipynb`](01_latency_anatomy_and_roofline.ipynb) | Hardware roofline model from scratch, arithmetic intensity calculations, prefill vs decode profiling, and MFU vs MBU benchmarks on tiny GPT | 40 min | ≈ 4 s | Linear algebra & transformer basics |
| 2 ⚡ | [`02_quantization_from_scratch.ipynb`](02_quantization_from_scratch.ipynb) | Symmetric absmax, zero-point affine INT8/INT4 group quantization, vector outlier decomposition (`LLM.int8()`), and perplexity benchmarking | 45 min | ≈ 6 s | Notebook 01 |
| 3 | [`03_batching_and_kv_cache_management.ipynb`](03_batching_and_kv_cache_management.ipynb) | Static vs dynamic vs continuous iteration-level batching simulator, PagedAttention virtual memory table, and prefix cache hit-rate benchmarks | 50 min | ≈ 8 s | Notebooks 01 & 02 |
| 4 | [`04_speculative_decoding.ipynb`](04_speculative_decoding.ipynb) | Speculative decoding engine pairing tiny draft and target models, acceptance sampling with residual correction, and wall-clock speedup profiling | 45 min | ≈ 6 s | Notebooks 01–03 |
| 5 | [`05_serving_engines.ipynb`](05_serving_engines.ipynb) | Architectural comparison of vLLM, SGLang, TensorRT-LLM, and Hex-LLM; complete OpenAI-compatible `/v1/chat/completions` HTTP server bound to `127.0.0.1` with SSE streaming, micro-batching, admission control, and concurrency load tests | 45 min | ≈ 8 s | Notebooks 01–04 |
| 6 ⚡ | [`06_serving_economics_simulator.ipynb`](06_serving_economics_simulator.ipynb) | Sizing simulator computing KV cache bytes, max concurrent sequences, roofline token throughput, self-hosted cost per 1M tokens across utilization $u \in [0.05, 0.95]$, and break-even comparisons against 5 Managed API tiers | 35 min | ≈ 3 s | Notebooks 01–05 |
| 7 ☁️ | [`07_scale_on_gcp_serving_and_consumption.ipynb`](07_scale_on_gcp_serving_and_consumption.ipynb) | Enterprise deployment on Vertex AI Model Garden (vLLM and Hex-LLM containers) with Multi-LoRA co-hosting, multi-tier router (Standard, Priority, Flex, Batch), Cloud Monitoring NVIDIA DCGM metrics, and automated cleanup | 45 min | Dry-run / GCP | Notebooks 01–06 |

## How to run

```bash
cd learning
uv sync
uv run python -m ipykernel install --user --name python3
```

To run and lint all notebooks in this folder:
```bash
uv run python shared/tools/lint_notebooks.py 17-inference-optimization-and-serving
```

To run the isolated express test suite (Q17):
```bash
uv run python shared/tools/lint_notebooks.py --run-express-isolated 17-inference-optimization-and-serving
```

## Official Documentation Links

| Topic | Official Documentation | Key Concepts & APIs Covered |
| :--- | :--- | :--- |
| **vLLM Serving Engine** | [vLLM Documentation](https://docs.vllm.ai/en/latest/) | PagedAttention, Orca-style continuous batching, chunked prefill, prefix caching |
| **SGLang Serving Engine** | [SGLang Documentation](https://sgl-project.github.io/) | RadixAttention tree-structured prefix caching, compressed FSM constrained decoding |
| **NVIDIA TensorRT-LLM** | [TensorRT-LLM Documentation](https://github.com/NVIDIA/TensorRT-LLM) | In-flight batching, FMHA kernels, CUTLASS FP8, multi-GPU tensor parallelism |
| **Google Cloud Hex-LLM** | [Vertex AI Hex-LLM Documentation](https://cloud.google.com/vertex-ai/docs/open-source-models/use-hex-llm) | Cloud TPU serving with XLA PagedAttention, TPU MXU matrix scheduling |
| **Vertex AI Model Garden** | [Vertex AI Model Garden Overview](https://cloud.google.com/vertex-ai/docs/model-garden/overview) | Managed open-weights deployment, multi-LoRA co-hosting, GPU/TPU machine specs |
| **Vertex AI Pricing & Tiers** | [Vertex AI Pricing Guide](https://cloud.google.com/vertex-ai/docs/general/pricing) | Standard PayGo, Priority PayGo (`x-vertex-ai-llm-shared-request-type: priority`), Flex PayGo, Batch API, Context Caching |
| **Cloud Monitoring DCGM** | [NVIDIA DCGM Metrics in Google Cloud](https://cloud.google.com/monitoring/api/metrics/compute#compute-gpu) | `DCGM_FI_DEV_SM_ACTIVE`, `DCGM_FI_DEV_PIPE_TENSOR_ACTIVE`, `DCGM_FI_DEV_MEM_COPY_UTIL` |
| **PagedAttention Paper** | [Kwon et al. (2023) — PagedAttention](https://arxiv.org/abs/2309.06180) | Virtual memory paging for KV cache, external/internal fragmentation elimination |
| **Speculative Decoding Paper** | [Leviathan et al. (2023) — Speculative Decoding](https://arxiv.org/abs/2211.17192) | Draft model proposing $\gamma$ tokens, parallel verifier forward pass, residual sampling |

## Source Attribution & Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | *Gemini Enterprise Agent Platform — P1* (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Vertex AI Model Garden serving containers, Hex-LLM Cloud TPU configurations, and Gemini Enterprise consumption tiers |
| **Tier 1** | *Installed Google ADK 2.12 Source* (`google.adk`) | Client interaction patterns, session token tracking, and tool context engineering |
| **Tier 2** | Official Docs & Papers (linked above) | Kwon et al. (PagedAttention), Leviathan et al. (Speculative Decoding), NVIDIA DCGM architecture, vLLM / SGLang / TensorRT-LLM source code |
| **Tier 3** | Pre-training memory | Pure-Python HTTP server implementation, continuous micro-batching queues, Little's Law queuing dynamics, and closed-form economics formulas |
