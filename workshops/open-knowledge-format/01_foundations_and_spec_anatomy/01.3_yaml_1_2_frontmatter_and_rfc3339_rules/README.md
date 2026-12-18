# Lesson 01.3 — YAML 1.2 Frontmatter & RFC 3339 Rules

YAML frontmatter is the machine-readable contract that turns plain Markdown into an auditable knowledge graph. Yet calling Python's standard `yaml.safe_load()` on an OKF v0.3 bundle quietly breaks the specification in five different ways: PyYAML implements **YAML 1.1**, coercing unquoted `yes`/`no`/`on`/`off` into booleans, parsing naive timestamps without UTC offsets, silently overwriting duplicate keys, expanding Billion Laughs alias bombs, and crashing on giant integer literals. This lesson dissects `okf_lab/parser.py`—a hardened **YAML 1.2 Core Schema** parser enforcing dual resource caps (`1 MiB` total file / `64 KB` frontmatter), strict RFC 3339 timestamp validation, absent-key normalization, and lossless `x-<producer>-<name>` extensions.

**Foundations Bridge:** [02 · Structured Outputs and Function Calling](../../../../learning/12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb) examines why deterministic schema validation at system boundaries stops silent type coercions before they poison downstream agent reasoning.

## 🧠 Intuition First

Imagine an international retail catalog adding a concept tagged with ISO 3166 country codes: `tags: [US, GB, NO, DE]`. Under PyYAML's default YAML 1.1 loader, `NO` (Norway) silently mutates into Python `False`! Worse, imagine an external pull request adding a duplicate `status: stable` line at the bottom of a `status: deprecated` metric, or hiding a 200-byte YAML anchor-and-alias chain (`&a` / `*a`) that explodes into gigabytes of RAM inside your CI runner.

Hardening OKF frontmatter parsing rests on three defensive principles:

1. **Bound Input Before Parsing:** Check file size via `stat().st_size` (`<= 1 MiB`) *before* reading bytes into memory, and check raw frontmatter size (`<= 64 KB`) *before* handing text to the YAML scanner.
2. **Restrict YAML to the 1.2 Core Schema:** Strip YAML 1.1 implicit boolean and timestamp resolvers so `yes`/`no`/`on`/`off`/`y`/`n` remain strings, timestamps stay exact strings until `parse_rfc3339()` verifies timezone offsets, and anchors, aliases, duplicate keys, custom tags (`!!python/object`), or deep nesting fail closed with explicit error codes.
3. **Normalize Deterministically Without Losing Unknown Keys:** Collapse `None`, `""`, and `[]` to absent keys, wrap single scalar values in list fields (`tags`, `sources`, `verified`, `parameters`) without splitting commas, and preserve every producer extension (`x-<producer>-<name>`) verbatim.

```mermaid
flowchart LR
    FILE["Candidate .md File"] --> STAT["1. stat() Size Gate (<= 1 MiB -> FILE_TOO_LARGE)"]
    STAT --> SPLIT["2. Split Leading --- Block (<= 64 KB -> FRONTMATTER_TOO_LARGE)"]
    SPLIT --> LOADER["3. YAML12SafeLoader (No 1.1 Bools, Aliases, Tags, Duplicate Keys, Depth <= 16)"]
    LOADER --> NORM["4. normalize_frontmatter (Drop Null/Empty, Wrap Scalar Lists, Keep x- Keys)"]
    NORM --> TIME["5. parse_rfc3339 (YYYY-MM-DD UTC or Offset Date-Time; Reject Naive)"]
    TIME --> DOC["Immutable OkfDocument"]
```

## YAML 1.1 vs. YAML 1.2 Core Schema Pitfalls

OKF v0.3 mandates the **YAML 1.2 Core Schema** (`SPEC.md` §3). The table below contrasts what Python's stock `yaml.safe_load()` produces against `okf_lab.parser.YAML12SafeLoader`:

| Input Frontmatter Snippet | PyYAML Default (`yaml.safe_load`, YAML 1.1) | `YAML12SafeLoader` (OKF v0.3 / YAML 1.2) | Security / Correctness Impact |
| :--- | :--- | :--- | :--- |
| `tags: [yes, no, on, off, y, n]` | `[True, False, True, False, 'y', 'n']` | `["yes", "no", "on", "off", "y", "n"]` | Eliminates the "Norway Problem" (`NO` -> `False`) |
| `flag: true` / `flag: FALSE` | `True` / `False` | `True` / `False` | Only YAML 1.2 boolean literals parse as `bool` |
| `at: 2026-10-15T12:00:00` | Naive `datetime.datetime` (silently accepted!) | Exact `str` -> rejected by `parse_rfc3339()` | Prevents ambiguous local-timezone drift |
| Duplicate `status:` key | Last key silently wins | Raises `OkfParseError(code="DUPLICATE_KEY")` | Stops shadowing `status: deprecated` |
| Anchors `&a` / aliases `*a` | Expands in memory (Billion Laughs DoS) | Raises `OkfParseError(code="YAML_ALIAS_FORBIDDEN")` | Blocks `CWE-776` exponential memory expansion |
| Custom tag `!!python/object:...` | Rejected or unsafe in non-safe loaders | Raises `OkfParseError(code="YAML_TAG_FORBIDDEN")` | Allowlists strictly the 7 YAML 1.2 core tags |
| `5,000`-digit integer scalar | Unhandled Python `ValueError` | Caught -> `OkfParseError(code="INVALID_FRONTMATTER")` | Survives `sys.set_int_max_str_digits` (`4,300`) DoS |

### Dual Resource Caps & Structural Limits (`okf_lab/parser.py`)

Every untrusted document passes four hard upper bounds before entering application logic:

| Constant | Default Cap | Error Code Raised | Why It Exists |
| :--- | :---: | :--- | :--- |
| `MAX_FILE_BYTES` | `1,048,576` (`1 MiB`) | `FILE_TOO_LARGE` (`E101`) | Checked via `stat().st_size` before `read_bytes()` |
| `MAX_FRONTMATTER_BYTES` | `65,536` (`64 KB`) | `FRONTMATTER_TOO_LARGE` (`E102`) | Bounds YAML tokenization CPU and memory |
| `MAX_YAML_DEPTH` | `16` levels | `YAML_DEPTH_EXCEEDED` (`E106`) | Prevents stack-overflow / recursion-depth attacks |
| `MAX_YAML_NODES` | `2,000` nodes | `YAML_DEPTH_EXCEEDED` (`E106`) | Caps total AST node allocation per document |

## Strict RFC 3339 Timestamp Discipline

Every OKF v0.3 timestamp (`generated.at`, `verified[].at`, `stale_after`, `sources[].last_modified`, `usage_window.from`, `usage_window.to`) must conform to **RFC 3339** as enforced by `parse_rfc3339()`:

1. **Date-only (`YYYY-MM-DD`):** Valid (e.g., `"2027-12-31"`). Interpreted deterministically as `00:00:00Z` UTC so staleness comparisons never vary by host machine timezone.
2. **Full date-time with offset:** Valid (e.g., `"2026-10-15T12:00:00Z"`, `"2026-10-15T07:00:00-05:00"`, or fractional seconds `"2026-10-15T12:00:00.250Z"`).
3. **Rejected (`INVALID_TIMESTAMP` / `E212`):** Naive datetimes lacking `Z` or `±HH:MM` (`"2026-10-15T12:00:00"`), slash dates (`"10/15/2026"`), impossible calendar dates (`"2026-02-30"`), offsets beyond `±23:59`, and non-string Python `int`/`date` objects.

## Normalization Rules & `x-<producer>-<name>` Extensions

`normalize_frontmatter()` enforces three subtle OKF v0.3 rules from `SPEC.md` §11:

- **Absent-Key Equivalence:** Keys whose values are `None`, `""`, or `[]` are stripped cleanly so `tags: []` and an omitted `tags` key behave identically downstream.
- **Single-Item List Wrapping (Never Comma-Splitting):** For `LIST_FIELDS = {"tags", "sources", "verified", "parameters"}`, a scalar value such as `tags: "retail, finance"` becomes `["retail, finance"]`—a 1-element list. Consumers must **never** split scalar strings on commas because tags or descriptions may legitimately contain punctuation.
- **Lossless Extension Preservation:** Keys following `x-<producer>-<name>` (such as `x-acme-domain: commerce-core` in `tables/orders.md` or `x-okf-migrated-from: "0.2"`) and unknown custom keys are preserved verbatim across `parse_okf_file()` and `dump_okf_document()`.

### Safe Canonical Round-Tripping (`dump_okf_document`)

Serializing back to disk has a subtle mirror trap: if a writer dumps `"NO"`, `"yes"`, `"on"`, or `"2027-12-31"` unquoted, any downstream YAML 1.1 reader (including older Ruby, Go, or Python scripts) could misread those values as booleans or naive dates! `okf_lab.parser.dump_okf_document()` solves this cleanly with `_YAML12SafeDumper`:

1. **Disables YAML Aliases (`ignore_aliases -> True`):** Even if two Python dicts share an object reference in memory, the serializer never emits `&id001` / `*id001` anchors that would violate `YAML_ALIAS_FORBIDDEN` on re-read.
2. **Explicitly Quotes Ambiguous Scalars:** Strings matching `_AMBIGUOUS_YAML_SCALAR_RE` (`yes`, `no`, `on`, `off`, `y`, `n`, `true`, `false`, numeric strings, and ISO date strings) are automatically wrapped in double quotes (`"2027-12-31"`, `"NO"`), guaranteeing identical semantics across both YAML 1.1 and YAML 1.2 consumers.
3. **Preserves Key Order (`sort_keys=False`):** Frontmatter keeps human-friendly field ordering (`type`, `title`, `description`, `tags`, `status`, `stale_after`, `generated`, `verified`, `sources`) so Git diffs stay concise and readable during pull-request review.

## Code Walkthrough (`okf_lab.parser`)

```python
from pathlib import Path
from okf_lab.parser import (
    OkfParseError,
    normalize_frontmatter,
    parse_okf_text,
    parse_rfc3339,
)

raw_doc = """---
type: Metric
title: Nordic Margin
tags:
  - yes
  - no
  - on
  - off
  - NO
stale_after: "2027-12-31"
x-acme-region: nordics
empty_notes: ""
---

# Nordic Margin

Preserves YAML 1.2 strings and custom `x-` extensions cleanly.
"""

bundle_root = Path("data/bundles/acme_retail_v03")
doc = parse_okf_text(raw_doc, path=bundle_root / "metrics/nordic.md", bundle_root=bundle_root)
assert doc.frontmatter["tags"] == ["yes", "no", "on", "off", "NO"]
assert "empty_notes" not in doc.frontmatter
assert doc.frontmatter["x-acme-region"] == "nordics"
assert parse_rfc3339(doc.frontmatter["stale_after"]).tzinfo is not None

norm_single = normalize_frontmatter({"type": "Policy", "tags": "retail, finance"})
assert norm_single["tags"] == ["retail, finance"]
```

## 💥 Break-It Lab: Six Adversarial Frontmatter Payloads

Run `demo.py` to throw six real attack and spec-violation payloads at `parse_okf_text()` and `parse_rfc3339()` and verify every single one fails closed with its exact `OkfParseError.code`:

1. **Duplicate Key Shadowing (`DUPLICATE_KEY`):** A document declaring `status: deprecated` followed later by `status: stable` is rejected instead of silently upgrading to `stable`.
2. **Billion Laughs Alias Bomb (`YAML_ALIAS_FORBIDDEN`):** Anchors `&a` and aliases `*a` are rejected during YAML composition before expansion occurs.
3. **Custom Tag Deserialization (`YAML_TAG_FORBIDDEN`):** Any tag outside the 7 YAML 1.2 Core Schema tags (such as `!!python/tuple` or `!custom`) is rejected immediately.
4. **Oversized Frontmatter (`FRONTMATTER_TOO_LARGE`):** A `70 KB` frontmatter block inside an otherwise small file fails before YAML parsing begins.
5. **Deeply Nested Mapping (`YAML_DEPTH_EXCEEDED`):** A 20-level nested mapping trips `MAX_YAML_DEPTH = 16`.
6. **Naive Datetime & Giant Integer (`INVALID_TIMESTAMP` / `INVALID_FRONTMATTER`):** Both `"2026-10-15T12:00:00"` (missing UTC offset) and a `4,500`-digit integer scalar raise clean `OkfParseError` diagnostics instead of unhandled exceptions.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Contrasts YAML 1.1 vs. YAML 1.2 scalar handling, validates RFC 3339 timestamps, verifies absent-key/comma-safe list normalization, and runs all 6 adversarial Break-It payloads offline. |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook interactively testing `YAML12SafeLoader`, `parse_rfc3339()`, `normalize_frontmatter()`, and adversarial parser probes. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `audit_yaml12_scalar_preservation`, `validate_timestamp_batch`, and `probe_parser_defenses`. |
| [`solution.py`](./solution.py) | Complete reference solution exercising `okf_lab.parser` offline (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.3_yaml_1_2_frontmatter_and_rfc3339_rules/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.3_yaml_1_2_frontmatter_and_rfc3339_rules/solution.py --dry-run
```

## Official OKF v0.3 Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| YAML 1.2 & Frontmatter Rules | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Frontmatter Authoring Reference | [Upstream `skills/okf-generate/references/frontmatter.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/frontmatter.md) |
| Spec Overview (`okf.md/spec`) | [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |
| Reference Document Parser | [Upstream `src/reference_agent/bundle/document.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/document.py) |

## Next Lesson

Continue to [Lesson 01.4 — File-Relative Paths & Index/Log Conformance](../01.4_file_relative_paths_and_index_log_conformance/README.md) to master OKF v0.3 file-relative link resolution, root vs. subdirectory `index.md` rules, and newest-first `log.md` audit trails.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
