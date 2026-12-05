# Module 02 — Unstructured Data, Multimodal Tables & Document Intelligence

**Industry Vertical:** Insurance Claims, Financial Filings & Media (`gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/`, `gs://cloud-samples-data/documentai/SampleDocuments/`, `bq_ai_workshop.insurance_claims_objects`, `gs://${GCS_BUCKET}/multimodal_samples/{pdfs,images,audio}/`)
**Runtime Contract:** Google Cloud BigQuery (`US`), GCS with UBLA & enforced PAP, GA `AI.PARSE_DOCUMENT` & `AI.CHUNK_DOCUMENT`, Multimodal Gemini (`gemini-3.8-flash`), Cloud AI Remote Models, Persistent BigQuery Python UDFs (`LANGUAGE python`)
**Companion Hubs:** [Workshop README](../README.md) · [Lecture 02](../lectures/02_unstructured_multimodal_and_document_intelligence.md) · [ADR 02](../architectures/02_unstructured_objectref_and_docai_adr.md) · [Cheatsheet 02](../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Slides Deck 01](../slides/01_genai_sql_multimodal_and_rag_deck.md) · [References](../references/README.md)

## Overview

Module `02` unifies unstructured Cloud Storage blobs—insurance claim PDFs, SEC 10-K filings, bumper damage PNGs, product photos, and call-center WAV recordings—directly with structured BigQuery tables. You build zero-copy `ObjectRef` multimodal tables, operate GA layout-aware document parsing and chunking (`AI.PARSE_DOCUMENT` -> `AI.CHUNK_DOCUMENT`) under a strict parse-once/chunk-many budget, run multimodal Gemini reasoning and native SQL image tensor transforms, and extend BigQuery with Cloud AI service remote models, persistent dataset-scoped Python UDFs, and Cloud Run remote functions.

```mermaid
flowchart LR
    L1["02.1 Object Tables and ObjectRef Multimodal Tables"] --> L2["02.2 Document Intelligence Parse and Chunk"]
    L2 --> L3["02.3 Multimodal Gemini and Image SQL Transforms"]
    L3 --> L4["02.4 Cloud AI Services, Python UDFs and Remote Functions"]
```

## Lesson Progression

| Lesson | Focus & Key BigQuery SQL Primitives | Primary Data Sources |
| :--- | :--- | :--- |
| **[02.1 — Object Tables & `ObjectRef` Multimodal Tables](./02.1_object_tables_and_objectref_multimodal_tables/README.md)** | BigLake Object Tables (`CMETA`), standard `ObjectRef` & `ARRAY<ObjectRef>` tables, `OBJ.MAKE_REF`, `OBJ.FETCH_METADATA`, `OBJ.GET_ACCESS_URL`, `OBJ.GET_READ_URL` (`45`-min expiry), `OBJ.LIST`, VPC-SC direct vs. delegated access, zero `AS ref` shadowing | `cymbal-pets/images/`, `insurance_claims_metadata`, `insurance_claims_objects` |
| **[02.2 — Document Intelligence: Parse & Chunk](./02.2_document_intelligence_parse_and_chunk/README.md)** | GA `AI.PARSE_DOCUMENT` (`layout-v1` vs. `raw-docai`), GA `AI.CHUNK_DOCUMENT`, `bq-created-layout-parser`, `roles/documentai.editor` -> `viewer`, `130`-page max, `europe-west2`/`europe-west6` exclusion, `ML.PROCESS_DOCUMENT` | `insurance_claim_auto_001.pdf`, `sec_10k_acme_q4.pdf`, `lending_bankstatement.pdf` |
| **[02.3 — Multimodal Gemini & Image SQL Transforms](./02.3_multimodal_gemini_and_image_sql_transforms/README.md)** | Multimodal `AI.GENERATE` / `AI.CLASSIFY` / `AI.IF` over PDFs, PNGs, and WAVs via `OBJ.GET_ACCESS_URL`, plus `ML.DECODE_IMAGE`, `ML.RESIZE_IMAGE`, `ML.CONVERT_COLOR_SPACE`, `ML.CONVERT_IMAGE_TYPE`, `ML.ANNOTATE_IMAGE` | `cymbal-pets/images/`, `insurance_bumper_damage.png`, `claims_call_center_001.wav` |
| **[02.4 — Cloud AI Services, Persistent Python UDFs & Remote Functions](./02.4_cloud_ai_services_python_udfs_and_remote_fns/README.md)** | Remote models (`CLOUD_AI_TRANSLATE_V3` -> `ML.TRANSLATE`, `CLOUD_AI_SPEECH_TO_TEXT_V2` -> `ML.TRANSCRIBE`, `CLOUD_AI_NATURAL_LANGUAGE_V1` -> `ML.UNDERSTAND_TEXT`), persistent dataset-scoped `LANGUAGE python` UDFs (never `TEMP`), Cloud Run `REMOTE FUNCTION`s | `retail_multilingual_reviews`, `insurance_claims_objects`, `claims_call_center_001.wav` |

## Execution Quickstart

```bash
# Offline rendered SQL + guardrail inspection (zero GCP credentials required)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.1_object_tables_and_objectref_multimodal_tables/demo.py \
  --print-plan

# Free live BigQuery dry-run byte estimation ($0 billed)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.1_object_tables_and_objectref_multimodal_tables/demo.py \
  --sql-dry-run

# Guarded live BigQuery execution (maximum_bytes_billed >= 50 MiB)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.1_object_tables_and_objectref_multimodal_tables/demo.py
```

## Foundational Math & Engineering Bridges

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md)
- [NLP Foundations](../../../learning/10-nlp-foundations/README.md)
- [Parsing & Chunking for RAG](../../../learning/13-retrieval-augmented-generation/02_parsing_and_chunking.ipynb)
- [Multimodal AI (Images, Documents & Audio)](../../../learning/20-multimodal-ai/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
