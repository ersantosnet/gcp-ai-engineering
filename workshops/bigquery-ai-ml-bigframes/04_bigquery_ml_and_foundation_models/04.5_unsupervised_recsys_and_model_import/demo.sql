-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Licensed under the Apache License, Version 2.0 (the "License");
-- you may not use this file except in compliance with the License.
-- You may obtain a copy of the License at
--
--     https://www.apache.org/licenses/LICENSE-2.0
--
-- Unless required by applicable law or agreed to in writing, software
-- distributed under the License is distributed on an "AS IS" BASIS,
-- WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
-- See the License for the specific language governing permissions and
-- limitations under the License.
--
-- ============================================================================
-- Lesson 04.5 (Demo): Unsupervised Learning, RecSys & External Model Import
-- Verticals: FinTech Segmentation + Digital Media RecSys (`media_user_ratings`)
-- Namespace: `demo_` model prefixes (isolated from `solution_`)
-- ============================================================================

-- 1. Unsupervised FinTech Borrower Segmentation via KMEANS++ (Standardized Features)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_segments_kmeans`
OPTIONS (
  model_type = 'KMEANS',
  num_clusters = 4,
  kmeans_init_method = 'KMEANS++',
  distance_type = 'EUCLIDEAN',
  standardize_features = TRUE,
  max_iterations = 20
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  loan_amount_usd,
  employment_years,
  loan_purpose
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

-- 2. Inspect Cluster Separation (Davies-Bouldin Index), Centroids & Vector Distance
SELECT *
FROM ML.EVALUATE(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_segments_kmeans`);

SELECT
  centroid_id,
  feature,
  ROUND(numerical_value, 4) AS numerical_value,
  categorical_value
FROM ML.CENTROIDS(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_segments_kmeans`)
ORDER BY centroid_id, feature
LIMIT 20;

SELECT
  ROUND(ML.DISTANCE([0.20, 740.0 / 850.0, 0.35], [0.44, 600.0 / 850.0, 0.80], 'EUCLIDEAN'), 4) AS euclidean_dist,
  ROUND(ML.DISTANCE([0.20, 740.0 / 850.0, 0.35], [0.44, 600.0 / 850.0, 0.80], 'COSINE'), 4) AS cosine_dist;

-- 3. Principal Component Analysis (`PCA`) for Correlated Feature Compression
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_features_pca`
OPTIONS (
  model_type = 'PCA',
  num_principal_components = 3,
  scale_features = TRUE
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  loan_amount_usd,
  delinquencies_2y,
  employment_years
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

SELECT
  principal_component_id,
  ROUND(eigenvalue, 4) AS eigenvalue,
  ROUND(explained_variance_ratio, 4) AS explained_variance_ratio
FROM ML.PRINCIPAL_COMPONENT_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_features_pca`)
ORDER BY principal_component_id;

SELECT *
FROM ML.PRINCIPAL_COMPONENTS(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_features_pca`)
LIMIT 10;

-- 4. Unsupervised Tabular Anomaly Scoring via AUTOENCODER & ML.RECONSTRUCTION_LOSS
--    (Validated via dry-run in fast smoke runs due to TF worker spin-up latency;
--     note that AUTOENCODER does not accept DATA_SPLIT_METHOD options.)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_anomaly_autoencoder`
OPTIONS (
  model_type = 'AUTOENCODER',
  activation_fn = 'RELU',
  hidden_units = [8, 3, 8],
  batch_size = 32,
  max_iterations = 10
) AS
SELECT
  annual_income_usd,
  debt_to_income,
  credit_score,
  loan_amount_usd,
  delinquencies_2y,
  employment_years
FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`;

SELECT *
FROM ML.RECONSTRUCTION_LOSS(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_anomaly_autoencoder`,
  (
    SELECT
      annual_income_usd,
      debt_to_income,
      credit_score,
      loan_amount_usd,
      delinquencies_2y,
      employment_years
    FROM `${PROJECT_ID}.${BQ_DATASET}.fintech_credit_applications`
    LIMIT 10
  )
)
ORDER BY mean_squared_error DESC
LIMIT 10;

-- 5. Collaborative Filtering on Digital Media Ratings (`MATRIX_FACTORIZATION`)
--    Requires BigQuery Enterprise/Flex reservation for live training (dry-run safe on-demand)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_media_mf_explicit`
OPTIONS (
  model_type = 'MATRIX_FACTORIZATION',
  feedback_type = 'EXPLICIT',
  user_col = 'user_id',
  item_col = 'item_id',
  rating_col = 'rating',
  num_factors = 5,
  l2_reg = 0.1,
  max_iterations = 10
) AS
SELECT
  user_id,
  item_id,
  rating
FROM `${PROJECT_ID}.${BQ_DATASET}.media_user_ratings`;

SELECT *
FROM ML.RECOMMEND(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_media_mf_explicit`,
  (SELECT DISTINCT user_id FROM `${PROJECT_ID}.${BQ_DATASET}.media_user_ratings` LIMIT 3)
)
ORDER BY user_id, predicted_rating DESC
LIMIT 10;

CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_media_mf_implicit`
OPTIONS (
  model_type = 'MATRIX_FACTORIZATION',
  feedback_type = 'IMPLICIT',
  user_col = 'user_id',
  item_col = 'item_id',
  rating_col = 'watch_minutes',
  wals_alpha = 40.0,
  num_factors = 5,
  l2_reg = 0.1,
  max_iterations = 10
) AS
SELECT
  user_id,
  item_id,
  CAST(watch_minutes AS FLOAT64) AS watch_minutes
FROM `${PROJECT_ID}.${BQ_DATASET}.media_user_ratings`;

SELECT *
FROM ML.RECOMMEND(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_media_mf_implicit`,
  (SELECT DISTINCT user_id FROM `${PROJECT_ID}.${BQ_DATASET}.media_user_ratings` LIMIT 3)
)
LIMIT 10;

-- 6. External Model Import DDL Reference (Uncomment Once Artifacts Exist in GCS):
--    a) PyTorch / Scikit-Learn ONNX Import:
--       CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_onnx`
--       OPTIONS (model_type = 'ONNX', model_path = 'gs://${GCS_BUCKET}/models/credit_pipeline.onnx');
--    b) TensorFlow SavedModel Import (Tabular or ResNet/MobileNet Object Table Inference):
--       CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_tf`
--       OPTIONS (model_type = 'TENSORFLOW', model_path = 'gs://${GCS_BUCKET}/models/tf_saved_model/*');
--    c) TensorFlow Lite Import:
--       CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_tflite`
--       OPTIONS (model_type = 'TENSORFLOW_LITE', model_path = 'gs://${GCS_BUCKET}/models/credit_edge.tflite');
--    d) External XGBoost Booster Import:
--       CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_imported_xgboost`
--       OPTIONS (model_type = 'XGBOOST', model_path = 'gs://${GCS_BUCKET}/models/xgb_booster/*');

-- 7. Governance Audit: Inspect Training Convergence via ML.TRAINING_INFO
--    (For full dataset model inventory in Python, call `bigquery.Client.list_models(dataset_id)`.)
SELECT
  training_run,
  iteration,
  ROUND(loss, 4) AS training_loss,
  duration_ms
FROM ML.TRAINING_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_credit_segments_kmeans`)
ORDER BY iteration DESC
LIMIT 15;
