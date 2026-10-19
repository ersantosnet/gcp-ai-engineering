# 19 · Dataset Engineering and Synthetic Data

> **Core question:** *How do we build, clean, decontaminate, and grow the high-quality datasets that make modern language models and evaluations good?*

**Status:** ⚡ Express Verified · last verified 2026-10-19 · [roadmap §19](../roadmap.md#suggested-folder-19-dataset-engineering-and-synthetic-data-priority-c)

## Source Attribution & Grounding

> [!NOTE]
> Grounded in Tier 1 (*Hugging Face FineWeb Architecture & MinHash Pipeline*, *BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames* `12841aa1-4b61-4955-9146-ed32fafadf02`, and *Scikit-Learn 1.9 Model Selection* `ab0f0742-b5e2-4615-840a-3abea3d77ff7`), Tier 2 (Direct Preference Optimization paper, DataPerf standards, Hugging Face Dataset Cards specification), and Tier 3 (pre-training memory verified by offline executable unit tests).

---

## The idea in 60 seconds

In modern foundation model pre-training, fine-tuning, and alignment, **data quality dramatically trumps sheer token quantity**:

1. **Data Quality vs. Quantity (FineWeb Paradigm):** Web scrapes contain massive amounts of boilerplate, repetition, and low-quality prose. Heuristic filtering (punctuation ratios, duplicate line density, short line thresholds) coupled with fastText language identification and snapshot-scoped MinHash deduplication creates cleaner corpora that train superior models in fewer FLOPs.
2. **LLM as Annotator & Rubric Scoring:** Scaling high-quality supervision requires structured 0–5 additive rubrics (correctness, clarity, reasoning depth) evaluated by strong frontier models, verified with human inter-annotator agreement metrics (Cohen's Kappa), and distilled into lightweight embedding classifiers.
3. **Synthetic Data Generation:** Expanding specialized capabilities (instruction-following, code generation, mathematical reasoning) through Self-Instruct loops, persona/topic diversification, and execution-backed unit test verifiers that filter out hallucinated outputs.
4. **Deduplication & Benchmark Decontamination:**
   - **Exact & MinHash Deduplication:** Cryptographic SHA-256 normalized hashing prunes exact duplicates; MinHash shingling with Union-Find connected-component clustering eliminates near-duplicates.
   - **Dual-Layer Benchmark Decontamination:** 13-gram exact matching catches verbatim test leaks; dense semantic embedding similarity ($> 0.92$) catches paraphrased benchmark questions.
   - **Group-Aware Splitting:** Enforcing `GroupShuffleSplit` on parent document/repository IDs guarantees that multi-chunk documents never straddle train and evaluation sets.
5. **Preference Pair Curation & Debiasing:** Curating winning (`chosen`) and losing (`rejected`) candidate pairs with strict rubric margins ($\Delta r \ge 2.0$), auditing and eliminating spurious **Length Bias** ($|\bar{L}_c - \bar{L}_r| / \bar{L}_r \le 5\%$) and **Formatting Bias**, and generating standardized machine-readable Dataset Cards.
6. **Enterprise Cloud Scale:** Scaling to petabytes using BigQuery `AI.GENERATE` / `AI.GENERATE_TABLE` for in-warehouse batch scoring, Dataproc Serverless PySpark `MinHashLSH` for distributed deduplication, and Dataplex Auto Data Quality rules with FinOps cost controls (`maximum_bytes_billed`).

---

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Quality vs Quantity<br/>(Heuristics, fastText, MinHash)"] --> B["02 ⚡ LLM as Annotator<br/>(Rubric 0-5, Kappa Agreement)"]
    B --> C["03 Synthetic Data Generation<br/>(Self-Instruct, Persona Mutation)"]
    C --> D["04 ⚡ Dedup & Decontamination<br/>(MinHash, 13-Gram, Group Split)"]
    D --> E["05 Preference & Eval Sets<br/>(Margin Δr≥2, Length Debias, Cards)"]
    E --> F["06 ☁️ Scale on GCP Pipelines<br/>(BigQuery AI, Dataproc LSH, Dataplex)"]
```

---

## Notebooks

| # | Notebook | Focus | Key Primitives | Express |
| :--- | :--- | :--- | :--- | :---: |
| 01 | `01_data_quality_vs_quantity.ipynb` | FineWeb filtering & deduplication | Trafilatura, fastText, heuristic filters, MinHash | ⚡ |
| 02 | `02_llm_as_annotator.ipynb` | Rubric scoring & agreement | Additive 0–5 rubric, Cohen's Kappa, distillation | ⚡ |
| 03 | `03_synthetic_data_generation.ipynb` | Self-Instruct & synthetic reasoning | Persona mutation, prompt evolution, unit-test verifiers | |
| 04 | `04_dedup_decontamination_and_splits.ipynb` | Dedup, decontamination & group splits | Exact SHA-256, MinHash union-find, 13-gram, `GroupShuffleSplit` | ⚡ |
| 05 | `05_preference_and_eval_datasets.ipynb` | Preference pairs, bias auditing & cards | Margin $\Delta r \ge 2.0$, Length/Markdown debiasing, Dataset Cards | |
| 06 | `06_scale_on_gcp_data_pipelines.ipynb` | BigQuery AI, Dataproc Spark & Dataplex | `AI.GENERATE_TABLE`, `MinHashLSH`, Dataplex quality YAML | ☁️ |

---

## Official Documentation Links

| Library / Tool | Official Link | Coverage in this Folder |
| :--- | :--- | :--- |
| **Hugging Face FineWeb** | [FineWeb Blog & Spec](https://huggingface.co/spaces/HuggingFaceFW/blogpost-fineweb-v1) | Web-scale data quality heuristics, line filtering, and MinHash clustering |
| **Datasketch** | [Datasketch Documentation](https://ekzhu.github.io/datasketch/minhash.html) | MinHash sketches, Jaccard similarity estimation, and LSH indices |
| **Scikit-Learn Model Selection** | [Scikit-Learn GroupShuffleSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html) | Leakage-free group-aware splitting by document/repository ID |
| **Sentence-Transformers** | [Sentence-Transformers Documentation](https://sbert.net/) | Dense semantic embedding extraction and cosine similarity decontamination |
| **BigQuery AI Functions** | [BigQuery AI.GENERATE_TABLE](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-table) | In-warehouse batch LLM rubric annotation with schema validation |
| **Dataproc Serverless** | [Dataproc Serverless Spark](https://cloud.google.com/dataproc-serverless/docs) | Distributed PySpark `MinHashLSH` near-duplicate document pruning |
| **Dataplex** | [Dataplex Auto Data Quality](https://cloud.google.com/dataplex/docs/auto-data-quality-overview) | Declarative YAML rule engine for completeness, uniqueness, and drift monitoring |
| **Direct Preference Optimization** | [DPO Paper (NeurIPS 2023)](https://arxiv.org/abs/2305.18290) | Mathematical foundations of preference pairs and length bias vulnerabilities |
