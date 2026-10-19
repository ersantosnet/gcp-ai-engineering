# 🧩 Folder 10 challenges — NLP Foundations

> Every notebook ends with two 🧩 challenges. Each one asks you to implement an NLP algorithm or component
> from scratch, to prove mathematical correctness with exact numerical parity assertions, or to demonstrate
> a critical production failure mode (such as regex false-positive order destruction, uncalibrated overconfident
> routing, or unbounded cloud API billing scans).
> The folder closes with the 🎯 **Mini-Project: Production PII Sanitizer & Intent Cascading Gateway**,
> an end-to-end multi-stage pipeline combining hybrid PII redaction, deterministic reversible pseudonymization,
> and calibrated MiniLM confidence-threshold cascading to an LLM fallback.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 Mini-Project: Production PII Sanitizer & Intent Cascading Gateway](#-mini-project--production-pii-sanitizer--intent-cascading-gateway), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 | Count-Based N-Gram Language Model & Add-k Smoothing | Backoff & Unseen N-Gram Perplexity Collapse | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 5 s |
| 02 ⚡ | Okapi BM25 from Scratch & Parameter Sensitivity ($k_1, b$) | Lexical vs Dense Retrieval Failure Modes | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 5 s |
| 03 | Sequence Labeling, BIO Alignment & Seqeval Token F1 | Subword Continuation Loss Masking (`label=-100`) | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 5 s |
| 04 ⚡ | ModernBERT Classification & SetFit Few-Shot Adaptation | GLiNER Zero-Shot NER with Custom Entity Types | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 15 s |
| 05 ⚡ | From-Scratch IBAN Modulo-97 Checksum Validator | Deterministic Reversible Pseudonymization | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 5 s |
| 06 | Temperature Scaling Calibration & ECE | Rule-Augmented Adaptive Cascade with Keyword Bypass | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 10 s |
| 07 ☁️ | BigQuery ML.UNDERSTAND_TEXT Remote Model Optimization | Cloud SDP Batch De-Identification Job Spec | `07_solutions.py` | drafted |
| 🎯 | Mini-Project: Production PII Sanitizer & Intent Cascade | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 15 s |

```bash
cd learning
# Run any individual solution:
uv run --offline python 10-nlp-foundations/challenges/solutions/01_solutions.py
uv run --offline python 10-nlp-foundations/challenges/solutions/02_solutions.py
uv run --offline python 10-nlp-foundations/challenges/solutions/03_solutions.py
uv run --offline python 10-nlp-foundations/challenges/solutions/04_solutions.py
uv run --offline python 10-nlp-foundations/challenges/solutions/05_solutions.py
uv run --offline python 10-nlp-foundations/challenges/solutions/06_solutions.py
uv run --offline python 10-nlp-foundations/challenges/solutions/mini_project_reference.py

# Or verify all solutions at once:
for s in 10-nlp-foundations/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · N-Gram Language Models

[Open notebook](../01_ngram_language_models.ipynb) · [Reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Count-Based N-Gram Model & Add-k Smoothing
> Build a character- and word-level bigram/trigram language model from scratch.
> Implement maximum likelihood count tables, Add-$k$ Laplace smoothing ($k \in [0.01, 1.0]$),
> and evaluate cross-entropy perplexity on held-out text.

<details><summary>💡 Hints</summary>

- Probability with add-$k$ smoothing: $P(w_i \mid w_{i-1}) = \frac{C(w_{i-1}, w_i) + k}{\sum_w C(w_{i-1}, w) + k \cdot |V|}$.
- Perplexity is $\text{PPL} = \exp\left(-\frac{1}{N} \sum_{i=1}^N \log P(w_i \mid w_{i-1})\right)$.
- Unseen n-grams without smoothing produce $P = 0 \implies \text{PPL} \to \infty$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Add-$k$ smoothing stabilizes trigram perplexity on held-out Shakespeare text from $\infty$ down to $\sim 11.1$ ($k=0.1$).

</details>

### 🧩 Challenge 2 — Backoff & Unseen N-Gram Perplexity Collapse
> Demonstrate that un-smoothed MLE models collapse to infinite perplexity on unseen n-grams.
> Implement Jelinek-Mercer linear interpolation backoff across trigram, bigram, and unigram models,
> proving strictly finite perplexity on arbitrary held-out corpora.

<details><summary>💡 Hints</summary>

- Jelinek-Mercer interpolation: $P_{\text{interp}}(w_3 \mid w_1, w_2) = \lambda_3 P_{\text{MLE}}(w_3 \mid w_1, w_2) + \lambda_2 P_{\text{MLE}}(w_3 \mid w_2) + \lambda_1 P_{\text{MLE}}(w_3)$ where $\sum \lambda_i = 1.0$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Unsmoothed trigram perplexity evaluates to $\infty$ immediately upon encountering an unseen trigram.
- Linear interpolation maintains strictly finite perplexity ($\sim 11.0$) across all held-out sequences.

</details>

---

## 02 · TF-IDF and BM25 from Scratch ⚡

[Open notebook](../02_tfidf_and_bm25_from_scratch.ipynb) · [Reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — Okapi BM25 Parameter Sensitivity ($k_1, b$)
> Implement Okapi BM25 from scratch with term frequency saturation $k_1$ and document length normalization $b$.
> Prove numerically that setting $b=0$ causes long documents to unfairly dominate rankings, while $b=0.75$
> rewards concise, highly concentrated documents.

<details><summary>💡 Hints</summary>

- $\text{BM25}(D, Q) = \sum_{q \in Q} \text{IDF}(q) \cdot \frac{f(q, D) \cdot (k_1 + 1)}{f(q, D) + k_1 \cdot (1 - b + b \cdot \frac{|D|}{\text{avgdl}})}$.
- When $b=0$, length normalization is disabled ($\text{len\_norm} = 1.0$), allowing repetitive long documents to accumulate higher scores.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- With $b=0.0$, a repetitive 15-token document defeats a concise 3-token guide ($0.260 > 0.182$).
- With $b=0.75$, length penalization reverses the ranking, ensuring the concise guide wins ($0.260 > 0.214$).

</details>

### 🧩 Challenge 2 — Lexical vs Dense Retrieval Failure Modes
> Demonstrate a vocabulary mismatch query where BM25 fails (score = 0) because synonyms are used
> (e.g. "doctor visit pricing" vs "physician consultation fee"), and demonstrate an exact identifier query
> where BM25 achieves 100% precision.

<details><summary>💡 Hints</summary>

- Exact term matching yields score 0.0 when no overlapping tokens exist.
- Dense embeddings often suffer from semantic drift between close SKUs (e.g., `SKU-9402-A` vs `SKU-9402-B`), while BM25 pinpoints exact tokens at rank 1.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- BM25 returns score $0.000$ on synonym queries lacking literal token matches.
- BM25 accurately isolates `SKU-9402-B` at rank 1 with 100% precision.

</details>

---

## 03 · Sequence Labeling and NER

[Open notebook](../03_sequence_labeling_and_ner.ipynb) · [Reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — Token Classification & Subword Alignment
> Train a token classification head for Named Entity Recognition using BIO tags.
> Implement subword alignment masking: map the entity label to the first WordPiece/BPE token and set continuation
> tokens and special tokens to `label = -100` so PyTorch cross-entropy ignores them during gradient updates.

<details><summary>💡 Hints</summary>

- Use `tokenizer(words, is_split_into_words=True)` and inspect `tokenized_inputs.word_ids()`.
- Continuation subwords share `word_idx == previous_word_idx`; assign them `label = -100`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Subwords like `##dar` in `Sundar` receive `-100`, preventing loss skew from multi-token words.

</details>

### 🧩 Challenge 2 — Subword Continuation Loss Masking & Exact Span F1
> Verify that PyTorch `CrossEntropyLoss(ignore_index=-100)` ignores continuation positions.
> Implement exact entity span extraction from BIO tags and evaluate Span-level Precision, Recall, and F1.

<details><summary>💡 Hints</summary>

- Extract spans as `(entity_type, start_idx, end_idx)`.
- Compute $\text{Precision} = \frac{|S_{\text{gold}} \cap S_{\text{pred}}|}{|S_{\text{pred}}|}$, $\text{Recall} = \frac{|S_{\text{gold}} \cap S_{\text{pred}}|}{|S_{\text{gold}}|}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Masked logits with arbitrary erroneous values do not corrupt cross-entropy loss.
- Exact span evaluation accurately penalizes boundary truncation (achieving 80.0% F1 when a multi-word span is missed).

</details>

---

## 04 · Modern Encoders for Classification and Extraction ⚡

[Open notebook](../04_modern_encoders_for_classification_and_extraction.ipynb) · [Reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — SetFit Few-Shot Text Classification
> Fine-tune a MiniLM model on 12 labeled examples per class using contrastive Sentence Transformer
> fine-tuning (SetFit pattern). Compare accuracy against naive few-shot fitting on held-out boundary cases.

<details><summary>💡 Hints</summary>

- Generate balanced positive (same class) and negative (different class) sentence pairs.
- Train a residual projection head with Cosine Similarity Loss: $\mathcal{L} = (\cos(\mathbf{z}_1, \mathbf{z}_2) - y)^2$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- SetFit achieves 100% Macro-F1 on subtle boundary cases where naive 2-shot collapses to 50% Macro-F1.

</details>

### 🧩 Challenge 2 — GLiNER Zero-Shot Span Entity Extraction
> Implement zero-shot span extraction by matching candidate subword/word spans against arbitrary
> natural language entity descriptions in the shared embedding space. Extract custom entity types
> (`cloud_service`, `error_code`, `datacenter_region`) with greedy non-overlapping selection.

<details><summary>💡 Hints</summary>

- Candidate spans $s_{ij}$ are embedded and compared against embedded type descriptions via dot product / cosine similarity.
- Filter candidate spans above threshold ($> 0.40$) and resolve overlaps greedily by descending confidence.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Custom entities like `ERR_0x80070005` (error_code), `BigQuery` (cloud_service), and `Frankfurt` (datacenter_region) are extracted with high confidence (> 0.55).

</details>

## 05 · Hybrid PII Redaction Pipeline ⚡

[Open notebook](../05_hybrid_pii_redaction_pipeline.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — From-Scratch IBAN Modulo-97 Checksum Validator

> Implement International Bank Account Number (IBAN) validation using ISO 7064 Modulo 97-10.
> Re-arrange country code and check digits to the end, convert letters to numbers ($A=10 \dots Z=35$),
> and compute integer modulo 97 == 1. Verify on valid and corrupted European IBANs.

<details><summary>💡 Hints</summary>

- Remove all whitespace and verify length ($15 \le \text{len} \le 34$).
- Move the first 4 characters to the end: `clean[4:] + clean[:4]`.
- Convert letters: `ord(c) - 55`.
- Calculate `int(digit_str) % 97 == 1`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Valid UK, German, and French IBANs pass modulo-97 with remainder 1.
- Altered check digits and account numbers fail immediately, preventing false-positive redaction of invoice IDs.

</details>

### 🧩 Challenge 2 — Deterministic Reversible Pseudonymization & De-Anonymization

> Implement reversible entity pseudonymization where identical entity texts receive consistent
> unique identifiers (`<PERSON_1>`, `<PERSON_2>`) across the entire document. Verify that a mocked LLM
> response referring to `<PERSON_1>` can be accurately de-anonymized back to the original entity text.

<details><summary>💡 Hints</summary>

- Maintain a bidict / mapping table: `(entity_type, text.lower()) -> token`.
- Replace tokens in generated LLM responses by string substitution or regex lookup.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Consistent placeholder assignment preserves cross-sentence coreference across multi-turn agent conversations.
- De-anonymization accurately restores original names in final user-facing responses.

</details>

---

## 06 · Encoders vs LLMs for AI Engineers

[Open notebook](../06_encoders_vs_llms_for_ai_engineers.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Temperature Scaling Calibration & Expected Calibration Error (ECE)

> Implement post-hoc temperature scaling on validation logits using L-BFGS to minimize
> Negative Log Likelihood. Implement an ECE (Expected Calibration Error) calculator with 10 bins.
> Verify that temperature scaling strictly reduces ECE without altering model classification accuracy.

<details><summary>💡 Hints</summary>

- Expected Calibration Error: $\text{ECE} = \sum_{m=1}^M \frac{|B_m|}{N} |\text{acc}(B_m) - \text{conf}(B_m)|$.
- Temperature scaling divides logits by a scalar $T > 0$: $\sigma(z / T)$. Since $T$ is monotonic, $\operatorname{argmax}$ is unchanged.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Temperature scaling reduces ECE from $0.3303$ to $0.2518$ (a 24% calibration improvement) while preserving 100% of classification accuracy.

</details>

### 🧩 Challenge 2 — Rule-Augmented Adaptive Cascade with Critical Keyword Bypass

> Build a hybrid router where incoming queries containing high-risk keywords (`"lawsuit"`, `"subpoena"`,
> `"emergency"`, `"fraud"`) immediately bypass the student encoder and route to the LLM teacher,
> regardless of confidence score. Verify that 100% of high-risk queries are escalated while
> routine high-confidence queries remain on the fast, cheap encoder path.

<details><summary>💡 Hints</summary>

- Evaluate regex / keyword trigger list before invoking encoder forward pass.
- Route = `LLM_DIRECT_BYPASS` if trigger matches, else evaluate $p_{\text{max}} \ge \tau$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- 100% of legal/emergency queries escalate safely to the LLM, while routine queries achieve $<4$ ms latency and 75%+ cost savings.

</details>

---

## 07 · Scale on Google Cloud: NLP Services ☁️

[Open notebook](../07_scale_on_gcp_nlp_services.ipynb)

### 🧩 Challenge 1 — BigQuery ML.UNDERSTAND_TEXT Remote Model Optimization
> Draft an enterprise SQL transformation pipeline using BigQuery `ML.UNDERSTAND_TEXT` that extracts
> entities and document sentiment over partitioned review tables, enforcing `maximum_bytes_billed = 1_000_000_000`
> and resource attribution labels `{"learning-folder": "10"}`.

### 🧩 Challenge 2 — Cloud Sensitive Data Protection (SDP) Inspection Spec
> Draft a Google Cloud SDP (`google.cloud.dlp_v2`) de-identification job specification that masks
> credit card numbers with `*` and replaces person names with typed infoType tags `<PERSON_NAME>`.

---

## 🎯 Mini-Project — Production PII Sanitizer & Intent Cascading Gateway

> **Brief:** Ingest raw customer support interactions containing sensitive PII and non-PII lookalike identifiers.
> Build a production-grade multi-stage NLP gateway combining:
> 1. Presidio-style hybrid PII detection (regex + Luhn mod-10 + gazetteer + contextual trigger boosting).
> 2. Deterministic reversible pseudonymization (`<PERSON_1>`, `<CREDIT_CARD_1>`).
> 3. Zero PII leakage verification into audit trace telemetry.
> 4. Fast MiniLM intent classification with confidence-threshold cascading to an LLM fallback ($\tau = 0.85$).
> 5. De-anonymization of generated model responses before returning to the end user.
> 6. Cost and latency benchmarking saving diagnostic visualizations to `.cache/artifacts/10/mini_project_pii_cascade.png`.

[Reference implementation](solutions/mini_project_reference.py)

### Grading Rubric (100 Points Total)

| Criterion | Points | What we look for |
| :--- | :---: | :--- |
| **1. Hybrid PII Detection & Checksum Validation** | 20 | Luhn algorithm accurately validates credit cards and rejects 16-digit order IDs; SSN validator enforces SSA area ranges; contextual triggers boost person name confidence. |
| **2. Deterministic Reversible Pseudonymization** | 20 | Identical entity text maps consistently to the same placeholder token; model response de-anonymization restores original text. |
| **3. Privacy & Telemetry Guardrails** | 20 | Intercepts prompts via `before_model_callback`; strictly proves zero raw PII strings appear in logged telemetry traces. |
| **4. Confidence-Threshold Cascade Architecture** | 20 | Local MiniLM student encoder handles high-confidence queries in $<5$ ms; low-confidence queries escalate to LLM fallback; achieves $\ge 70\%$ cost savings. |
| **5. Verification, Artifacts & Code Quality** | 20 | Standalone execution exiting 0, `matplotlib.use("Agg")`, diagnostic plot artifact written to `.cache/artifacts/10/mini_project_pii_cascade.png`. |
