# Folder 19 Challenges: Dataset Engineering and Synthetic Data

This directory contains practical coding challenges extending the data quality filters, deduplication algorithms,
benchmark decontamination scanners, preference studio debiasers, and synthetic data engines developed across Folder 19.
Reference solutions for all challenges and the mini-project are located in [`solutions/`](solutions/).

---

## Notebook 01: Data Quality vs Quantity

- 🧩 **Challenge 1 (Automated Curation Pipeline Auditor & Drift Detector):**
  Implement an automated statistical auditor that inspects an arbitrary stream of crawled documents, computes stage-by-stage rejection rates across all FineWeb heuristics (terminal punctuation $\le 12\%$, duplicated line characters $\ge 10\%$, short line fraction $\ge 67\%$, abnormal token-to-character ratio), and flags distribution drift if any rejection category deviates by $> 25\%$ relative to an empirical baseline.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

- 🧩 **Challenge 2 (Incremental LSH Shingle Streamer):**
  Build a memory-bounded streaming MinHash LSH deduplicator that processes documents as an iterator/generator, maintains a bounded sliding-window hash bucket index ($b=14, r=8$), and enforces Jaccard thresholding without retaining all signatures in memory.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

---

## Notebook 02: LLM as Annotator and Classifier Distillation

- 🧩 **Challenge 1 (Active Learning Uncertainty Sampler for LLM Annotation):**
  Implement an active-learning query strategy using margin-sampling and Shannon entropy on distilled classifier outputs to identify borderline documents closest to the educational decision boundary ($\hat{p} \approx 0.50$) for targeted, cost-effective LLM re-annotation.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

- 🧩 **Challenge 2 (Multi-Task Ordinal Distillation Head):**
  Build a PyTorch multi-task classification head on top of frozen sentence embeddings (`all-MiniLM-L6-v2`) that concurrently predicts the 5 independent binary rubric criteria ($C_1 \dots C_5$) alongside the total continuous educational score with combined BCE and MSE loss.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

---

## Notebook 03: Synthetic Data Generation and Diversity

- 🧩 **Challenge 1 (Deterministic Multi-Turn Dialogue Synthesizer with Tool Invocations):**
  Implement an automated synthesizer that constructs realistic multi-turn agent conversations with structured tool call invocations, and verifies that every tool invocation strictly conforms to a specified JSON schema before accepting it into a fine-tuning dataset.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

- 🧩 **Challenge 2 (Maximal Marginal Relevance Diversity Re-Ranker):**
  Implement an offline Maximal Marginal Relevance (MMR) diversity algorithm that balances domain query relevance with pairwise embedding dissimilarity across candidate synthetic instructions, producing an optimal diversity subset.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

---

## Notebook 04: Deduplication, Decontamination, and Splits

- 🧩 **Challenge 1 (Banded MinHash LSH Index):**
  Implement an incremental MinHash LSH index using band partitioning ($b$ bands of $r$ rows) to query near-duplicate candidates in $O(1)$ time rather than pairwise $O(N^2)$ comparisons.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

- 🧩 **Challenge 2 (Bidirectional Benchmark Decontamination Scanner):**
  Build a dual-target decontamination scanner that evaluates training documents for lexical and semantic overlap against both benchmark questions and reference answers with weighted composite scoring.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

---

## Notebook 05: Preference and Evaluation Datasets

- 🧩 **Challenge 1 (Joint Multi-Attribute Debiasing Filter):**
  Implement a debiasing filter that balances both token length distributions and Markdown formatting rates (bulleted lists, bold headers) between winning (`chosen`) and losing (`rejected`) candidate sets.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

- 🧩 **Challenge 2 (Automated PII Scanner for Dataset Cards):**
  Build an automated PII detector scanning preference pairs for credit card numbers (with Luhn checksum validation), emails, and API keys prior to dataset card publication.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

---

## Capstone Mini-Project: Enterprise Dataset Quality & Alignment Studio

Build an end-to-end dataset curation and alignment engine combining:
1. Exact SHA-256 and MinHash near-duplicate clustering.
2. 13-gram benchmark decontamination against held-out evaluation sets.
3. Group-aware splitting (`GroupShuffleSplit`) by parent document ID.
4. Preference pair curation with rubric margin filtering ($\Delta r \ge 2.0$).
5. Length-matched propensity debiasing and automated Dataset Card generation.

*Reference Implementation:* [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)
