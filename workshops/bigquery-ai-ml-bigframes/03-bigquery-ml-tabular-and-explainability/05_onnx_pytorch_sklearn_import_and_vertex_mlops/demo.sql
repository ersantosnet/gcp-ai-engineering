-- ============================================================================
-- Sub-Module 03.5: ONNX (Scikit-Learn / PyTorch) & TensorFlow Import + Vertex MLOps
-- ============================================================================

-- 1. Import a Pre-Trained ONNX Model (Scikit-Learn or PyTorch) from Cloud Storage
-- CREATE OR REPLACE MODEL `bq_ai_workshop.imported_sklearn_onnx`
-- OPTIONS (
--   model_type = 'ONNX',
--   model_path = 'gs://cloud-samples-data/bigquery/ml/onnx/pipeline_rf.onnx'
-- );

-- 2. Register an Existing BQML Model into Vertex AI Model Registry & Add Governance Metadata
ALTER MODEL IF EXISTS `bq_ai_workshop.high_margin_product_clf`
SET OPTIONS (
  description = 'Production Logistic Regression Classifier with Leakage-Free TRANSFORM Clause',
  labels = [('env', 'production'), ('owner', 'ai-engineering'), ('framework', 'bqml')],
  vertex_ai_model_id = 'bqml_high_margin_product_classifier'
);

-- 3. Audit All Models in the Dataset via INFORMATION_SCHEMA.MODELS
SELECT
  model_name,
  model_type,
  creation_time,
  last_modified_time
FROM `bq_ai_workshop.INFORMATION_SCHEMA.MODELS`
ORDER BY creation_time DESC;

-- 4. Export Model Artifact to Cloud Storage for Container / Edge Deployment
-- EXPORT MODEL `bq_ai_workshop.high_margin_product_clf`
-- OPTIONS (
--   uri = 'gs://my-mlops-artifact-bucket/exported_models/high_margin_product_clf'
-- );
