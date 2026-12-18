# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Zero-CDN offline SVG knowledge graph viewer and blast-radius impact analyzer (`viz.html`)."""

from __future__ import annotations

import base64
import collections
import hashlib
import html as html_lib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from okf_lab.parser import OkfDocument, OkfParseError, parse_okf_file
from okf_lab.paths import PathSecurityError, is_hidden_path, path_to_concept_id, resolve_okf_link
from okf_lab.trust import derive_trust_tier, effective_status, is_stale

_URI_SCHEME_RE: re.Pattern[str] = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
_FENCE_OPEN_RE: re.Pattern[str] = re.compile(r"^\s*(`{3,}|~{3,})")
_INLINE_CODE_RE: re.Pattern[str] = re.compile(r"`+[^`\n]*`+")
_MD_LINK_RE: re.Pattern[str] = re.compile(r"!?\[[^\]]*\]\(([^)\n]+)\)")
_H1_RE: re.Pattern[str] = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)

_VIEWER_STYLE_CSS: str = """
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }
    header { padding: 14px 20px; background: #1e293b; border-bottom: 1px solid #334155; display: flex; justify-content: space-between; align-items: center; }
    main { display: grid; grid-template-columns: 1fr 340px; height: calc(100vh - 58px); }
    #canvas-wrap { overflow: auto; padding: 16px; }
    svg { width: 100%; height: 100%; min-height: 520px; background: #0b1120; border: 1px solid #334155; border-radius: 8px; }
    aside { padding: 16px; border-left: 1px solid #334155; background: #111827; overflow-y: auto; }
    .meta-row { margin: 6px 0; font-size: 13px; color: #cbd5e1; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; background: #1e293b; border: 1px solid #475569; margin-right: 4px; }
    a { color: #38bdf8; text-decoration: none; }
    a:hover { text-decoration: underline; }
    #status-banner { padding: 8px 12px; border-radius: 6px; background: #1e293b; font-size: 12px; margin-bottom: 12px; }
"""

_VIEWER_SCRIPT_JS: str = """
    (function () {
      "use strict";
      var SVG_NS = "http://www.w3.org/2000/svg";
      var dataEl = document.getElementById("okf-graph-data");
      var graph = JSON.parse(dataEl.textContent || "{}");
      var nodes = Array.isArray(graph.nodes) ? graph.nodes : [];
      var edges = Array.isArray(graph.edges) ? graph.edges : [];
      var orphans = Array.isArray(graph.orphans) ? graph.orphans : [];

      var countsEl = document.getElementById("graph-counts");
      countsEl.textContent = nodes.length + " concepts | " + edges.length + " links | " + orphans.length + " orphans";

      var svg = document.getElementById("okf-svg");
      var inspector = document.getElementById("inspector");
      var statusBanner = document.getElementById("status-banner");

      function isSafeHref(href) {
        if (typeof href !== "string" || !href) return false;
        if (/[\\s\\x00-\\x1f\\x7f]/.test(href)) return false;
        if (/^[A-Za-z][A-Za-z0-9+.\\-]*:/i.test(href)) {
          return href.toLowerCase().indexOf("https://") === 0;
        }
        if (href.indexOf("//") === 0 || href.indexOf("/") === 0 || href.indexOf("\\\\") !== -1) {
          return false;
        }
        var pathPart = href.split("#")[0].split("?")[0];
        var decoded = pathPart;
        try {
          decoded = decodeURIComponent(pathPart);
        } catch (err) {
          return false;
        }
        if (!decoded || /[\\s\\x00-\\x1f\\x7f]/.test(decoded)) return false;
        if (/^[A-Za-z][A-Za-z0-9+.\\-]*:/i.test(decoded)) return false;
        if (decoded.indexOf("//") === 0 || decoded.indexOf("/") === 0 || decoded.indexOf("\\\\") !== -1) {
          return false;
        }
        var depth = 0;
        var parts = decoded.split("/");
        for (var i = 0; i < parts.length; i++) {
          var seg = parts[i];
          if (!seg || seg === ".") continue;
          if (seg === "..") {
            depth -= 1;
            if (depth < 0) return false;
            continue;
          }
          if (seg.charAt(0) === ".") return false;
          depth += 1;
        }
        return depth > 0;
      }

      function tierColor(node) {
        if (node.status === "deprecated") return "#ef4444";
        if (node.trust_tier === "human-reviewed") return "#10b981";
        if (node.trust_tier === "machine-confirmed") return "#3b82f6";
        return "#f59e0b";
      }

      function renderInspector(node) {
        var frag = document.createDocumentFragment();
        var heading = document.createElement("h3");
        heading.textContent = node.title || node.concept_id;
        frag.appendChild(heading);

        var fields = [
          ["Concept ID", node.concept_id],
          ["Type", node.type],
          ["Status", node.status],
          ["Trust Tier", node.trust_tier],
          ["Stale", String(Boolean(node.stale))]
        ];
        for (var i = 0; i < fields.length; i++) {
          var row = document.createElement("div");
          row.className = "meta-row";
          var strong = document.createElement("strong");
          strong.textContent = fields[i][0] + ": ";
          row.appendChild(strong);
          row.appendChild(document.createTextNode(String(fields[i][1] || "")));
          frag.appendChild(row);
        }

        if (node.safe_href && isSafeHref(node.safe_href)) {
          var linkRow = document.createElement("div");
          linkRow.className = "meta-row";
          var anchor = document.createElement("a");
          anchor.setAttribute("href", node.safe_href);
          anchor.setAttribute("rel", "noopener noreferrer");
          anchor.textContent = "Open source document (" + node.rel_path + ")";
          linkRow.appendChild(anchor);
          frag.appendChild(linkRow);
        }

        inspector.replaceChildren(frag);
        statusBanner.textContent = "Inspecting " + node.concept_id;
      }

      var positions = Object.create(null);
      var cx = 480;
      var cy = 320;
      var radius = Math.max(120, Math.min(240, nodes.length * 22));
      for (var i = 0; i < nodes.length; i++) {
        var angle = (2 * Math.PI * i) / Math.max(1, nodes.length);
        positions[nodes[i].concept_id] = {
          x: cx + radius * Math.cos(angle),
          y: cy + radius * Math.sin(angle)
        };
      }

      var edgeGroup = document.createElementNS(SVG_NS, "g");
      for (var e = 0; e < edges.length; e++) {
        var p1 = positions[edges[e].source];
        var p2 = positions[edges[e].target];
        if (!p1 || !p2) continue;
        var line = document.createElementNS(SVG_NS, "line");
        line.setAttribute("x1", String(p1.x));
        line.setAttribute("y1", String(p1.y));
        line.setAttribute("x2", String(p2.x));
        line.setAttribute("y2", String(p2.y));
        line.setAttribute("stroke", "#475569");
        line.setAttribute("stroke-width", "1.5");
        edgeGroup.appendChild(line);
      }
      svg.appendChild(edgeGroup);

      var nodeGroup = document.createElementNS(SVG_NS, "g");
      for (var n = 0; n < nodes.length; n++) {
        (function (node) {
          var pos = positions[node.concept_id];
          var g = document.createElementNS(SVG_NS, "g");
          g.setAttribute("tabindex", "0");
          g.style.cursor = "pointer";

          var circle = document.createElementNS(SVG_NS, "circle");
          circle.setAttribute("cx", String(pos.x));
          circle.setAttribute("cy", String(pos.y));
          circle.setAttribute("r", "18");
          circle.setAttribute("fill", tierColor(node));
          circle.setAttribute("stroke", "#e2e8f0");
          circle.setAttribute("stroke-width", "1.5");
          g.appendChild(circle);

          var label = document.createElementNS(SVG_NS, "text");
          label.setAttribute("x", String(pos.x));
          label.setAttribute("y", String(pos.y + 32));
          label.setAttribute("text-anchor", "middle");
          label.setAttribute("fill", "#e2e8f0");
          label.setAttribute("font-size", "11");
          label.textContent = node.concept_id;
          g.appendChild(label);

          g.addEventListener("click", function () { renderInspector(node); });
          g.addEventListener("keydown", function (evt) {
            if (evt.key === "Enter" || evt.key === " ") renderInspector(node);
          });
          nodeGroup.appendChild(g);
        })(nodes[n]);
      }
      svg.appendChild(nodeGroup);
      if (nodes.length > 0) {
        renderInspector(nodes[0]);
      }
    })();
"""


def _csp_sha256_token(content: str) -> str:
    digest = hashlib.sha256(content.encode("utf-8")).digest()
    return f"'sha256-{base64.b64encode(digest).decode('ascii')}'"


STRICT_VIEWER_CSP: str = (
    f"default-src 'none'; "
    f"script-src {_csp_sha256_token(_VIEWER_SCRIPT_JS)}; "
    f"style-src {_csp_sha256_token(_VIEWER_STYLE_CSS)}; "
    f"img-src data:; base-uri 'none'; form-action 'none';"
)


@dataclass(frozen=True)
class GraphData:
    """Directed dependency graph extracted from an OKF v0.3 bundle."""

    bundle_name: str
    nodes: tuple[dict[str, Any], ...]
    edges: tuple[dict[str, str], ...]
    orphans: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bundle_name": self.bundle_name,
            "nodes": list(self.nodes),
            "edges": list(self.edges),
            "orphans": list(self.orphans),
        }


def is_safe_viewer_href(raw_href: str) -> bool:
    """Allow ONLY `https://` URLs and normalized in-bundle relative paths without traversal."""
    if not isinstance(raw_href, str):
        return False
    cleaned = raw_href.strip()
    if not cleaned or "\x00" in cleaned or "\\" in cleaned:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        return False
    if cleaned.startswith("//"):
        return False

    parsed = urlsplit(cleaned)
    if parsed.scheme:
        return parsed.scheme.lower() == "https" and bool(parsed.netloc)
    if _URI_SCHEME_RE.match(cleaned):
        return False

    # Reject root-anchored paths; allow normalized in-bundle relative paths only.
    path_part = cleaned.split("#", 1)[0].split("?", 1)[0]
    decoded = unquote(path_part)
    if not decoded or decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded or "\x00" in decoded:
        return False
    if urlsplit(decoded).scheme or _URI_SCHEME_RE.match(decoded):
        return False

    depth = 0
    for segment in decoded.split("/"):
        if segment in {"", "."}:
            continue
        if segment == "..":
            depth -= 1
            if depth < 0:
                return False
            continue
        if segment.startswith("."):
            return False
        depth += 1
    return depth > 0


def escape_json_for_html_script(payload: Any) -> str:
    """Serialize JSON safely for inline HTML `<script>` blocks, neutralizing `<`, `>`, `&`, U+2028/U+2029."""
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _strip_fences(text: str) -> str:
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip(" \t")
        nl = "\n" if line.endswith("\n") else ""
        if not in_fence:
            m_open = _FENCE_OPEN_RE.match(line)
            if m_open:
                in_fence = True
                fence_char = m_open.group(1)[0]
                fence_len = len(m_open.group(1))
                out.append(nl)
                continue
            out.append(line)
        else:
            if stripped.startswith(fence_char * fence_len) and stripped.strip(fence_char + " \t\r\n") == "":
                in_fence = False
            out.append(nl)
    return "".join(out)


def _extract_links(body: str) -> list[str]:
    prose = _INLINE_CODE_RE.sub("", _strip_fences(body))
    targets: list[str] = []
    for match in _MD_LINK_RE.finditer(prose):
        raw = match.group(1).strip()
        if raw.startswith("<") and ">" in raw:
            raw = raw[1 : raw.index(">")].strip()
        elif raw:
            raw = raw.split()[0].strip()
        if raw:
            targets.append(raw)
    return targets


def _doc_title(doc: OkfDocument) -> str:
    fm_title = doc.frontmatter.get("title")
    if isinstance(fm_title, str) and fm_title.strip():
        return fm_title.strip()
    m_h1 = _H1_RE.search(doc.body)
    if m_h1:
        return m_h1.group(1).strip()
    return doc.concept_id


def build_bundle_graph(bundle_root: Path) -> GraphData:
    """Parse an OKF v0.3 bundle into concept nodes, directed in-bundle edges, and orphan IDs."""
    root = Path(bundle_root).resolve()
    concepts: dict[str, OkfDocument] = {}
    all_docs: list[OkfDocument] = []

    for walk_root, dirs, filenames in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        walk_path = Path(walk_root)
        for fname in sorted(filenames):
            if fname.startswith(".") or not fname.lower().endswith(".md"):
                continue
            full = walk_path / fname
            if is_hidden_path(full.relative_to(root)):
                continue
            try:
                doc = parse_okf_file(root, full)
            except (OkfParseError, PathSecurityError):
                continue
            all_docs.append(doc)
            if doc.kind == "concept":
                concepts[doc.concept_id] = doc

    nodes: list[dict[str, Any]] = []
    for cid in sorted(concepts.keys()):
        doc = concepts[cid]
        fm = doc.frontmatter
        stale_flag, _ = is_stale(fm)
        safe_href = doc.rel_path if is_safe_viewer_href(doc.rel_path) else ""
        nodes.append(
            {
                "concept_id": cid,
                "rel_path": doc.rel_path,
                "title": _doc_title(doc),
                "type": str(fm.get("type", "Concept")),
                "status": effective_status(fm),
                "trust_tier": derive_trust_tier(fm),
                "stale": stale_flag,
                "safe_href": safe_href,
            }
        )

    edge_set: set[tuple[str, str]] = set()
    in_degree: dict[str, int] = {cid: 0 for cid in concepts}

    for doc in all_docs:
        src_is_concept = doc.concept_id in concepts
        for raw_target in _extract_links(doc.body):
            lowered = raw_target.lower()
            if raw_target.startswith("#") or lowered.startswith(("https://", "http://", "mailto:")):
                continue
            try:
                resolved = resolve_okf_link(root, doc.path, raw_target)
            except PathSecurityError:
                continue
            if not resolved.is_file():
                continue
            try:
                target_id = path_to_concept_id(root, resolved)
            except PathSecurityError:
                continue
            if target_id not in concepts or target_id == doc.concept_id:
                continue
            if src_is_concept:
                edge_set.add((doc.concept_id, target_id))
            in_degree[target_id] = in_degree.get(target_id, 0) + 1

    # Also track `superseded_by` edges between concepts.
    for cid, doc in sorted(concepts.items()):
        raw_sup = doc.frontmatter.get("superseded_by")
        if isinstance(raw_sup, str) and raw_sup.strip():
            try:
                resolved = resolve_okf_link(root, doc.path, raw_sup)
                target_id = path_to_concept_id(root, resolved)
            except PathSecurityError:
                continue
            if target_id in concepts and target_id != cid:
                edge_set.add((cid, target_id))
                in_degree[target_id] = in_degree.get(target_id, 0) + 1

    edges = tuple({"source": s, "target": t} for s, t in sorted(edge_set))
    orphans = tuple(
        cid for cid in sorted(concepts.keys()) if cid != "index" and in_degree.get(cid, 0) == 0
    )
    return GraphData(
        bundle_name=root.name,
        nodes=tuple(nodes),
        edges=edges,
        orphans=orphans,
    )


def compute_blast_radius(graph: GraphData, target_concept_id: str) -> dict[str, Any]:
    """Run bidirectional BFS over `graph` to identify upstream dependencies and downstream impacted concepts."""
    forward: dict[str, list[str]] = collections.defaultdict(list)
    reverse: dict[str, list[str]] = collections.defaultdict(list)
    for edge in graph.edges:
        src = edge["source"]
        tgt = edge["target"]
        forward[src].append(tgt)
        reverse[tgt].append(src)

    def _bfs(adj: dict[str, list[str]]) -> dict[str, int]:
        distances: dict[str, int] = {}
        queue: collections.deque[tuple[str, int]] = collections.deque([(target_concept_id, 0)])
        seen: set[str] = {target_concept_id}
        while queue:
            cur, dist = queue.popleft()
            for nxt in sorted(adj.get(cur, [])):
                if nxt in seen:
                    continue
                seen.add(nxt)
                distances[nxt] = dist + 1
                queue.append((nxt, dist + 1))
        return distances

    upstream_dist = _bfs(forward)
    downstream_dist = _bfs(reverse)
    hop_distances: dict[str, int] = {target_concept_id: 0}
    for cid, d in upstream_dist.items():
        hop_distances[cid] = min(d, hop_distances.get(cid, d))
    for cid, d in downstream_dist.items():
        hop_distances[cid] = min(d, hop_distances.get(cid, d))

    return {
        "target": target_concept_id,
        "upstream_dependencies": sorted(upstream_dist.keys()),
        "downstream_impacted": sorted(downstream_dist.keys()),
        "hop_distances": hop_distances,
    }


def render_viz_html(
    bundle_root: Path,
    *,
    output_path: Path | None = None,
    bundle_name: str | None = None,
) -> str:
    """Render a self-contained, zero-CDN, CSP-hardened offline SVG + vanilla JS graph viewer."""
    graph = build_bundle_graph(bundle_root)
    title_text = bundle_name or graph.bundle_name
    safe_title_html = html_lib.escape(title_text, quote=True)
    payload = graph.to_dict()
    payload["bundle_name"] = title_text
    escaped_json = escape_json_for_html_script(payload)

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="{STRICT_VIEWER_CSP}">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>OKF v0.3 Knowledge Graph — {safe_title_html}</title>
  <style>{_VIEWER_STYLE_CSS}</style>
</head>
<body>
  <header>
    <strong id="bundle-heading">{safe_title_html}</strong>
    <span id="graph-counts"></span>
  </header>
  <main>
    <div id="canvas-wrap">
      <svg id="okf-svg" viewBox="0 0 960 640" role="img" aria-label="OKF v0.3 Knowledge Graph"></svg>
    </div>
    <aside>
      <div id="status-banner" role="status">Select any concept node to inspect trust, status, and links.</div>
      <div id="inspector"></div>
    </aside>
  </main>
  <script id="okf-graph-data" type="application/json">{escaped_json}</script>
  <script>{_VIEWER_SCRIPT_JS}</script>
</body>
</html>
"""

    if output_path is not None:
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(html_doc, encoding="utf-8")

    return html_doc
