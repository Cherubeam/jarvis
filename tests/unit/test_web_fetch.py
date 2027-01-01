"""
Unit tests for the fetch_url web fetch tool.
"""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from packages.core.tools.base import Capability
from packages.core.tools.egress import EgressRefused, Fetched
from packages.core.tools.web_fetch import _MAX_BYTES, FETCH_URL_TOOL, _fetch_url

_FETCH = "packages.core.tools.web_fetch.fetch"


def _page(body: str | bytes, status: int = 200, content_type: str = "text/html; charset=utf-8") -> Fetched:
    raw = body.encode() if isinstance(body, str) else body
    return Fetched(url="https://example.com/", status=status, content_type=content_type, body=raw, truncated=False)


@pytest.mark.unit
class TestFetchUrlTool:
    def test_tool_definition_structure(self):
        assert FETCH_URL_TOOL.name == "fetch_url"
        params = FETCH_URL_TOOL.parameters
        assert params["type"] == "object"
        assert set(params["properties"].keys()) == {"url"}
        assert params["properties"]["url"]["type"] == "string"
        assert params["required"] == ["url"]
        assert callable(FETCH_URL_TOOL.execute)

    def test_successful_fetch_with_trafilatura_extraction(self):
        html = "<html><body><article>Clean article text here.</article></body></html>"
        page = _page(html)

        with (
            patch(_FETCH, return_value=page),
            patch(
                "packages.core.tools.web_fetch.trafilatura.extract",
                return_value="Clean article text here.",
            ),
        ):
            result = _fetch_url("https://example.com/article")

        assert result == "Clean article text here."

    def test_falls_back_to_raw_html_when_trafilatura_returns_none(self):
        html = "<html><body>Raw HTML content</body></html>"
        page = _page(html)

        with (
            patch(_FETCH, return_value=page),
            patch("packages.core.tools.web_fetch.trafilatura.extract", return_value=None),
        ):
            result = _fetch_url("https://example.com")

        assert "Raw HTML content" in result

    def test_timeout_returns_error_string(self):
        with patch(_FETCH, side_effect=httpx.TimeoutException("timeout")):
            result = _fetch_url("https://example.com")

        assert result == "Error: Request to https://example.com timed out after 10s."

    def test_http_error_returns_error_string(self):
        with patch(_FETCH, return_value=_page("<html>gone</html>", status=404)):
            result = _fetch_url("https://example.com/missing")

        assert result == "Error: HTTP 404 from https://example.com/missing."

    def test_network_error_returns_error_string(self):
        with patch(
            _FETCH,
            side_effect=httpx.RequestError("connection refused", request=MagicMock()),
        ):
            result = _fetch_url("https://example.com")

        assert result.startswith("Error: Network error fetching https://example.com:")
        assert "connection refused" in result

    def test_content_truncated_at_50kb(self):
        large_content = "x" * (_MAX_BYTES + 1000)
        page = _page("<html><body>stub</body></html>")

        with (
            patch(_FETCH, return_value=page),
            patch("packages.core.tools.web_fetch.trafilatura.extract", return_value=large_content),
        ):
            result = _fetch_url("https://example.com")

        assert result.endswith("\n\n[Content truncated at 50 KB]")
        assert len(result) == _MAX_BYTES + len("\n\n[Content truncated at 50 KB]")

    def test_content_exactly_at_max_not_truncated(self):
        """Boundary: content exactly at _MAX_BYTES should NOT be truncated."""
        exact_content = "x" * _MAX_BYTES
        page = _page("<html><body>stub</body></html>")

        with (
            patch(_FETCH, return_value=page),
            patch("packages.core.tools.web_fetch.trafilatura.extract", return_value=exact_content),
        ):
            result = _fetch_url("https://example.com")

        assert result == exact_content
        assert "[Content truncated" not in result

    def test_raw_html_fallback_truncated_when_large(self):
        large_html = "A" * (_MAX_BYTES + 5000)
        page = _page(large_html)

        with (
            patch(_FETCH, return_value=page),
            patch("packages.core.tools.web_fetch.trafilatura.extract", return_value=None),
        ):
            result = _fetch_url("https://example.com")

        assert result.endswith("\n\n[Content truncated at 50 KB]")
        assert result[:_MAX_BYTES] == "A" * _MAX_BYTES

    def test_raw_html_exactly_at_max_not_truncated(self):
        """Boundary: raw HTML fallback exactly at _MAX_BYTES should NOT truncate."""
        exact_html = "B" * _MAX_BYTES
        page = _page(exact_html)

        with (
            patch(_FETCH, return_value=page),
            patch("packages.core.tools.web_fetch.trafilatura.extract", return_value=None),
        ):
            result = _fetch_url("https://example.com")

        assert result == exact_html
        assert "[Content truncated" not in result

    def test_goes_through_the_egress_guard(self):
        """Loopback is refused before any request: Cortex, PI and JARVIS itself listen there."""
        for url in ("http://127.0.0.1:8100/chunks/export", "http://[::1]:8200/", "http://192.168.1.1/"):
            result = _fetch_url(url)
            assert result.startswith(f"Error: Refused to fetch {url}: ")
            assert "non-public address" in result

    def test_refused_redirect_returns_error_string(self):
        refusal = EgressRefused("localhost resolves to non-public address 127.0.0.1")
        with patch(_FETCH, side_effect=refusal):
            result = _fetch_url("https://evil.example/")
        assert result == f"Error: Refused to fetch https://evil.example/: {refusal}"

    def test_malformed_url_returns_error_string(self):
        assert _fetch_url("https://example.com/\x00").startswith("Error: Network error fetching https://example.com/")

    def test_charset_comes_from_the_content_type(self):
        page = _page("Übergröße".encode("latin-1"), content_type="text/html; charset=iso-8859-1")
        with (
            patch(_FETCH, return_value=page),
            patch("packages.core.tools.web_fetch.trafilatura.extract", return_value=None),
        ):
            assert _fetch_url("https://example.com") == "Übergröße"

    def test_is_tagged_untrusted_and_outbound_and_not_confirmed_by_itself(self):
        assert FETCH_URL_TOOL.capabilities == {Capability.UNTRUSTED_INPUT, Capability.OUTBOUND}
        assert FETCH_URL_TOOL.confirmed is False
