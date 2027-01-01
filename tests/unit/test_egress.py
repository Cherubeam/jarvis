"""Tests for the egress guard behind fetch_url (suite threat model TM-13).

Copied with `packages/core/tools/egress.py` from personal-intelligence; see there for the commit.
"""

from __future__ import annotations

import socket

import httpx
import pytest

from packages.core.tools.egress import EgressRefused, FetchLimits, fetch

PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    def resolve(host: str, port: int) -> list:
        if host not in table:
            raise socket.gaierror(f"unknown host {host}")
        return [
            (socket.AF_INET6 if ":" in a else socket.AF_INET, socket.SOCK_STREAM, 6, "", (a, port)) for a in table[host]
        ]

    return resolve


def _no_network(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"guard let a request through to {request.url}")


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8100/conversations/search",  # Cortex
        "http://[::1]:8200/",  # PI over IPv6 loopback
        "http://100.100.100.100/",  # Tailscale's MagicDNS address (tailnet range)
        "http://169.254.169.254/latest/meta-data/",  # link-local metadata
        "http://[fd7a:115c:a1e0::1]/",  # tailnet IPv6 (ULA)
        "http://[::ffff:127.0.0.1]/",  # IPv4-mapped loopback
        "http://[64:ff9b::7f00:1]/",  # NAT64 to loopback
        "http://0.0.0.0:8123/",
        "http://224.0.0.1/",
    ],
)
def test_non_public_addresses_are_refused(url: str) -> None:
    with pytest.raises(EgressRefused):
        fetch(url, resolve=_literal, transport=httpx.MockTransport(_no_network))


def _literal(host: str, port: int) -> list:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    return [(family, socket.SOCK_STREAM, 6, "", (host, port))]


def test_hostname_resolving_to_private_address_is_refused() -> None:
    resolve = _resolver({"intranet.example": ["10.0.0.5"]})
    with pytest.raises(EgressRefused, match=r"10\.0\.0\.5"):
        fetch("https://intranet.example/", resolve=resolve, transport=httpx.MockTransport(_no_network))


def test_hostname_with_any_private_address_is_refused() -> None:
    resolve = _resolver({"mixed.example": [PUBLIC, "127.0.0.1"]})
    with pytest.raises(EgressRefused):
        fetch("https://mixed.example/", resolve=resolve, transport=httpx.MockTransport(_no_network))


def test_redirect_to_loopback_is_refused() -> None:
    resolve = _resolver({"evil.example": [PUBLIC], "localhost": ["127.0.0.1"]})
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://localhost:8100/chunks/export"})

    with pytest.raises(EgressRefused, match=r"127\.0\.0\.1"):
        fetch("https://evil.example/", resolve=resolve, transport=httpx.MockTransport(handler))
    assert len(seen) == 1


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/", "gopher://example.com/"])
def test_only_http_and_https(url: str) -> None:
    with pytest.raises(EgressRefused, match="scheme"):
        fetch(url, resolve=_literal, transport=httpx.MockTransport(_no_network))


def test_credentials_in_url_are_refused() -> None:
    with pytest.raises(EgressRefused, match="credentials"):
        fetch("https://user:pw@example.com/", resolve=_resolver({"example.com": [PUBLIC]}))


def test_connects_to_the_checked_address_and_keeps_the_name() -> None:
    """The second DNS answer can't swap the address: the request goes to the IP checked."""
    resolve = _resolver({"jobs.example": [PUBLIC]})
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text="posting", headers={"content-type": "text/html"})

    result = fetch("https://jobs.example/p/1", resolve=resolve, transport=httpx.MockTransport(handler))
    assert seen[0].url.host == PUBLIC
    assert seen[0].headers["host"] == "jobs.example"
    assert seen[0].extensions["sni_hostname"] == "jobs.example"
    assert (result.url, result.status, result.body, result.truncated) == (
        "https://jobs.example/p/1",
        200,
        b"posting",
        False,
    )


def test_public_redirect_is_followed_and_each_hop_checked() -> None:
    resolve = _resolver({"a.example": [PUBLIC], "b.example": ["93.184.215.15"]})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers["host"] == "a.example":
            return httpx.Response(301, headers={"location": "https://b.example/final"})
        return httpx.Response(200, text="ok")

    result = fetch("https://a.example/", resolve=resolve, transport=httpx.MockTransport(handler))
    assert result.url == "https://b.example/final" and result.body == b"ok"


def test_redirect_loop_is_capped() -> None:
    resolve = _resolver({"loop.example": [PUBLIC]})
    handler = lambda request: httpx.Response(302, headers={"location": "/again"})  # noqa: E731
    with pytest.raises(EgressRefused, match="redirects"):
        fetch(
            "https://loop.example/",
            FetchLimits(max_redirects=3),
            resolve=resolve,
            transport=httpx.MockTransport(handler),
        )


def test_body_is_capped() -> None:
    resolve = _resolver({"big.example": [PUBLIC]})
    handler = lambda request: httpx.Response(200, content=b"x" * 5000)  # noqa: E731
    result = fetch(
        "https://big.example/", FetchLimits(max_bytes=1000), resolve=resolve, transport=httpx.MockTransport(handler)
    )
    assert len(result.body) == 1000 and result.truncated


def test_time_is_capped() -> None:
    resolve = _resolver({"slow.example": [PUBLIC]})
    ticks = iter([0.0, 0.0])  # deadline, then the request; reading happens at 30 s
    handler = lambda request: httpx.Response(200, content=b"x" * 10)  # noqa: E731
    with pytest.raises(EgressRefused, match="time limit reached while reading"):
        fetch(
            "https://slow.example/",
            FetchLimits(timeout_seconds=20),
            resolve=resolve,
            transport=httpx.MockTransport(handler),
            clock=lambda: next(ticks, 30.0),
        )


def test_proxy_settings_are_ignored(monkeypatch) -> None:
    """A proxy from the environment would connect for us, bypassing the checked address."""
    built: list[dict] = []
    real_client = httpx.Client

    def client(**kwargs):
        built.append(kwargs)
        return real_client(**kwargs)

    monkeypatch.setattr(httpx, "Client", client)
    handler = lambda request: httpx.Response(200, text="ok")  # noqa: E731
    fetch(
        "https://jobs.example/", resolve=_resolver({"jobs.example": [PUBLIC]}), transport=httpx.MockTransport(handler)
    )
    assert built[0]["trust_env"] is False


def test_unresolvable_host_is_refused() -> None:
    with pytest.raises(EgressRefused, match="does not resolve"):
        fetch("https://nowhere.example/", resolve=_resolver({}))


def test_caller_headers_are_sent_and_host_stays_the_guards() -> None:
    """A caller's headers (an API's client id) go out; ``Host`` can't be overridden."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(request.headers)
        return httpx.Response(200, content=b"ok")

    fetch(
        "https://example.com/",
        headers={"X-API-Key": "public-id", "Host": "127.0.0.1"},
        resolve=_resolver({"example.com": [PUBLIC]}),
        transport=httpx.MockTransport(handler),
    )
    assert seen["x-api-key"] == "public-id" and seen["host"] == "example.com"
