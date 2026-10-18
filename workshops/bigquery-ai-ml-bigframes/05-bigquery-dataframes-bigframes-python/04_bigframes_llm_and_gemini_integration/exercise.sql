-- ============================================================================
-- Exercise 05.4: GeminiTextGenerator in Python BigFrames (`solution.py`)
-- ============================================================================
-- Python BigFrames Reference Solution:
--
-- import bigframes.pandas as bpd
-- from bigframes.ml.llm import GeminiTextGenerator
--
-- bpd.options.bigquery.ordering_mode = "partial"
-- tickets_df = bpd.read_gbq("bq_ai_workshop.support_tickets")
-- tickets_df["prompt"] = "Provide a 10-word root cause summary for: " + tickets_df["ticket_text"]
--
-- gemini = GeminiTextGenerator(model_name="gemini-3.8-flash")
-- result_df = gemini.predict(tickets_df[["ticket_id", "prompt"]])
-- print(result_df.peek(5))

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
