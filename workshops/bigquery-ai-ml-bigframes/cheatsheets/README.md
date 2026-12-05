# BigQuery AI, ML, Unstructured Data & BigFrames — Reference Cheatsheets

Production quick-reference sheets for the **BigQuery AI, Machine Learning, Unstructured Data & BigFrames Mastery Workshop** ([`../README.md`](../README.md) | [`../INSTRUCTOR_GUIDE.md`](../INSTRUCTOR_GUIDE.md)). Every SQL signature, Python import path, and operational limit reflects empirically verified BigQuery (`US`), `bigframes==2.54.0`, `google-adk==2.15.0`, Cloud DLP v2, Regional Model Armor, and Managed MCP behavior.

## Cheatsheet Index

| # | Cheatsheet File | Primary Engineering Focus | Target Modules |
| :---: | :--- | :--- | :---: |
| **01** | [`01_genai_sql_and_pipe_syntax_matrix.md`](./01_genai_sql_and_pipe_syntax_matrix.md) | Managed GenAI SQL (`AI.GENERATE*`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`, `AI.COUNT_TOKENS`, `AI.TRANSLATE`), single-`STRUCT` rules, default vs. Cloud resource connections, model routing, and GoogleSQL pipe syntax (`\|>`) | Module `01` |
| **02** | [`02_unstructured_objectref_and_docai_reference.md`](./02_unstructured_objectref_and_docai_reference.md) | Object Tables vs. `ObjectRef` columns, `OBJ.*` functions, `AI.PARSE_DOCUMENT` (`layout-v1` vs. `raw-docai`), `AI.CHUNK_DOCUMENT`, Document AI / Cloud AI remote models, persistent `LANGUAGE python` UDFs, and Cloud Run Remote Functions | Module `02` |
| **03** | [`03_vector_ai_index_search_and_rank_matrix.md`](./03_vector_ai_index_search_and_rank_matrix.md) | Text & multimodal embeddings (`gemini-embedding-2`, `text-embedding-005`, `multimodalembedding@001`), autonomous embeddings, `CREATE AI INDEX` vs. `CREATE VECTOR INDEX` (`IVF` / `TREE_AH`), lexical `SEARCH` / `TEXT_ANALYZE`, `VECTOR_SEARCH`, `AI.SEARCH`, and two-stage `AI.RANK` | Module `03` |
| **04** | [`04_bqml_tabfm_and_timesfm3_decision_guide.md`](./04_bqml_tabfm_and_timesfm3_decision_guide.md) | Classical BQML `CREATE MODEL` + `TRANSFORM(...)`, tree ensembles/DNN/HPT, zero-shot `TabFM 1.1` (`AI.PREDICT` caps), XAI (`ML.EXPLAIN_PREDICT`, `AI.KEY_DRIVERS`, `CONTRIBUTION_ANALYSIS`, `AI.CAUSAL_EFFECT`), `TimesFM 2.5`/`3.0`, `ARIMA_PLUS_XREG`, and `ML.DETECT_CHANGE_POINTS` | Modules `04`, `05` |
| **05** | [`05_bigframes_bbq_and_blob_accessor_reference.md`](./05_bigframes_bbq_and_blob_accessor_reference.md) | `bigframes==2.54.0` session options (`from bigframes import BigQueryOptions`), `ordering_mode="partial"`, `bbq.obj`, `bbq.ai`, `bigframes.ml.llm`, `@bpd.remote_function`, `to_gbq()` persistence, dbt integration, and `BlobAccessor` migration notes | Module `06` |
| **06** | [`06_finops_quotas_iam_and_vpc_sc_checklist.md`](./06_finops_quotas_iam_and_vpc_sc_checklist.md) | On-demand scan pricing (`$6.25/TiB`, `10 MiB` table floor, `50 MiB` workshop floor), `AI.COUNT_TOKENS` budgeting, `MINIMIZE_COST` distillation, Document AI per-page pricing, IAM least privilege, Org-Policy Terraform guardrails, VPC-SC, and ledger teardown | Modules `01`–`09` |
| **07** | [`07_managed_mcp_agent_skills_and_safety_gates.md`](./07_managed_mcp_agent_skills_and_safety_gates.md) | Mandatory **Cloud DLP v2 BEFORE Regional Model Armor** pipeline, Public Managed BigQuery / Migration / Data Transfer MCP servers, BigQuery Agent Skills, `BigQueryAgentAnalyticsPlugin`, ADK 2.x graph `Workflow`, and Showcase Studio (`127.0.0.1:8091`) | Modules `08`, `09` |

## Cross-Hub Navigation

- [Workshop Overview & Curriculum (`../README.md`)](../README.md)
- [Instructor Delivery Guide (`../INSTRUCTOR_GUIDE.md`)](../INSTRUCTOR_GUIDE.md)
- [Setup & BigQuery AI Compass Notebook (`../00_setup_and_bigquery_ai_compass.ipynb`)](../00_setup_and_bigquery_ai_compass.ipynb)
- [Master Official Documentation Reference Hub (`../references/README.md`)](../references/README.md)
- [Theoretical Lectures Hub (`../lectures/README.md`)](../lectures/README.md)
- [Architecture Decision Records (`../architectures/README.md`)](../architectures/README.md)
- [Marp Presentation Decks (`../slides/README.md`)](../slides/README.md)
- [Infrastructure & Terraform Runbook (`../infra/README.md`)](../infra/README.md)
- [BigQuery AI Showcase Studio (`../studio/README.md`)](../studio/README.md)

## Official Google Cloud Portals

- [BigQuery AI Overview](https://docs.cloud.google.com/bigquery/docs/ai-introduction)
- [Generative AI in BigQuery](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview)
- [BigQuery ML Introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction)
- [BigQuery DataFrames (`bigframes`) Introduction](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction)
- [BigQuery MCP Server Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
