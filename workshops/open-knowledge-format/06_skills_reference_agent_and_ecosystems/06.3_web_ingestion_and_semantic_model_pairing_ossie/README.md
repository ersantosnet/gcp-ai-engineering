# 06.3 — Web Ingestion & Semantic Model Pairing (Ossie)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [08 · Hashing and similarity sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · **Module Hub:** [Module 06 — Skills, Reference Agent & Ecosystems](../README.md) · **Lecture:** [Lecture 06](../../lectures/06_skills_reference_agent_and_ecosystems.md) · **ADR:** [ADR-06](../../architectures/06_adr_skills_ossie_and_ssrf_web_ingestion.md)

Two external boundaries routinely expose AI knowledge pipelines to security failures and silent semantic drift:

1. **External Web Documentation Ingestion (`okf_lab/web_fetcher.py`, Control `F-02`):** Agents that fetch external API docs or BI wikis with naive `httpx.get(url)` fall prey to **Server-Side Request Forgery (SSRF, `CWE-918`)**, **DNS rebinding (`CWE-367`)**, **Carrier-Grade NAT (`100.64.0.0/10`)** and **IPv6-mapped IPv4 (`::ffff:169.254.169.254`)** filter bypasses, malicious `302` redirects, and multi-gigabyte response streams (`CWE-400`).
2. **Semantic Layer Pairing (`data/ossie_model_sample/`, Control `F-06`):** Pairing OKF prose with **Apache Ossie (`0.1.1`)** YAML semantic models gives agents a bounded menu of certified metrics and dimensions — provided the consuming agent cryptographically verifies the pinned `sha256:` content digest in constant time via `hmac.compare_digest` before trusting the semantic layer.

## 🧠 Intuition First

Why is checking `urlparse(url).hostname != "169.254.169.254"` completely broken in cloud environments?

1. **DNS Rebinding (TOCTOU):** An attacker's DNS server answers `validate()` with a public IP (`93.184.216.34`, `TTL=0`), then answers `httpx.get()` milliseconds later with `169.254.169.254` (the Compute Engine metadata server). **Connection-level IP pinning** closes the race window permanently: resolve DNS once, validate **every** returned IP, and open the TLS socket directly to `https://{pinned_ip}:{port}{path}` while passing `headers={"Host": orig_host}` and `extensions={"sni_hostname": orig_host}`.
2. **IPv6 & CGNAT Bypass Gaps:** Naive IPv4 blocklists miss **`100.64.0.0/10` (RFC 6598 CGNAT)** used by cloud VPC overlays and Kubernetes pods, as well as IPv6 transition encodings (`::ffff:169.254.169.254`, `6to4`, `Teredo`). Unwrapping transition prefixes before verifying `ip.is_global` eliminates all of them.
3. **Streaming Memory Cap (`40 KB`):** Reading via `response.iter_bytes()` stops cleanly at `MAX_RESPONSE_BYTES = 40_960` (`40 KB`) instead of buffering a `1 GB` payload into RAM.
4. **Constant-Time Hash Pinning (`Apache Ossie 0.1.1`):** Hashing `acme_retail.ossie.yaml` with SHA-256 produces a $256$-bit fingerprint with collision probability below $2^{-128}$ under birthday bounds, and `hmac.compare_digest()` compares the digest in constant time without timing side-channels:

$$h(\text{model}) = \text{SHA-256}\big(\text{bytes}(\text{model})\big), \qquad \text{ok} = \text{compareDigest}\big(h(\text{model}), h_{\text{pinned}}\big)$$

```python
from pathlib import Path
from okf_lab.attestation import verify_ossie_model_hash

ok, computed = verify_ossie_model_hash(
    Path("data/ossie_model_sample/acme_retail.ossie.yaml"),
    expected_hash="sha256:c381277756c4998c7c826d908a5b5cae9cb00c89c1bf2dbc33da2f0b3b308a5c",
)
assert ok is True
```

## IP-Pinned Web Ingestion & Two-Stage Ossie Pairing Architecture

```mermaid
flowchart TB
    URL["Candidate Doc URL (HTTPS Only)"] --> POL["1. Policy Gate: https:// + allowed_hosts + allowed_path_prefixes"]
    POL --> DNS["2. resolve_and_pin_host(): Validate ALL IPs (Block Private, 169.254, CGNAT 100.64, ::ffff:)"]
    DNS --> PIN["3. IP-Pinned Connect: https://pinned_ip + Host + sni_hostname + follow_redirects=False (<= 3)"]
    PIN --> STR["4. Streaming iter_bytes(): Stop at 40 KB (5s Connect / 10s Read)"]
    OSSIE["data/ossie_model_sample/acme_retail.ossie.yaml (Ossie 0.1.1)"] --> S1["Stage 1: verify_ossie_model_hash() via hmac.compare_digest"]
    S1 --> S2["Stage 2: Bounded Query Menu (metric=gross_margin, dimensions=[order_date, channel, region])"]
    STR --> BUNDLE["OKF v0.3 Knowledge Bundle"]
    S2 --> BUNDLE
```

### SSRF Defense Matrix (`okf_lab/web_fetcher.py`, Control `F-02`)

| Attack Vector | Example Malicious Input | Exception / Outcome |
| :--- | :--- | :--- |
| **Non-HTTPS Scheme** | `http://docs.example.com/guide` or `file:///etc/passwd` | `SsrfBlockedError` (strict `https://` allowlist) |
| **Cloud Metadata / Loopback / RFC-1918** | `169.254.169.254`, `127.0.0.1`, `::1`, `10.0.0.5` | `SsrfBlockedError` (`validate_ip_is_global`) |
| **CGNAT Range (`100.64.0.0/10`)** | `100.64.0.1`, `100.127.255.254` | `SsrfBlockedError` (explicit `_CGNAT_NETWORK` block) |
| **IPv6 Transition Encodings** | `::ffff:169.254.169.254`, `::ffff:100.64.0.1`, `6to4`, `Teredo` | `SsrfBlockedError` (unwraps `ipv4_mapped`/`sixtofour`/`teredo`) |
| **DNS Rebinding (TOCTOU)** | DNS flips from `93.184.216.34` to `169.254.169.254` | Defeated: outbound request pins `https://93.184.216.34/...` with `Host` + `sni_hostname` |
| **Unsafe Redirect / Hop Loop** | `302 -> https://169.254.169.254/...` or `> 3` redirects | `SsrfBlockedError` on unsafe target; `FetchLimitError` beyond `MAX_REDIRECTS = 3` |
| **Oversized Stream (`> 40 KB`)** | `100 KB` chunked HTTP response body | Stops streaming at `40,960` B (`truncated=True` by default; `FetchLimitError` when `strict_size=True`) |

### Two-Stage Apache Ossie (`0.1.1`) Semantic Pairing

Inspect [`data/ossie_model_sample/gross-margin-ossie.md`](../../data/ossie_model_sample/gross-margin-ossie.md) alongside [`acme_retail.ossie.yaml`](../../data/ossie_model_sample/acme_retail.ossie.yaml):

1. **Stage 1 — Cryptographic Integrity Binding:** Frontmatter declares `semantic_model: acme_retail.ossie.yaml` and `semantic_model_version: "sha256:..."`, plus `#metric:gross_margin` body link fragments. Any silent edit to the YAML expression breaks `verify_ossie_model_hash()` immediately.
2. **Stage 2 — Bounded Semantic Query Surface:** Frontmatter restricts agents to `metric: gross_margin`, `dimensions: [order_date, channel, region]`, and `default_time_dimension: order_date` so agents submit structured semantic requests rather than inventing ad-hoc table joins.

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in default `--dry-run` mode to exercise every SSRF control and Ossie pairing check offline (using a local in-memory `httpx.BaseTransport` with zero network calls):

1. **IP & Transition-Address Blocklist Sweep:** Run `validate_ip_is_global()` against `93.184.216.34` (allowed) and `169.254.169.254`, `100.64.0.1` (CGNAT), `::ffff:169.254.169.254`, `::1`, and `10.0.0.1` (all blocked with `SsrfBlockedError`).
2. **IP-Pinned Fetch, `40 KB` Streaming Truncation & Redirect Trap:** Run `fetch_url_safe()` through a local in-memory `httpx.BaseTransport` confirming (a) outbound request hits `https://93.184.216.34/...` with `Host` and `sni_hostname` preserved, (b) a `64 KB` chunked payload stops strictly at `40,960` bytes (`truncated=True`, raising `FetchLimitError` under `strict_size=True`), and (c) a `302` redirect to `https://169.254.169.254/computeMetadata/v1/` raises `SsrfBlockedError`.
3. **Apache Ossie `0.1.1` Two-Stage Verification:** Parse `data/ossie_model_sample/gross-margin-ossie.md`, verify `acme_retail.ossie.yaml` matches `semantic_model_version` via `verify_ossie_model_hash()` (`hmac.compare_digest`), verify tampered hashes return `False`, and cross-check declared `metric` and `dimensions` against the Ossie YAML.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "06.3_web_ingestion_and_semantic_model_pairing_ossie",
  "dry_run": true,
  "web_fetcher_ssrf_defense": {
    "caps": {"max_response_bytes": 40960, "max_redirects": 3},
    "ip_global_validation": {
      "93.184.216.34": true,
      "169.254.169.254": false,
      "100.64.0.1": false,
      "::ffff:169.254.169.254": false,
      "::1": false,
      "10.0.0.1": false
    },
    "oversize_streaming_check": {
      "bytes_read": 40960,
      "truncated": true,
      "strict_size_raised_fetch_limit": true
    },
    "redirect_to_metadata_blocked": true
  },
  "apache_ossie_pairing": {
    "ossie_version": "0.1.1",
    "stage_1_hash_verified": true,
    "stage_1_tampered_hash_rejected": true
  }
}
```

### Security & Integrity Checklist

Before enabling external web ingestion or Apache Ossie semantic execution in an agent pipeline:

1. **Allowlist both host and path prefix:** Never pass empty `allowed_hosts` when crawling third-party documentation portals.
2. **Verify IP pinning in tests:** Assert outbound `request.url.host == pinned_ip`, `Host == orig_host`, and `extensions["sni_hostname"] == orig_host` so DNS rebinding cannot occur.
3. **Recompute Ossie SHA-256 on every load:** Run `verify_ossie_model_hash()` (`hmac.compare_digest`) at startup or query time and reject any mismatched semantic model file immediately.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 06.3 SSRF web_fetcher and Apache Ossie 0.1.1 pairing demo offline
uv run python 06_skills_reference_agent_and_ecosystems/06.3_web_ingestion_and_semantic_model_pairing_ossie/demo.py --dry-run

# 2. Verify exercise starter raises NotImplementedError
uv run python 06_skills_reference_agent_and_ecosystems/06.3_web_ingestion_and_semantic_model_pairing_ossie/exercise.py

# 3. Run the verified reference solution
uv run python 06_skills_reference_agent_and_ecosystems/06.3_web_ingestion_and_semantic_model_pairing_ossie/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `audit_ip_ssrf_boundaries(ip_literals)` — evaluate each IP literal through `validate_ip_is_global()`, returning `{ip: True}` for globally routable addresses and `{ip: False}` whenever `SsrfBlockedError` is raised.
2. `verify_paired_ossie_concept(concept_path, ossie_dir)` — parse `gross-margin-ossie.md`, run Stage 1 `verify_ossie_model_hash()`, load `acme_retail.ossie.yaml` with `YAML12SafeLoader`, and verify Stage 2 `metric`, `dimensions`, and `default_time_dimension` exist in the YAML model.
3. `validate_semantic_query_request(concept_fm, *, metric, requested_dimensions)` — fail closed (`ValueError`) if an agent requests an undeclared metric or dimension outside the Stage 2 OKF contract.

Compare your results against [`solution.py`](./solution.py).

## 💥 Break-It & Failure Traps

| Attack / Drift Vector | Broken Implementation | Exploit / Silent Failure | Guardrail |
| :--- | :--- | :--- | :--- |
| **CGNAT / IPv6-Mapped SSRF** | Blocking only `127.0.0.1` and `169.254.169.254` | `100.64.0.1` or `::ffff:169.254.169.254` reaches internal VPC/metadata services | `validate_ip_is_global()` blocks `_CGNAT_NETWORK` and unwraps `ipv4_mapped`/`sixtofour`/`teredo` |
| **DNS Rebinding** | Resolving DNS separately from `httpx.get(url)` | Second lookup returns `169.254.169.254` after validation passes | Pin resolved IP directly in `https://{pinned_ip}` with `Host` + `sni_hostname` |
| **Unbounded `response.text`** | Reading full HTTP response into RAM before slicing | `500 MB` response triggers container OOM crash | Stream via `response.iter_bytes()` stopping strictly at `40,960` B (`40 KB`) |
| **Unpinned Ossie YAML Drift** | Linking `acme_retail.ossie.yaml` without `semantic_model_version` | Silent change to `gross_margin` SQL breaks financial reconciliation | Pin `sha256:` hash and verify via `verify_ossie_model_hash()` (`hmac.compare_digest`) |

## Key Takeaways

- Always combine **strict `https://` allowlists**, **global IP validation** (including CGNAT `100.64.0.0/10` and unwrapped IPv6 transitions), **connection-level IP pinning (`Host` + `sni_hostname`)**, **manual `follow_redirects=False` (`<= 3` hops)**, and **streaming `40 KB` `iter_bytes()` caps** when ingesting external docs (`okf_lab/web_fetcher.py`).
- Pair OKF v0.3 prose with **Apache Ossie (`0.1.1`)** in two additive stages — cryptographic `sha256:` pinning verified with `hmac.compare_digest` plus a bounded `metric`/`dimensions` query menu.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Apache Ossie Two-Stage Pairing Guide | [`usecases/ossie/README.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/usecases/ossie/README.md) |
| Upstream Reference Agent Web Fetcher | [`src/reference_agent/web/fetcher.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/web/fetcher.py) · [`src/reference_agent/tools/web_tools.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/tools/web_tools.py) |
| Web Ingestion Prompt & OKF Spec | [`web_ingestion_instruction.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/prompts/web_ingestion_instruction.md) · [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
