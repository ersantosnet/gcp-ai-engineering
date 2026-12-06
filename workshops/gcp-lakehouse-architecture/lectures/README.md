# Google Cloud Lakehouse Architecture — Lecture Hub

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Workshop README](../README.md) | [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architectures Hub](../architectures/README.md) | [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) | [Cheatsheets Hub](../cheatsheets/README.md) | [Slides Hub](../slides/README.md) | [Official References](../references/README.md)

This hub indexes ten textbook-depth chapters paired one-for-one with the ten curriculum modules of [`workshops/gcp-lakehouse-architecture/`](../README.md). Each chapter opens with an intuition-first mental model, connects operational sizing formulas to [`learning/00-math-for-ai/concept_index.md`](../../../learning/00-math-for-ai/concept_index.md), explains Google Cloud Lakehouse engine internals, walks through Break-It forensics, weighs Physical vs. Logical vs. Copy-on-Write vs. Hybrid trade-offs, provides review questions with worked answers, and links naturally to official documentation.

## Curriculum Reading Sequence

Read chapters `01`–`10` in sequence alongside each paired module, ADR, and foundational math notebook:

| Chapter | Lecture File | Module Directory (`4` Lessons Each) | Companion ADR | Foundational Math Bridge |
| :---: | :--- | :--- | :--- | :--- |
| **01** | [`01_lakehouse_foundations_and_storage_physics.md`](./01_lakehouse_foundations_and_storage_physics.md) | [`01_lakehouse_foundations_and_storage_physics`](../01_lakehouse_foundations_and_storage_physics/README.md) (`01.1`–`01.4`) | [ADR 01](../architectures/01_storage_formats_gcs_physics_and_dual_location_adr.md) | [Vectorized Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) |
| **02** | [`02_resource_hierarchy_iam_finops_and_zero_trust.md`](./02_resource_hierarchy_iam_finops_and_zero_trust.md) | [`02_resource_hierarchy_iam_finops_and_zero_trust`](../02_resource_hierarchy_iam_finops_and_zero_trust/README.md) (`02.1`–`02.4`) | [ADR 02](../architectures/02_hierarchy_agent_identity_vpc_sc_and_dr_adr.md) | [Numerics & Precision](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) |
| **03** | [`03_medallion_architecture_physical_logical_and_hybrid.md`](./03_medallion_architecture_physical_logical_and_hybrid.md) | [`03_medallion_architecture_physical_logical_and_hybrid`](../03_medallion_architecture_physical_logical_and_hybrid/README.md) (`03.1`–`03.4`) | [ADR 03](../architectures/03_four_way_medallion_clean_rooms_and_data_products_adr.md) | [Probability & Information](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) |
| **04** | [`04_knowledge_catalog_governance_quality_and_lineage.md`](./04_knowledge_catalog_governance_quality_and_lineage.md) | [`04_knowledge_catalog_governance_quality_and_lineage`](../04_knowledge_catalog_governance_quality_and_lineage/README.md) (`04.1`–`04.4`) | [ADR 04](../architectures/04_knowledge_catalog_openlineage_and_sdp_adr.md) | [Hashing & Sketches](../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) |
| **05** | [`05_multi_engine_processing_streaming_and_serving.md`](./05_multi_engine_processing_streaming_and_serving.md) | [`05_multi_engine_processing_streaming_and_serving`](../05_multi_engine_processing_streaming_and_serving/README.md) (`05.1`–`05.4`) | [ADR 05](../architectures/05_multi_engine_streaming_cdc_and_serving_adr.md) | [Distributed Aggregation](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) |
| **06** | [`06_orchestration_composer_pipelines_and_cicd.md`](./06_orchestration_composer_pipelines_and_cicd.md) | [`06_orchestration_composer_pipelines_and_cicd`](../06_orchestration_composer_pipelines_and_cicd/README.md) (`06.1`–`06.4`) | [ADR 06](../architectures/06_orchestration_eventarc_and_keyless_cicd_adr.md) | [Distributed Aggregation](../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) |
| **07** | [`07_borderless_cross_cloud_lakehouse_federation.md`](./07_borderless_cross_cloud_lakehouse_federation.md) | [`07_borderless_cross_cloud_lakehouse_federation`](../07_borderless_cross_cloud_lakehouse_federation/README.md) (`07.1`–`07.4`) | [ADR 07](../architectures/07_borderless_cross_cloud_federation_and_sap_bdc_adr.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) |
| **08** | [`08_lakehouse_migration_and_zero_downtime_cutover.md`](./08_lakehouse_migration_and_zero_downtime_cutover.md) | [`08_lakehouse_migration_and_zero_downtime_cutover`](../08_lakehouse_migration_and_zero_downtime_cutover/README.md) (`08.1`–`08.4`) | [ADR 08](../architectures/08_zero_downtime_cdc_migration_and_cutover_adr.md) | [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) |
| **09** | [`09_semantic_layer_conversational_bi_and_gemini_enterprise.md`](./09_semantic_layer_conversational_bi_and_gemini_enterprise.md) | [`09_semantic_layer_conversational_bi_and_gemini_enterprise`](../09_semantic_layer_conversational_bi_and_gemini_enterprise/README.md) (`09.1`–`09.4`) | [ADR 09](../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md) | [Linear Algebra for Embeddings](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) |
| **10** | [`10_lakehouse_mlops_agentops_aiops_and_capstone.md`](./10_lakehouse_mlops_agentops_aiops_and_capstone.md) | [`10_lakehouse_mlops_agentops_aiops_and_capstone`](../10_lakehouse_mlops_agentops_aiops_and_capstone/README.md) (`10.1`–`10.4`) | [ADR 10](../architectures/10_lakehouse_mlops_agentops_aiops_and_studio_adr.md) | [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) |

## Pedagogical Flow

```mermaid
flowchart LR
    L1["01 Foundations & Storage"] --> L2["02 Hierarchy, IAM & FinOps"]
    L2 --> L3["03 4-Way Medallion"]
    L3 --> L4["04 Knowledge Catalog & SDP"]
    L4 --> L5["05 Multi-Engine & Streaming"]
    L5 --> L6["06 Orchestration & CI/CD"]
    L6 --> L7["07 Borderless Federation"]
    L7 --> L8["08 Migration & CDC Cutover"]
    L8 --> L9["09 Semantics & Conversational BI"]
    L9 --> L10["10 MLOps, AgentOps & Capstone"]
```

## How to Study Each Chapter

1. Begin with [`00_setup_and_gcp_lakehouse_compass.ipynb`](../00_setup_and_gcp_lakehouse_compass.ipynb) and [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) to verify your `us-central1` writable spine and `US` public dataset probes.
2. Read the chapter's `Intuition First` model and run its short Python sizing expressions before executing the module's four lesson notebooks.
3. Cross-check production limits and trade-offs against the paired ADR in [`architectures/`](../architectures/README.md) and quick-reference sheets in [`cheatsheets/`](../cheatsheets/README.md).
4. Complete the `exercise.sql` and `exercise.py` tasks and check the worked solutions before moving to the next module.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
