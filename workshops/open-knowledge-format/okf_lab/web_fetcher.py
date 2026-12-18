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
"""SSRF-hardened, IP-pinned, streaming HTTPS fetcher for OKF web documentation ingestion."""

from __future__ import annotations

import ipaddress
import posixpath
import socket
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

import httpx

MAX_RESPONSE_BYTES: int = 40_960  # 40 KB streaming cap
MAX_REDIRECTS: int = 3
CONNECT_TIMEOUT_S: float = 5.0
READ_TIMEOUT_S: float = 10.0

_CGNAT_NETWORK: ipaddress.IPv4Network = ipaddress.ip_network("100.64.0.0/10")
_REDIRECT_STATUS_CODES: frozenset[int] = frozenset({301, 302, 303, 307, 308})


class SsrfBlockedError(ValueError):
    """Raised when a URL, host, path, or resolved IP violates SSRF allowlist or global-IP rules."""


class FetchLimitError(ValueError):
    """Raised when a fetch exceeds redirect limits or strict response byte caps."""


@dataclass(frozen=True)
class FetchedPage:
    """Normalized result of a validated, IP-pinned HTTPS fetch."""

    url: str
    resolved_ip: str
    status_code: int
    content_type: str
    text: str
    bytes_read: int
    truncated: bool
    outbound_links: tuple[str, ...]


class _HrefCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        for attr_name, attr_val in attrs:
            if attr_name.lower() == "href" and attr_val:
                self.hrefs.append(attr_val.strip())


def _extract_outbound_https_links(html_text: str, base_url: str) -> tuple[str, ...]:
    parser = _HrefCollector()
    try:
        parser.feed(html_text)
    except Exception:
        return ()
    seen: set[str] = set()
    links: list[str] = []
    for raw_href in parser.hrefs:
        resolved = urljoin(base_url, raw_href)
        parsed = urlsplit(resolved)
        if parsed.scheme.lower() == "https" and parsed.netloc and resolved not in seen:
            seen.add(resolved)
            links.append(resolved)
    return tuple(links)


def _assert_ipv4_global(addr: ipaddress.IPv4Address, raw_label: str) -> None:
    if (
        addr in _CGNAT_NETWORK
        or addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
        or not addr.is_global
    ):
        raise SsrfBlockedError(f"Non-global or restricted IPv4 address blocked: {raw_label!r}")


def validate_ip_is_global(
    ip_str: str,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """Validate an IPv4/IPv6 literal is globally routable, unwrapping IPv4-mapped, 6to4, and Teredo."""
    if not isinstance(ip_str, str) or not ip_str.strip():
        raise SsrfBlockedError("IP address must be a non-empty string.")
    cleaned = ip_str.strip().split("%", 1)[0]
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError as exc:
        raise SsrfBlockedError(f"Invalid IP address literal: {ip_str!r}") from exc

    if isinstance(addr, ipaddress.IPv4Address):
        _assert_ipv4_global(addr, ip_str)
        return addr

    # IPv6: unwrap embedded IPv4 transitions BEFORE checking top-level IPv6 flags.
    if addr.ipv4_mapped is not None:
        _assert_ipv4_global(addr.ipv4_mapped, ip_str)
    if addr.sixtofour is not None:
        _assert_ipv4_global(addr.sixtofour, ip_str)
    if addr.teredo is not None:
        teredo_server, teredo_client = addr.teredo
        _assert_ipv4_global(teredo_server, ip_str)
        _assert_ipv4_global(teredo_client, ip_str)

    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
        or addr.is_site_local
        or not addr.is_global
    ):
        raise SsrfBlockedError(f"Non-global or restricted IPv6 address blocked: {ip_str!r}")

    return addr


def resolve_and_pin_host(
    hostname: str,
    port: int,
    *,
    resolver: Callable[..., list[Any]] | None = None,
) -> str:
    """Resolve `hostname`, validate EVERY returned IP is globally routable, and return the pinned IP."""
    if not isinstance(hostname, str) or not hostname.strip():
        raise SsrfBlockedError("Hostname must be non-empty.")
    clean_host = hostname.strip().strip("[]")

    # Direct IP literal check (skip DNS if literal IP)
    try:
        validated = validate_ip_is_global(clean_host)
        return str(validated)
    except ValueError as exc:
        # Distinguish a syntactically valid non-global IP from a domain name.
        try:
            ipaddress.ip_address(clean_host.split("%", 1)[0])
        except ValueError:
            pass
        else:
            raise SsrfBlockedError(str(exc)) from exc

    getaddrinfo_fn = resolver if resolver is not None else socket.getaddrinfo
    try:
        records = getaddrinfo_fn(clean_host, port, 0, socket.SOCK_STREAM)
    except OSError as exc:
        raise SsrfBlockedError(f"DNS resolution failed for {clean_host!r}: {exc}") from exc

    if not records:
        raise SsrfBlockedError(f"DNS resolution returned no addresses for {clean_host!r}.")

    validated_ips: list[str] = []
    for entry in records:
        sockaddr = entry[4]
        ip_literal = str(sockaddr[0])
        validated = validate_ip_is_global(ip_literal)
        validated_ips.append(str(validated))

    return validated_ips[0]


def _normalize_url_path(path_value: str) -> str:
    norm = posixpath.normpath(path_value or "/")
    if not norm.startswith("/"):
        norm = f"/{norm}"
    if path_value.endswith("/") and norm != "/":
        norm = f"{norm}/"
    return norm


def _validate_url_policy(
    url: str,
    *,
    allowed_hosts: Collection[str],
    allowed_path_prefixes: Sequence[str],
    denied_path_substrings: Sequence[str],
    allowed_ports: Collection[int] = (443,),
) -> tuple[str, int, str, str]:
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https":
        raise SsrfBlockedError(
            f"Only `https://` URLs are allowed; blocked scheme {parsed.scheme!r} in {url!r}."
        )
    if parsed.username is not None or parsed.password is not None:
        raise SsrfBlockedError(f"Embedded credentials are forbidden in URL: {url!r}")
    if not parsed.hostname:
        raise SsrfBlockedError(f"URL is missing a hostname: {url!r}")

    hostname = parsed.hostname.lower()
    try:
        port = parsed.port if parsed.port is not None else 443
    except ValueError as exc:
        raise SsrfBlockedError(f"Malformed port in URL: {url!r}") from exc
    if port < 1 or port > 65535:
        raise SsrfBlockedError(f"Invalid port {port} in URL: {url!r}")
    allowed_port_set = {int(p) for p in allowed_ports}
    if not allowed_port_set or port not in allowed_port_set:
        raise SsrfBlockedError(
            f"Port {port} is not in allowed_ports {sorted(allowed_port_set)} for URL: {url!r}"
        )

    if allowed_hosts:
        allowed_lower = {h.strip().lower() for h in allowed_hosts if h.strip()}
        if hostname not in allowed_lower:
            raise SsrfBlockedError(
                f"Host {hostname!r} is not in allowed_hosts {sorted(allowed_lower)}."
            )

    raw_path = parsed.path or "/"
    decoded_path = raw_path
    for _ in range(3):
        next_decoded = unquote(decoded_path)
        if next_decoded == decoded_path:
            break
        decoded_path = next_decoded

    for candidate in (raw_path, decoded_path):
        if "\x00" in candidate or "\\" in candidate or any(ord(c) < 32 or ord(c) == 127 for c in candidate):
            raise SsrfBlockedError(f"Forbidden control or backslash character in URL path: {raw_path!r}")
        if any(seg == ".." for seg in candidate.split("/")):
            raise SsrfBlockedError(f"Dot-segment path traversal is forbidden in URL path: {raw_path!r}")

    raw_norm = _normalize_url_path(raw_path)
    decoded_norm = _normalize_url_path(decoded_path)

    if allowed_path_prefixes:
        if not (
            any(raw_norm.startswith(pref) for pref in allowed_path_prefixes)
            and any(decoded_norm.startswith(pref) for pref in allowed_path_prefixes)
        ):
            raise SsrfBlockedError(
                f"Path {decoded_norm!r} does not match allowed_path_prefixes {list(allowed_path_prefixes)!r}."
            )

    candidates_lower = (
        raw_path.lower(),
        raw_norm.lower(),
        decoded_path.lower(),
        decoded_norm.lower(),
    )
    for denied in denied_path_substrings:
        denied_lower = denied.lower()
        if denied_lower and any(denied_lower in cand for cand in candidates_lower):
            raise SsrfBlockedError(f"Path {decoded_norm!r} matches denied substring {denied!r}.")

    path_and_query = f"{raw_norm}?{parsed.query}" if parsed.query else raw_norm
    return hostname, port, decoded_norm, path_and_query


def fetch_url_safe(
    url: str,
    *,
    allowed_hosts: Collection[str] = (),
    allowed_path_prefixes: Sequence[str] = (),
    denied_path_substrings: Sequence[str] = (),
    allowed_ports: Collection[int] = (443,),
    max_bytes: int = MAX_RESPONSE_BYTES,
    max_redirects: int = MAX_REDIRECTS,
    strict_size: bool = False,
    resolver: Callable[..., list[Any]] | None = None,
    transport: Any | None = None,
) -> FetchedPage:
    """Fetch an HTTPS URL using connection-level IP pinning, redirect validation, and streaming byte caps."""
    if max_bytes <= 0:
        raise ValueError(f"`max_bytes` must be positive, got {max_bytes}.")
    if max_redirects < 0:
        raise ValueError(f"`max_redirects` must be >= 0, got {max_redirects}.")

    timeout = httpx.Timeout(
        connect=CONNECT_TIMEOUT_S,
        read=READ_TIMEOUT_S,
        write=CONNECT_TIMEOUT_S,
        pool=CONNECT_TIMEOUT_S,
    )
    current_url = url
    redirects_followed = 0

    with httpx.Client(
        transport=transport,
        follow_redirects=False,
        timeout=timeout,
        trust_env=False,
    ) as client:
        while True:
            hostname, port, _path, path_and_query = _validate_url_policy(
                current_url,
                allowed_hosts=allowed_hosts,
                allowed_path_prefixes=allowed_path_prefixes,
                denied_path_substrings=denied_path_substrings,
                allowed_ports=allowed_ports,
            )
            pinned_ip = resolve_and_pin_host(hostname, port, resolver=resolver)
            ip_host = f"[{pinned_ip}]" if ":" in pinned_ip else pinned_ip
            port_part = "" if port == 443 else f":{port}"
            pinned_url = f"https://{ip_host}{port_part}{path_and_query}"
            host_header = hostname if port == 443 else f"{hostname}:{port}"

            with client.stream(
                "GET",
                pinned_url,
                headers={"Host": host_header},
                extensions={"sni_hostname": hostname},
            ) as response:
                status_code = int(response.status_code)
                location = response.headers.get("location")
                if status_code in _REDIRECT_STATUS_CODES and location:
                    redirects_followed += 1
                    if redirects_followed > max_redirects:
                        raise FetchLimitError(
                            f"Redirect chain exceeded max_redirects={max_redirects} starting from {url!r}."
                        )
                    current_url = urljoin(current_url, location.strip())
                    continue

                content_type = str(response.headers.get("content-type", ""))
                buf = bytearray()
                truncated = False

                for chunk in response.iter_bytes():
                    if not chunk:
                        continue
                    remaining = max_bytes - len(buf)
                    if remaining <= 0 or len(chunk) > remaining:
                        if strict_size:
                            raise FetchLimitError(
                                f"Response from {current_url!r} exceeded max_bytes={max_bytes}."
                            )
                        if remaining > 0:
                            buf.extend(chunk[:remaining])
                        truncated = True
                        break
                    buf.extend(chunk)

                raw_bytes = bytes(buf)
                text = raw_bytes.decode("utf-8", errors="replace")
                outbound = (
                    _extract_outbound_https_links(text, current_url)
                    if "html" in content_type.lower() or "<a " in text.lower()
                    else ()
                )
                return FetchedPage(
                    url=current_url,
                    resolved_ip=pinned_ip,
                    status_code=status_code,
                    content_type=content_type,
                    text=text,
                    bytes_read=len(raw_bytes),
                    truncated=truncated,
                    outbound_links=outbound,
                )
