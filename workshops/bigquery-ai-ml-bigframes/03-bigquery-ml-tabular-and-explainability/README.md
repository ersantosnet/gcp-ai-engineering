# 🧠 Module 03: BigQuery ML (BQML) — Tabular Modeling, Explainability & Vertex MLOps

Welcome to **Module 03** of the **BigQuery AI, BQML, Vector Search & BigFrames Workshop**!

In this module, you will master end-to-end machine learning directly inside BigQuery SQL: profiling datasets with `ML.DESCRIBE_DATA`, encapsulating zero-leakage feature engineering inside `CREATE MODEL ... TRANSFORM(...)`, training regularized linear models, `BOOSTED_TREE_CLASSIFIER`, `RANDOM_FOREST`, `DNN_CLASSIFIER`, and `WIDE_AND_DEEP` networks with automated hyperparameter tuning (`NUM_TRIALS`), generating Shapley attributions (`ML.EXPLAIN_PREDICT`) and automated root-cause insights (`AI.KEY_DRIVERS` & `CONTRIBUTION_ANALYSIS`), fitting unsupervised `KMEANS`/`PCA`/`AUTOENCODER` models, and importing/exporting `ONNX` (Scikit-Learn/PyTorch) and TensorFlow models to **Vertex AI Model Registry**.

---

## 🗺️ Module 03 Architecture & Learning Flow

```mermaid
flowchart LR
    subgraph L1["03.1 TRANSFORM & Linear Models"]
        A1["ML.DESCRIBE_DATA"] --> A2["CREATE MODEL ... TRANSFORM(...)"]
    end
    subgraph L2["03.2 Boosted Trees, DNN & HPT"]
        B1["BOOSTED_TREE / DNN / WND"] --> B2["NUM_TRIALS Hyperparameter Tuning"]
    end
    subgraph L3["03.3 Explainable AI & Key Drivers"]
        C1["ML.EXPLAIN_PREDICT (Shapley)"] --> C2["AI.KEY_DRIVERS & CONTRIBUTION_ANALYSIS"]
    end
    subgraph L4["03.4 Unsupervised & Recommenders"]
        D1["KMEANS & PCA"] --> D2["AUTOENCODER & MATRIX_FACTORIZATION"]
    end
    subgraph L5["03.5 ONNX/PyTorch Import & Vertex MLOps"]
        E1["ONNX / TensorFlow Import"] --> E2["VERTEX_AI_MODEL_ID & Monitoring"]
    end
    L1 --> L2 --> L3 --> L4 --> L5
```

---

## 📚 Sub-Module Catalog

| Sub-Module | Lesson Title | Folder | Key BQML & MLOps APIs |
| :---: | :--- | :--- | :--- |
| **03.1** | **BQML Foundations & Leakage-Free `TRANSFORM` Pipelines** | [`01_bqml_foundations_and_transform_pipelines`](./01_bqml_foundations_and_transform_pipelines/README.md) | `ML.DESCRIBE_DATA`, `CREATE MODEL`, `TRANSFORM(...)`, `ML.STANDARD_SCALER`, `ML.QUANTILE_BUCKETIZE`, `ML.TRANSFORM`, `LOGISTIC_REGRESSION`. |
| **03.2** | **Tree Ensembles, Deep Neural Nets & Hyperparameter Tuning** | [`02_tree_ensembles_dnn_and_hyperparameter_tuning`](./02_tree_ensembles_dnn_and_hyperparameter_tuning/README.md) | `BOOSTED_TREE_CLASSIFIER`, `RANDOM_FOREST`, `DNN_CLASSIFIER`, `WIDE_AND_DEEP`, `NUM_TRIALS`, `ML.EVALUATE`. |
| **03.3** | **Explainable AI (`ML.EXPLAIN_PREDICT`), `AI.KEY_DRIVERS` & Contribution Analysis** | [`03_explainable_ai_and_contribution_analysis`](./03_explainable_ai_and_contribution_analysis/README.md) | `ML.EXPLAIN_PREDICT`, `ENABLE_GLOBAL_EXPLAIN`, `AI.KEY_DRIVERS`, `CONTRIBUTION_ANALYSIS`, `ML.GET_INSIGHTS`. |
| **03.4** | **Unsupervised Learning (`KMEANS`, `PCA`, `AUTOENCODER`) & Recommenders** | [`04_unsupervised_learning_and_recommenders`](./04_unsupervised_learning_and_recommenders/README.md) | `KMEANS`, `PCA`, `AUTOENCODER`, `MATRIX_FACTORIZATION`, `ML.PREDICT`, `AI.PREDICT`. |
| **03.5** | **Importing `ONNX` (Scikit-Learn / PyTorch) & TensorFlow + Vertex AI MLOps** | [`05_onnx_pytorch_sklearn_import_and_vertex_mlops`](./05_onnx_pytorch_sklearn_import_and_vertex_mlops/README.md) | `MODEL_TYPE='ONNX'`, `MODEL_TYPE='TENSORFLOW'`, `ResNet`/`MobileNet`, `EXPORT MODEL`, `VERTEX_AI_MODEL_ID`, model monitoring. |
