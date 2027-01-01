"""
Web fetch tool — fetches and extracts text content from URLs.

Requests go through the egress guard (public addresses only, redirects included);
trafilatura does the article extraction. The session factory wraps the tool so that
each call needs the user's approval (packages/core/tools/outbound.py).
All errors are returned as strings so the LLM can reason about failures.
"""

import httpx
import trafilatura

from packages.core.tools.base import Capability, ToolDefinition
from packages.core.tools.egress import EgressRefused, FetchLimits, fetch

_MAX_BYTES = 50_000  # 50 KB cap on extracted content
_TIMEOUT = 10.0


def _fetch_url(url: str) -> str:
    """Fetch a URL and return its extracted text content."""
    try:
        page = fetch(url, FetchLimits(timeout_seconds=_TIMEOUT))
    except EgressRefused as e:
        return f"Error: Refused to fetch {url}: {e}"
    except httpx.TimeoutException:
        return f"Error: Request to {url} timed out after {int(_TIMEOUT)}s."
    except (httpx.RequestError, httpx.InvalidURL) as e:
        return f"Error: Network error fetching {url}: {e}"
    if page.status >= 400:
        return f"Error: HTTP {page.status} from {url}."

    # httpx picks the charset from the header, as it does for a normal response
    html = httpx.Response(page.status, headers={"content-type": page.content_type}, content=page.body).text

    # Try trafilatura for clean article extraction
    extracted = trafilatura.extract(html)
    if not extracted:
        # Fall back to a raw HTML slice so the LLM still gets something
        extracted = html[:_MAX_BYTES]
        if len(html) > _MAX_BYTES:
            extracted += "\n\n[Content truncated at 50 KB]"
        return extracted

    if len(extracted) > _MAX_BYTES:
        extracted = extracted[:_MAX_BYTES] + "\n\n[Content truncated at 50 KB]"

    return extracted


FETCH_URL_TOOL = ToolDefinition(
    name="fetch_url",
    description=(  # pragma: no mutate
        "Fetch the text content of a web page. "  # pragma: no mutate
        "Use this to read articles, documentation, or any public URL. "  # pragma: no mutate
        "Returns the extracted text. Returns an error string on failure."  # pragma: no mutate
    ),
    parameters={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "The full URL to fetch (must start with http:// or https://).",  # pragma: no mutate
            }
        },
        "required": ["url"],
    },
    execute=_fetch_url,
    capabilities=frozenset({Capability.UNTRUSTED_INPUT, Capability.OUTBOUND}),
)
