# Instructor Slide Decks — Google ADK Agents CLI

Three Marp-compatible Markdown slide decks covering all five modules, `reference_app/`, and the Ops Console (`console/` on `127.0.0.1:8087`) for **Google ADK Agents CLI** (Stage 4 of the **TheLook analyst** production lifecycle on `google-adk==2.15.0` and `google-agents-cli==1.15.0`). Each deck provides 12 structured slides aligned with both the 2-day standard schedule (`9–11 hours`) and the 1-day express schedule (`6.5 hours`).

- **Quick Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [References](../references/README.md)

## Slide Deck Index

| # | Marp Deck File | Modules Covered | Suggested Delivery Time | Companion Hubs |
| :-: | :--- | :---: | :---: | :--- |
| **01** | [`01_scaffolding_skills_and_quality_flywheel_deck.md`](./01_scaffolding_skills_and_quality_flywheel_deck.md) | M01–M02 (`l01_1`–`l02_3`) | `3.5–4.0 hours` (Day 1 AM) | [Lectures 01–02](../lectures/README.md), [Cheatsheets 01–02](../cheatsheets/README.md) |
| **02** | [`02_terraform_wif_cicd_and_multi_target_deploy_deck.md`](./02_terraform_wif_cicd_and_multi_target_deploy_deck.md) | M03–M04 (`l03_1`–`l04_3`) | `3.0–3.5 hours` (Day 1 PM / Day 2 AM) | [Lectures 03–04](../lectures/README.md), [Cheatsheet 03](../cheatsheets/03_terraform_wif_cicd_and_deployment_targets.md) |
| **03** | [`03_publish_observability_finops_and_ops_console_deck.md`](./03_publish_observability_finops_and_ops_console_deck.md) | M05 (`l05_1`–`l05_5`) + `console/` | `3.0–3.5 hours` (Day 2 PM) | [Lecture 05](../lectures/05_publish_observability_online_eval_and_finops.md), [Cheatsheets 04–05](../cheatsheets/README.md) |

## Exporting Slides to HTML or PDF with Marp CLI

Render any deck locally to standalone HTML or PDF using `@marp-team/marp-cli` (write exported binaries to `/tmp` or a git-ignored directory so binary files are never committed):

```bash
# Render Deck 01 to standalone HTML
npx @marp-team/marp-cli@latest workshops/google-adk-agentcli/slides/01_scaffolding_skills_and_quality_flywheel_deck.md -o /tmp/adk_agentcli_deck01.html

# Export all three Stage 4 decks to PDF
npx @marp-team/marp-cli@latest workshops/google-adk-agentcli/slides/01_scaffolding_skills_and_quality_flywheel_deck.md --pdf -o /tmp/adk_agentcli_deck01.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-agentcli/slides/02_terraform_wif_cicd_and_multi_target_deploy_deck.md --pdf -o /tmp/adk_agentcli_deck02.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-agentcli/slides/03_publish_observability_finops_and_ops_console_deck.md --pdf -o /tmp/adk_agentcli_deck03.pdf
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
