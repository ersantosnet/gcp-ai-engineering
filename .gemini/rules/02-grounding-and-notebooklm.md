---
description: Mandatory 3-Tier Grounding Hierarchy (NotebookLM first -> Official Docs/Web Search -> Pre-Training Memory), source attribution requirements, and NotebookLM skill integration.
trigger: always_on
---

# 02 — Grounding Hierarchy & NotebookLM Protocol

All technical design, curriculum authoring, code generation, and documentation in `gcp-ai-engineering` must follow the **3-Tier Grounding Hierarchy** to prevent hallucinated APIs or stale syntax.

## 1. The 3-Tier Grounding Hierarchy

Whenever researching APIs, designing plans, or generating code, consult sources in this strict order of precedence:

1. **Tier 1 (Primary Authority) — User's NotebookLM Knowledge Base:**
   - Always use the **`notebooklm` skill** ([`/usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md`](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md)) to list and query relevant NotebookLM notebooks (`notebooklm list`, `notebooklm ask -n <notebook_id> "..."`).
   - Whenever the user provides a documentation URL (e.g., `https://docs.cloud.google.com/bigquery/docs/`) to extract URLs for building a new NotebookLM, use the **`wget-url-extractor` workspace skill** ([`.gemini/skills/wget-url-extractor/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/SKILL.md)) to spider and generate a structured `.json` URL manifest.
2. **Tier 2 (Secondary Fallback) — Official Documentation & Web Search:**
   - When a topic is not covered by an existing NotebookLM notebook (or to verify exact URL paths and latest library releases), use `search_web` and `read_url_content` against official documentation (e.g., `docs.cloud.google.com`, `scikit-learn.org`, `google.github.io/adk-docs/`).
3. **Tier 3 (Tertiary Fallback) — Pre-Training Memory:**
   - Use internal model pre-training knowledge only for general software engineering patterns, glue logic, or after verifying against Tier 1 and Tier 2.

## 2. Mandatory Source Attribution & Fallback Disclosure

- **Every Plan Must Disclose Grounding Tiers:**
  - Include a `## Source Attribution & Grounding Status` callout at the top of every plan explicitly stating which sections are grounded in **Tier 1 (NotebookLM)**, **Tier 2 (Official Docs / Web Search)**, and **Tier 3 (Pre-Training Memory)**.
- **Prominent Warning When NotebookLM Is Unavailable:**
  - If `notebooklm` CLI calls fail (for example, due to an expired Chrome session cookie or missing login), you **MUST** display a prominent warning banner at the top of your response and plan:
    ```markdown
    > [!WARNING]
    > **NotebookLM Grounding Unavailable:** Could not authenticate with NotebookLM (`notebooklm auth` / Chrome session expired). Falling back to Tier 2 (Official Documentation / Web Search) and Tier 3 (Pre-Training Memory). Run `notebooklm login` or refresh your Chrome session to restore Tier 1 grounding.
    ```

## 3. Active Scikit-Learn 1.9 NotebookLM Registry

For all Machine Learning tasks in [`workshops/machine-learning/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/workshops/machine-learning/), query these 5 partitioned NotebookLM notebooks:

| Partition | Notebook Title | Notebook ID | Primary Coverage |
| :--- | :--- | :--- | :--- |
| **P1** | `Scikit-Learn 1.9 — P1: Core & User Guides` | `d0fc2eb6-b02f-4e6f-a60d-3a60e2a89811` | `Pipeline`, `ColumnTransformer`, `set_output(transform="pandas")`, `TunedThresholdClassifierCV`, cross-validation, metadata routing |
| **P2** | `Scikit-Learn 1.9 — P2: Supervised Learning` | `c8505f06-e794-4ef6-88f2-4a2b308e5917` | Linear models, SVM, Decision Trees, Random Forests, `HistGradientBoostingClassifier` / `Regressor`, `CalibratedClassifierCV` |
| **P3** | `Scikit-Learn 1.9 — P3: Unsupervised & Decomposition` | `07a14f66-e745-4191-a217-1d7a9bc82bc9` | `KMeans`, `DBSCAN`, `HDBSCAN`, `GaussianMixture`, `PCA`, `TSNE`, `IsolationForest`, `LocalOutlierFactor` |
| **P4** | `Scikit-Learn 1.9 — P4: Preprocessing, Metrics & Inspection` | `8a885c48-2ff0-4c9a-9025-8356b43d69d8` | Scalers, `TargetEncoder`, `OneHotEncoder`, `SimpleImputer`, `IterativeImputer`, `permutation_importance`, `PartialDependenceDisplay`, `PredictionErrorDisplay` |
| **P5** | `Scikit-Learn 1.9 — P5: Releases, Dev & Examples` | `bf5fc5a8-6348-41b3-b2b2-a65445721156` | Release highlights (1.4–1.9), API deprecations, `free-threaded` CPython 3.13+ support, array API (`xp`) support |
