# Moved: `modules/module_00_skills_onboarding`

This legacy module folder has moved to the modular ADK 2.15 and `agents-cli==1.15.0` curriculum layout:

- **New Location:** [`m01_spec_driven_scaffolding/l01_1_skills_and_environment/`](../../m01_spec_driven_scaffolding/l01_1_skills_and_environment/README.md)
- **Module Overview:** [`m01_spec_driven_scaffolding/README.md`](../../m01_spec_driven_scaffolding/README.md)
- **Reference App:** [`reference_app/README.md`](../../reference_app/README.md)
- **Workshop Home:** [`README.md`](../../README.md)

The upgraded lesson drives a fresh temporary copy of `reference_app/` using the 6-stage `demo.py` harness (live by default on Google Cloud, deterministic `--offline` CI mode), validates the open Agent Skill (`agentskills.io`) loaded via `load_skill_from_dir()` + `SkillToolset`, and checks `agents-cli==1.15.0` preflight readiness.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
