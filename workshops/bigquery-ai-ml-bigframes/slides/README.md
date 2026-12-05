# Marp Presentation Slide Decks (`bigquery-ai-ml-bigframes`)

Three presenter-ready **Marp** slide decks (12 slides each) accompanying the **BigQuery AI, Machine Learning, Unstructured Data & BigFrames Mastery Workshop** across all nine multi-industry modules, the interactive `BigQuery AI Showcase Studio` (`127.0.0.1:8091`), and the ADK 2.x enterprise capstone.

- **Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [References](../references/README.md)

## Slide Deck Index

| # | Deck File | Modules Covered | Primary Industry Verticals | Companion Cheatsheets |
| :---: | :--- | :---: | :--- | :--- |
| **01** | [`01_genai_sql_multimodal_and_rag_deck.md`](./01_genai_sql_multimodal_and_rag_deck.md) | Modules `00`–`03` (`01.1`–`03.5`) | Retail & E-Commerce · Insurance & Media · Capital Markets | [Cheatsheet 01](../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Cheatsheet 02](../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Cheatsheet 03](../cheatsheets/03_vector_ai_index_search_and_rank_matrix.md) |
| **02** | [`02_bqml_tabfm_timesfm3_and_bigframes_deck.md`](./02_bqml_tabfm_timesfm3_and_bigframes_deck.md) | Modules `04`–`06` (`04.1`–`06.4`) | FinTech, Healthcare & Media · Supply Chain & Energy IoT · Telecom & Mobility | [Cheatsheet 04](../cheatsheets/04_bqml_tabfm_and_timesfm3_decision_guide.md) · [Cheatsheet 05](../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md) |
| **03** | [`03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md`](./03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md) | Modules `07`–`09` (`07.1`–`09.3`) + `studio/` | Logistics & Fraud Graphs · Regulated Banking · Cross-Industry Capstone | [Cheatsheet 06](../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [Cheatsheet 07](../cheatsheets/07_managed_mcp_agent_skills_and_safety_gates.md) |

## Rendering HTML or PDF Slides with Marp CLI

Preview decks directly inside VS Code with the Marp extension, or export standalone HTML / PDF handouts outside the repository before classroom delivery:

```bash
# Export Deck 01 (Modules 00-03) to HTML
npx @marp-team/marp-cli@latest workshops/bigquery-ai-ml-bigframes/slides/01_genai_sql_multimodal_and_rag_deck.md -o /tmp/bq_ai_deck01.html

# Export Deck 02 (Modules 04-06) to HTML
npx @marp-team/marp-cli@latest workshops/bigquery-ai-ml-bigframes/slides/02_bqml_tabfm_timesfm3_and_bigframes_deck.md -o /tmp/bq_ai_deck02.html

# Export Deck 03 (Modules 07-09 + Studio + Capstone) to PDF
npx @marp-team/marp-cli@latest workshops/bigquery-ai-ml-bigframes/slides/03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md -o /tmp/bq_ai_deck03.pdf
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
