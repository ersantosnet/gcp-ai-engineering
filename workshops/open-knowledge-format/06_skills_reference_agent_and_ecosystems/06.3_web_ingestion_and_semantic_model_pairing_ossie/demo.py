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
"""Lesson 06.3 demo: IP-pinned SSRF streaming web_fetcher (F-02) and Apache Ossie 0.1.1 pairing (F-06)."""

from __future__ import annotations

import argparse
import json
import socket
import sys
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import httpx
import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import verify_ossie_model_hash  # noqa: E402
from okf_lab.parser import YAML12SafeLoader, parse_okf_file  # noqa: E402
from okf_lab.web_fetcher import (  # noqa: E402
    MAX_REDIRECTS,
    MAX_RESPONSE_BYTES,
    FetchLimitError,
    SsrfBlockedError,
    fetch_url_safe,
    validate_ip_is_global,
)

OSSIE_SAMPLE_DIR = WORKSHOP_ROOT / "data" / "ossie_model_sample"


class ChunkedByteStream(httpx.SyncByteStream):
    """Stream deterministic byte chunks so `iter_bytes()` truncation can be observed locally."""

    def __init__(self, payload: bytes, chunk_size: int = 8192) -> None:
        self._payload = payload
        self._chunk_size = chunk_size
        self.chunks_yielded = 0

    def __iter__(self) -> Iterator[bytes]:
        for offset in range(0, len(self._payload), self._chunk_size):
            self.chunks_yielded += 1
            yield self._payload[offset : offset + self._chunk_size]


class InMemoryHttpTransport(httpx.BaseTransport):
    """Local `httpx.BaseTransport` recording IP-pinned URL, `Host`, and `sni_hostname` without network I/O."""

    def __init__(self, routes: Mapping[str, tuple[int, dict[str, str], bytes]]) -> None:
        self._routes = dict(routes)
        self.recorded_requests: list[dict[str, Any]] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.recorded_requests.append(
            {
                "url_host": request.url.host,
                "path": request.url.path,
                "host_header": request.headers.get("host"),
                "sni_hostname": request.extensions.get("sni_hostname"),
            }
        )
        status, headers, body = self._routes.get(
            request.url.path, (404, {"content-type": "text/plain"}, b"not found")
        )
        return httpx.Response(status, headers=headers, stream=ChunkedByteStream(body))


def _static_dns(mapping: Mapping[str, Sequence[str]]) -> Any:
    def _resolve(host: str, port: int, *_args: Any) -> list[Any]:
        ips = mapping.get(host, ())
        results = []
        for ip in ips:
            family = socket.AF_INET6 if ":" in ip else socket.AF_INET
            results.append((family, socket.SOCK_STREAM, 6, "", (ip, port)))
        return results

    return _resolve


def demonstrate_ssrf_and_streaming() -> dict[str, Any]:
    """Verify IP validation, IP pinning (`Host` + `sni_hostname`), 40 KB streaming cap, and redirect blocks."""
    ip_probes = (
        "93.184.216.34",
        "169.254.169.254",
        "100.64.0.1",
        "::ffff:169.254.169.254",
        "::1",
        "10.0.0.1",
    )
    ip_matrix: dict[str, bool] = {}
    for ip in ip_probes:
        try:
            validate_ip_is_global(ip)
            ip_matrix[ip] = True
        except SsrfBlockedError:
            ip_matrix[ip] = False

    dns_resolver = _static_dns({"docs.example.com": ("93.184.216.34",)})
    oversize_html = b"<html><body>" + (b"A" * 65_536) + b"</body></html>"
    transport = InMemoryHttpTransport(
        {
            "/metrics/gross-margin": (
                200,
                {"content-type": "text/html; charset=utf-8"},
                b'<html><body><h1>Gross Margin</h1><a href="/metrics/revenue">Revenue</a></body></html>',
            ),
            "/metrics/huge": (
                200,
                {"content-type": "text/html; charset=utf-8"},
                oversize_html,
            ),
            "/metrics/evil-redirect": (
                302,
                {"location": "https://169.254.169.254/computeMetadata/v1/"},
                b"",
            ),
        }
    )

    clean_page = fetch_url_safe(
        "https://docs.example.com/metrics/gross-margin",
        allowed_hosts=("docs.example.com",),
        allowed_path_prefixes=("/metrics/",),
        resolver=dns_resolver,
        transport=transport,
    )
    truncated_page = fetch_url_safe(
        "https://docs.example.com/metrics/huge",
        allowed_hosts=("docs.example.com",),
        allowed_path_prefixes=("/metrics/",),
        resolver=dns_resolver,
        transport=transport,
    )

    strict_blocked = False
    try:
        fetch_url_safe(
            "https://docs.example.com/metrics/huge",
            allowed_hosts=("docs.example.com",),
            allowed_path_prefixes=("/metrics/",),
            strict_size=True,
            resolver=dns_resolver,
            transport=transport,
        )
    except FetchLimitError:
        strict_blocked = True

    redirect_ssrf_blocked = False
    try:
        fetch_url_safe(
            "https://docs.example.com/metrics/evil-redirect",
            allowed_hosts=("docs.example.com",),
            allowed_path_prefixes=("/metrics/",),
            resolver=dns_resolver,
            transport=transport,
        )
    except SsrfBlockedError:
        redirect_ssrf_blocked = True

    return {
        "caps": {"max_response_bytes": MAX_RESPONSE_BYTES, "max_redirects": MAX_REDIRECTS},
        "ip_global_validation": ip_matrix,
        "pinned_request_observed": transport.recorded_requests[0],
        "clean_fetch": {
            "resolved_ip": clean_page.resolved_ip,
            "bytes_read": clean_page.bytes_read,
            "truncated": clean_page.truncated,
            "outbound_links": list(clean_page.outbound_links),
        },
        "oversize_streaming_check": {
            "bytes_read": truncated_page.bytes_read,
            "truncated": truncated_page.truncated,
            "strict_size_raised_fetch_limit": strict_blocked,
        },
        "redirect_to_metadata_blocked": redirect_ssrf_blocked,
    }


def demonstrate_ossie_pairing() -> dict[str, Any]:
    """Verify Stage 1 SHA-256 `hmac.compare_digest` binding and Stage 2 query surface on Ossie 0.1.1 fixture."""
    concept_doc = parse_okf_file(OSSIE_SAMPLE_DIR, OSSIE_SAMPLE_DIR / "gross-margin-ossie.md")
    fm = concept_doc.frontmatter
    model_path = OSSIE_SAMPLE_DIR / str(fm["semantic_model"])
    expected_hash = str(fm["semantic_model_version"])

    valid_ok, computed_hash = verify_ossie_model_hash(model_path, expected_hash)
    tampered_ok, _ = verify_ossie_model_hash(model_path, "sha256:" + ("0" * 64))

    ossie_yaml = yaml.load(model_path.read_text(encoding="utf-8"), Loader=YAML12SafeLoader)  # noqa: S506
    yaml_metrics = {m["name"] for m in ossie_yaml.get("metrics", ())}
    yaml_dims = {d["name"] for d in ossie_yaml.get("dimensions", ())}

    return {
        "ossie_version": ossie_yaml.get("ossie_version"),
        "stage_1_hash_verified": valid_ok,
        "stage_1_tampered_hash_rejected": not tampered_ok,
        "computed_sha256": computed_hash,
        "stage_2_bounded_surface": {
            "metric": fm.get("metric"),
            "metric_present_in_yaml": fm.get("metric") in yaml_metrics,
            "dimensions": list(fm.get("dimensions", ())),
            "all_dimensions_present_in_yaml": set(fm.get("dimensions", ())).issubset(yaml_dims),
            "default_time_dimension": fm.get("default_time_dimension"),
        },
    }


def run_demo(*, dry_run: bool = True) -> dict[str, Any]:
    """Run Lesson 06.3 SSRF web fetcher and Apache Ossie 0.1.1 pairing walkthrough offline."""
    return {
        "lesson": "06.3_web_ingestion_and_semantic_model_pairing_ossie",
        "dry_run": dry_run,
        "web_fetcher_ssrf_defense": demonstrate_ssrf_and_streaming(),
        "apache_ossie_pairing": demonstrate_ossie_pairing(),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lesson 06.3: IP-Pinned SSRF Web Ingestion & Apache Ossie 0.1.1 Pairing"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run offline SSRF transport tests and Apache Ossie SHA-256 verification (default).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    print(json.dumps(run_demo(dry_run=args.dry_run), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
