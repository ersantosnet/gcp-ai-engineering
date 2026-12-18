# Official Documentation & API References

Curated natural-link catalog of official public **Open Knowledge Format (OKF) v0.3** specifications, canonical repository artifacts, and **Google Cloud Knowledge Catalog** documentation supporting every module, Architecture Decision Record, lecture, cheatsheet, and hands-on lab in this workshop.

## Quick Navigation

- [Important CLI & Compliance Notices](#important-cli--compliance-notices)
- [Open Knowledge Format (OKF) v0.3 Portal & Specification](#open-knowledge-format-okf-v03-portal--specification)
- [OKF Canonical Repository & Upstream Bundles](#okf-canonical-repository--upstream-bundles)
- [Google Cloud Knowledge Catalog Documentation](#google-cloud-knowledge-catalog-documentation)
- [Related Repository Workshops & Primers](#related-repository-workshops--primers)

## Important CLI & Compliance Notices

> [!WARNING]
> **Scoped `@google-cloud/kcmd` vs. Unscoped `kcmd` Package Collision:** Google Cloud's Preview Context Set CLI uses the scoped package **`@google-cloud/kcmd`**, which is completely distinct from unrelated unscoped `kcmd` packages (for example, the GitHub TypeScript Apache Kafka CLI `cengler/kcmd`, and public npm distributions under unscoped `kcmd` can diverge). Never run unscoped `npx kcmd` or `curl` pipe-to-shell installers. This workshop executes Knowledge Catalog synchronization in pure Python (`dataplex_v1`) and provides a docs-only `command_builder()` preview with zero auto-executed Node or npm subprocesses.

> [!IMPORTANT]
> **Google Cloud Knowledge Catalog Preview Compliance Exclusions:** Preview **Knowledge Studio**, **Context Sets** (`type="context-set"`), and automated enrichment tasks currently **exclude** **VPC Service Controls (VPC-SC)**, **Customer-Managed Encryption Keys (CMEK)**, **Data Residency (DRZ)**, **Access Transparency (AXT)**, and **Assured Workloads** (FedRAMP, CJIS, IL4/IL5, HIPAA). Regulated workloads requiring any of these controls must use **GA Path A** (`EntryGroup` `okf-retail-v03`, custom `AspectType` `okf-concept-v03`, and bulk `metadataJobs`), enforced by `okf_lab.catalog_bridge.check_preview_compliance_gate()`.

## Open Knowledge Format (OKF) v0.3 Portal & Specification

- [OKF Home (`okf.md`)](https://okf.md/)
- [OKF Specification Portal (`okf.md/spec`)](https://okf.md/spec)
- [OKF Quickstart (`okf.md/quickstart`)](https://okf.md/quickstart)
- [OKF Reference Examples (`okf.md/examples`)](https://okf.md/examples)
- [OKF Tools Directory (`okf.md/tools`)](https://okf.md/tools)
- [OKF Validator Guide (`okf.md/validator`)](https://okf.md/validator)
- [OKF Agent Skills Guide (`okf.md/skill`)](https://okf.md/skill)
- [OKF Ecosystem Map (`okf.md/ecosystem-map`)](https://okf.md/ecosystem-map)
- [OKF Frequently Asked Questions (`okf.md/faq`)](https://okf.md/faq)
- [Contributing to OKF (`okf.md/contribute`)](https://okf.md/contribute)

## OKF Canonical Repository & Upstream Bundles

### Repository Root & Governance

- [Open Knowledge Format Repository](https://github.com/open-knowledge-format/open-knowledge-format)
- [`README.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/README.md)
- [`SPEC.md` (Normative OKF v0.3 Specification)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md)
- [`CONTRIBUTING.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/CONTRIBUTING.md)
- [`LICENSE.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/LICENSE.md)
- [`CODE_OF_CONDUCT.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/CODE_OF_CONDUCT.md)

### Connectors, Sample Recipes & Apache Ossie Use Case

- [Google Cloud Knowledge Catalog Connector (`connectors/gcp-knowledge-catalog.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/connectors/gcp-knowledge-catalog.md)
- [Apache Ossie Semantic Model Pairing (`usecases/ossie/README.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/usecases/ossie/README.md)
- [Bitcoin Public Dataset Sample (`samples/crypto_bitcoin/README.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/samples/crypto_bitcoin/README.md)
- [GA4 Merchandise Store Sample (`samples/ga4_merch_store/README.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/samples/ga4_merch_store/README.md)
- [Stack Overflow Archive Sample (`samples/stackoverflow/README.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/samples/stackoverflow/README.md)

### Upstream Agent Skills

- [`skills/okf-consume/SKILL.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/SKILL.md)
- [`skills/okf-consume/references/trust.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/references/trust.md)
- [`skills/okf-generate/SKILL.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/SKILL.md)
- [`skills/okf-generate/references/attested-computations.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/attested-computations.md)
- [`skills/okf-generate/references/frontmatter.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/frontmatter.md)
- [`skills/okf-generate/references/migration.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/migration.md)
- [`skills/okf-generate/references/templates.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/templates.md)

### Reference Bundle — `acme_retail`

- [`bundles/acme_retail/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/index.md)
- [`bundles/acme_retail/log.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/log.md)
- [`bundles/acme_retail/attesters/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/attesters/index.md)
- [`bundles/acme_retail/computations/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/index.md)
- [`bundles/acme_retail/computations/gross-margin-period.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/gross-margin-period.md)
- [`bundles/acme_retail/computations/revenue-ytd.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/computations/revenue-ytd.md)
- [`bundles/acme_retail/metrics/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/metrics/index.md)
- [`bundles/acme_retail/metrics/gross-margin.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/metrics/gross-margin.md)
- [`bundles/acme_retail/metrics/gross-margin-legacy.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/metrics/gross-margin-legacy.md)
- [`bundles/acme_retail/metrics/revenue.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/metrics/revenue.md)
- [`bundles/acme_retail/policies/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/policies/index.md)
- [`bundles/acme_retail/policies/margin-standard.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/policies/margin-standard.md)
- [`bundles/acme_retail/policies/revenue-recognition.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/policies/revenue-recognition.md)
- [`bundles/acme_retail/skills/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/skills/index.md)
- [`bundles/acme_retail/skills/run-on-bq.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/skills/run-on-bq.md)
- [`bundles/acme_retail/tables/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/tables/index.md)
- [`bundles/acme_retail/tables/orders.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/tables/orders.md)

### Reference Bundle — `crypto_bitcoin`

- [`bundles/crypto_bitcoin/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/index.md)
- [`bundles/crypto_bitcoin/datasets/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/datasets/index.md)
- [`bundles/crypto_bitcoin/datasets/crypto_bitcoin.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/datasets/crypto_bitcoin.md)
- [`bundles/crypto_bitcoin/references/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/references/index.md)
- [`bundles/crypto_bitcoin/references/joins/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/references/joins/index.md)
- [`bundles/crypto_bitcoin/references/joins/blocks___transactions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/references/joins/blocks___transactions.md)
- [`bundles/crypto_bitcoin/references/joins/inputs___transactions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/references/joins/inputs___transactions.md)
- [`bundles/crypto_bitcoin/references/joins/outputs___transactions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/references/joins/outputs___transactions.md)
- [`bundles/crypto_bitcoin/references/metrics/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/references/metrics/index.md)
- [`bundles/crypto_bitcoin/references/metrics/duplicate_transactions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/references/metrics/duplicate_transactions.md)
- [`bundles/crypto_bitcoin/tables/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/tables/index.md)
- [`bundles/crypto_bitcoin/tables/blocks.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/tables/blocks.md)
- [`bundles/crypto_bitcoin/tables/inputs.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/tables/inputs.md)
- [`bundles/crypto_bitcoin/tables/outputs.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/tables/outputs.md)
- [`bundles/crypto_bitcoin/tables/transactions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/crypto_bitcoin/tables/transactions.md)

### Reference Bundle — `ga4`

- [`bundles/ga4/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/index.md)
- [`bundles/ga4/datasets/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/datasets/index.md)
- [`bundles/ga4/datasets/ga4_obfuscated_sample_ecommerce.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/datasets/ga4_obfuscated_sample_ecommerce.md)
- [`bundles/ga4/references/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/index.md)
- [`bundles/ga4/references/metrics/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/index.md)
- [`bundles/ga4/references/metrics/acquired_users.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/acquired_users.md)
- [`bundles/ga4/references/metrics/frequently_active_users.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/frequently_active_users.md)
- [`bundles/ga4/references/metrics/google_acquired_cohorts.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/google_acquired_cohorts.md)
- [`bundles/ga4/references/metrics/highly_active_users.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/highly_active_users.md)
- [`bundles/ga4/references/metrics/n_day_active_users.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/n_day_active_users.md)
- [`bundles/ga4/references/metrics/n_day_inactive_users.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/n_day_inactive_users.md)
- [`bundles/ga4/references/metrics/purchasers.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/references/metrics/purchasers.md)
- [`bundles/ga4/tables/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/tables/index.md)
- [`bundles/ga4/tables/events_.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/ga4/tables/events_.md)

### Reference Bundle — `stackoverflow`

- [`bundles/stackoverflow/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/index.md)
- [`bundles/stackoverflow/datasets/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/datasets/index.md)
- [`bundles/stackoverflow/datasets/stackoverflow.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/datasets/stackoverflow.md)
- [`bundles/stackoverflow/references/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/index.md)
- [`bundles/stackoverflow/references/content_licenses.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/content_licenses.md)
- [`bundles/stackoverflow/references/post_types.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/post_types.md)
- [`bundles/stackoverflow/references/vote_types.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/vote_types.md)
- [`bundles/stackoverflow/references/joins/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/joins/index.md)
- [`bundles/stackoverflow/references/joins/comments__posts.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/joins/comments__posts.md)
- [`bundles/stackoverflow/references/joins/post_links__posts.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/joins/post_links__posts.md)
- [`bundles/stackoverflow/references/joins/posts__votes.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/joins/posts__votes.md)
- [`bundles/stackoverflow/references/joins/posts_answers__posts_questions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/joins/posts_answers__posts_questions.md)
- [`bundles/stackoverflow/references/metrics/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/metrics/index.md)
- [`bundles/stackoverflow/references/metrics/accepted_answer_rate.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/metrics/accepted_answer_rate.md)
- [`bundles/stackoverflow/references/metrics/bad_question_flag_ratio.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/references/metrics/bad_question_flag_ratio.md)
- [`bundles/stackoverflow/tables/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/index.md)
- [`bundles/stackoverflow/tables/badges.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/badges.md)
- [`bundles/stackoverflow/tables/comments.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/comments.md)
- [`bundles/stackoverflow/tables/post_history.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/post_history.md)
- [`bundles/stackoverflow/tables/post_links.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/post_links.md)
- [`bundles/stackoverflow/tables/posts_answers.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_answers.md)
- [`bundles/stackoverflow/tables/posts_moderator_nomination.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_moderator_nomination.md)
- [`bundles/stackoverflow/tables/posts_orphaned_tag_wiki.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_orphaned_tag_wiki.md)
- [`bundles/stackoverflow/tables/posts_privilege_wiki.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_privilege_wiki.md)
- [`bundles/stackoverflow/tables/posts_questions.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_questions.md)
- [`bundles/stackoverflow/tables/posts_tag_wiki.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_tag_wiki.md)
- [`bundles/stackoverflow/tables/posts_tag_wiki_excerpt.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_tag_wiki_excerpt.md)
- [`bundles/stackoverflow/tables/posts_wiki_placeholder.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/posts_wiki_placeholder.md)
- [`bundles/stackoverflow/tables/stackoverflow_posts.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/stackoverflow_posts.md)
- [`bundles/stackoverflow/tables/tags.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/tags.md)
- [`bundles/stackoverflow/tables/users.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/users.md)
- [`bundles/stackoverflow/tables/votes.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/stackoverflow/tables/votes.md)

### Reference Agent Source & Prompts (`src/reference_agent/`)

- [`src/reference_agent/__init__.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/__init__.py)
- [`src/reference_agent/__main__.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/__main__.py)
- [`src/reference_agent/agent.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/agent.py)
- [`src/reference_agent/cli.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/cli.py)
- [`src/reference_agent/runner.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/runner.py)
- [`src/reference_agent/bundle/__init__.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/__init__.py)
- [`src/reference_agent/bundle/document.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/document.py)
- [`src/reference_agent/bundle/index.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/index.py)
- [`src/reference_agent/bundle/paths.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/paths.py)
- [`src/reference_agent/bundle/synthesizer.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/synthesizer.py)
- [`src/reference_agent/prompts/reference_instruction.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/prompts/reference_instruction.md)
- [`src/reference_agent/prompts/web_ingestion_instruction.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/prompts/web_ingestion_instruction.md)
- [`src/reference_agent/sources/__init__.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/sources/__init__.py)
- [`src/reference_agent/sources/base.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/sources/base.py)
- [`src/reference_agent/sources/bigquery.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/sources/bigquery.py)
- [`src/reference_agent/tools/__init__.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/tools/__init__.py)
- [`src/reference_agent/tools/bundle_tools.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/tools/bundle_tools.py)
- [`src/reference_agent/tools/context.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/tools/context.py)
- [`src/reference_agent/tools/source_tools.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/tools/source_tools.py)
- [`src/reference_agent/tools/web_tools.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/tools/web_tools.py)
- [`src/reference_agent/viewer/__init__.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/viewer/__init__.py)
- [`src/reference_agent/viewer/generator.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/viewer/generator.py)
- [`src/reference_agent/web/__init__.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/web/__init__.py)
- [`src/reference_agent/web/fetcher.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/web/fetcher.py)

## Google Cloud Knowledge Catalog Documentation

### Context Sets, OKF & Knowledge Studio

- [`knowledge-catalog/docs`](https://docs.cloud.google.com/knowledge-catalog/docs)
- [`introduction`](https://docs.cloud.google.com/knowledge-catalog/docs/introduction)
- [`about-context`](https://docs.cloud.google.com/knowledge-catalog/docs/about-context)
- [`context-sets`](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [`manage-context-sets`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets)
- [`curate-context-sets-data-agent-kit`](https://docs.cloud.google.com/knowledge-catalog/docs/curate-context-sets-data-agent-kit)
- [`knowledge-studio`](https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio)
- [`about-enrichment-tasks`](https://docs.cloud.google.com/knowledge-catalog/docs/about-enrichment-tasks)
- [`create-enrichment-tasks`](https://docs.cloud.google.com/knowledge-catalog/docs/create-enrichment-tasks)
- [`manage-enrichment-tasks`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-enrichment-tasks)
- [`manage-enrichment-runs`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-enrichment-runs)
- [`configure-enrichment-prerequisites`](https://docs.cloud.google.com/knowledge-catalog/docs/configure-enrichment-prerequisites)
- [`configure-enrichment-connectors`](https://docs.cloud.google.com/knowledge-catalog/docs/configure-enrichment-connectors)
- [`build-agent-to-enrich-metadata`](https://docs.cloud.google.com/knowledge-catalog/docs/build-agent-to-enrich-metadata)
- [`use-antigravity-cli-agent-to-test-data-context`](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context)
- [`establish-foundational-data-context`](https://docs.cloud.google.com/knowledge-catalog/docs/establish-foundational-data-context)

### Aspects, Entries, Naming, Search & LookupContext

- [`about-aspects`](https://docs.cloud.google.com/knowledge-catalog/docs/about-aspects)
- [`system-aspect-types`](https://docs.cloud.google.com/knowledge-catalog/docs/system-aspect-types)
- [`enrich-entries-metadata`](https://docs.cloud.google.com/knowledge-catalog/docs/enrich-entries-metadata)
- [`add-metadata-quickstart`](https://docs.cloud.google.com/knowledge-catalog/docs/add-metadata-quickstart)
- [`ingest-custom-sources`](https://docs.cloud.google.com/knowledge-catalog/docs/ingest-custom-sources)
- [`guidelines-resources`](https://docs.cloud.google.com/knowledge-catalog/docs/guidelines-resources)
- [`fully-qualified-names`](https://docs.cloud.google.com/knowledge-catalog/docs/fully-qualified-names)
- [`about-search`](https://docs.cloud.google.com/knowledge-catalog/docs/about-search)
- [`keyword-search`](https://docs.cloud.google.com/knowledge-catalog/docs/keyword-search)
- [`search-assets`](https://docs.cloud.google.com/knowledge-catalog/docs/search-assets)
- [`search-syntax`](https://docs.cloud.google.com/knowledge-catalog/docs/search-syntax)
- [`retrieve-data-context`](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context)
- [`explore-data-assets`](https://docs.cloud.google.com/knowledge-catalog/docs/explore-data-assets)

### Glossaries, EntryLinks & Data Products

- [`quickstart-business-glossary`](https://docs.cloud.google.com/knowledge-catalog/docs/quickstart-business-glossary)
- [`manage-glossaries`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-glossaries)
- [`entries-relationship`](https://docs.cloud.google.com/knowledge-catalog/docs/entries-relationship)
- [`data-relationships`](https://docs.cloud.google.com/knowledge-catalog/docs/data-relationships)
- [`manage-entry-links`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-links)
- [`manage-entry-link-types`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-entry-link-types)
- [`data-products-overview`](https://docs.cloud.google.com/knowledge-catalog/docs/data-products-overview)
- [`create-data-products`](https://docs.cloud.google.com/knowledge-catalog/docs/create-data-products)
- [`manage-data-products`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-data-products)
- [`use-data-products`](https://docs.cloud.google.com/knowledge-catalog/docs/use-data-products)

### Metadata Jobs, Feeds, Change Requests & Insights

- [`import-metadata`](https://docs.cloud.google.com/knowledge-catalog/docs/import-metadata)
- [`export-metadata`](https://docs.cloud.google.com/knowledge-catalog/docs/export-metadata)
- [`metadata-change-feeds-overview`](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview)
- [`receive-metadata-notifications`](https://docs.cloud.google.com/knowledge-catalog/docs/receive-metadata-notifications)
- [`troubleshoot-metadata-change-feeds`](https://docs.cloud.google.com/knowledge-catalog/docs/troubleshoot-metadata-change-feeds)
- [`metadata-change-workflows`](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows)
- [`request-batch-metadata-changes`](https://docs.cloud.google.com/knowledge-catalog/docs/request-batch-metadata-changes)
- [`manage-requests`](https://docs.cloud.google.com/knowledge-catalog/docs/manage-requests)
- [`data-insights-structured-data`](https://docs.cloud.google.com/knowledge-catalog/docs/data-insights-structured-data)
- [`use-data-insights-structured-data`](https://docs.cloud.google.com/knowledge-catalog/docs/use-data-insights-structured-data)
- [`monitor-insights-token-usage`](https://docs.cloud.google.com/knowledge-catalog/docs/monitor-insights-token-usage)

### Hosted Remote MCP & MCP Toolbox

- [`mcp-overview`](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [`use-remote-mcp`](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp)
- [`pre-built-tools-with-mcp-toolbox`](https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox)
- [`use-lineage-mcp`](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp)
- [`use-lineage-mcp-toolbox`](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp-toolbox)
- [`reference/mcp`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp)
- [`reference/data-lineage/mcp`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp)
- [`reference/mcp/tools_list/search_entries`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/search_entries)
- [`reference/mcp/tools_list/lookup_context`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/lookup_context)
- [`reference/mcp/tools_list/lookup_entry`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/lookup_entry)
- [`reference/data-lineage/mcp/tools_list/search_lineage`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp/tools_list/search_lineage)

### IAM, Quotas, Compliance & REST/RPC API References

- [`iam-and-access-control`](https://docs.cloud.google.com/knowledge-catalog/docs/iam-and-access-control)
- [`iam-roles`](https://docs.cloud.google.com/knowledge-catalog/docs/iam-roles)
- [`iam-permissions`](https://docs.cloud.google.com/knowledge-catalog/docs/iam-permissions)
- [`quotas`](https://docs.cloud.google.com/knowledge-catalog/docs/quotas)
- [`security-privacy-compliance`](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance)
- [`cmek`](https://docs.cloud.google.com/knowledge-catalog/docs/cmek)
- [`vpc-sc`](https://docs.cloud.google.com/knowledge-catalog/docs/vpc-sc)
- [`locations`](https://docs.cloud.google.com/knowledge-catalog/docs/locations)
- [`terraform`](https://docs.cloud.google.com/knowledge-catalog/docs/terraform)
- [`reference/rest/v1/projects.locations/lookupContext`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations/lookupContext)
- [`reference/rest/v1/projects.locations.entryGroups/create`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.entryGroups/create)
- [`reference/rest/v1/projects.locations.aspectTypes/create`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.aspectTypes/create)
- [`reference/rest/v1/projects.locations.metadataJobs/create`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.metadataJobs/create)
- [`reference/rest/v1/projects.locations.metadataFeeds/create`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.metadataFeeds/create)
- [`reference/rest/v1/projects.locations.changeRequests`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rest/v1/projects.locations.changeRequests)
- [`reference/rpc/google.cloud.dataplex.v1`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rpc/google.cloud.dataplex.v1)

## Related Repository Workshops & Primers

- [Workshop Hub (`workshops/open-knowledge-format/README.md`)](../README.md)
- [Knowledge Catalog, Conversational Analytics & Context-Aware AI Agents](../../knowledge-catalog-conversational-ai/README.md) (including [Lesson 02.4 on OKF v0.2 Context Sets](../../knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md))
- [AI-Native Harness Engineering](../../ai-native-harness-engineering/README.md)
- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0.
