---
marp: true
theme: default
paginate: true
header: "Open Knowledge Format (OKF v0.3) — Day 2 Deck"
footer: "Copyright 2026 Eri Santos · Apache-2.0"
---

# Validation, Attestation & Knowledge Catalog
### Day 2: Scanning, Reference Bundles, Deterministic SQL & Enterprise Sync

**Author:** Eri Santos
**Modules Covered:** `M03` Validation & Bundles · `M04` Attested Computations · `M05` Knowledge Catalog Integration

---

## Deterministic Validation & Ecosystem Linters (`03.1`)

CI gates keep Markdown bundles structurally sound without running an LLM:

- **`okf_lab/validator.py` (`validate.py --json --strict`):**
  - **Errors (`E100`–`E230`):** Parse/cap errors, frontmatter on subdir `index.md` (`E201`) or `log.md` (`E202`), missing `generated.by`/`verified[].at`/`sources[].resource`/`runtime`, escaping links, `superseded_by` cycles.
  - **Warnings (`W*`):** `W120` non-concept `.md` (`README.md`), `W130` broken relative link, `W140` `superseded_by` on non-deprecated, `W150` non-standard key hint.
  - **Info (`I*`):** `I204` historical verification, `I205` stale concept, `I206` incomplete attestation contract.
- **Ecosystem Linters:**
  - **`okflint`:** `Core` (`F001`–`F002`, `R001`–`R002`), `Profile` (`F101`–`F106`, `S101`–`S102`), `Hygiene` (`L001`–`L003`, `S201`, `R201`, `F201`).
  - **`okf-cli` (rierek):** `35` `okf/*` spec rules (`34` mapped + `okf/bundle/version`) + `26` `kc/*` catalog rules.
  - **`OKF-Schema`:** Per-`type` `_schema/` validation.

---

## Progressive Disclosure & 7-Flag Bundle Scanning (`03.2`)

Loading an entire bundle into a prompt burns tokens and confuses models. OKF separates **known knowns** (zero embedding latency) from fuzzy search:

1. Read root `index.md` (title, description, subdirectory map).
2. Hop one directory level at a time via subdirectory `index.md`.
3. Filter deterministically with `scan.py`:
   - `--type`, `--tag`, `--grep`, `--current`, `--stale`, `--deprecated`, `--unverified`, `--json`, `--budget`.
4. Pack context greedily in `O(k log k + n)` (`pack_context_budget`): always keep root `index.md`, then rank remaining entries by conflict precedence and hop distance until `context_budget` fills.

---

## Real-World Reference Bundles & Data Quirks (`03.3`)

Four upstream bundles teach concrete warehouse edge cases captured in `data/bundles/`:

| Bundle | Critical Domain Quirk Captured in OKF |
| :--- | :--- |
| **`acme_retail`** | Full COGS requires **4 components**: `product_cost` (inner `JOIN`) + `fulfillment_cost`, `shipping_cost`, `payment_fee` (`LEFT JOIN`s). |
| **`ga4`** | Date-sharded tables collapsed by `_SHARD_SUFFIX_RE` (`^(?P<prefix>.+?)(?P<suffix>\d{6,8})$`); queries use `_TABLE_SUFFIX` and `UNNEST(event_params)` / `CROSS JOIN T.event_params`. |
| **`crypto_bitcoin`** | `1 BTC = 100,000,000 Satoshis` (`/ 100000000.0`) and `BIP-0030` duplicate transaction hashes. |
| **`stackoverflow`** | Static archive last updated **`2022-11-25`**; `posts_questions.tags` uses pipe `\|` delimiters vs. `<python><sql>` angle-bracket format in other tables. |

---

## Zero-CDN Offline SVG Graph Viewer & Blast Radius (`03.4`)

Upstream `viz.html` loads external Cytoscape.js and `marked` CDNs. Workshop #14 replaces them with a **server-free, zero-CDN** offline SVG generator (`okf_lab/viewer.py`, Control `F-05`):

- **Strict hash-based CSP (`STRICT_VIEWER_CSP`):** `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-...'; style-src 'sha256-...'; img-src data:; base-uri 'none'; form-action 'none';">` (deterministic SHA-256 hashes, zero `'unsafe-inline'`).
- **Script-breakout escaping:** Escapes `<`, `>`, `&`, `\u2028`, `\u2029` inside embedded JSON.
- **Strict URI allowlist:** Permits only `https://` and normalized in-bundle relative paths (blocks `javascript:`, `data:`, `vbscript:`, `file:`, `http:`, `//`, `..`).
- **DOM-safe rendering:** Uses `createElementNS` and `textContent` exclusively (zero `.innerHTML`, zero `alert()`/`confirm()`/`prompt()`).
- **Graph analysis:** BFS `compute_blast_radius()` finds upstream dependencies, downstream impacted concepts, and orphan nodes (`in_degree == 0`).

---

## Attested Computations: Definition vs. Execution (`04.1`–`04.2`)

A `human-reviewed` metric doc proves the *definition* is right — it does **not** prove the number an agent printed came from that SQL.

```text
Discover Concept -> Supply Typed @params Only -> Execute on BigQuery (50 MiB cap) -> Ephemeral Receipt -> Deterministic sql_equality Attester -> Gate Output
```

- **Sole normative type:** `type: Attested Computation` (`runtime`, `parameters`, inline `## Computation` or external path, `executor`, `attester`).
- **Execution guardrails (`run-on-bq`):**
  - Strictly named BigQuery `@param` binding (zero string interpolation).
  - Strict allowlists for `project` (`BQ_PROJECT_RE`) and `dataset`/`table`/`column` (`BQ_IDENTIFIER_RE`).
  - `useLegacySql: false`, `okf_concept` FinOps label, `maximum_bytes_billed >= 52_428_800` (`50 MiB`).
  - Only `bigquery` is executable; `python`, `postgres`, `dbt`, `looker` stay inspect-only declarations.
  - Receipts stay strictly ephemeral (`receipts/`, git-ignored; never saved inside the bundle).

---

## Deterministic `O(n)` SQL Attester & 6 Break-It Attacks (`04.3`–`04.4`)

`okf_lab/attestation.py` verifies **provenance** and **fidelity** without an LLM:

1. **Linear-time `O(n)` finite-state GoogleSQL tokenizer (`<= 64 KB`):** Strips `#`, `--`, `/* */` across `\r`/`\n`, parses `'''`/`"""`/backticks, blocks multi-statement `;`, DML/DDL keywords, and `INFORMATION_SCHEMA` (both bare and backticked). Zero backtracking regexes.
2. **Authoritative job re-read:** Fetches `bq_client.get_job(receipt["job_id"])` — never trusts `receipt["executed_sql"]` or agent prose. Checks `job.state == "DONE"`, `job.project == expected_project`, canonical SQL equality, parameter equality, and result row equality.
3. **6 Break-It attacks defeated fail-closed:**
   - Dropped COGS `LEFT JOIN` (`fulfillment`/`shipping`/`payment`)
   - Staging table swap
   - Extra `WHERE` filter
   - Spoofed display figure
   - `#`/`--`/`/* */`/`\r`/triple-quote/`;` smuggling
   - `100 KB` ReDoS payload (`stale_after` overlay emits `stale_warning`)

---

## Dual-Path Knowledge Catalog Integration (`05.1`)

| Dimension | GA Path A (`okf-retail-v03` + `okf-concept-v03`) | Preview Path B (`okf-retail-context-set`) |
| :--- | :--- | :--- |
| **OKF Version** | Native **OKF v0.3** (`7` core keys + v0.3 trust/extension fields) | **OKF v0.2** (`bundle/`, `_links.yaml`, read-only `catalog.yaml`) |
| **Sync Engine** | Pure-Python `dataplex_v1` `push`/`pull`/`diff` + GCS `metadataJobs` | Docs-only `@google-cloud/kcmd`, `curate-context`, Knowledge Studio |
| **Compliance** | Inherits GA VPC-SC, CMEK, DRZ, AXT, Assured Workloads | Preview Knowledge Studio & enrichment **exclude** VPC-SC, CMEK, DRZ, AXT, Assured Workloads |

- **AIP-122 exact rule:** `entryGroupId`/`aspectTypeId` accept `[a-z0-9_-]`; `entryLinkId`/`dataProductId`/`dataAssetId` are strictly hyphens-only. Workshop adopts uniform hyphens everywhere.
- **Compliance gate:** `check_preview_compliance_gate()` fails closed whenever a workload needs any of the `5` Preview-excluded controls.

---

## IAM Traps, Sync Workflows & CLI Safety (`05.2`–`05.3`)

- **No entry-level ACLs inside an `EntryGroup`:** Project `roles/viewer` is a strict superset of `roles/dataplex.catalogViewer` that adds **`dataplex.entryGroups.export`**. Segregate sensitivity tiers by `EntryGroup`.
- **Context Set IAM trap:** First `kcmd push` grants `contentAdmin` only to the creator; teammates need explicit roles, and `roles/dataplex.contentUser` must be paired with `roles/dataplex.catalogViewer` for `entryLinks.get`.
- **Package collision warning (`F-07`):** Always reference scoped **`@google-cloud/kcmd`**; never install unscoped `kcmd` (collides with unrelated `cengler/kcmd` Kafka CLI). `command_builder()` previews argv safely with `executed: False`.
- **Retrieval triad & relationships:**
  - `searchEntries` (`500` keyword / `100` semantic) -> `lookupContext` (`<= 10` entries, `yaml`/`xml`/`json`, soft `context_budget`) -> `entries.get(view=ALL)`.
  - `schema-join` precedence: **`USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`** (max `1` system aspect/link).
  - Async `@bigquery` registration lag handled via exponential backoff (`wait_for_bigquery_entry`).

---

## Quotas, Bulk Jobs, Feeds & `15`-Tool Remote MCP (`05.4`)

- **Hard quotas:**
  - Entries/aspects: **`1,500` write req/min** / **`6,000` read req/min** (`toolbox/mdcode`: *"Scale is untested beyond the 14-file demo"*).
  - `Aspect.data`: **`120 KB`** (`schema` & `data-profile` `1 MB` exempt); `overview.content`: **`100 KiB`**.
  - `metadataJobs`: **`IMPORT`** `< 1 GiB`/file & `3 GB`/job (empty-file `FULL` wipe blocked by `F-08`!); **`EXPORT`** `1M` entries/file, `10 GB`/org/day exported, `100 GB`/org/day scanned.
  - `metadataFeeds`: `10 min` activation delay (signature-only Pub/Sub).
  - `requestBatchMetadataChange`: `<= 250` ops, **no rollback**.
  - Glossaries: `5,000` terms / `200` categories / `3` levels · Data Products: `1,000` / `10` added / `50` assets / `3` access groups · Knowledge Studio: `500` targets / `100` `AgentTask`s / `0.85` & `5 pp`.
- **Server-Free MCP (`MCP-Protocol-Version: 2026-07-28`):**
  - `dataplex.googleapis.com/mcp` (`3` tools) + `dataplex.googleapis.com/mcp/data-products` (`11` tools) + `datalineage.googleapis.com/mcp` (`1` tool) = **`15` unique hosted tools**.
  - Local **MCP Toolbox `v0.31.0+`** adds **`search_aspect_types`** (not `list_aspect_types`). Docs-only `kcmd mcp` exposes `5` preview tools.

---

## Day 2 Checkpoint

Verify Modules `03`–`05` SQL syntax and offline tests:

```bash
# 1. From repository root: validate GoogleSQL syntax across demo.sql files
tools/.venv/bin/python tools/bq_dry_run.py --workshop open-knowledge-format

# 2. From workshops/open-knowledge-format/: run catalog & security test suites
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/test_catalog_bridge.py tests/test_security_guards.py -q
```
