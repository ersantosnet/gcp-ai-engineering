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
-- Lesson 04.5 (Solution): Digital Media User Segmentation (KMEANS + PCA)
-- Namespace: `solution_` model prefixes (isolated from `demo_`)
-- ============================================================================

-- 1. Train Standardized K-Means++ Segmentation on Digital Media Viewer Profiles
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_media_users_kmeans`
OPTIONS (
  model_type = 'KMEANS',
  num_clusters = 3,
  kmeans_init_method = 'KMEANS++',
  distance_type = 'EUCLIDEAN',
  standardize_features = TRUE,
  max_iterations = 20
) AS
SELECT
  COUNT(*) AS interaction_count,
  SUM(watch_minutes) AS total_watch_minutes,
  AVG(rating) AS avg_rating,
  COUNT(DISTINCT genre) AS distinct_genres
FROM `${PROJECT_ID}.${BQ_DATASET}.media_user_ratings`
GROUP BY user_id;

-- 2. Evaluate Davies-Bouldin Index & Inspect Cluster Centroids
SELECT
  davies_bouldin_index,
  mean_squared_distance
FROM ML.EVALUATE(MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_media_users_kmeans`);

SELECT
  centroid_id,
  feature,
  ROUND(numerical_value, 4) AS numerical_value
FROM ML.CENTROIDS(MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_media_users_kmeans`)
ORDER BY centroid_id, feature;

-- 3. Fit Scaled PCA (`num_principal_components = 2`) & Audit Explained Variance
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_media_users_pca`
OPTIONS (
  model_type = 'PCA',
  num_principal_components = 2,
  scale_features = TRUE
) AS
SELECT
  COUNT(*) AS interaction_count,
  SUM(watch_minutes) AS total_watch_minutes,
  AVG(rating) AS avg_rating,
  COUNT(DISTINCT genre) AS distinct_genres
FROM `${PROJECT_ID}.${BQ_DATASET}.media_user_ratings`
GROUP BY user_id;

SELECT
  principal_component_id,
  ROUND(eigenvalue, 4) AS eigenvalue,
  ROUND(explained_variance_ratio, 4) AS explained_variance_ratio
FROM ML.PRINCIPAL_COMPONENT_INFO(MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_media_users_pca`)
ORDER BY principal_component_id;
