# 15 · Fine-Tuning and Post-Training

> **Core question:** *When should I change the model's weights — and how do I do it cheaply, safely, and without catastrophic forgetting?*

**Status:** ✅ Active Curriculum · 6 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §6](../roadmap.md#suggested-folder-15-fine-tuning-and-post-training-priority-b)

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder
> was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during
> planning and repository knowledge bases; everything else falls back to Tier 2 (official documentation and
> research papers, linked inline) and Tier 3 (pre-training memory, checked by executable assertions in the notebooks).
> Run `notebooklm login` to restore Tier 1 grounding.

---

## The idea in 60 seconds

Foundation models arrive with vast world knowledge and conversational capabilities, but generic base weights often fail on specialized enterprise tasks, structured formatting requirements, domain lexicons, or strict latency/cost budgets.

While prompt engineering and RAG handle dynamic knowledge retrieval, **Post-Training and Fine-Tuning** directly modify parameter weights to achieve permanent behavior adaptation, stylistic consistency, and cost reduction:

1. **The 2x2 Decision Matrix:** AI engineers only fine-tune when external knowledge is static or internalized and high behavioral adaptation is required. When fresh knowledge is needed, RAG remains the default.
2. **Supervised Fine-Tuning (SFT):** Demonstrations of input-output pairs train the model with loss computed *exclusively on completion tokens* (prompt tokens are masked with label `-100`).
3. **Parameter-Efficient Fine-Tuning (PEFT / LoRA / QLoRA):** Instead of updating all billions of parameters, Low-Rank Adaptation (LoRA) freezes the base model and injects trainable low-rank decomposition matrices ($W_0 + B \cdot A$), reducing trainable parameters by $99\%$. QLoRA quantizes the base model to 4-bit NormalFloat (NF4), enabling fine-tuning on consumer-grade hardware.
4. **Knowledge Distillation:** High-capacity teacher models soften output logits with temperature $T > 1$, transferring "dark knowledge" to compact student models via KL-divergence normalized by the essential $T^2$ factor.
5. **Model Merging:** Multiple specialized task vectors ($\tau = W_{\text{task}} - W_0$) are merged algebraically into a single unified checkpoint without training using Linear Task Arithmetic, SLERP, and TIES-Merging (Trimming, Sign Election, and Disjoint Merging).
6. **4-Dimensional Evaluation:** Rigorous release gates evaluate domain task uplift (paired bootstrap 95% CIs), catastrophic forgetting tax on general reasoning, safety refusal alignment, and confidence calibration drift (Expected Calibration Error).
7. **Cloud Scale on GCP:** Enterprise pipelines scale via Vertex AI Gemini Supervised and Preference Tuning, Gemma LoRA/QLoRA in Model Garden, and BigQuery ML `CREATE MODEL ... REMOTE WITH CONNECTION` with `maximum_bytes_billed` safeguards.

---

## Concept map

```mermaid
flowchart TD
    A["01 ⚡ Prompting vs RAG vs Fine-Tuning<br/>(2x2 Decision Matrix, Cost-Latency Frontier)"] --> B["02 SFT from Scratch<br/>(Loss Masking, Chat Templates, Sequence Packing)"]
    B --> C["03 ⚡ LoRA & QLoRA from Scratch<br/>(Low-Rank Decomposition, NF4 Quantization)"]
    C --> D["04 Distillation & Model Merging<br/>(Dark Knowledge T^2, SLERP, TIES-Merge)"]
    D --> E["05 ⚡ Evaluating Fine-Tunes<br/>(Bootstrap CIs, Forgetting Tax, ECE Drift, Safety Gate)"]
    E --> F["06 ☁️ Scale on GCP Gemini & Gemma Tuning<br/>(Vertex AI Tuning, Model Garden, BigQuery ML)"]
    D & E --> G["🎯 Mini-Project: Teach Tiny GPT to Add & Reason<br/>(Pretrain -> Masked SFT -> TIES Merge -> 4-D Eval)"]
```

---

## Why an AI engineer cares

1. **Inference Latency & Cost Compression:**
   - Long prompt instructions and multi-shot exemplars consume thousands of input tokens on every request. SFT bakes instructions and formatting directly into model weights, cutting prompt tokens by up to $80\%$ and drastically reducing Time to First Token (TTFT).
2. **Deterministic Output Formatting & JSON Adherence:**
   - Prompted foundation models occasionally drop brackets or deviate from strict JSON schemas. SFT with loss masking enforces $100\%$ schema adherence on specialized domain entities.
3. **Multi-Task Modularity via Model Merging:**
   - Deploying separate LLMs for coding, math, and medical classification creates immense operational overhead. Model Merging (TIES, SLERP) unites multiple task adapters into a single inference deployment at zero training cost.
4. **Preventing Catastrophic Forgetting & Safety Drift:**
   - Unfiltered full-parameter fine-tuning frequently destroys baseline general reasoning and erodes safety refusals. Automated regression evaluation gates catch regressions before bad weights reach production.
5. **FinOps Governance in Cloud Workflows:**
   - Cloud fine-tuning jobs on GPUs/TPUs can incur unexpected costs. Vertex AI attribution labels (`learning-folder: "15"`) and BigQuery `maximum_bytes_billed` caps ensure budgets remain strictly controlled.

---

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_prompting_vs_rag_vs_finetuning.ipynb`](01_prompting_vs_rag_vs_finetuning.ipynb) | The 2x2 decision framework, cost-latency simulator, and hybrid routing cascade | 45 min | 1.0 min | Folder 06, 12, 13 |
| 2 | `02_sft_from_scratch.ipynb` | SFT pipeline from scratch with chat templates, prompt loss masking, and sequence packing | 60 min | 1.5 min | 15/01 |
| 3 ⚡ | `03_lora_and_qlora_from_scratch.ipynb` | LoRA linear layer from scratch ($W_0 + B \cdot A$), zero-overhead weight merging, and NF4 quantization | 45 min | 1.5 min | 15/02 |
| 4 | [`04_distillation_and_model_merging.ipynb`](04_distillation_and_model_merging.ipynb) | Soft-label Hinton KD loss with $T^2$ scaling, student training, SLERP, and TIES model merging | 60 min | 1.5 min | 15/02, 15/03 |
| 5 ⚡ | [`05_evaluating_fine_tunes.ipynb`](05_evaluating_fine_tunes.ipynb) | 4-D evaluation harness: paired bootstrap CIs, catastrophic forgetting tax, safety audit, ECE calibration drift | 45 min | 0.8 min | Folder 14, 15/04 |
| 6 ☁️ | [`06_scale_on_gcp_gemini_and_gemma_tuning.ipynb`](06_scale_on_gcp_gemini_and_gemma_tuning.ipynb) | Gemini SFT & preference tuning on Vertex AI, Gemma QLoRA in Model Garden, BigQuery ML remote model tuning | 45 min | Cloud deployment | 15/01–15/05 |

---

## Challenges and Mini-Project

Every concept is reinforced with runnable coding challenges and a capstone mini-project in [`challenges/`](challenges/README.md):

- **Notebook 04 Solutions:** [`challenges/solutions/04_solutions.py`](challenges/solutions/04_solutions.py)
  - 🧩 Dynamic temperature annealing in knowledge distillation ($T: 5.0 \to 1.0$)
  - 🧩 DARE (Drop And REscale) model merging
- **Notebook 05 Solutions:** [`challenges/solutions/05_solutions.py`](challenges/solutions/05_solutions.py)
  - 🧩 McNemar's discordance contingency matrix for paired model testing
  - 🧩 Length-conditioned out-of-distribution Expected Calibration Error sweeper
- **Mini-Project Solution:** [`challenges/solutions/mini_project_reference.py`](challenges/solutions/mini_project_reference.py)
  - 🎯 *"Teach the Tiny GPT to Reason & Add"*: Autoregressive transformer pre-training $\to$ prompt-masked SFT on addition and subtraction $\to$ TIES-Merging $\to$ 4-D evaluation gate.

---

## Source Attribution & Grounding

This curriculum is grounded across the 3-tier hierarchy:

- **Tier 1 (Internal Knowledge Bases & Precedence):**
  - `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`): Supervised and preference tuning, TRL recipes, and Model Garden deployment.
  - `BigQuery Docs — P1` (`12841aa1-4b61-4955-9146-ed32fafadf02`): Remote foundation model tuning via `CREATE MODEL ... REMOTE WITH CONNECTION` and `ML.EVALUATE` task specifications.
- **Tier 2 (Official Documentation & Research Literature):**
  - [Hinton et al. (2015) — Distilling the Knowledge in a Neural Network](https://arxiv.org/abs/1503.02531)
  - [Hu et al. (2021) — LoRA: Low-Rank Adaptation of Large Language Models](https://arxiv.org/abs/2106.09685)
  - [Dettmers et al. (2023) — QLoRA: Efficient Finetuning of Quantized LLMs](https://arxiv.org/abs/2305.14314)
  - [Yadav et al. (2023) — TIES-Merging: Resolving Interference When Merging Models](https://arxiv.org/abs/2306.01708)
  - [Guo et al. (2017) — On Calibration of Modern Neural Networks](https://arxiv.org/abs/1706.04599)
- **Tier 3 (Pre-Training Memory):**
  - General PyTorch tensor math, causal masking, and optimization patterns, verified via executable assertions in unit scripts and notebook cells.

---

## Official Documentation Links

| Topic | Resource | URL |
| :--- | :--- | :--- |
| **Vertex AI Gemini Tuning** | Supervised Fine-Tuning Guide | `https://cloud.google.com/vertex-ai/generative-ai/docs/models/tune-models` |
| **Vertex AI Preference Tuning** | Direct Preference Optimization (DPO) | `https://cloud.google.com/vertex-ai/generative-ai/docs/models/tune-dpo` |
| **Model Garden Gemma** | Open Models Tuning Recipes | `https://cloud.google.com/vertex-ai/generative-ai/docs/model-garden/explore-models` |
| **BigQuery ML Remote Models** | CREATE MODEL (Remote Foundation) | `https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model` |
| **BigQuery ML Evaluation** | ML.EVALUATE Function Reference | `https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate` |
| **Hugging Face PEFT** | Parameter-Efficient Fine-Tuning Docs | `https://huggingface.co/docs/peft/index` |
| **Hugging Face TRL** | Transformer Reinforcement Learning & SFT | `https://huggingface.co/docs/trl/index` |
| **Mergekit** | Model Merging Reference & Architectures | `https://github.com/arcee-ai/mergekit` |
