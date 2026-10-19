# 10 · NLP Foundations

> **Core question:** *Which language tasks are solved faster, cheaper, and more reliably without an LLM — and how do classic NLP and modern encoders work side-by-side with generative models in production?*

**Status:** ✅ Active development — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §10](../roadmap.md#suggested-folder-10-nlp-foundations-priority-a)

## Source Attribution & Grounding Status

> [!NOTE]
> All technical curriculum, code patterns, and architectural designs in this folder follow the 3-Tier Grounding Hierarchy:
> - **Tier 1 (Grounding Authority):** Grounded in Google ADK, Gemini Enterprise Agent Platform (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`), and installed library sources (`sentence-transformers`, `transformers`, `torch`).
> - **Tier 2 (Official Documentation):** Grounded in [Microsoft Presidio Architecture](https://microsoft.github.io/presidio/), [Google Cloud Sensitive Data Protection](https://cloud.google.com/sensitive-data-protection/docs/), [Google Cloud Model Armor](https://cloud.google.com/model-armor/docs/), and [BigQuery ML.UNDERSTAND_TEXT](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-understand-text).
> - **Tier 3 (Pre-Training Memory):** General algorithm implementations (Luhn mod-10, Modulo 97-10 IBAN, temperature-scaled knowledge distillation loss) verified with rigorous executable assertions.

## The idea in 60 seconds

Generative Large Language Models (LLMs) are powerful generalists, but invoking an 8B+ parameter model for *every* language task introduces severe latency (300–800 ms), high cost (\$0.50–\$2.00 per 1M requests), sampling non-determinism, and privacy/egress vulnerabilities.

**Classic Natural Language Processing and Modern Encoders** solve foundational language tasks faster, cheaper, and with mathematical guarantees:
1. **Lexical Exact Matching (Okapi BM25):** Where dense semantic embeddings fail on exact SKU numbers, error codes, and unique IDs, lexical frequency models with term saturation ($k_1$) and document length normalization ($b$) excel.
2. **Sequence Labeling & NER:** Token-classification heads over lightweight bi-encoders identify names, locations, and organizations with sub-word alignment masking (`label = -100`) and sub-5ms latency.
3. **Hybrid PII Redaction:** Combining algorithmic checksums (Luhn algorithm for 16-digit credit cards, rejecting non-PII order IDs), regex patterns, gazetteers, and contextual trigger boosting achieves $\ge 95\%$ recall with zero false-positive order destruction.
4. **Knowledge Distillation ($T=2.0$):** High-parameter LLM teachers distill rich "dark knowledge" (cross-class soft probabilities) into fast 22M-parameter student encoders (`all-MiniLM-L6-v2`) via temperature-scaled KL divergence.
5. **Calibrated Confidence Cascades:** Routing routine, high-confidence queries ($p_{\text{max}} \ge \tau$) to a local encoder in $<4$ ms while escalating edge cases to the LLM reduces operational cloud bills by 70%–85% with zero quality degradation.
6. **Cloud Scale on GCP:** In enterprise production, NLP scales natively across BigQuery SQL (`ML.UNDERSTAND_TEXT`, `ML.TRANSLATE`, `ML.PROCESS_DOCUMENT`, `AI.GENERATE` with `output_schema`), Cloud Sensitive Data Protection (SDP), and Model Armor.

## Concept map

```mermaid
flowchart LR
    A["01 N-Gram Language Models<br/>(Count tables, Add-k, Perplexity)"] --> B["02 ⚡ Okapi BM25 from Scratch<br/>(Term saturation k1, Length norm b)"]
    B --> C["03 Sequence Labeling & NER<br/>(BIO tags, Subword alignment, Seqeval)"]
    C --> D["04 ⚡ Modern Encoders & Extraction<br/>(ModernBERT, SetFit few-shot, GLiNER)"]
    D --> E["05 ⚡ Hybrid PII Redaction<br/>(Luhn checksum, Gazetteers, ADK callback)"]
    E --> F["06 Encoders vs LLMs<br/>(Distillation T=2.0, Confidence Cascade)"]
    F --> G["07 ☁️ Scale on GCP NLP Services<br/>(ML.UNDERSTAND_TEXT, Cloud SDP, Model Armor)"]
    E --> H["🎯 Mini-Project: PII Sanitizer & Cascade Gateway<br/>(Hybrid Redactor, MiniLM Router, De-anonymization)"]
    F --> H
```

## Why an AI engineer cares

1. **Defense-in-Depth Privacy Guardrails (Zero PII in Audit Logs):**
   - Regulatory frameworks (GDPR, HIPAA, PCI-DSS) strictly prohibit logging unencrypted credit cards, SSNs, or patient names.
   - Running hybrid redaction in an ADK `before_model_callback` guarantees that sensitive data is intercepted and pseudonymized before entering model prompts or persistence layers.
2. **Preventing E-Commerce Data Destruction:**
   - Naive regex (`\b\d{16}\b`) falsely redacts internal 16-digit tracking codes and warehouse order IDs (`ORD-4000123456789010`), breaking downstream database queries and tool calls.
   - Algorithmic checksums (Luhn mod-10) validate the mathematical structure of card numbers, completely eliminating false-positive order destruction.
3. **Slashing Production Inference Costs by 80%:**
   - Routing 100% of customer queries to a generative LLM costs \$1,000 per 1M queries.
   - An Encoder → LLM Cascade routes 75%–85% of traffic to a local 22M encoder at \$0.00004 per query, slashing overall infrastructure spend while cutting p50 latency from 450 ms to 3 ms.
4. **Exploiting "Dark Knowledge" via Distillation:**
   - Hard labels erase the semantic geometry between related classes.
   - Temperature-scaled soft distillation ($T=2.0$) transfers secondary probability mass (e.g. cross-class relationship between billing delinquency and account security), doubling calibration fidelity.
5. **In-Database BigQuery Scaling:**
   - Moving millions of rows from a data warehouse to a Python cluster introduces high egress costs and infrastructure overhead.
   - BigQuery remote models (`ML.UNDERSTAND_TEXT`, `ML.TRANSLATE`, `AI.GENERATE`) execute NLP models directly where the data lives.

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 02 → 04 → 05, ~2.5 hours):** Master Okapi BM25 lexical retrieval from first principles, few-shot classification and extraction with modern encoders, and an enterprise hybrid PII redaction pipeline with Luhn checksum validation.
- **Full Track (Notebooks 01–07 + Mini-Project, ~6.5 hours):** Complete mastery including n-gram language models, subword BIO sequence labeling, teacher-student knowledge distillation, calibrated confidence cascades, and Google Cloud BigQuery ML / Cloud SDP scaling.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | `01_ngram_language_models.ipynb` | Count-based bigram and trigram models from scratch; Add-$k$ Laplace smoothing; backoff; perplexity on held-out text; why sparsity limits n-grams | 45 min | ≈ 15 s | Python, basic probability |
| 2 ⚡ | `02_tfidf_and_bm25_from_scratch.ipynb` | Okapi BM25 from scratch ($k_1, b$); parity with `TfidfVectorizer` and `bm25s`; length normalization; where lexical search beats dense retrieval | 60 min | ≈ 20 s | Notebook 01, basic matrix ops |
| 3 | `03_sequence_labeling_and_ner.ipynb` | BIO tagging scheme; token-classification head on a small encoder; subword continuation masking (`label = -100`); entity-level precision, recall, and F1 with `seqeval` | 60 min | ≈ 30 s | Notebook 02, PyTorch nn.Module |
| 4 ⚡ | `04_modern_encoders_for_classification_and_extraction.ipynb` | Fine-tune ModernBERT (8,192 context); SetFit few-shot classification from 8 examples per class; GLiNER zero-shot NER; latency/cost benchmark vs LLM | 60 min | ≈ 35 s | Notebooks 02 & 03 |
| 5 ⚡ | [`05_hybrid_pii_redaction_pipeline.ipynb`](05_hybrid_pii_redaction_pipeline.ipynb) | Presidio-style hybrid analyzer & anonymizer; regex + Luhn checksum (credit cards) and SSA range validator (SSN); contextual gazetteer with trigger boosting; greedy span conflict resolution; 70-record benchmark with Recall $\ge 0.95$; ADK `before_model_callback` with zero raw PII leaks | 45 min | ≈ 4 s | Regular expressions, Python |
| 6 | [`06_encoders_vs_llms_for_ai_engineers.ipynb`](06_encoders_vs_llms_for_ai_engineers.ipynb) | Quantitative decision matrix (cost, latency, determinism, privacy); knowledge distillation from an LLM teacher into `all-MiniLM-L6-v2` with soft labels ($T=2.0$); calibrated confidence-threshold Encoder → LLM Cascade; Cost vs Accuracy Pareto frontier; overconfident logit saturation break-it | 60 min | ≈ 18 s | Notebooks 04 & 05, PyTorch |
| 7 ☁️ | [`07_scale_on_gcp_nlp_services.ipynb`](07_scale_on_gcp_nlp_services.ipynb) | BigQuery SQL NLP pipelines: `ML.UNDERSTAND_TEXT` (`REMOTE_SERVICE_TYPE = 'CLOUD_AI_NATURAL_LANGUAGE_V1'`), `ML.TRANSLATE`, `ML.PROCESS_DOCUMENT`, and `AI.GENERATE` with strict `output_schema`; Cloud Sensitive Data Protection (SDP) and Model Armor; `maximum_bytes_billed` and resource labels | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — Production PII Sanitizer & Intent Cascading Gateway:**
Ingest customer support interactions containing sensitive PII and non-PII lookalike identifiers. Build a multi-stage production gateway combining Presidio-style hybrid PII detection (regex + Luhn mod-10 + gazetteer + contextual trigger boosting), deterministic reversible pseudonymization (`<PERSON_1>`, `<CREDIT_CARD_1>`), zero PII leakage verification into audit trace telemetry, and fast MiniLM intent classification with confidence-threshold cascading to an LLM fallback ($\tau = 0.85$). Benchmark cost savings ($\ge 70\%$) and save diagnostic plots to `.cache/artifacts/10/mini_project_pii_cascade.png`. Full brief and grading rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync
uv run jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify parity:

```bash
for s in 10-nlp-foundations/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

## Glossary

| Term | Meaning with Concrete Evidence | Notebook |
| :--- | :--- | :---: |
| **Luhn Algorithm** | ISO/IEC 7812 mod-10 checksum doubling alternating digits from right to left; validates authentic credit cards and rejects 16-digit order IDs | 05 ⚡ |
| **Okapi BM25** | Probabilistic lexical ranking function incorporating non-linear term frequency saturation ($k_1$) and document length normalization ($b$) | 02 ⚡ |
| **BIO Tagging** | Sequence labeling scheme where `B-` marks the beginning, `I-` continuation, and `O` non-entity tokens | 03 |
| **Knowledge Distillation** | Training a compact student model to mimic the temperature-scaled soft probability distribution ($\sigma(z/T)$) of a larger teacher model | 06 |
| **Confidence Cascade** | Routing architecture where a fast, low-cost classifier handles queries exceeding confidence threshold $\tau$, escalating uncertain queries to an LLM | 06 |
| **Pseudonymization** | Replacing direct identifiers with consistent, typed tokens (`<PERSON_1>`) while maintaining a secure mapping table for reversible restoration | 05 ⚡ |
| **Temperature Scaling** | Post-hoc single-parameter calibration dividing uncalibrated logits by scalar $T > 0$ to minimize Negative Log Likelihood without altering accuracy | 06 |
| **Cloud SDP** | Google Cloud Sensitive Data Protection; scalable managed service for discovering, classifying, and de-identifying sensitive data assets | 07 ☁️ |

## Official Documentation Links

| Resource | Documentation URL | Covered In |
| :--- | :--- | :---: |
| **Microsoft Presidio** | [https://microsoft.github.io/presidio/](https://microsoft.github.io/presidio/) | 05 ⚡, Mini-Project |
| **Google Cloud Sensitive Data Protection (SDP)** | [https://cloud.google.com/sensitive-data-protection/docs/](https://cloud.google.com/sensitive-data-protection/docs/) | 05 ⚡, 07 ☁️ |
| **Google Cloud Model Armor** | [https://cloud.google.com/model-armor/docs/](https://cloud.google.com/model-armor/docs/) | 05 ⚡, 07 ☁️ |
| **BigQuery ML.UNDERSTAND_TEXT** | [https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-understand-text](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-understand-text) | 07 ☁️ |
| **BigQuery ML.TRANSLATE** | [https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-translate](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-translate) | 07 ☁️ |
| **BigQuery ML.PROCESS_DOCUMENT** | [https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-process-document](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-process-document) | 07 ☁️ |
| **Hugging Face Transformers** | [https://huggingface.co/docs/transformers/index](https://huggingface.co/docs/transformers/index) | 03, 04 ⚡, 06 |
| **Sentence-Transformers** | [https://www.sbert.net/](https://www.sbert.net/) | 04 ⚡, 06, Mini-Project |
