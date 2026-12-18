# Lesson 01.2 — Bundle Directory Layout & File Classification

An Open Knowledge Format (OKF) v0.3 **Knowledge Bundle** is a self-contained directory tree. Unlike proprietary metadata databases, every concept identifier, containment boundary, and asset relationship derives directly from the filesystem layout. To consume untrusted or multi-team bundles safely, an OKF reader must do two things deterministically: assign every file to one of **six mutually exclusive classes**, and enforce strict **bundle containment** against `../` traversal, escaping symlinks, hidden dotfiles, and sibling-prefix escapes such as `/bundle-evil`.

**Foundations Bridge:** [04 · Context Engineering: Token Budgets, Pruning and Sub-Agent Isolation](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) explains how clear structural boundaries let agents navigate large corpora progressively without leaking unrelated or sensitive files into context.

## 🧠 Intuition First

Suppose an analytics agent runs inside a monorepo containing `data/bundles/acme_retail_v03/`, a sibling directory `data/bundles/acme_retail_v03-evil/`, and a developer `.env` file with API credentials. If your bundle loader simply runs `rglob("*.md")` and checks `str(candidate).startswith(str(bundle_root))`, three serious bugs happen at once:

1. **Human documentation breaks validation:** A contributor `README.md` or `CONTRIBUTING.md` lacks `type:` frontmatter. A naive parser crashes instead of skipping it with a non-fatal warning (`W120`).
2. **Reserved files get miscounted as concepts:** `index.md` and `log.md` exist to navigate and audit the bundle, never to act as domain concepts.
3. **Sibling-prefix & symlink escapes leak host files:** `"/tmp/acme_retail_v03-evil/secret.md".startswith("/tmp/acme_retail_v03")` evaluates to `True`, and a symlink inside `tables/` pointing to `/etc/passwd` or `../.env` slips straight past lexical checks!

OKF v0.3 paired with `okf_lab/paths.py` fixes all three by normalizing paths through `os.path.realpath()` + `os.path.commonpath()`, rejecting hidden dot-segments on both lexical and resolved paths, and classifying every remaining file into six crisp roles.

```mermaid
flowchart TB
    PATH["Candidate Path Inside or Near Bundle"] --> NUL["1. Reject NUL Bytes and Resolve realpath"]
    NUL --> COMMON["2. Enforce os.path.commonpath == root_real"]
    COMMON -->|"Mismatch (../ or /bundle-evil or Escaping Symlink)"| DENY["Raise PathSecurityError"]
    COMMON -->|"Contained"| DOT["3. Check Dot-Prefixed Segments (.git, .env)"]
    DOT -->|"Hidden Segment"| HIDDEN["Class: hidden (Excluded from Walk / Blocked on Direct Open)"]
    DOT -->|"Visible Path"| NAME["4. Inspect Filename and Extension"]
    NAME -->|"index.md"| IDX["Class: reserved_index"]
    NAME -->|"log.md"| LOG["Class: reserved_log"]
    NAME -->|"Non-.md (.py, .sql, .png)"| ASSET["Class: asset"]
    NAME -->|"Visible .md With type:"| CONCEPT["Class: concept (ID = POSIX Path Without .md)"]
    NAME -->|"Visible .md Without type:"| NONC["Class: non_concept (Emits Warning W120)"]
```

## Bundle Root Markers & Directory Hierarchy

An OKF v0.3 bundle may live at the root of a dedicated Git repository or inside a nested directory of a monorepo (`data/bundles/acme_retail_v03/`). Consumers identify the **bundle root** via the root `index.md` carrying `okf_version: "0.3"` frontmatter.

Inspect the canonical layout of `data/bundles/acme_retail_v03/`:

```text
data/bundles/acme_retail_v03/
├── index.md                         # reserved_index (root metadata: okf_version: "0.3")
├── log.md                           # reserved_log (no frontmatter, newest-first audit trail)
├── README.md                        # non_concept (visible .md lacking type: -> warning W120)
├── tables/
│   ├── index.md                     # reserved_index (subdirectory -> NO frontmatter!)
│   └── orders.md                    # concept -> concept_id = "tables/orders"
├── metrics/
│   ├── index.md                     # reserved_index
│   ├── revenue.md                   # concept -> concept_id = "metrics/revenue"
│   ├── gross-margin.md              # concept -> concept_id = "metrics/gross-margin"
│   └── gross-margin-legacy.md       # concept -> concept_id = "metrics/gross-margin-legacy"
├── computations/
│   ├── index.md                     # reserved_index
│   ├── revenue-ytd.md               # concept -> concept_id = "computations/revenue-ytd"
│   └── gross-margin-period.md       # concept -> concept_id = "computations/gross-margin-period"
├── policies/
│   ├── index.md                     # reserved_index
│   ├── margin-standard.md           # concept -> concept_id = "policies/margin-standard"
│   └── revenue-recognition.md       # concept -> concept_id = "policies/revenue-recognition"
├── skills/
│   ├── index.md                     # reserved_index
│   └── run-on-bq.md                 # concept -> concept_id = "skills/run-on-bq"
└── attesters/
    ├── index.md                     # reserved_index
    └── sql_equality.py              # asset (non-.md executable verifier script)
```

Notice how **concept IDs** work cleanly across operating systems: `path_to_concept_id()` computes the POSIX relative path from the bundle root and strips the `.md` suffix (`metrics/gross-margin.md` becomes `"metrics/gross-margin"`). The inverse helper `concept_id_to_path()` rejects empty IDs, leading slashes, backslashes, NUL bytes, hidden segments, and `..` escapes before returning a safe absolute `Path`.

## The Six Deterministic File Classes

`okf_lab.paths.classify_bundle_file()` partitions every contained file into six mutually exclusive categories:

| Class | Detection Rule | Counted as Concept? | Validation Behavior (`validate_bundle`) |
| :--- | :--- | :---: | :--- |
| **`concept`** | Visible non-reserved `.md` with YAML frontmatter containing a non-empty `type` string | Yes | Full frontmatter, timestamp, trust, freshness, and link checks |
| **`non_concept`** | Visible non-reserved `.md` without frontmatter or without `type` (e.g., `README.md`) | No | Emits warning **`W120`** (passes default validation; fails `--strict`) |
| **`reserved_index`** | Filename is `index.md` at root or any subdirectory | No | Frontmatter permitted **only** at root; subdirectory frontmatter fails with **`E201`** |
| **`reserved_log`** | Filename is `log.md` | No | Frontmatter forbidden; must use newest-first `## YYYY-MM-DD` headings (**`E202`**) |
| **`asset`** | Visible file whose extension is not `.md` (`.py`, `.sql`, `.yaml`, `.svg`) | No | Never parsed for frontmatter; may be linked from concepts or `attester.resource` |
| **`hidden`** | Any path component starts with `.` (`.git`, `.env`, `.hidden/note.md`) | No | Skipped during directory walk; direct access via `ensure_within_bundle()` raises `PathSecurityError` |

### Default vs. Strict Conformance (`W120`)

In `data/bundles/acme_retail_v03/`, `README.md` is intentionally included as a human contributor guide with no YAML frontmatter:

- **`validate_bundle(bundle, strict=False)`:** Returns `ok=True` (zero errors), reporting `W120` on `README.md` alongside informational diagnostics `I204` and `I205` on `metrics/gross-margin-legacy.md`.
- **`validate_bundle(bundle, strict=True)`:** Promotes warnings to failures, returning `ok=False` specifically because `W120` was emitted on `README.md`.

Teams use default mode during exploratory authoring and `--strict` in CI when every visible Markdown file must be an intentional concept, `index.md`, or `log.md`.

## Security Control `F-03`: Defending Against Sibling-Prefix & Symlink Escapes

Why does `okf_lab/paths.py` rely on `os.path.realpath()` plus `os.path.commonpath()` instead of `str.startswith()` or `Path.resolve()` alone?

```python
import os
from pathlib import Path

# BROKEN pattern (vulnerable to sibling-prefix bypass):
# "/tmp/acme_retail_v03-evil/secret.md".startswith("/tmp/acme_retail_v03") -> True!

# SAFE pattern implemented in okf_lab.paths.ensure_within_bundle():
root_real = os.path.realpath(bundle_root)
cand_real = os.path.realpath(candidate)
if os.path.commonpath([root_real, cand_real]) != root_real:
    raise PathSecurityError("Candidate escapes bundle root")
```

Let's trace four concrete attack vectors blocked by `ensure_within_bundle()`:

| Attack Vector | Example Input | Why Naive Checks Fail | `okf_lab.paths` Defense |
| :--- | :--- | :--- | :--- |
| **Parent Traversal** | `../../etc/hosts` | Relative lexical join stays unchecked | `realpath` resolves `..`; `commonpath != root_real` raises `PathSecurityError` |
| **Sibling-Prefix Bypass** | `../acme_retail_v03-evil/secret.md` | `str.startswith(root)` matches shared string prefix | `os.path.commonpath` compares path **components**, not raw characters |
| **Escaping Symlink** | `tables/link.md -> /outside/secret.md` | Lexical `abspath()` stays inside `tables/` | `os.path.realpath` follows symlinks to `/outside/secret.md` before `commonpath` |
| **Hidden Dot-Segment** | `.env` or `.git/config` or `sub/.secret.md` | Path is physically inside `bundle_root` | `_has_hidden_segment_relative_to_root()` checks BOTH lexical and resolved components |

## Code Walkthrough (`okf_lab.paths`)

```python
from pathlib import Path
from okf_lab.parser import parse_okf_file
from okf_lab.paths import (
    PathSecurityError,
    classify_bundle_file,
    concept_id_to_path,
    ensure_within_bundle,
    path_to_concept_id,
)

bundle = Path("data/bundles/acme_retail_v03")
orders_path = bundle / "tables" / "orders.md"
doc = parse_okf_file(bundle, orders_path)

cid = path_to_concept_id(bundle, orders_path)
assert cid == "tables/orders"
assert concept_id_to_path(bundle, cid) == orders_path.resolve()
assert classify_bundle_file(bundle, bundle / "attesters" / "sql_equality.py") == "asset"
assert classify_bundle_file(bundle, bundle / "README.md", has_type_frontmatter=False) == "non_concept"

try:
    ensure_within_bundle(bundle, bundle.parent / f"{bundle.name}-evil" / "leak.md")
except PathSecurityError as exc:
    print("Blocked sibling-prefix escape:", exc)
```

## 💥 Break-It Lab: Four Containment Attacks & `W120` Strictness

Run `demo.py` to stage a realistic temporary workspace containing `bundle/` plus an adjacent sibling directory `bundle-evil/` and execute five checks:

1. **Sibling-Prefix Escape (`../bundle-evil/secret.md`):** Confirmed blocked with `PathSecurityError` even though `str(evil_file).startswith(str(bundle_root))` is `True`.
2. **Escaping Symlink (`tables/leak.md -> ../bundle-evil/secret.md`):** Confirmed blocked by `realpath()` before a single byte is read.
3. **Dot-Prefixed Secret (`.env`):** Classified as `hidden` by `classify_bundle_file()`, skipped by `validate_bundle()`, and blocked with `PathSecurityError` by `ensure_within_bundle()`.
4. **NUL Byte Injection (`tables/orders.md\x00.txt`):** Rejected immediately before touching OS syscalls.
5. **Default vs. Strict `W120` Toggle:** Verifies `acme_retail_v03` returns `ok=True` when `strict=False` and `ok=False` when `strict=True` due to `README.md`.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Inventories all 6 file classes across `acme_retail_v03`, compares default vs. `--strict` `W120` outcomes, and runs the live sibling-prefix, escaping-symlink, dotfile, and NUL-byte Break-It probes. |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook inspecting `acme_retail_v03` classification, concept-ID roundtrips, and `os.path.commonpath` containment defenses. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `inventory_bundle_classes`, `verify_containment_boundary`, and `compare_default_vs_strict_validation`. |
| [`solution.py`](./solution.py) | Complete reference solution exercising `okf_lab.paths` and `okf_lab.validator` offline (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.2_bundle_directory_layout_and_file_classification/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.2_bundle_directory_layout_and_file_classification/solution.py --dry-run
```

## Official OKF v0.3 Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Bundle Layout & File Classification | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Spec Summary (`okf.md/spec`) | [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |
| Reference Agent Path Handling | [Upstream `src/reference_agent/bundle/paths.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/paths.py) |
| Reference Acme Retail Layout | [Upstream `bundles/acme_retail/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/index.md) |

## Next Lesson

Continue to [Lesson 01.3 — YAML 1.2 Frontmatter & RFC 3339 Rules](../01.3_yaml_1_2_frontmatter_and_rfc3339_rules/README.md) to build a hardened YAML 1.2 Core Schema parser with dual byte caps, duplicate-key and alias-bomb blocking, and strict RFC 3339 timestamp validation.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
