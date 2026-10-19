Recorded and synthetic LLM responses used by the offline `fixture` backend of `learnkit.llm`.

* One JSONL file per notebook family: `NN_topic.jsonl` (for example `05_llm_head.jsonl`).
* Each line: `{"key", "system", "prompt", "response", "input_tokens", "output_tokens", "latency_s", "model", "note"}`.
* Write entries with `learnkit.llm.add_fixture(prompt, response, system=..., fixture_set="NN_topic")`.
* Responses recorded from a live API (`LEARNKIT_RECORD_FIXTURES=1`) go to `recorded.jsonl` — review them before committing (no secrets, no personal data).
* **Synthetic** fixture sets (seeded simulations, `"model": "synthetic"`, with a `note` saying so) are produced by a
  deterministic generator committed next to them in [`generators/`](generators/), named `make_NN_topic.py`. Re-run it from
  `learning/` to rebuild the file byte for byte, for example
  `uv run --offline python shared/fixtures/llm/generators/make_02_ticket_router.py`.

| Fixture set | Used by | Records | Generator |
| :--- | :--- | ---: | :--- |
| `02_ticket_router.jsonl` | [`02-supervised-learning/06_supervised_learning_for_ai_engineers.ipynb`](../../../02-supervised-learning/06_supervised_learning_for_ai_engineers.ipynb) | 358 | [`make_02_ticket_router.py`](generators/make_02_ticket_router.py) |
| `03_intent_naming.jsonl` | [`03-unsupervised-learning/06_unsupervised_learning_for_ai_engineers.ipynb`](../../../03-unsupervised-learning/06_unsupervised_learning_for_ai_engineers.ipynb) | 74 | [`make_03_intent_naming.py`](generators/make_03_intent_naming.py) |
| `07_token_audit.jsonl` | [`07-tokenization/challenges/solutions/mini_project_reference.py`](../../../07-tokenization/challenges/solutions/mini_project_reference.py) | 291 | [`make_07_token_audit.py`](generators/make_07_token_audit.py) |
| `08_edu_quality.jsonl` | [`08-embeddings/06_embeddings_for_ai_engineers.ipynb`](../../../08-embeddings/06_embeddings_for_ai_engineers.ipynb) | 150 | [`make_08_edu_quality.py`](generators/make_08_edu_quality.py) |
| `09_preferences.jsonl` | [`09-reinforcement-learning/06_preferences_reward_models_and_dpo.ipynb`](../../../09-reinforcement-learning/06_preferences_reward_models_and_dpo.ipynb) | 140 | [`make_09_preferences.py`](generators/make_09_preferences.py) |
