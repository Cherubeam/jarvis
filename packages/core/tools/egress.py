"""Egress guard: the only way `fetch_url` reaches the web.

Copied, not imported, from personal-intelligence `src/personal_intelligence/research/egress.py`
(its SEC-15) at commit 9cbf050b54176f42c6ca6897bd6d3db6069fd513, with
`tests/unit/test_egress.py`. Only the User-Agent, type hints and formatting differ; fix bugs in both.

Suite threat model TM-13 (T8.2, SSRF). A fetch may go to public addresses
only. The host is resolved here, every address it resolves to must be public,
and the connection goes to the checked address (``Host`` and TLS SNI keep the
name), so a second DNS answer can't swap in loopback. Redirects are followed
by hand and each hop is checked the same way. Size and time are capped.
Known limit: the size cap counts decompressed bytes, one chunk at a time.

Whether an address is public is Python's ``is_global`` (IANA special-purpose
registries), which refuses loopback, RFC 1918, link-local, 100.64.0.0/10 (the
tailnet), IPv6 ULA and link-local; plus no multicast, and IPv4 embedded in
IPv6 (mapped, NAT64) is judged as the IPv4 address it reaches.
"""

from __future__ import annotations

import ipaddress
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import httpx

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

#: host, port -> getaddrinfo-style results
Resolver = Callable[[str, int], list[Any]]

_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_REDIRECTS = {301, 302, 303, 307, 308}
_HEADERS = {"User-Agent": "JARVIS/1.0"}


class EgressRefused(Exception):  # noqa: N818  (name kept from the original)
    """The guard refused a fetch: scheme, address, redirect or size."""


@dataclass(frozen=True)
class FetchLimits:
    """Per-fetch caps (``research.fetch`` in the config)."""

    max_bytes: int = 2_000_000
    timeout_seconds: float = 20
    max_redirects: int = 5


@dataclass(frozen=True)
class Fetched:
    url: str  # after redirects
    status: int
    content_type: str
    body: bytes
    truncated: bool


def is_public(ip: IPAddress) -> bool:
    """True if *ip* is a global unicast address (see the module docstring)."""
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif ip in _NAT64:
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return ip.is_global and not ip.is_multicast


def _system_resolve(host: str, port: int) -> list[Any]:
    return socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)


def resolve_public(host: str, port: int, resolve: Resolver = _system_resolve) -> IPAddress:
    """Resolve *host* and return an address to connect to.

    Every address must be public, not just the first: a name that resolves to
    a public and a private address is refused.
    """
    try:
        infos = resolve(host, port)
    except OSError as exc:
        raise EgressRefused(f"{host} does not resolve: {exc}") from exc
    addresses = [ipaddress.ip_address(info[4][0].split("%", 1)[0]) for info in infos]
    if not addresses:
        raise EgressRefused(f"{host} does not resolve")
    for address in addresses:
        if not is_public(address):
            raise EgressRefused(f"{host} resolves to non-public address {address}")
    return addresses[0]


def _target(url: str, resolve: Resolver) -> tuple[httpx.URL, str, str]:
    """The checked IP URL to request, the ``Host`` header and the SNI name."""
    parsed = httpx.URL(url)
    if parsed.scheme not in ("http", "https"):
        raise EgressRefused(f"scheme {parsed.scheme!r} is not http(s): {url}")
    if parsed.userinfo:
        raise EgressRefused(f"credentials in the URL: {url}")
    if not parsed.host:
        raise EgressRefused(f"no host: {url}")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    address = resolve_public(parsed.host, port, resolve)
    return parsed.copy_with(host=str(address)), parsed.netloc.decode("ascii"), parsed.host


def fetch(
    url: str,
    limits: FetchLimits = FetchLimits(),  # noqa: B008  (frozen dataclass)
    *,
    headers: dict[str, str] | None = None,
    resolve: Resolver = _system_resolve,
    transport: httpx.BaseTransport | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> Fetched:
    """GET *url* within the guard. Raises ``EgressRefused`` or ``httpx.HTTPError``.

    *headers* are the caller's own (an API's client id, ``Accept``). They are
    sent on every hop, so they must never hold a secret; ``Host`` is always
    the guard's.
    """
    deadline = clock() + limits.timeout_seconds
    # trust_env=False: no proxy from HTTP(S)_PROXY (it would connect for us,
    # bypassing the checked address) and no credentials from .netrc.
    with httpx.Client(transport=transport, follow_redirects=False, headers=_HEADERS, trust_env=False) as client:
        for _hop in range(limits.max_redirects + 1):
            target, host_header, sni = _target(url, resolve)
            remaining = deadline - clock()
            if remaining <= 0:
                raise EgressRefused(f"time limit of {limits.timeout_seconds}s reached: {url}")
            request = client.build_request(
                "GET",
                target,
                headers={**(headers or {}), "Host": host_header},
                timeout=remaining,
                extensions={"sni_hostname": sni},
            )
            response = client.send(request, stream=True)
            try:
                location = response.headers.get("location")
                if response.status_code in _REDIRECTS and location:
                    url = urljoin(url, location)
                    continue
                body, truncated = _read_capped(response, limits.max_bytes, deadline, clock)
                return Fetched(
                    url=url,
                    status=response.status_code,
                    content_type=response.headers.get("content-type", ""),
                    body=body,
                    truncated=truncated,
                )
            finally:
                response.close()
    raise EgressRefused(f"more than {limits.max_redirects} redirects: {url}")


def _read_capped(
    response: httpx.Response, max_bytes: int, deadline: float, clock: Callable[[], float]
) -> tuple[bytes, bool]:
    body = bytearray()
    for chunk in response.iter_bytes():
        if clock() > deadline:
            raise EgressRefused("time limit reached while reading")
        body.extend(chunk)
        if len(body) > max_bytes:
            return bytes(body[:max_bytes]), True
    return bytes(body), False
