# Marp Slide Decks (`google-adk-advanced`)

Three presenter-ready **Marp** slide decks (12 slides each) accompanying **Stage 3: TheLook Governed Data Agent on Gemini Enterprise Agent Platform** (`google-adk==2.15.0`).

- **Navigation:** [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lectures](../lectures/README.md) | [Architectures](../architectures/README.md) | [Cheatsheets](../cheatsheets/README.md) | [References](../references/README.md)

## Slide Deck Index

| # | Deck File | Modules Covered | Delivery Window (2-Day Standard) | Companion Cheatsheets |
| :-: | :--- | :---: | :--- | :--- |
| **01** | [`01_durable_agents_and_enterprise_protocols_deck.md`](./01_durable_agents_and_enterprise_protocols_deck.md) | M01–M02 (`l01_1`–`l02_4`) | Day 1 Morning (`4.0 h`) | [Cheatsheet 01](../cheatsheets/01_app_runconfig_resumability_and_base_agent.md) · [Cheatsheet 02](../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md) |
| **02** | [`02_context_plugins_sandboxes_and_knowledge_backends_deck.md`](./02_context_plugins_sandboxes_and_knowledge_backends_deck.md) | M03–M04 (`l03_1`–`l04_5`) | Day 1 Afternoon (`3.5 h`) | [Cheatsheet 03](../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md) · [Cheatsheet 04](../cheatsheets/04_agent_runtime_service_uris_and_knowledge_backends.md) |
| **03** | [`03_zero_trust_governance_multimodal_and_capstone_deck.md`](./03_zero_trust_governance_multimodal_and_capstone_deck.md) | M05–M07 (`l05_1`–`l07_2`) + `studio/` | Day 2 Full Day (`6.5 h`) | [Cheatsheet 05](../cheatsheets/05_identity_registry_and_agent_gateway_matrix.md) · [Cheatsheet 06](../cheatsheets/06_model_armor_layers_and_endpoints.md) · [Cheatsheet 07](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) |

## Rendering HTML or PDF Slides with Marp CLI

Render any deck locally to standalone HTML or PDF slides before cohort delivery (write exported artifacts outside the repository or clean up before committing):

```bash
# Export Deck 01 to PDF
npx @marp-team/marp-cli@latest workshops/google-adk-advanced/slides/01_durable_agents_and_enterprise_protocols_deck.md -o /tmp/adk_adv_deck01.pdf

# Export Deck 02 to HTML
npx @marp-team/marp-cli@latest workshops/google-adk-advanced/slides/02_context_plugins_sandboxes_and_knowledge_backends_deck.md -o /tmp/adk_adv_deck02.html

# Export Deck 03 to PDF
npx @marp-team/marp-cli@latest workshops/google-adk-advanced/slides/03_zero_trust_governance_multimodal_and_capstone_deck.md -o /tmp/adk_adv_deck03.pdf
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
