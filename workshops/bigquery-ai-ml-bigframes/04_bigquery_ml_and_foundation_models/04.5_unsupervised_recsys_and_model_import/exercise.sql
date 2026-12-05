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
-- Lesson 04.5 (Exercise): Digital Media User Segmentation (KMEANS + PCA) & RecSys
-- Objective:
--   1. Aggregate `media_user_ratings` per `user_id` (sessions, total watch minutes,
--      average rating, distinct genres watched).
--   2. Train `exercise_media_users_kmeans` (`num_clusters = 3`, `standardize_features = TRUE`)
--      and inspect Davies-Bouldin Index (`ML.EVALUATE`) and `ML.CENTROIDS`.
--   3. Train `exercise_media_users_pca` (`num_principal_components = 2`, `scale_features = TRUE`)
--      and inspect `ML.PRINCIPAL_COMPONENT_INFO`.
--   4. Author an `ONNX` / `TENSORFLOW` import plan verified against GCS URI rules.
-- ============================================================================

-- Starter Verification: Aggregate Digital Media Engagement Profile per User
SELECT
  user_id,
  COUNT(*) AS interaction_count,
  SUM(watch_minutes) AS total_watch_minutes,
  ROUND(AVG(rating), 2) AS avg_rating,
  COUNT(DISTINCT genre) AS distinct_genres
FROM `${PROJECT_ID}.${BQ_DATASET}.media_user_ratings`
GROUP BY user_id
ORDER BY total_watch_minutes DESC
LIMIT 10;

-- TODO: Add CREATE OR REPLACE MODEL KMEANS + ML.EVALUATE + ML.CENTROIDS and
-- CREATE OR REPLACE MODEL PCA + ML.PRINCIPAL_COMPONENT_INFO over user aggregates.
