-- ============================================================================
-- Exercise 01.4: Multimodal Quality Audit on GCS Object Tables
-- ============================================================================
-- TASK:
-- Write a query against `bq_ai_workshop.cymbal_product_images` (filtering to `size < 5000000`
-- and `content_type = 'image/png'`) that uses `AI.GENERATE` with `output_schema`
-- `'is_clear_product_photo BOOL, suggested_caption STRING'` on 5 images.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
SELECT
  uri,
  size,
  AI.GENERATE(
    ('Verify if this is a clear retail product photo and write a 1-sentence caption.', OBJ.GET_ACCESS_URL(ref, 'r')),
    connection_id => 'DEFAULT',
    endpoint => 'gemini-2.5-flash',
    output_schema => 'is_clear_product_photo BOOL, suggested_caption STRING'
  ) AS audit_result
FROM `bq_ai_workshop.cymbal_product_images` AS ref
WHERE content_type = 'image/png'
  AND size < 5000000
LIMIT 5;
