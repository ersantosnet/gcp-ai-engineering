# Math Concept Index

> **Navigation:** [Folder 00 (`00 · Math for AI`)](README.md) · [Learning Track (`learning/`)](../README.md) · [Apache Spark ML Workshop](../../workshops/apache-spark-ml/README.md) · [BigQuery AI, ML & BigFrames Workshop](../../workshops/bigquery-ai-ml-bigframes/README.md) · [Google Cloud Lakehouse Architecture Workshop](../../workshops/gcp-lakehouse-architecture/README.md) · [Knowledge Catalog & Conversational AI Workshop](../../workshops/knowledge-catalog-conversational-ai/README.md) · [Open Knowledge Format (OKF v0.3) Workshop](../../workshops/open-knowledge-format/README.md)

Every mathematical and systems sizing rule in the [Apache Spark ML Workshop](../../workshops/apache-spark-ml/README.md), the [BigQuery AI, ML & BigFrames Workshop](../../workshops/bigquery-ai-ml-bigframes/README.md), and the [Google Cloud Lakehouse Architecture Workshop](../../workshops/gcp-lakehouse-architecture/README.md) maps to a runnable primer or self-contained note here. Use the master table below to jump from any Spark, BigQuery AI, or Lakehouse estimator, knob, or execution pattern to its first-principles intuition and NumPy code. You can also jump back from any math primer to see how that primitive behaves across multi-partition lakehouse and warehouse tables.

## Status Legend

Each concept row carries one of four coverage markers:

- ✅ Explained in Folder `00-math-for-ai` (notebook `01`–`07` or a [Going Deeper Notes](#going-deeper-notes) section below)
- 🔗 Explained in another `learning/` folder (`01`–`20`)
- 🆕 Covered in new Folder `00` notebooks [`08_hashing_and_similarity_sketches.ipynb`](08_hashing_and_similarity_sketches.ipynb) or [`09_distributed_aggregation_and_parallelism.ipynb`](09_distributed_aggregation_and_parallelism.ipynb)
- 📝 Workshop-only intuition for domain or engine rules that need no standalone derivation notebook

## Concept Families

Every entry in the [Master Concept Table](#master-concept-table) belongs to one of ten mathematical and distributed systems families.

### Vectors and Similarity

Vector layout and unit-sphere geometry determine memory footprint and similarity search cost before any model trains.

### Hashing and Sketches

Randomized hashing maps unbounded vocabularies into fixed-width vectors and turns quadratic deduplication into linear bucket scans.

### Distributed Aggregation

Associative partition summaries scale without shuffles, whereas non-mergeable operations or skewed keys require adaptive splitting and salting.

### Numerics and Systems

Hardware memory layouts, precision formats, and fixed-cost amortization govern GPU VRAM limits and cluster bills.

### Probability and Information

Log-odds, impurity, and distribution divergence measure uncertainty during tree splitting, latent topic modeling, and production drift monitoring.

### Statistics and Tests

Hypothesis tests, multiple-testing corrections, shrinkage, and split discipline separate real signal from high-cardinality memorization.

### Linear Algebra and Factorization

Low-rank decompositions and regularized linear systems compress correlated features, uncover latent user-item taste, and cluster affinity graphs.

### Optimization

First- and second-order solvers fit linear, boosted, survival, and calibrated probability models across distributed partitions.

### Ranking and Retrieval

Rank-based metrics, reciprocal fusion, and association lift score top-$K$ recommendation lists and hybrid lexical-plus-vector search.

### Streaming and Layout

Stateful event-time horizons, physical file curves, semi-structured binary trees, and graph barriers bound latency and cost in production pipelines.

## Master Concept Table

All 48 concepts across the ten families above map bidirectionally between runnable Folder `00`–`20` primers and the 25 Spark ML lessons (`01.1`–`07.4`), seven lectures, and three slide decks.

| Concept | One-line intuition | Learn it in | Used in Spark ML | Status |
| :--- | :--- | :--- | :--- | :---: |
| Sparse vs. dense vectors (`Vector.compressed`) | Sparse `VectorUDT` (`12·nnz + 28` bytes) beats dense (`8·d + 12` bytes) whenever fewer than about two-thirds of entries are non-zero | [00/01](01_vectors_matrices_and_shapes.ipynb), [00/08](08_hashing_and_similarity_sketches.ipynb), [08/01](../08-embeddings/01_from_one_hot_to_dense_vectors.ipynb) | [01.2](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.2_catalyst_tungsten_and_distributed_linalg/README.md), [Lecture 01](../../workshops/apache-spark-ml/lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | ✅ |
| Cosine similarity and L2-normalized vectors | Scaling vectors to unit L2 length turns cosine similarity into a dot product and makes Euclidean rank order identical | [00/01](01_vectors_matrices_and_shapes.ipynb), [00/05](05_linear_algebra_for_embeddings.ipynb), [08/01](../08-embeddings/01_from_one_hot_to_dense_vectors.ipynb) | [06.2](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml/README.md), [Lecture 06](../../workshops/apache-spark-ml/lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md), [Slides 03](../../workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | ✅ |
| Random projections (`BucketedRandomProjectionLSH`) | Projecting vectors onto random unit lines buckets nearby Euclidean points together without comparing all $\binom{N}{2}$ pairs | [00/08](08_hashing_and_similarity_sketches.ipynb), [00/05](05_linear_algebra_for_embeddings.ipynb), [03/03](../03-unsupervised-learning/03_dimensionality_reduction_pca_tsne_umap.ipynb), [08/05](../08-embeddings/05_vector_indexes_and_ann.ipynb) | [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md), [Lecture 02](../../workshops/apache-spark-ml/lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md), [Slides 03](../../workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | 🆕 |
| Signed and unsigned feature hashing (`FeatureHasher`) | Spark maps tokens to buckets with unsigned `MurmurHash3` (`seed=42`), whereas a $\pm 1$ sign hash cancels collision bias on average | [00/08](08_hashing_and_similarity_sketches.ipynb) | [02.3](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/README.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | 🆕 |
| Hash collisions vs. `numFeatures` (power-of-two advice) | Distinct feature count relative to `numFeatures` sets collision rates, while `MurmurHash3` shows no measurable non-power-of-two bucket skew | [00/08](08_hashing_and_similarity_sketches.ipynb) | [02.3](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/README.md), [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md) | 🆕 |
| Jaccard similarity and MinHash (`MinHashLSH`) | The smallest hash across random permutations collides with probability equal to exact set overlap $\lvert A \cap B \rvert / \lvert A \cup B \rvert$ | [00/08](08_hashing_and_similarity_sketches.ipynb), [01/05](../01-exploratory-data-analysis/05_eda_for_text_and_llm_datasets.ipynb), [19/04](../19-dataset-engineering-and-synthetic-data/04_dedup_decontamination_and_splits.ipynb) | [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md), [Lecture 02](../../workshops/apache-spark-ml/lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | 🆕 |
| OR-amplification across `numHashTables` | More hash tables catch more true matches as $1 - (1 - J)^L$, and also emit more false candidates that exact distance filtering prunes | [00/08](08_hashing_and_similarity_sketches.ipynb), [01/05](../01-exploratory-data-analysis/05_eda_for_text_and_llm_datasets.ipynb), [19/04](../19-dataset-engineering-and-synthetic-data/04_dedup_decontamination_and_splits.ipynb) | [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md), [Lecture 02](../../workshops/apache-spark-ml/lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md) | 🆕 |
| Bucket-then-search ANN (`approxNearestNeighbors` & `VECTOR_SEARCH`) | Coarse partition indexes (`IVF`, `TreeAH`, or LSH) narrow millions of vectors to a shortlist before exact distance ranking | [00/08](08_hashing_and_similarity_sketches.ipynb), [08/05](../08-embeddings/05_vector_indexes_and_ann.ipynb), [08/08](../08-embeddings/08_scale_on_gcp_embeddings_and_vector_search.ipynb) | [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md), [06.2](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml/README.md), [06.3](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.3_spark_vs_bigquery_ai_and_bigframes/README.md) | 🔗 |
| Mergeable statistics (`Summarizer` Chan variance) | Summarize `(count, mean, M2)` per partition and merge the tuples in one pass without shuffling raw rows or losing float32 precision | [00/09](09_distributed_aggregation_and_parallelism.ipynb), [00/06](06_numerics_and_precision.ipynb) | [01.3](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/README.md), [01.4](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.4_leakage_free_ml_pipelines_and_persistence/README.md), [Lecture 01](../../workshops/apache-spark-ml/lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | 🆕 |
| Gramian `treeAggregate` ($\mathbf{X}^\top \mathbf{X}$) | Summing local $d \times d$ outer-product matrices across partitions builds global correlation, PCA, and normal equations when $d \le 4{,}096$ | [00/09](09_distributed_aggregation_and_parallelism.ipynb), [00/05](05_linear_algebra_for_embeddings.ipynb) | [01.3](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/README.md), [02.3](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/README.md), [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md), [Lecture 01](../../workshops/apache-spark-ml/lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md) | 🆕 |
| Approximate quantiles (`approxQuantile` & `QuantileDiscretizer`) | Mergeable order-statistic sketches bound quantile rank error within $\pm \varepsilon N$ while avoiding an expensive global sort | [00/09](09_distributed_aggregation_and_parallelism.ipynb) | [01.4](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.4_leakage_free_ml_pipelines_and_persistence/README.md), [02.3](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/README.md), [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md), [04.2](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/README.md) | 🆕 |
| Gradient averaging and Ring-AllReduce (`TorchDistributor`) | Sample-weighted worker gradients match full-batch updates, and ring all-reduce sends $2(N - 1)/N$ times model bytes per worker | [00/09](09_distributed_aggregation_and_parallelism.ipynb), [04/05](../04-gradient-descent/05_lr_schedules_batch_size_and_stability.ipynb), [06/08](../06-attention-and-transformers/08_scale_on_gcp_distributed_training.ipynb) | [04.2](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/README.md), [05.1](../../workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.1_torch_distributor_ddp_on_serverless_gpus/README.md), [Lecture 05](../../workshops/apache-spark-ml/lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | 🆕 |
| Partition sizing, AQE coalescing, and skew split target | Balanced file and shuffle partitions prevent stragglers; AQE coalesces toward `64 MB` when `parallelismFirst=false` and splits skew (`> 256 MB` and `> 5x` median) toward `max(advisory, mean(non_skewed))` | [00/09](09_distributed_aggregation_and_parallelism.ipynb) | [02.1](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.1_lakehouse_iceberg_wap_compaction_and_time_travel/README.md), [02.2](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.2_delta_lake_uniform_cdf_and_liquid_clustering/README.md), [03.2](../../workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.2_aqe_skew_mitigation_and_shuffle_tuning/README.md), [Lecture 03](../../workshops/apache-spark-ml/lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | 🆕 |
| Deterministic $N$-bucket key salting | Appending a $0 \dots N-1$ salt spreads a hot Zipfian key across $N$ parallel tasks before a final un-salted merge | [00/09](09_distributed_aggregation_and_parallelism.ipynb) | [03.2](../../workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.2_aqe_skew_mitigation_and_shuffle_tuning/README.md), [Lecture 03](../../workshops/apache-spark-ml/lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md) | 🆕 |
| Vectorized Arrow and SIMD vs. row execution | Contiguous Arrow and Velox C++ buffers run in SIMD lanes, while row UDFs and ANSI fallbacks pay per-row dispatch overhead | [00/07](07_vectorized_vs_row_based_processing.ipynb), [17/01](../17-inference-optimization-and-serving/01_latency_anatomy_and_roofline.ipynb) | [01.1](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.1_spark_connect_and_serverless_architecture/README.md), [01.2](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.2_catalyst_tungsten_and_distributed_linalg/README.md), [03.1](../../workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.1_lightning_engine_velox_and_nqe_qualification/README.md), [06.3](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.3_spark_vs_bigquery_ai_and_bigframes/README.md), [Lecture 03](../../workshops/apache-spark-ml/lectures/03_lightning_engine_gluten_velox_aqe_and_axion_finops.md) | ✅ |
| Batching and startup amortization (`ModelCache` & `venv-pack`) | Caching weights once per worker (`ModelCache`) and pre-packing environments (`venv-pack`) spread fixed load time across whole partitions | [00/07](07_vectorized_vs_row_based_processing.ipynb), [17/03](../17-inference-optimization-and-serving/03_batching_and_kv_cache_management.ipynb), [17/06](../17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) | [03.3](../../workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.3_axion_arm_autotuning_and_spark_finops/README.md), [05.3](../../workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.3_arrow_predict_batch_udf_and_model_cache/README.md), [06.1](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.1_spark4_variant_rag_dlp_and_model_armor/README.md), [Lecture 05](../../workshops/apache-spark-ml/lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | ✅ |
| Bytes per parameter and DeepSpeed ZeRO sharding | Mixed-precision AdamW needs $16\Psi$ bytes per GPU (`2 + 2 + 12`), and ZeRO-2 shards gradients plus optimizer state to $(2 + 14/N_g)\Psi$ | [00/06](06_numerics_and_precision.ipynb), [04/04](../04-gradient-descent/04_optimizer_zoo.ipynb), [06/08](../06-attention-and-transformers/08_scale_on_gcp_distributed_training.ipynb), [17/02](../17-inference-optimization-and-serving/02_quantization_from_scratch.ipynb) | [05.2](../../workshops/apache-spark-ml/05_distributed_deep_learning_and_inference/05.2_multinode_deepspeed_and_ray_on_spark/README.md), [Lecture 05](../../workshops/apache-spark-ml/lectures/05_distributed_deep_learning_torch_deepspeed_raydp_and_arrow_udf.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | ✅ |
| Floating-point `rtol` and `atol` parity (`allclose`) | Parallel reduction order changes low-order float bits, so engine migrations verify bounded tolerances rather than exact bit equality | [00/06](06_numerics_and_precision.ipynb) | [04.4](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.4_mllib_rdd_to_dataframe_ml_migration/README.md), [07.1](../../workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.1_structured_streaming_transformwithstate_and_feature_store/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | ✅ |
| Log-odds and class weights (`scale_pos_weight`) | Up-weighting rare positives by $w_+$ shifts raw log-odds by $+\ln w_+$, keeping ranking intact while requiring post-hoc probability calibration | [00/03](03_probability_and_information.ipynb), [02/04](../02-supervised-learning/04_metrics_thresholds_and_calibration.ipynb) | [04.2](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | ✅ |
| Shannon entropy and Gini impurity | Tree splitters pick the histogram threshold that yields the largest weighted drop in child class entropy or Gini impurity | [00/03](03_probability_and_information.ipynb), [02/03](../02-supervised-learning/03_trees_forests_and_boosting.ipynb) | [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md) | ✅ |
| Population Stability Index (`PSI`) and KL divergence | Symmetric KL divergence $(p - q)\ln(p/q)$ across training quantile bins measures how far live traffic drifted (`0.10` warn, `0.25` retrain) | [00/03](03_probability_and_information.ipynb), [01/06](../01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb), [18/05](../18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb) | [07.1](../../workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.1_structured_streaming_transformwithstate_and_feature_store/README.md), [07.2](../../workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.2_vertex_pipelines_kfp_and_model_registry/README.md), [Lecture 07](../../workshops/apache-spark-ml/lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md), [Slides 03](../../workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | ✅ |
| Skip-gram negative sampling (`Word2Vec`) | Predicting nearby context tokens against noise samples maps co-occurring words or zone sequences to nearby dense vectors | [08/02](../08-embeddings/02_word2vec_from_scratch.ipynb), [00/03](03_probability_and_information.ipynb) | [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md) | 🔗 |
| Gaussian Mixtures (`GMM`) and `LDA` topic models | Expectation-Maximization and variational inference factor data into soft elliptical Gaussians (`GMM`) or Dirichlet document-topic mixtures (`LDA`) | [03/02](../03-unsupervised-learning/02_density_hierarchical_and_probabilistic_clustering.ipynb), [03/05](../03-unsupervised-learning/05_topic_discovery_on_text.ipynb), [00/03](03_probability_and_information.ipynb) | [01.3](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/README.md), [04.3](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | 🔗 |
| Chi-square, Kolmogorov–Smirnov, and ANOVA tests | Screen features by contingency-table deviation (`ChiSquareTest`), maximum ECDF gap (`KolmogorovSmirnovTest`), or group F-ratios (`UnivariateFeatureSelector`) | [00/04](04_statistics_for_evaluation.ipynb), [01/02](../01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb), [01/04](../01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb) | [01.3](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/README.md), [02.3](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/README.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | ✅ |
| Benjamini–Hochberg (`fdr`) and Bonferroni (`fwe`) | Adjust p-value thresholds across wide feature banks to bound expected false discoveries (`fdr`) or any single false positive (`fwe`) | [00/04](04_statistics_for_evaluation.ipynb) | [02.3](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/README.md) | ✅ |
| Pearson linear vs. Spearman rank correlation | Pearson computes linear correlation in one pass, whereas Spearman correlates monotonic rank order at the cost of a distributed sort | [01/04](../01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb), [00/04](04_statistics_for_evaluation.ipynb) | [01.3](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/README.md), [Lecture 01](../../workshops/apache-spark-ml/lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md) | 🔗 |
| Target-encoding shrinkage (`TargetEncoder`) | Blend rare-category averages toward the global mean (`smoothing > 0`) strictly after splitting so singletons cannot memorize training labels | [00/03](03_probability_and_information.ipynb), [01/01](../01-exploratory-data-analysis/01_first_look_and_eda_checklist.ipynb), [02/05](../02-supervised-learning/05_generalization_cv_and_model_selection.ipynb) | [01.4](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.4_leakage_free_ml_pipelines_and_persistence/README.md), [Lecture 01](../../workshops/apache-spark-ml/lectures/01_spark_connect_catalyst_tungsten_and_ml_pipelines.md) | 🔗 |
| Leakage-free `Pipeline` splits, `CrossValidator`, and champion-challenger | Fit full `Pipeline` stages inside each fold and promote a retrained challenger only when held-out metrics beat the active champion | [00/04](04_statistics_for_evaluation.ipynb), [02/05](../02-supervised-learning/05_generalization_cv_and_model_selection.ipynb), [14/05](../14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) | [01.4](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.4_leakage_free_ml_pipelines_and_persistence/README.md), [04.3](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md), [07.2](../../workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.2_vertex_pipelines_kfp_and_model_registry/README.md) | ✅ |
| Principal Component Analysis (`PCA`) and SVD | Project correlated columns onto top covariance eigenvectors (`RowMatrix` SVD) to keep dominant signal in $k \ll d$ orthogonal axes | [00/05](05_linear_algebra_for_embeddings.ipynb), [03/03](../03-unsupervised-learning/03_dimensionality_reduction_pca_tsne_umap.ipynb) | [01.3](../../workshops/apache-spark-ml/01_spark_connect_and_pipelines/01.3_distributed_statistical_testing_and_eda/README.md), [02.3](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.3_bigquery_storage_api_and_spark_stored_procedures/README.md), [04.4](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.4_mllib_rdd_to_dataframe_ml_migration/README.md) | ✅ |
| Ridge conditioning and Cholesky normal equations | Adding $\lambda \mathbf{I}$ lifts near-zero eigenvalues so symmetric positive-definite normal equations solve cleanly via Cholesky factorization | [00/05](05_linear_algebra_for_embeddings.ipynb), [02/02](../02-supervised-learning/02_linear_and_logistic_regression_from_scratch.ipynb) | [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md), [04.3](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | ✅ |
| ALS and ALS-WR implicit-feedback factorization | Alternating count-scaled ridge solves over observed interactions plus confidence $c_{ui} = 1 + \alpha r_{ui}$ avoid treating missing entries as zero | [#als-wr-and-implicit-feedback](#als-wr-and-implicit-feedback), [00/05](05_linear_algebra_for_embeddings.ipynb), [08/04](../08-embeddings/04_semantic_search_from_scratch.ipynb) | [04.3](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | ✅ |
| Power iteration (`PowerIterationClustering`) and `KMeans` | Repeatedly multiplying by a degree-normalized affinity matrix collapses graph communities onto a 1-D vector for `parallel k-means++ (initSteps=2)` clustering | [00/05](05_linear_algebra_for_embeddings.ipynb), [03/01](../03-unsupervised-learning/01_kmeans_from_scratch.ipynb), [03/02](../03-unsupervised-learning/02_density_hierarchical_and_probabilistic_clustering.ipynb) | [04.3](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | ✅ |
| Factorization Machines (`FMClassifier` / `FMRegressor`) | Rewriting pairwise dot-product sums as squared sum minus sum of squares scores sparse second-order interactions in $O(k \cdot d)$ linear time | [00/05](05_linear_algebra_for_embeddings.ipynb) | [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md) | 📝 |
| Gradient and Hessian curvature in `XGBoost` | Dividing summed gradients by summed curvatures ($-G / (H + \lambda)$) takes damped Newton leaf steps from Rabit-aggregated histograms | [00/02](02_calculus_for_learning.ipynb), [02/03](../02-supervised-learning/03_trees_forests_and_boosting.ipynb) | [04.2](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | ✅ |
| L1/L2 ElasticNet and OWL-QN orthant clipping | Quasi-Newton steps confined to one sign orthant clip zero-crossing coordinates to exact `0.0`, giving sparse L1 selection at L-BFGS speed | [#owl-qn-orthant-clipping](#owl-qn-orthant-clipping), [00/02](02_calculus_for_learning.ipynb), [02/02](../02-supervised-learning/02_linear_and_logistic_regression_from_scratch.ipynb), [04/04](../04-gradient-descent/04_optimizer_zoo.ipynb) | [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md), [04.4](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.4_mllib_rdd_to_dataframe_ml_migration/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | ✅ |
| GLM links, Tweedie variance, and `4,096` IRLS cap | Link $g(\mu)$ and variance $V(\mu) = \mu^p$ fit zero-inflated or skewed positive targets via IRLS up to `4,096` features (switch to L-BFGS wider than that) | [02/02](../02-supervised-learning/02_linear_and_logistic_regression_from_scratch.ipynb), [00/02](02_calculus_for_learning.ipynb), [../02-supervised-learning/README.md](../02-supervised-learning/README.md) | [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | 🔗 |
| Isotonic calibration (`IsotonicRegression` PAVA) | Pool-Adjacent-Violators fits a monotonic step map from raw scores to empirical rates, needing well above `1,000` rows lest steps overfit | [02/04](../02-supervised-learning/04_metrics_thresholds_and_calibration.ipynb) | [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md), [04.2](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.2_gpu_xgboost_on_managed_spark_l4/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | 🔗 |
| Weibull AFT and right-censoring (`AFTSurvivalRegression`) | Right-censored trips (`censor=0`) contribute "lasted at least $t_i$" ($\ln S(t_i)$) to the likelihood instead of an exact finish density $\ln f(t_i)$ | [#weibull-aft-and-right-censoring](#weibull-aft-and-right-censoring), [00/03](03_probability_and_information.ipynb), [01/02](../01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb), [../01-exploratory-data-analysis/README.md](../01-exploratory-data-analysis/README.md) | [04.1](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | ✅ |
| Normalized Discounted Cumulative Gain (`NDCG@K`) | Log-discounted hit gains ($1 / \log_2(r + 1)$) normalized by the ideal ordering reward surfacing relevant items near rank 1 | [08/04](../08-embeddings/04_semantic_search_from_scratch.ipynb), [14/02](../14-evaluation-and-llm-as-judge/02_metrics_zoo.ipynb) | [04.3](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md), [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) | 🔗 |
| Reciprocal Rank Fusion (`RRF`) | Merging lists via $\sum 1 / (k + \text{rank})$ blends BM25 keyword and dense vector retrievers by rank position instead of incompatible raw scores | [08/04](../08-embeddings/04_semantic_search_from_scratch.ipynb), [13/03](../13-retrieval-augmented-generation/03_advanced_retrieval.ipynb) | [06.2](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml/README.md), [Lecture 06](../../workshops/apache-spark-ml/lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md), [Slides 03](../../workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | 🔗 |
| BM25 and Inverse Document Frequency (`IDF`) | Log-dampened inverse document frequency boosts rare identifiers and error codes while suppressing ubiquitous corpus terms | [10/02](../10-nlp-foundations/02_tfidf_and_bm25_from_scratch.ipynb), [08/04](../08-embeddings/04_semantic_search_from_scratch.ipynb), [00/03](03_probability_and_information.ipynb) | [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md), [06.2](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.2_multimodal_embeddings_and_hybrid_ml/README.md), [Lecture 06](../../workshops/apache-spark-ml/lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md) | 🔗 |
| Support, confidence, and lift (`FPGrowth` & `PrefixSpan`) | Lift divides conditional rule confidence by baseline item popularity so genuine co-occurrence stands apart from universally frequent zones | [00/03](03_probability_and_information.ipynb) | [04.3](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md), [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md) | 📝 |
| Event-time watermarks and EWMA (`transformWithState`) | Advancing $\max(\tau_i) - \delta_{\text{delay}}$ evicts expired RocksDB key timers safely while EWMA updates rolling averages in $O(1)$ state | [04/04](../04-gradient-descent/04_optimizer_zoo.ipynb) | [07.1](../../workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.1_structured_streaming_transformwithstate_and_feature_store/README.md), [Lecture 07](../../workshops/apache-spark-ml/lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md), [Slides 03](../../workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | 📝 |
| Jittered exponential backoff and token-bucket rate limits | Sampling retry sleep uniformly over $[0, \min(\text{cap}, \text{base} \cdot 2^{\text{attempt}})]$ breaks thundering-herd retries across Spark partitions | [16/02](../16-agents-and-tool-use/02_tools_and_function_calling.ipynb) | [Lecture 06](../../workshops/apache-spark-ml/lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md) | 📝 |
| Space-filling curves (`CLUSTER BY`) and snapshot compaction | Hilbert-curve Liquid Clustering, WAP pointer swaps, and bin-packed compaction preserve min/max file skipping without small-file explosion | [00/09](09_distributed_aggregation_and_parallelism.ipynb), [00/07](07_vectorized_vs_row_based_processing.ipynb) | [02.1](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.1_lakehouse_iceberg_wap_compaction_and_time_travel/README.md), [02.2](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.2_delta_lake_uniform_cdf_and_liquid_clustering/README.md), [Lecture 02](../../workshops/apache-spark-ml/lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md), [Slides 01](../../workshops/apache-spark-ml/slides/01_spark4_connect_lakehouse_and_lightning_engine_deck.md) | 📝 |
| Discrete Cosine Transform (`DCT`) | Projecting ordered numeric trajectories onto low-frequency cosine basis vectors compresses smooth time-series signals before similarity search | [00/05](05_linear_algebra_for_embeddings.ipynb) | [02.4](../../workshops/apache-spark-ml/02_open_lakehouse_feature_engineering/02.4_locality_sensitive_hashing_and_entity_dedup/README.md) | 📝 |
| Binary `VariantType` dictionary-offset lookup | Compiling JSON once into a sorted field-ID dictionary plus offset-indexed binary tree avoids $\Theta(Q \cdot L)$ repeated string parsing | [00/07](07_vectorized_vs_row_based_processing.ipynb), [13/07](../13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb) | [06.1](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.1_spark4_variant_rag_dlp_and_model_armor/README.md), [06.3](../../workshops/apache-spark-ml/06_multimodal_genai_and_embeddings/06.3_spark_vs_bigquery_ai_and_bigframes/README.md), [Lecture 06](../../workshops/apache-spark-ml/lectures/06_multimodal_variant_rag_dlp_model_armor_and_gemini.md), [Slides 03](../../workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | 📝 |
| Agentic `McpToolset` allowlists and `JoinNode` barriers | Read-only MCP `tool_filter` allowlists and deterministic `Workflow` `JoinNode` fan-in barriers prevent unconstrained agent mutations in MLOps | [16/04](../16-agents-and-tool-use/04_multi_agent_patterns.ipynb), [16/05](../16-agents-and-tool-use/05_mcp_and_a2a.ipynb), [16/06](../16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb) | [07.3](../../workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md), [07.4](../../workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.4_adk2_agentic_lakehouse_ml_capstone/README.md), [Lecture 07](../../workshops/apache-spark-ml/lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md), [Slides 03](../../workshops/apache-spark-ml/slides/03_multimodal_genai_safety_gates_mlops_and_agentic_spark_deck.md) | 🔗 |

## BigQuery AI, ML & BigFrames Workshop Mappings

Core BigQuery AI, foundation-model, retrieval, causal-inference, and drift-monitoring concepts in the [BigQuery AI, ML & BigFrames Workshop](../../workshops/bigquery-ai-ml-bigframes/README.md) map bidirectionally to Folder `00`–`20` primers below.

| Concept | One-line intuition | Learn it in | Used in BigQuery AI Workshop | Status |
| :--- | :--- | :--- | :--- | :---: |
| Embeddings & ANN (`AI.EMBED`, `CREATE AI INDEX`, `IVF`/`TREE_AH`, `VECTOR_SEARCH`) | Unit-normalized dense embeddings plus coarse partition/quantized ANN indexes narrow millions of rows to candidate shortlists before exact cosine/dot-product distance scoring | [00/05](05_linear_algebra_for_embeddings.ipynb), [08/05](../08-embeddings/05_vector_indexes_and_ann.ipynb), [08/08](../08-embeddings/08_scale_on_gcp_embeddings_and_vector_search.ipynb) | [03.1](../../workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.1_text_multimodal_and_open_embeddings/README.md), [03.2](../../workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.2_autonomous_embeddings_and_ai_indexes/README.md), [03.3](../../workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.3_vector_indexes_and_lexical_search_indexes/README.md), [Lecture 03](../../workshops/bigquery-ai-ml-bigframes/lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) | ✅ |
| Two-stage semantic reranking (`AI.RANK` & RRF) | Fast lexical + vector retrieval gathers a bounded shortlist (`top_k <= 50`) before a cross-encoder reranker (`semantic-ranker-default@latest`) scores full query-document interaction | [08/04](../08-embeddings/04_semantic_search_from_scratch.ipynb), [13/03](../13-retrieval-augmented-generation/03_advanced_retrieval.ipynb), [14/02](../14-evaluation-and-llm-as-judge/02_metrics_zoo.ipynb) | [03.4](../../workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.4_vector_search_hybrid_ai_search_and_ai_rank/README.md), [03.5](../../workshops/bigquery-ai-ml-bigframes/03_embeddings_vector_search_and_rag/03.5_end_to_end_multimodal_pdf_rag_pipeline/README.md), [Lecture 03](../../workshops/bigquery-ai-ml-bigframes/lectures/03_embeddings_ai_indexes_vector_search_and_rag.md) | 🔗 |
| In-context tabular foundation models (`TabFM 1.1` via `AI.PREDICT`) | Attention over context rows and columns performs zero-shot Bayesian posterior approximation without gradient training, bounded by `<= 128` columns, `<= 80,000` rows, and `1..32` ensemble permutations | [00/02](02_calculus_for_learning.ipynb), [02/03](../02-supervised-learning/03_trees_forests_and_boosting.ipynb), [06/02](../06-attention-and-transformers/02_self_attention_and_multi_head_from_scratch.ipynb) | [04.3](../../workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.3_zero_shot_tabfm_and_supervised_benchmarks/README.md), [Lecture 04](../../workshops/bigquery-ai-ml-bigframes/lectures/04_bigquery_ml_and_tabfm_foundation_models.md) | 🔗 |
| Multivariate time-series foundation forecasting (`TimesFM 3.0` via `AI.FORECAST`) | Patched decoder-only transformers map historical context plus covariates into quantile forecast bands without per-series ARIMA fitting | [00/04](04_statistics_for_evaluation.ipynb), [06/02](../06-attention-and-transformers/02_self_attention_and_multi_head_from_scratch.ipynb), [01/02](../01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb) | [05.1](../../workshops/bigquery-ai-ml-bigframes/05_time_series_forecasting_and_anomalies/05.1_timesfm_univariate_and_anomaly_detection/README.md), [05.2](../../workshops/bigquery-ai-ml-bigframes/05_time_series_forecasting_and_anomalies/05.2_timesfm_3_multivariate_forecasting/README.md), [Lecture 05](../../workshops/bigquery-ai-ml-bigframes/lectures/05_time_series_timesfm3_and_anomaly_detection.md) | 🔗 |
| Counterfactual causal impact (`AI.CAUSAL_EFFECT` & `AI.KEY_DRIVERS`) | Structural time-series counterfactuals estimate cumulative intervention lift relative to synthetic pre-intervention baselines with confidence intervals | [00/04](04_statistics_for_evaluation.ipynb), [01/04](../01-exploratory-data-analysis/04_relationships_correlation_and_leakage.ipynb) | [04.4](../../workshops/bigquery-ai-ml-bigframes/04_bigquery_ml_and_foundation_models/04.4_xai_key_drivers_contribution_and_causal_effect/README.md), [Lecture 04](../../workshops/bigquery-ai-ml-bigframes/lectures/04_bigquery_ml_and_tabfm_foundation_models.md) | ✅ |
| Training-serving skew & drift (`ML.VALIDATE_DATA_SKEW`, `ML.VALIDATE_DATA_DRIFT`, `ML.TFDV_VALIDATE`) | Jensen-Shannon divergence (numeric) and $L_\infty$ distance (categorical) detect feature shift between training snapshots and live serving windows before accuracy degrades | [00/03](03_probability_and_information.ipynb), [01/06](../01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb), [18/05](../18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb) | [08.3](../../workshops/bigquery-ai-ml-bigframes/08_mlops_governance_and_safety_gates/08.3_skew_drift_tfdv_and_ai_index_monitoring/README.md), [Lecture 08](../../workshops/bigquery-ai-ml-bigframes/lectures/08_mlops_feature_serving_monitoring_and_safety_gates.md) | ✅ |

## Google Cloud Lakehouse Architecture Workshop Mappings

Five deterministic storage-physics, compaction, federation, and FinOps sizing formulas in the [Google Cloud Lakehouse Architecture Workshop](../../workshops/gcp-lakehouse-architecture/README.md) (`lakehouse_lab.medallion_model`) map bidirectionally to Folder `00` and applied `learning/` primers below.

| Concept | One-line intuition | Learn it in | Used in Lakehouse Workshop | Status |
| :--- | :--- | :--- | :--- | :---: |
| BigQuery `PHYSICAL` vs. `LOGICAL` storage billing break-even (`physical_vs_logical_breakeven`) | Physical billing beats logical billing whenever compression ratio $r > (p_{\text{phys}} / p_{\text{log}})(1 + \tau_{\text{tt}} + \tau_{\text{fs}})$ across Time Travel and Fail-Safe retention | [00/06](06_numerics_and_precision.ipynb), [17/06](../17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) | [01.3](../../workshops/gcp-lakehouse-architecture/01_lakehouse_foundations_and_storage_physics/01.3_bigquery_capacitor_billing_range_scd2_and_colocation/README.md), [Lecture 01](../../workshops/gcp-lakehouse-architecture/lectures/01_lakehouse_foundations_and_storage_physics.md) | 📝 |
| Medallion storage amplification factor (`medallion_storage_amplification`) | Effective total footprint $T_{\text{eff}} = T_{\text{bronze}} \cdot A$ stays $1.0\times$ for Logical views, grows only on diverged blocks for Copy-on-Write clones, materializes Gold only for Hybrid, and reaches $k + (k - 1) c \cdot \min(d, 7)$ for Physical copies | [00/09](09_distributed_aggregation_and_parallelism.ipynb), [17/06](../17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) | [03.1](../../workshops/gcp-lakehouse-architecture/03_medallion_architecture_physical_logical_and_hybrid/03.1_physical_medallion_and_zero_copy_cow_clones_wap/README.md), [Lecture 03](../../workshops/gcp-lakehouse-architecture/lectures/03_medallion_architecture_physical_logical_and_hybrid.md) | 📝 |
| Iceberg CoW vs. MoR vs. v3 Deletion-Vector compaction cost (`iceberg_compaction_cost`) | Copy-on-Write rewrites whole touched Parquet files, v2 Merge-on-Read adds positional/equality delete merges, and v3 `.puffin` Roaring-bitmap binary deletion vectors shrink delete payloads (`0.015x` vs. `0.15x`) while bounding small-file planning latency | [00/07](07_vectorized_vs_row_based_processing.ipynb), [00/09](09_distributed_aggregation_and_parallelism.ipynb) | [01.4](../../workshops/gcp-lakehouse-architecture/01_lakehouse_foundations_and_storage_physics/01.4_iceberg_v3_table_options_rules_public_datasets_and_delta/README.md), [Lecture 01](../../workshops/gcp-lakehouse-architecture/lectures/01_lakehouse_foundations_and_storage_physics.md) | 📝 |
| Cross-cloud egress vs. Lakehouse cache hit-rate break-even (`cross_cloud_egress_breakeven`) | Borderless federation beats GCS replication once cache hit rate $h$ satisfies $h \ge 1 - C_{\text{rep}} / (S_{\text{mo}} \cdot p_{\text{egress}})$ across internet or Cross-Cloud Interconnect rates | [00/09](09_distributed_aggregation_and_parallelism.ipynb), [17/06](../17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb) | [08.4](../../workshops/gcp-lakehouse-architecture/08_lakehouse_migration_and_zero_downtime_cutover/08.4_platform_cutover_blueprints_and_egress_tco_calculator/README.md), [Lecture 08](../../workshops/gcp-lakehouse-architecture/lectures/08_lakehouse_migration_and_zero_downtime_cutover.md) | 📝 |
| BigQuery `10 MiB`/table join billing floor (`bigquery_join_billing_floor`) | On-demand joins bill at least $\sum_i \max(b_i, 10 \text{ MiB})$ across referenced tables, so multi-table small joins require a `>= 50 MiB` (`52,428,800`-byte) `maximum_bytes_billed` guardrail | [00/06](06_numerics_and_precision.ipynb), [00/09](09_distributed_aggregation_and_parallelism.ipynb) | [02.4](../../workshops/gcp-lakehouse-architecture/02_resource_hierarchy_iam_finops_and_zero_trust/02.4_bigquery_editions_focus_finops_app_hub_and_managed_dr/README.md), [Lecture 02](../../workshops/gcp-lakehouse-architecture/lectures/02_resource_hierarchy_iam_finops_and_zero_trust.md) | 📝 |

## Knowledge Catalog & Conversational AI Workshop Mappings

Semantic accuracy, retrieval token budgeting, paired bootstrap evaluation, and claim-level grounding concepts in the [Knowledge Catalog & Conversational AI Workshop](../../workshops/knowledge-catalog-conversational-ai/README.md) map bidirectionally to Folder `00`–`18` primers below.

| Concept | One-line intuition | Learn it in | Used in Knowledge Catalog & CA Workshop | Status |
| :--- | :--- | :--- | :--- | :---: |
| Semantic drift & data contract invariants | Missing glossary filters (`Cancelled`/`Returned`) or unit scaling (`int_accr_bp / 10000.0`) inject systematic bias even when SQL executes cleanly | [01/06](../01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb), [12/04](../12-prompt-and-context-engineering/04_context_engineering.ipynb) | [01.1](../../workshops/knowledge-catalog-conversational-ai/01_catalog_foundations_and_ai_context_model/01.1_ungoverned_nl2sql_baseline_and_catalog_core/README.md), [02.1](../../workshops/knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.1_business_glossaries_and_column_entry_links/README.md) | 🔗 |
| Context compression & soft token budgets | YAML `lookup_context` (`<= 10` entries) and OKF `v0.2` progressive disclosure bound prompt tokens before LLM cost scales super-linearly with irrelevant columns | [12/05](../12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb) | [01.4](../../workshops/knowledge-catalog-conversational-ai/01_catalog_foundations_and_ai_context_model/01.4_lookup_context_yaml_compression_and_token_budgets/README.md), [02.4](../../workshops/knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md) | 🔗 |
| Retrieval recall vs. precision & source caps | Keeping Data Agents at `<= 20` sources (`100` hard cap) and Looker Explore agents at `<= 5` Explores trades coverage for sharper schema precision | [08/04](../08-embeddings/04_semantic_search_from_scratch.ipynb), [13/06](../13-retrieval-augmented-generation/06_agentic_rag.ipynb) | [01.3](../../workshops/knowledge-catalog-conversational-ai/01_catalog_foundations_and_ai_context_model/01.3_semantic_search_entries_and_iam_trimmed_discovery/README.md), [06.1](../../workshops/knowledge-catalog-conversational-ai/06_conversational_analytics_and_bigquery_data_agents/06.1_conversational_analytics_architecture_and_context_priority/README.md) | 🔗 |
| Paired percentile bootstrap confidence intervals | Resampling per-prompt paired deltas (`treatment_i - baseline_i`, `seed=42`) removes prompt-difficulty variance when testing 4-tier NL2SQL grounding lift | [00/04](04_statistics_for_evaluation.ipynb), [14/05](../14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) | [09.1](../../workshops/knowledge-catalog-conversational-ai/09_eval_finops_context_testing_and_capstone/09.1_four_tier_nl2sql_ablation_and_bootstrap_cis/README.md), [Lecture 09](../../workshops/knowledge-catalog-conversational-ai/lectures/09_eval_finops_context_testing_and_capstone.md) | ✅ |
| Claim-level groundedness (`CheckGrounding`) | Scoring each synthesized claim against `<= 200` `FactChunk`s (`4,096`-token cap, threshold `0.6`) flags unsupported prose numbers after SQL runs | [14/01](../14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb) | [07.4](../../workshops/knowledge-catalog-conversational-ai/07_gemini_enterprise_federated_search_and_a2a/07.4_check_grounding_client_and_a2ui_bridge/README.md), [Lecture 07](../../workshops/knowledge-catalog-conversational-ai/lectures/07_gemini_enterprise_federation_and_a2a.md) | 🔗 |

## Open Knowledge Format (OKF v0.3) Workshop Mappings

Deterministic schema parsing, trust-tier recency filters, graph blast-radius traversal, linear-time SQL attestation, content hashing, and paired bootstrap evaluation concepts in the [Open Knowledge Format (OKF v0.3) Workshop](../../workshops/open-knowledge-format/README.md) map bidirectionally to Folder `00`–`14` primers below.

| Concept | One-line intuition | Learn it in | Used in Open Knowledge Format (OKF v0.3) Workshop | Status |
| :--- | :--- | :--- | :--- | :---: |
| Bounded YAML 1.2 & RFC 3339 schema parsing | Stripping YAML 1.1 implicit booleans (`yes`/`no`/`on`/`off`) and enforcing `1 MiB` file / `64 KB` frontmatter caps prevent type coercion bugs and parser DoS | [12/02](../12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb) | [01.3](../../workshops/open-knowledge-format/01_foundations_and_spec_anatomy/01.3_yaml_1_2_frontmatter_and_rfc3339_rules/README.md), [Lecture 01](../../workshops/open-knowledge-format/lectures/01_foundations_and_spec_anatomy.md) | 🔗 |
| Trust-tier recency filtering & trivial-edit invariance | Filtering `verified[].at >= generated.at` (`I204`) separates current attestations from historical events while keeping `team:` bounded to `machine-confirmed` | [00/03](03_probability_and_information.ipynb) | [02.2](../../workshops/open-knowledge-format/02_provenance_trust_freshness_and_lifecycle/02.2_actor_schemes_and_trust_tier_derivation/README.md), [Lecture 02](../../workshops/open-knowledge-format/lectures/02_provenance_trust_freshness_and_lifecycle.md) | ✅ |
| Total-order 4-level conflict resolution | Lexicographic sorting across `(status, trust_tier, freshness, generated.at)` breaks multi-document ties deterministically during `v0.2` to `v0.3` migration | [00/04](04_statistics_for_evaluation.ipynb) | [02.4](../../workshops/open-knowledge-format/02_provenance_trust_freshness_and_lifecycle/02.4_conflict_resolution_and_v02_to_v03_migration/README.md), [Lecture 02](../../workshops/open-knowledge-format/lectures/02_provenance_trust_freshness_and_lifecycle.md) | ✅ |
| Directed concept graph & BFS blast-radius traversal | Modeling file-relative links as a directed adjacency matrix surfaces orphan concepts (`in_degree == 0`) and exact downstream hop distances before edits ship | [00/01](01_vectors_matrices_and_shapes.ipynb) | [03.4](../../workshops/open-knowledge-format/03_validation_scanning_and_reference_bundles/03.4_static_graph_visualization_and_impact_analysis/README.md), [Lecture 03](../../workshops/open-knowledge-format/lectures/03_validation_scanning_and_reference_bundles.md) | ✅ |
| Linear-time `O(n)` SQL canonicalization (`sql_equality`) | A single-pass finite-state GoogleSQL tokenizer (`<= 64 KB`) compares authoritative BigQuery `job.query` tokens against contracts without regex backtracking | [00/06](06_numerics_and_precision.ipynb) | [04.3](../../workshops/open-knowledge-format/04_attested_computations_and_runtime_verification/04.3_deterministic_attesters_and_provenance_fidelity/README.md), [Lecture 04](../../workshops/open-knowledge-format/lectures/04_attested_computations_and_runtime_verification.md) | ✅ |
| Content-hash diffing, orphan detection & quota pacing | Comparing canonical entry digests detects create/update/orphan deltas idempotently while pacing sync batches under `1,500` write / `6,000` read req/min quotas | [00/08](08_hashing_and_similarity_sketches.ipynb) | [05.2](../../workshops/open-knowledge-format/05_knowledge_catalog_integration_and_sync/05.2_bidirectional_sync_kcmd_and_connector_workflows/README.md), [Lecture 05](../../workshops/open-knowledge-format/lectures/05_knowledge_catalog_integration_and_sync.md) | 🆕 |
| Bounded context retrieval (`lookupContext`) & join precedence | Combining `searchEntries` shortlists with `<= 10`-entry `lookupContext` packing and deterministic `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT` link precedence bounds prompt tokens | [08/04](../08-embeddings/04_semantic_search_from_scratch.ipynb) | [05.3](../../workshops/open-knowledge-format/05_knowledge_catalog_integration_and_sync/05.3_lookup_context_glossaries_and_entry_links/README.md), [Lecture 05](../../workshops/open-knowledge-format/lectures/05_knowledge_catalog_integration_and_sync.md) | 🔗 |
| Constant-time SHA-256 semantic model pinning (Apache Ossie) | Verifying `semantic_model_version` (`sha256:`) via `hmac.compare_digest` guarantees portable OKF concepts stay synchronized with exact Ossie `0.1.1` YAML bytes | [00/08](08_hashing_and_similarity_sketches.ipynb) | [06.3](../../workshops/open-knowledge-format/06_skills_reference_agent_and_ecosystems/06.3_web_ingestion_and_semantic_model_pairing_ossie/README.md), [Lecture 06](../../workshops/open-knowledge-format/lectures/06_skills_reference_agent_and_ecosystems.md) | 🆕 |
| Paired bootstrap 95% CIs & ablation FinOps | Resampling per-case deltas across `20` golden cases (`T0`–`T3`) quantifies accuracy lift, unattested-claim reduction, stale-citation drops, and token savings | [00/04](04_statistics_for_evaluation.ipynb), [14/01](../14-evaluation-and-llm-as-judge/01_eval_driven_development.ipynb), [14/05](../14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb) | [07.2](../../workshops/open-knowledge-format/07_security_evaluation_and_capstone/07.2_eval_ablation_and_finops_measurement/README.md), [Lecture 07](../../workshops/open-knowledge-format/lectures/07_security_evaluation_and_capstone.md) | ✅ |

## Going Deeper Notes

Three Spark ML estimators rely on specialized likelihood or optimization rules that go beyond basic calculus and linear algebra: right-censored Weibull Accelerated Failure Time (`AFTSurvivalRegression`), Alternating Least Squares with Weighted Regularization and implicit feedback (`ALS`), and Orthant-Wise Limited-memory Quasi-Newton (`OWL-QN` in `LogisticRegression` and `LinearRegression`). Each note below derives the exact rule Spark 4.2 executes and verifies it in pure NumPy.

### Weibull AFT and Right-Censoring

In survival and duration modeling (trip completion time, hardware failure, customer churn), observations stop at a finite window cutoff. In PySpark's `AFTSurvivalRegression(censorCol="censor")`, each row $(t_i, \delta_i, \mathbf{x}_i)$ has a strictly positive duration $t_i > 0$ and an event indicator $\delta_i \in \lbrace 1, 0 \rbrace$ where **$\delta_i = 1$ marks an observed finish (uncensored)** and **$\delta_i = 0$ marks a right-censored record** still running at $t_i$.

Dropping right-censored rows ($\delta_i = 0$) creates severe downward truncation bias because long trips are disproportionately still in progress when the snapshot closes. Treating $t_i$ as an exact finish time makes the opposite mistake by pretending every ongoing trip ended at the cutoff. Right-censored maximum likelihood fixes both errors by giving each row the exact probability of what was observed:

1. **Log-linear Accelerated Failure Time model:** `AFTSurvivalRegression` models log-time as $\ln T_i = \eta_i + \sigma \epsilon_i$, where $\eta_i = \mathbf{x}_i^\top \boldsymbol{\beta}$, $\sigma > 0$ is `model.scale`, and $\epsilon_i$ follows the standard minimum extreme-value distribution with density $f_\epsilon(u) = \exp(u - e^u)$ and survival function $S_\epsilon(u) = P(\epsilon_i > u) = \exp(-e^u)$.
2. **Density vs. survival contribution:** For standardized log-residual $u_i = (\ln t_i - \eta_i) / \sigma$, the change of variables $du_i / dt_i = 1 / (\sigma t_i)$ gives the exact finish log-density $\ln f(t_i \mid \mathbf{x}_i) = -\ln \sigma - \ln t_i + u_i - e^{u_i}$, whereas a right-censored row contributes only $\ln S(t_i \mid \mathbf{x}_i) = \ln P(T_i > t_i \mid \mathbf{x}_i) = -e^{u_i}$:

$$\ell(\boldsymbol{\beta}, \ln \sigma) = \sum_{i=1}^{N} \left[ \delta_i \ln f(t_i \mid \mathbf{x}_i) + (1 - \delta_i) \ln S(t_i \mid \mathbf{x}_i) \right] = \sum_{i=1}^{N} \left[ \delta_i \left(-\ln \sigma - \ln t_i + u_i\right) - e^{u_i} \right]$$

3. **Extreme-value quantile inversion:** Setting $1 - S(t_q \mid \mathbf{x}_i) = 1 - \exp(-e^{u_q}) = q$ for $q \in (0, 1)$ gives $u_q = \ln(-\ln(1 - q))$, producing Spark's `predictQuantiles` formula:

$$t_q(\mathbf{x}_i) = \exp\left(\mathbf{x}_i^\top \boldsymbol{\beta} + \sigma \ln(-\ln(1 - q))\right)$$

```python
import numpy as np

rng = np.random.default_rng(42)
n = 600
X = np.column_stack([np.ones(n), rng.uniform(1.0, 12.0, n), rng.integers(0, 2, n)])
beta_true, sigma_true = np.array([2.20, 0.15, 0.25]), 0.30

# Simulate Weibull AFT durations: ln(T) = X @ beta + sigma * eps, censored at 25 min
eps = np.log(rng.exponential(scale=1.0, size=n))
t_true = np.exp(X @ beta_true + sigma_true * eps)
t_obs = np.minimum(t_true, 25.0)
delta = (t_true <= 25.0).astype(np.float64)  # Spark censorCol: 1.0 = event, 0.0 = censored

def aft_nll_and_grad(params: np.ndarray, X_m: np.ndarray, t: np.ndarray, d: np.ndarray):
    beta, log_s = params[:-1], float(params[-1])
    if not np.all(np.isfinite(params)) or log_s < -30.0 or log_s > 30.0:
        return np.inf, np.zeros_like(params)
    s = np.exp(log_s)
    u = (np.log(t) - X_m @ beta) / s
    if not np.all(np.isfinite(u)) or np.any(u > 60.0):
        return np.inf, np.zeros_like(params)
    exp_u = np.exp(u)
    nll = float(np.mean(exp_u - d * (u - log_s - np.log(t))))
    du = (exp_u - d) / len(t)
    return nll, np.append(-(X_m.T @ du) / s, float(np.sum(-u * du) + np.mean(d)))

def fit_aft_bfgs(X_m: np.ndarray, t: np.ndarray, d: np.ndarray) -> np.ndarray:
    p = np.array([float(np.mean(np.log(t))), 0.0, 0.0, 0.0])
    H = np.eye(len(p))
    val, g = aft_nll_and_grad(p, X_m, t, d)
    for _ in range(120):
        if np.linalg.norm(g) < 1e-8:
            break
        step_dir = -H @ g if float((-H @ g) @ g) < 0.0 else -g
        alpha = 1.0
        for _ in range(30):
            cand = p + alpha * step_dir
            cand_val, cand_g = aft_nll_and_grad(cand, X_m, t, d)
            if cand_val <= val + 1e-4 * alpha * float(step_dir @ g):
                break
            alpha *= 0.5
        s_vec, y_vec = cand - p, cand_g - g
        if float(s_vec @ y_vec) > 1e-12:
            rho = 1.0 / float(s_vec @ y_vec)
            I_m = np.eye(len(p))
            H = (I_m - rho * np.outer(s_vec, y_vec)) @ H @ (I_m - rho * np.outer(y_vec, s_vec)) + rho * np.outer(s_vec, s_vec)
        p, val, g = cand, cand_val, cand_g
    return p

mle_p = fit_aft_bfgs(X, t_obs, delta)
drop_p = fit_aft_bfgs(X[delta == 1.0], t_obs[delta == 1.0], delta[delta == 1.0])

# Quantile inversion for Lesson 04.1 Short Off-Peak (eta = 2.50, sigma = 0.30)
q_probs = np.array([0.25, 0.50, 0.75])
t_q = np.exp(2.50 + sigma_true * np.log(-np.log(1.0 - q_probs)))

x_air = np.array([1.0, 10.0, 1.0])  # Airport Express (true median = 46.53 min)
med_u = float(np.log(-np.log(0.5)))
med_true = float(np.exp(x_air @ beta_true + sigma_true * med_u))
med_mle = float(np.exp(x_air @ mle_p[:-1] + np.exp(mle_p[-1]) * med_u))
med_drop = float(np.exp(x_air @ drop_p[:-1] + np.exp(drop_p[-1]) * med_u))

assert np.allclose(t_q, [8.3831, 10.9138, 13.4366], atol=1e-3)
assert abs(med_mle - med_true) < 2.5 and med_drop < med_mle - 15.0
print(f"Short Off-Peak quantiles (25%, 50%, 75%): {np.round(t_q, 2)} min")
print(f"Airport median -> True: {med_true:.2f}m | Censored MLE: {med_mle:.2f}m | Dropped-censored: {med_drop:.2f}m")
```

- **Related primers & Spark touchpoints:** [Probability and information (`00/03`)](03_probability_and_information.ipynb) · [Distributions, outliers, and transformations (`01/02`)](../01-exploratory-data-analysis/02_distributions_outliers_and_transformations.ipynb) · [Folder 01 README](../01-exploratory-data-analysis/README.md) · [Spark ML Lesson `04.1`](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md) · [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md)

### ALS-WR and Implicit Feedback

Standard truncated SVD requires a fully populated matrix. Filling unobserved user-item cells with `0.0` treats "the rider has never visited Zone 4" with the exact same weight as an observed rating, dragging unseen recommendations down toward zero. PySpark's `ALS` avoids that distortion in two ways:

1. **Count-scaled weighted regularization (`ALS-WR`, Zhou et al., 2008):** In both explicit and implicit modes, Spark multiplies `regParam` ($\lambda$) by each user's positive interaction count $n_u$ (and each item's count $n_i$). Dividing the normal equation by $n_u$ keeps regularization balanced against the average per-interaction Gramian, so one `regParam` transfers cleanly from sample tables to full production logs.
2. **Hu–Koren–Volinsky implicit confidence (`implicitPrefs=True`):** Raw trip or click counts $r_{ui} \ge 0$ split into binary preference $p_{ui} = \mathbb{I}(r_{ui} > 0)$ and linear confidence $c_{ui} = 1 + \alpha \lvert r_{ui} \rvert$ (`alpha` $= \alpha$). Unobserved pairs ($r_{ui} = 0$) carry baseline confidence $c_{ui} = 1$, while repeated visits amplify confidence linearly. Using the **Gramian decomposition** $\mathbf{V}^\top \mathbf{C}^u \mathbf{V} = \mathbf{V}^\top \mathbf{V} + \sum_{i \in \Omega_u} (c_{ui} - 1)\mathbf{v}_i \mathbf{v}_i^\top$, Spark precomputes $\mathbf{V}^\top \mathbf{V} \in \mathbb{R}^{k \times k}$ once per half-step across all $N$ items and updates each user $\mathbf{u}_u \in \mathbb{R}^k$ in $O(\lvert \Omega_u \rvert k^2 + k^3)$ instead of $O(N k^2)$:

$$\left(\mathbf{V}^\top \mathbf{V} + \sum_{i \in \Omega_u} (c_{ui} - 1)\mathbf{v}_i \mathbf{v}_i^\top + \lambda n_u \mathbf{I}_k\right) \mathbf{u}_u = \sum_{i \in \Omega_u : r_{ui} > 0} c_{ui} \mathbf{v}_i$$

```python
import numpy as np

# 5 riders x 5 zones: Riders 2-4 share corridor {2, 3, 4}, with Zone 4 unseen for Rider 2
R = np.array([
    [15.0, 12.0,  0.0,  0.0,  0.0],
    [10.0, 14.0,  0.0,  0.0,  0.0],
    [ 0.0,  0.0, 10.0,  9.0,  0.0],
    [ 0.0,  0.0,  8.0, 11.0,  9.0],
    [ 0.0,  0.0, 12.0, 10.0, 11.0],
])
P = (R > 0).astype(np.float64)
alpha, reg_param, rank = 40.0, 0.05, 2

rng = np.random.default_rng(42)
U = rng.normal(0.0, 0.1, size=(R.shape[0], rank))
V = rng.normal(0.0, 0.1, size=(R.shape[1], rank))

def als_wr_implicit_half_step(fixed: np.ndarray, R_mat: np.ndarray, alpha: float, lam: float) -> np.ndarray:
    k = fixed.shape[1]
    gram_all = fixed.T @ fixed  # V^T V in R^{k x k}, shared across all rows in this half-step
    out = np.zeros((R_mat.shape[0], k))
    for u in range(R_mat.shape[0]):
        obs = np.flatnonzero(R_mat[u] > 0)
        n_pos = len(obs)        # Spark ALS-WR scales regParam by positive count n_u
        V_u = fixed[obs]
        c_minus_1 = alpha * np.abs(R_mat[u, obs])
        A = gram_all + (V_u * c_minus_1[:, None]).T @ V_u + (lam * max(n_pos, 1)) * np.eye(k)
        b = V_u.T @ (1.0 + c_minus_1)
        out[u] = np.linalg.solve(A, b)
    return out

for _ in range(15):
    U = als_wr_implicit_half_step(V, R, alpha, reg_param)
    V = als_wr_implicit_half_step(U, R.T, alpha, reg_param)

scores_als = U @ V.T
u_svd, s_svd, vt_svd = np.linalg.svd(P, full_matrices=False)
scores_svd = (u_svd[:, :rank] * s_svd[:rank]) @ vt_svd[:rank, :]

assert scores_als[2, 4] > 0.90 and scores_svd[2, 4] < 0.65 and abs(scores_als[2, 0]) < 0.10
print(f"Rider 2 unseen Zone-4 preference -> ALS-WR: {scores_als[2, 4]:.3f} vs. zero-filled SVD: {scores_svd[2, 4]:.3f}")
print(f"Rider 2 unrelated Zone-0 score   -> ALS-WR: {scores_als[2, 0]:.3f}")
```

- **Related primers & Spark touchpoints:** [Linear algebra for embeddings (`00/05`)](05_linear_algebra_for_embeddings.ipynb) · [Semantic search and NDCG (`08/04`)](../08-embeddings/04_semantic_search_from_scratch.ipynb) · [Advanced retrieval and RRF (`13/03`)](../13-retrieval-augmented-generation/03_advanced_retrieval.ipynb) · [Folder 03 README](../03-unsupervised-learning/README.md) · [Spark ML Lesson `04.3`](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.3_als_recommendations_clustering_fpm_and_tuning/README.md) · [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md) · [Slides 02](../../workshops/apache-spark-ml/slides/02_distributed_gpu_ml_deep_learning_and_arrow_inference_deck.md)

### OWL-QN Orthant Clipping

When `elasticNetParam` $\alpha > 0$ and `regParam` $\lambda > 0$, PySpark's `LogisticRegression` and `LinearRegression` minimize a smooth loss $f(\mathbf{w}) = \mathcal{L}(\mathbf{w}) + \frac{\lambda(1 - \alpha)}{2}\lVert \mathbf{w} \rVert_2^2$ plus a non-smooth $L_1$ penalty $\lambda_1 \lVert \mathbf{w} \rVert_1$ ($\lambda_1 = \lambda \alpha$). Because $\lvert w_j \rvert$ has a sharp corner at $w_j = 0$ where the slope jumps from $-\lambda_1$ to $+\lambda_1$, standard L-BFGS secant updates chatter across zero and fail to produce exact sparse zeros.

Breeze's `OWLQN` optimizer (Andrew & Gao, 2007) used inside Spark ML restores quasi-Newton convergence by keeping each line-search step inside a single sign orthant:

1. **Minimum-norm pseudo-gradient ($\tilde{\mathbf{g}}$):** Let $g_j = \nabla_j f(\mathbf{w})$ be the smooth gradient coordinate. At $w_j = 0$, the coordinate moves only if the smooth pull $\lvert g_j \rvert$ exceeds the $L_1$ friction threshold $\lambda_1$:

$$\tilde{g}_j = \begin{cases} g_j + \lambda_1 \operatorname{sign}(w_j) & \text{if } w_j \neq 0 \cr g_j + \lambda_1 & \text{if } w_j = 0 \text{ and } g_j < -\lambda_1 \cr g_j - \lambda_1 & \text{if } w_j = 0 \text{ and } g_j > \lambda_1 \cr 0 & \text{if } w_j = 0 \text{ and } \lvert g_j \rvert \le \lambda_1 \end{cases}$$

2. **Orthant-aligned quasi-Newton step and zero clipping:** Within the active orthant $\xi_j = \operatorname{sign}(w_j)$ (or $\operatorname{sign}(-\tilde{g}_j)$ when $w_j = 0$), the objective is smooth. L-BFGS maps $-\tilde{\mathbf{g}}$ through its $m = 10$ curvature pairs $(\mathbf{s}_k, \mathbf{y}_k)$ from smooth gradient differences $\mathbf{y}_k = \nabla f(\mathbf{w}_{k+1}) - \nabla f(\mathbf{w}_k)$ and zeros out any coordinate with $d_j \tilde{g}_j \ge 0$. During backtracking line search, it **clips any trial coordinate $w_j + \eta d_j$ that crosses into the opposite sign directly to `0.0`**:

$$\pi_{\boldsymbol{\xi}}(\mathbf{w} + \eta \mathbf{d})_j = \begin{cases} w_j + \eta d_j & \text{if } \operatorname{sign}(w_j + \eta d_j) = \xi_j \cr 0 & \text{otherwise} \end{cases}$$

```python
import numpy as np

rng = np.random.default_rng(42)
X = rng.normal(size=(300, 12))
w_true = np.array([1.8, -1.4, 0.9] + [0.0] * 9)
y = (rng.uniform(size=300) < 1.0 / (1.0 + np.exp(-(X @ w_true)))).astype(np.float64)

reg_param, elastic_alpha = 0.08, 0.85  # Spark regParam (lambda) & elasticNetParam (alpha)
l1_reg, l2_reg = reg_param * elastic_alpha, reg_param * (1.0 - elastic_alpha)

def smooth_loss_and_grad(w: np.ndarray) -> tuple[float, np.ndarray]:
    z = X @ w
    p = 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))
    loss = float(np.mean(np.logaddexp(0.0, z) - y * z) + 0.5 * l2_reg * (w @ w))
    return loss, (X.T @ (p - y)) / len(y) + l2_reg * w

def owlqn_pseudo_grad(w: np.ndarray, g: np.ndarray, l1: float) -> np.ndarray:
    pg = np.zeros_like(w)
    nz = w != 0.0
    pg[nz] = g[nz] + l1 * np.sign(w[nz])
    pg[(~nz) & (g < -l1)] = g[(~nz) & (g < -l1)] + l1
    pg[(~nz) & (g > l1)] = g[(~nz) & (g > l1)] - l1
    return pg

w = np.zeros(X.shape[1])
s_hist, y_hist = [], []
for _ in range(80):
    f_val, g = smooth_loss_and_grad(w)
    pg = owlqn_pseudo_grad(w, g, l1_reg)
    if np.linalg.norm(pg) < 1e-6:
        break
    q, alphas = pg.copy(), []
    for s_k, y_k in reversed(list(zip(s_hist, y_hist))):
        rho_k = 1.0 / float(y_k @ s_k)
        a_k = rho_k * float(s_k @ q)
        alphas.append((rho_k, a_k))
        q = q - a_k * y_k
    r = ((float(s_hist[-1] @ y_hist[-1]) / float(y_hist[-1] @ y_hist[-1])) * q) if y_hist else q
    for (s_k, y_k), (rho_k, a_k) in zip(zip(s_hist, y_hist), reversed(alphas)):
        r = r + (a_k - rho_k * float(y_k @ r)) * s_k

    d = np.where((-r) * pg < 0.0, -r, 0.0)
    orthant = np.where(w != 0.0, np.sign(w), np.sign(-pg))
    obj_curr = f_val + l1_reg * float(np.sum(np.abs(w)))
    step, w_next, g_next = 1.0, w, g
    for _ in range(25):
        cand = np.where(np.sign(w + step * d) == orthant, w + step * d, 0.0)
        f_cand, g_cand = smooth_loss_and_grad(cand)
        if f_cand + l1_reg * float(np.sum(np.abs(cand))) <= obj_curr + 1e-4 * float((cand - w) @ pg):
            w_next, g_next = cand, g_cand
            break
        step *= 0.5
    if float((w_next - w) @ (g_next - g)) > 1e-12:
        s_hist.append(w_next - w)
        y_hist.append(g_next - g)
        if len(s_hist) > 10:
            s_hist.pop(0)
            y_hist.pop(0)
    w = w_next

assert int(np.sum(w == 0.0)) == 9 and np.all(w[:3] != 0.0)
print(f"Active non-zero indices: {np.flatnonzero(w).tolist()} | Exact 0.0 count: {int(np.sum(w == 0.0))}/12")
```

- **Related primers & Spark touchpoints:** [Calculus for learning (`00/02`)](02_calculus_for_learning.ipynb) · [Linear and logistic regression from scratch (`02/02`)](../02-supervised-learning/02_linear_and_logistic_regression_from_scratch.ipynb) · [Folder 02 README](../02-supervised-learning/README.md) · [Optimizer zoo (`04/04`)](../04-gradient-descent/04_optimizer_zoo.ipynb) · [Spark ML Lesson `04.1`](../../workshops/apache-spark-ml/04_distributed_ml_xgboost_and_als/04.1_distributed_glm_tree_ensembles_and_survival/README.md) · [Lecture 04](../../workshops/apache-spark-ml/lectures/04_distributed_classical_ml_gpu_xgboost_als_and_migration.md)
