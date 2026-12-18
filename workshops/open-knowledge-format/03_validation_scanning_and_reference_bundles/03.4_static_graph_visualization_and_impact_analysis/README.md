# 03.4 — Static Graph Visualization & Impact Analysis

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Vectors, Matrices & Shapes](../../../../learning/00-math-for-ai/01_vectors_matrices_and_shapes.ipynb) · **Module Hub:** [Module 03 — Validation, Scanning & Reference Bundles](../README.md) · **Lecture:** [Lecture 03](../../lectures/03_validation_scanning_and_reference_bundles.md)

Every OKF v0.3 bundle is implicitly a directed knowledge graph: tables feed metrics, metrics link to policies and `Attested Computation` contracts, and deprecated concepts point forward via `superseded_by`. Before modifying a core table like `tables/orders.md`, data stewards need two answers instantly: *which downstream KPIs and computations break if this column changes?* and *are any concepts completely orphaned from navigation?*

This lesson implements static graph extraction (`build_bundle_graph`), bidirectional BFS blast-radius analysis (`compute_blast_radius`), and our **Security Control `F-05` zero-CDN offline SVG viewer (`render_viz_html`)** — hardened with strict CSP headers, script-breakout JSON escaping, strict URI allowlisting, and DOM-safe SVG construction with zero `.innerHTML` or native browser dialogs.

## 🧠 Intuition First

Representing a bundle as a directed graph $G = (V, E)$ with adjacency matrix $A \in \lbrace 0, 1 \rbrace^{|V| \times |V|}$ makes impact analysis mechanical rather than manual guesswork:

1. **Forward edges ($u \to v$)** mean concept $u$ references concept $v$ (for example, `computations/gross-margin-period` references `tables/orders` and `metrics/gross-margin`). Walking forward edges reveals a concept's **upstream dependencies**.
2. **Reverse edges ($v \to u$)** follow the transpose graph $A^\top$. Running Breadth-First Search (BFS) from `tables/orders` over $A^\top$ gives the exact **downstream blast radius** and shortest hop distance to every affected metric, policy, and computation.
3. **Orphan concepts** have in-degree zero ($\deg^-(v) = 0$) outside root `index.md` — meaning neither root navigation nor any peer concept links to them.

Bidirectional BFS visits every concept node and directed edge at most once:

$$T_{\text{BFS}}(|V|, |E|) = \mathcal{O}(|V| + |E|)$$

```python
# Adjacency-list traversal cost for a 200-concept bundle with 600 cross-links
nodes, edges = 200, 600
bfs_operations = nodes + edges  # 800 operations (< 1 ms in pure Python)
```

### Why Zero-CDN Offline SVG Instead of CDN-Hosted JS Libraries?

Loading third-party JavaScript from public CDNs inside a generated HTML report breaks air-gapped classrooms, violates enterprise Content Security Policies, and expands XSS risk when rendering untrusted Markdown titles or links. `okf_lab/viewer.py` eliminates those hazards completely:

1. **Zero External Dependencies:** Zero `<script src="http...">` or `<link href="http...">` tags; works completely offline in any browser.
2. **Strict Hash-Pinned CSP `<meta>` Header:** `default-src 'none'; script-src 'sha256-...'; style-src 'sha256-...'; img-src data:; base-uri 'none'; form-action 'none';` (with deterministic SHA-256 hashes computed over the exact static viewer script and stylesheet, zero `'unsafe-inline'`) blocks external script loading, inline XSS execution, base-tag hijacking, form exfiltration, and unsafe object execution.
3. **Script-Breakout JSON Escaping (`escape_json_for_html_script`):** Escapes `<` (`\u003c`), `>` (`\u003e`), `&` (`\u0026`), `\u2028`, and `\u2029` so malicious concept titles containing `</script><img onerror=...>` can never close the `<script id="okf-graph-data">` block early.
4. **URI Allowlist (`is_safe_viewer_href`):** Permits **only** `https://` URLs and normalized in-bundle relative paths — explicitly blocking `javascript:`, `data:`, `vbscript:`, `file:`, `http:`, protocol-relative `//`, and `..` escapes.
5. **DOM-Safe Rendering & Zero Native Dialogs:** Uses `document.createElementNS`, `document.createElement`, `textContent`, and `replaceChildren` with zero `.innerHTML`, zero `eval`, and zero `window.alert()`/`confirm()`/`prompt()`.

## Static Graph & Hardened Viewer Pipeline

```mermaid
flowchart LR
    BND["OKF v0.3 Bundle (data/bundles/acme_retail_v03)"] --> GRAPH["build_bundle_graph (Nodes, Directed Edges, Orphans)"]
    GRAPH --> BFS["compute_blast_radius (Upstream Forward BFS + Downstream Reverse BFS)"]
    GRAPH --> ESC["escape_json_for_html_script + is_safe_viewer_href Allowlist"]
    ESC --> HTML["render_viz_html (Zero-CDN Offline SVG + Strict CSP + createElementNS)"]
    HTML --> TMP["Write to Ephemeral Temp Dir in --dry-run (Zero Repo Residue)"]
```

### Security Control `F-05` Hardening Checklist

| Attack Vector | Vulnerable Viewer Pattern | Hardened `okf_lab/viewer.py` Defense |
| :--- | :--- | :--- |
| **Stored Script Breakout** | Raw `json.dumps()` inside `<script>` tag | `escape_json_for_html_script()` escapes `<`, `>`, `&`, `\u2028`, `\u2029` |
| **DOM XSS via Concept Title** | `el.innerHTML = node.title` | `document.createElement` / `createElementNS` + `textContent` / `replaceChildren` |
| **`javascript:` / `data:` Link Injection** | Copying raw Markdown `href` into `<a href>` | `is_safe_viewer_href()` allowlists only `https://` and non-escaping relative paths |
| **Supply-Chain CDN Tampering** | `<script src="https://cdn...">` | Zero CDN tags + strict CSP `default-src 'none'` |
| **Blocking Native Alerts** | `window.alert(node.title)` | Accessible inline `#status-banner` (`role="status"`) + inspector panel |

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in `--dry-run` mode to build the `acme_retail_v03` graph, calculate the downstream blast radius of `tables/orders`, run XSS and URI allowlist Break-It assertions, and render `viz.html` strictly inside `tempfile.TemporaryDirectory()` (leaving **zero** `viz.html` files in the repository).

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "03.4_static_graph_visualization_and_impact_analysis",
  "graph_summary": {
    "node_count": 9,
    "edge_count": 17,
    "orphans": []
  },
  "orders_blast_radius": {
    "target": "tables/orders",
    "downstream_count": 6
  },
  "security_f05_checks": {
    "strict_csp_present": true,
    "zero_cdn_tags": true,
    "zero_unsafe_dom_sinks": true,
    "script_breakout_neutralized": true,
    "malicious_uris_blocked": true
  }
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 03.4 offline graph analysis and ephemeral viz.html security audit
uv run python 03_validation_scanning_and_reference_bundles/03.4_static_graph_visualization_and_impact_analysis/demo.py --dry-run

# 2. Run the reference solution (writes viz.html strictly inside TemporaryDirectory)
uv run python 03_validation_scanning_and_reference_bundles/03.4_static_graph_visualization_and_impact_analysis/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `analyze_concept_impact(bundle_root, target_concept_id)` — build `GraphData` with `build_bundle_graph()`, compute `compute_blast_radius()`, and return a summary containing `node_count`, `edge_count`, `orphans`, `upstream_dependencies`, `downstream_impacted`, and `hop_distances`.
2. `audit_uri_allowlist(candidate_hrefs)` — evaluate every URI with `is_safe_viewer_href()` and return `{"allowed": [...], "blocked": [...]}`.
3. `verify_offline_viz_security(bundle_root)` — render `viz.html` inside `tempfile.TemporaryDirectory()` using `render_viz_html()`, verify strict CSP, zero external `<script src=`/`<link href=` tags, zero `.innerHTML`/`alert(`, and proper escaping of a `</script>` payload via `escape_json_for_html_script()`.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Viewer Security Scenarios

| Attack Payload | Function Tested | Expected Hardened Outcome |
| :--- | :--- | :--- |
| `{"title": "</script><img src=x onerror=alert(1)>"}` | `escape_json_for_html_script()` | Literal `</script>` absent; encoded as `\u003c/script\u003e` |
| `javascript:alert(1)`, `data:text/html,...`, `vbscript:msgbox`, `file:///etc/passwd` | `is_safe_viewer_href()` | All return `False` |
| `http://insecure.example.com`, `//cdn.example.com/app.js`, `../../etc/passwd` | `is_safe_viewer_href()` | All return `False` |
| `https://okf.md/spec`, `metrics/gross-margin.md` | `is_safe_viewer_href()` | Both return `True` |
| Unreferenced concept added to temp bundle copy | `build_bundle_graph().orphans` | Unlinked concept ID reported in `orphans` tuple |

## Key Takeaways

- Treat every OKF bundle as a directed graph: bidirectional BFS gives stewards instant, deterministic upstream/downstream impact checklists before changing warehouse tables.
- Generated HTML reports from untrusted Markdown are a real stored-XSS surface; enforce zero-CDN CSP, script-breakout JSON escaping, strict URI allowlists, and `createElementNS`/`textContent` DOM construction.
- Keep generated `viz.html` artifacts git-ignored or inside `tempfile.TemporaryDirectory()` during automated runs so repositories stay spotless.

## Graph Governance & Viewer Hardening Checklist

1. **Run Blast-Radius Audits Before Schema Changes:** Execute `compute_blast_radius(graph, "tables/orders")` in PR checks whenever a warehouse table schema changes so owners of impacted metrics and computations are automatically notified.
2. **Eliminate Orphan Concepts:** Investigate every concept reported in `graph.orphans`; either link it from its subdirectory `index.md` and peer metrics, or deprecate it cleanly.
3. **Verify Zero-CDN Hash-Pinned CSP Header:** Confirm generated HTML always embeds `default-src 'none'; script-src 'sha256-...'; style-src 'sha256-...'; img-src data:; base-uri 'none'; form-action 'none';` (zero `'unsafe-inline'`) with zero external `<script src=` or `<link href=` tags.
4. **Enforce Dual-Side URI Validation:** Validate URLs in Python (`is_safe_viewer_href()`) before embedding JSON **and** re-validate inside the client-side `isSafeHref()` helper before setting `anchor.setAttribute("href", ...)`.
5. **Keep Rendered Viewers Ephemeral:** Never commit generated `viz.html` files; generate them on demand into git-ignored local paths or `tempfile.TemporaryDirectory()`.

## Self-Check Review Questions

1. **Why is `json.dumps()` alone unsafe inside an HTML `<script type="application/json">` tag?**
   <details><summary>Answer</summary>Browsers tokenize HTML before running JavaScript. A concept title containing literal `</script><img src=x onerror=...>` prematurely closes the script block unless `<`, `>`, `&`, `\u2028`, and `\u2029` are escaped via `escape_json_for_html_script()`.</details>
2. **Why does `compute_blast_radius()` run BFS on both forward edges and reverse edges?**
   <details><summary>Answer</summary>Forward edges list a concept's upstream dependencies (what it reads or cites), whereas reverse edges list every downstream metric, policy, and computation that depends on it directly or transitively.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Upstream Viewer Generator | [`src/reference_agent/viewer/generator.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/viewer/generator.py) |
| OKF Tools & Ecosystem | [OKF Tools (`okf.md/tools`)](https://okf.md/tools) |
| OKF v0.3 Specification | [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Acme Retail Orders Concept | [`bundles/acme_retail/tables/orders.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/tables/orders.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
