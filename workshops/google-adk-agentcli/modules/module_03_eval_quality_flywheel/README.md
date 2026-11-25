# Moved: `modules/module_03_eval_quality_flywheel`

This legacy module folder has expanded into **Module 02: The Quality Flywheel, Evaluation & GEPA Optimization** under the modular ADK 2.15 and `agents-cli==1.15.0` layout:

- **Primary Replacement:** [`m02_quality_flywheel/l02_1_eval_datasets_and_metrics/`](../../m02_quality_flywheel/l02_1_eval_datasets_and_metrics/README.md)
- **Eval Compare, Synthesize & Submit:** [`m02_quality_flywheel/l02_2_eval_compare_and_synthesize/`](../../m02_quality_flywheel/l02_2_eval_compare_and_synthesize/README.md)
- **GEPA Prompt & Skill Optimization:** [`m02_quality_flywheel/l02_3_optimize_with_gepa/`](../../m02_quality_flywheel/l02_3_optimize_with_gepa/README.md)
- **Module Overview:** [`m02_quality_flywheel/README.md`](../../m02_quality_flywheel/README.md)
- **Workshop Home:** [`README.md`](../../README.md)

The upgraded module replaces legacy evaluation keys and hardcoded pass rates with canonical `eval_cases` (Shape A + Shape B N+1), all 17 built-in `agents-cli==1.15.0` metrics, `--fail-under` CI gates, `agents-cli eval compare`, and budget-guarded GEPA optimization (`optimizer_model="gemini-3.8-flash"`).

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
