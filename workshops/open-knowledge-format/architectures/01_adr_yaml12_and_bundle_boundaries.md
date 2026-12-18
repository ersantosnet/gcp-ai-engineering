# ADR-01 — YAML 1.2 SafeLoader & Bundle Containment Boundaries

**Status:** Accepted · **Module:** [`01_foundations_and_spec_anatomy`](../01_foundations_and_spec_anatomy/README.md) · **Security Control:** `F-03`

## Context

Python's default `yaml.safe_load()` implements **YAML 1.1**, which silently coerces unquoted strings such as `yes`, `no`, `on`, `off`, `y`, and `n` into Python `bool` values, converts ISO date literals into `datetime.date` or `datetime.datetime` objects, allows silent duplicate mapping keys (last-key-wins), and permits YAML anchor/alias expansion (billion-laughs memory exhaustion). At the filesystem layer, naive `str(candidate).startswith(str(bundle_root))` checks fail against sibling-prefix directories (`/tmp/bundle-evil` matching `/tmp/bundle`) and symbolic links pointing outside the bundle root.

## Decision

1. **Custom `YAML12SafeLoader(yaml.SafeLoader)` (`okf_lab/parser.py`):**
   - Strip PyYAML 1.1 implicit boolean resolvers so only YAML 1.2 core schema literals (`true`, `false`, `True`, `False`, `TRUE`, `FALSE`) parse as `bool`, keeping `yes`, `no`, `on`, `off`, `y`, and `n` as strings.
   - Strip PyYAML's implicit timestamp resolver so RFC 3339 timestamps stay exact strings until `parse_rfc3339()` enforces strict date-only (`YYYY-MM-DD`, interpreted as `00:00:00Z`) or explicit UTC-offset datetime validation (rejecting naive datetimes).
   - Reject duplicate mapping keys (`DUPLICATE_KEY`), aliases/anchors (`YAML_ALIAS_FORBIDDEN`), custom YAML tags such as `!!python/object` (`YAML_TAG_FORBIDDEN`), excessive nesting (`MAX_YAML_DEPTH = 16`), node bombs (`MAX_YAML_NODES = 2_000`), and `4,300`-digit `int()` string DoS errors.
   - Invoke `yaml.load(raw_fm, Loader=YAML12SafeLoader)` on a single line for deterministic static security auditing.
2. **Dual Resource Caps Before Parsing:**
   - Enforce `MAX_FILE_BYTES = 1_048_576` (`1 MiB`) via `stat().st_size` *before* reading file bytes into RAM.
   - Enforce `MAX_FRONTMATTER_BYTES = 65_536` (`64 KB`) on raw YAML frontmatter bytes before invoking the YAML loader.
3. **Canonical Normalization & `x-*` Preservation:**
   - Treat `None`, `""`, and `[]` as absent keys (`SPEC.md` §11).
   - Wrap scalar values in list fields (`tags`, `sources`, `verified`, `parameters`) into 1-element lists without splitting scalar `tags` on commas.
   - Preserve all `x-<producer>-<name>` and unknown keys verbatim across edits.
4. **Bundle Confinement & File Classification (`okf_lab/paths.py`):**
   - Canonicalize both root and candidate with `os.path.realpath` and enforce `os.path.commonpath([root_real, cand_real]) == root_real`, blocking `..` traversal, escaping symlinks, and sibling-prefix escapes (`/bundle-evil`).
   - Reject hidden dot-prefixed segments (`.git`, `.env`, `.hidden`).
   - Classify files strictly into `reserved_index` (`index.md`), `reserved_log` (`log.md`), `hidden`, `asset` (non-`.md`), `concept` (`.md` with non-empty `type`), and `non_concept` (`.md` lacking frontmatter or `type`, emitting non-fatal warning `W120`).
   - Enforce v0.3 file-relative link resolution for relative paths and bundle-root resolution for leading-`/` paths, rejecting non-file URI schemes (`javascript:`, `data:`, `file:`, `http:`, `https:`) during local link traversal.

## Consequences

- **Positive:** Eliminates YAML 1.1 Norway-problem type bugs, alias/memory DoS attacks, naive timestamp ambiguity, and path traversal vulnerabilities with `O(n)` parsing overhead.
- **Trade-off:** Producers migrating from permissive YAML 1.1 files that relied on duplicate keys or YAML anchors must expand mappings explicitly before validation passes.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
