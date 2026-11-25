# TheLook Evaluation Datasets

This directory stores canonical `agents-cli==1.15.0` evaluation datasets using the
top-level `eval_cases` array schema:

- **`thelook_eval_dataset.json`** — 4-case single-turn Shape A benchmark (`prompt` as
  `genai.types.Content` + `context` + `reference.response`) covering BigQuery revenue
  rankings and all three return-policy outcomes (`thelook_top_categories`,
  `thelook_return_standard`, `thelook_return_high_value`,
  `thelook_followup_return_window`), paired with `tests/eval/eval_config.yaml` and used
  as `train_dataset` in `tests/eval/optimization_config.json`.
- **`basic-dataset.json`** — Disjoint 3-case single-turn Shape A validation split
  (`thelook_val_revenue_leaders`, `thelook_val_return_boundary_30d`,
  `thelook_val_return_supervisor_510`) matching the default `agents-cli eval generate`
  path and used as `validation_dataset` in `tests/eval/optimization_config.json`.
- **`thelook_multiturn_dataset.json`** — 2-case multi-turn Shape B N+1 benchmark
  (`agent_data.turns` with `ConversationTurn` and `AgentEvent` entries ending on a
  trailing `user` event), paired with `tests/eval/eval_multiturn_config.yaml`.
