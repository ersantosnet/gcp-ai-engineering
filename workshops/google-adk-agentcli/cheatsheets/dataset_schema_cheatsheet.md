# 📋 Evaluation Dataset Schema Cheatsheet

Reference guide for writing `EvaluationDataset` JSON files used by `agents-cli eval`.

---

## 📝 1. Single-Turn Evaluation Schema

```json
{
  "name": "Single-Turn Tool Use Dataset",
  "description": "Validates that the agent correctly calls the tax calculator tool.",
  "cases": [
    {
      "id": "tax_calculation_standard",
      "turns": [
        {
          "input": "Calculate sales tax for $150 in Austin, TX.",
          "expected_tool_calls": [
            {
              "name": "calculate_sales_tax",
              "args": {
                "amount": 150.0,
                "city": "Austin",
                "state": "TX"
              }
            }
          ],
          "expected_output": "The total sales tax for $150 in Austin, TX is $12.38.",
          "rubric": "Response must provide exact dollar amount of $12.38 and mention the 8.25% Austin tax rate."
        }
      ]
    }
  ]
}
```

---

## 🔄 2. Multi-Turn Evaluation Schema

```json
{
  "name": "Multi-Turn Conversational Session",
  "description": "Tests cross-turn memory and state retention.",
  "cases": [
    {
      "id": "multi_turn_booking",
      "turns": [
        {
          "input": "I need to book a flight to Seattle next Monday.",
          "expected_tool_calls": [
            {
              "name": "search_flights",
              "args": { "destination": "Seattle" }
            }
          ]
        },
        {
          "input": "Book the earliest morning option.",
          "expected_tool_calls": [
            {
              "name": "confirm_flight_booking",
              "args": { "flight_number": "SEA-101" }
            }
          ],
          "expected_output": "Confirmed reservation for SEA-101 departing at 07:15 AM."
        }
      ]
    }
  ]
}
```

---

## ⚖️ 3. Built-In Evaluation Metrics

| Metric Identifier | Description | Best Used For |
|---|---|---|
| `trajectory_match` | Verifies that exact tool names and required arguments were called in sequence. | Deterministic API integrations |
| `semantic_similarity` | Evaluates cosine embedding distance between actual response and `expected_output`. | Fact-based question answering |
| `rubric_score` | Uses an LLM judge to evaluate actual response against custom natural-language guidelines. | Tone, completeness, policy checks |
| `hallucination_detection` | Detects claims made by the model unsupported by retrieved grounding context. | RAG and document search agents |
| `safety_guardrail` | Scans outputs for PII leaks, prompt injection echoes, and harmful content. | Enterprise customer-facing agents |
