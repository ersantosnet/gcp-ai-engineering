-- ============================================================================
-- Reference Solution (04_multimodal_object_tables_and_remote_functions)
-- ============================================================================
-- ============================================================================
SELECT
  uri,
  size,
  AI.GENERATE(
    ('Verify if this is a clear retail product photo and write a 1-sentence caption.', OBJ.GET_ACCESS_URL(ref, 'r')),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'is_clear_product_photo BOOL, suggested_caption STRING'
  ) AS audit_result
FROM `bq_ai_workshop.cymbal_product_images` AS ref
WHERE content_type = 'image/png'
  AND size < 5000000
LIMIT 5;
