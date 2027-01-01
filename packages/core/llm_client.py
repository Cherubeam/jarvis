"""
Thin wrapper around LiteLLM for unified LLM access.
Supports multiple providers via LiteLLM's routing conventions.
"""

import re
from collections.abc import Generator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import litellm

from packages.core.model_resolver import get_api_key, infer_provider, zdr_params

if TYPE_CHECKING:
    from packages.core.cost_ledger import CostLedger


def _apply_cache_control(messages: list[dict[str, Any]], model: str) -> list[dict[str, Any]]:
    """Add cache_control breakpoint to system message for Anthropic models.

    Only activates when the model string contains 'anthropic' (covers both
    openrouter/anthropic/... and direct anthropic/... models).
    """
    if "anthropic" not in model:
        return messages
    if not messages or messages[0].get("role") != "system":
        return messages

    system_msg = messages[0]
    content = system_msg["content"]

    if isinstance(content, str):
        messages = [
            {
                "role": "system",
                "content": [
                    {
                        "type": "text",
                        "text": content,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
            },
            *messages[1:],
        ]
    return messages


def _get_nested(obj: Any, *attrs: str) -> Any:
    """Safely traverse nested attributes, returning None if any is missing."""
    for attr in attrs:
        obj = getattr(obj, attr, None)
        if obj is None:
            return None
    return obj


def _extract_cache_tokens(usage: Any) -> tuple[int, int]:
    """Extract cache read/write tokens from a usage object, regardless of provider.

    Anthropic: cache_read_input_tokens, cache_creation_input_tokens
    OpenAI:    prompt_tokens_details.cached_tokens (read only, no write concept)
    LiteLLM:   May normalize to cache_read_input_tokens / cache_creation_input_tokens
    """
    cache_read = (
        getattr(usage, "cache_read_input_tokens", 0)
        or _get_nested(usage, "prompt_tokens_details", "cached_tokens")
        or 0
    )
    cache_write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    return cache_read, cache_write


def _attach_generation_id(usage: "TokenUsage", generation_id: str | None, model: str) -> None:
    """Record an OpenRouter stream's generation id so its billed usage can be looked up."""
    if generation_id and model.startswith("openrouter/"):
        usage.generation_ids = [generation_id]


class InsufficientCreditsError(Exception):
    """Raised when OpenRouter returns 402 due to insufficient credits."""

    def __init__(self, requested: int, affordable: int, original_error: Exception):
        self.requested = requested
        self.affordable = affordable
        self.original_error = original_error
        super().__init__(f"Requested {requested} tokens but can only afford {affordable}")


class PromptTokenLimitError(Exception):
    """Raised when prompt tokens exceed the API key's monthly limit."""

    def __init__(self, prompt_tokens: int, limit: int, original_error: Exception):
        self.prompt_tokens = prompt_tokens
        self.limit = limit
        self.original_error = original_error
        super().__init__(f"Prompt tokens ({prompt_tokens}) exceed key limit ({limit})")


_AFFORDABLE_TOKENS_RE = re.compile(r"can only afford (\d+)")
_PROMPT_LIMIT_RE = re.compile(r"Prompt tokens limit exceeded:\s*(\d+)\s*>\s*(\d+)")


def _parse_credit_error(
    error: Exception,
    max_tokens: int | None,
) -> InsufficientCreditsError | PromptTokenLimitError | None:
    """Parse a 402 API error into a typed exception, or return None."""
    if getattr(error, "status_code", None) != 402:
        return None
    msg = str(error)
    prompt_match = _PROMPT_LIMIT_RE.search(msg)
    if prompt_match:
        return PromptTokenLimitError(int(prompt_match.group(1)), int(prompt_match.group(2)), error)
    match = _AFFORDABLE_TOKENS_RE.search(msg)
    if not match:
        return None
    return InsufficientCreditsError(max_tokens or 0, int(match.group(1)), error)


@dataclass
class TokenUsage:
    """Token usage statistics from a single API call."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    # Exact billed cost reported by the provider (OpenRouter `usage.cost` on non-streamed
    # responses, or its billing record looked up after a stream); None when not reported.
    # Takes precedence over price-table estimates, and marks the token counts as exact too.
    reported_cost: float | None = None
    # OpenRouter generation ids of streamed calls, whose usage LiteLLM replaces with a local
    # estimate. StreamHandler looks up the billed record for each at the end of a turn.
    generation_ids: list[str] = field(default_factory=list)

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        costs = [c for c in (self.reported_cost, other.reported_cost) if c is not None]
        return TokenUsage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
            reported_cost=sum(costs) if costs else None,
            generation_ids=self.generation_ids + other.generation_ids,
        )


def reported_cost(usage: Any) -> float | None:
    """The provider-reported cost on a response's usage object, if it carries one."""
    cost = getattr(usage, "cost", None)
    return float(cost) if isinstance(cost, int | float) and not isinstance(cost, bool) else None


def served_model(response: Any) -> str | None:
    """The model that actually answered (differs from the request for routers like openrouter/auto)."""
    model = getattr(response, "model", None)
    return model if isinstance(model, str) and model else None


@dataclass
class StreamToolResult:
    """Result from a streaming call that detected tool calls instead of content."""

    tool_calls: list[Any]  # Accumulated tool call objects
    usage: TokenUsage
    finish_reason: str = "tool_calls"


class StreamingResponse:
    """Wrapper for streaming that captures both content and usage."""

    def __init__(self, generator: Generator[str, None, tuple[TokenUsage, object]]):
        self._generator = generator
        self._usage: TokenUsage | None = None
        self._raw_response: object | None = None

    def __iter__(self) -> "StreamingResponse":
        return self

    def __next__(self) -> str:
        try:
            return next(self._generator)
        except StopIteration as e:
            self._usage, self._raw_response = e.value
            raise

    @property
    def usage(self) -> TokenUsage:
        """Get token usage. Only available after iteration completes."""
        return self._usage or TokenUsage()

    @property
    def raw_response(self) -> object | None:
        """Get the raw LiteLLM response object. Only available after iteration completes."""
        return self._raw_response


class LLMClient:
    """Handles communication with LLM providers via LiteLLM."""

    def __init__(
        self,
        api_keys: dict[str, str],
        default_model: str,
        extra_body: dict[str, dict[str, Any]] | None = None,
    ):
        """
        Initialize the LLM client.

        Args:
            api_keys: Mapping of provider name -> API key
                      (e.g. {"openrouter": "sk-...", "anthropic": "sk-ant-..."})
            default_model: Default LiteLLM-routable model ID
                           (e.g. "openrouter/anthropic/claude-sonnet-4.6")
            extra_body: Per-model request body fields, keyed by full model ID
                        (e.g. {"openrouter/qwen/...": {"reasoning": {"effort": "none"}}})
        """
        self.api_keys = api_keys
        self.default_model = default_model
        self.extra_body = extra_body or {}
        # Spend ledger shared by every caller of this client (set by the session factory)
        self.ledger: CostLedger | None = None

    def set_model(self, model_id: str) -> None:
        """Switch the default model mid-session."""
        self.default_model = model_id

    def _resolve_api_key(self, model: str) -> str | None:
        """Pick the right API key based on the model's provider prefix."""
        provider = infer_provider(model)
        return get_api_key(provider, self.api_keys)

    def _base_kwargs(self, messages: list[dict[str, Any]], model: str | None, stream: bool) -> dict[str, Any]:
        """Build the litellm.completion kwargs shared by every call path."""
        model_to_use = model or self.default_model
        kwargs: dict[str, Any] = dict(
            model=model_to_use,
            messages=_apply_cache_control(messages, model_to_use),
            stream=stream,
            api_key=self._resolve_api_key(model_to_use),
        )
        if stream:
            kwargs["stream_options"] = {"include_usage": True}
        body = self.extra_body.get(model_to_use, {})
        body = {**body, **zdr_params(model_to_use, body.get("provider"))}
        if body:
            kwargs["extra_body"] = body
        return kwargs

    def complete(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> Any:
        """
        Non-streaming completion. Used in the agentic tool-calling loop
        and as the primary path when streaming is disabled.

        Args:
            messages: List of {"role": "...", "content": "..."} dicts
            model: Override default model if needed
            tools: LiteLLM-formatted tool definitions
            temperature: Sampling temperature override
            max_tokens: Maximum tokens to generate

        Returns:
            Raw LiteLLM ModelResponse object
        """
        kwargs = self._base_kwargs(messages, model, stream=False)
        if tools:
            kwargs["tools"] = tools
        if temperature is not None:
            kwargs["temperature"] = temperature
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        try:
            return litellm.completion(**kwargs)
        except litellm.APIError as e:  # type: ignore[attr-defined]
            credit_err = _parse_credit_error(e, kwargs.get("max_tokens"))
            if credit_err:
                raise credit_err from e
            raise

    def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> StreamingResponse:
        """
        Stream a chat response, yielding chunks as they arrive.

        Args:
            messages: List of {"role": "...", "content": "..."} dicts
            model: Override default model if needed
            tools: LiteLLM-formatted tool definitions
            temperature: Sampling temperature override (None → not sent)
            max_tokens: Maximum tokens for the response

        Returns:
            StreamingResponse that yields text chunks and provides usage stats after completion
        """
        return StreamingResponse(
            self._stream_response(messages, model, tools, temperature=temperature, max_tokens=max_tokens)
        )

    def stream_with_tool_detection(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> StreamingResponse | StreamToolResult:
        """Stream a response, detecting tool calls without a separate complete() call.

        If the model wants to call tools, accumulates the full tool call info
        from streaming deltas and returns a StreamToolResult.
        If the model returns content, returns a normal StreamingResponse.

        This eliminates the separate complete() call in the agentic loop,
        saving one round-trip per non-tool query.
        """
        kwargs = self._base_kwargs(messages, model, stream=True)
        if tools:
            kwargs["tools"] = tools
        if temperature is not None:
            kwargs["temperature"] = temperature
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        try:
            response = litellm.completion(**kwargs)
        except litellm.APIError as e:  # type: ignore[attr-defined]
            credit_err = _parse_credit_error(e, kwargs.get("max_tokens"))
            if credit_err:
                raise credit_err from e
            raise

        # Peek at chunks to determine if this is a tool call or content response
        content_chunks: list[str] = []
        tool_call_deltas: dict[int, dict[str, Any]] = {}  # index -> accumulated tool call
        usage = TokenUsage()
        is_tool_response = False
        generation_id = None

        for chunk in response:
            generation_id = generation_id or getattr(chunk, "id", None)
            # Extract usage from final chunk
            if hasattr(chunk, "usage") and chunk.usage:
                cache_read, cache_write = _extract_cache_tokens(chunk.usage)
                usage = TokenUsage(
                    prompt_tokens=chunk.usage.prompt_tokens or 0,
                    completion_tokens=chunk.usage.completion_tokens or 0,
                    total_tokens=chunk.usage.total_tokens or 0,
                    cache_read_tokens=cache_read,
                    cache_write_tokens=cache_write,
                )

            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta

            # Accumulate tool call deltas
            if hasattr(delta, "tool_calls") and delta.tool_calls:
                is_tool_response = True
                for tc_delta in delta.tool_calls:
                    idx = tc_delta.index
                    if idx not in tool_call_deltas:
                        tool_call_deltas[idx] = {
                            "id": tc_delta.id or "",
                            "function": {"name": "", "arguments": ""},
                        }
                    entry = tool_call_deltas[idx]
                    if tc_delta.id:
                        entry["id"] = tc_delta.id
                    if hasattr(tc_delta, "function") and tc_delta.function:
                        if tc_delta.function.name:
                            entry["function"]["name"] = tc_delta.function.name
                        if tc_delta.function.arguments:
                            entry["function"]["arguments"] += tc_delta.function.arguments

            # Accumulate content
            if delta.content:
                content_chunks.append(delta.content)

        _attach_generation_id(usage, generation_id, kwargs["model"])

        if is_tool_response:
            # Build tool call objects that match the complete() response format
            from types import SimpleNamespace

            tool_calls = []
            for idx in sorted(tool_call_deltas):
                tc = tool_call_deltas[idx]
                tool_calls.append(
                    SimpleNamespace(
                        id=tc["id"],
                        function=SimpleNamespace(
                            name=tc["function"]["name"],
                            arguments=tc["function"]["arguments"],
                        ),
                        type="function",
                    )
                )
            return StreamToolResult(tool_calls=tool_calls, usage=usage)

        # Content response — wrap remaining content in a StreamingResponse
        def _replay_content() -> Generator[str, None, tuple[TokenUsage, object]]:
            yield from content_chunks
            return usage, response

        return StreamingResponse(_replay_content())

    def _stream_response(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> Generator[str, None, tuple[TokenUsage, object]]:
        """Stream the response chunk by chunk, returning usage stats and raw response at the end."""

        # LiteLLM will handle provider-specific auth and formatting
        kwargs = self._base_kwargs(messages, model, stream=True)
        if tools:
            kwargs["tools"] = tools
        if temperature is not None:
            kwargs["temperature"] = temperature
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        try:
            response = litellm.completion(**kwargs)
        except litellm.APIError as e:  # type: ignore[attr-defined]
            credit_err = _parse_credit_error(e, kwargs.get("max_tokens"))
            if credit_err:
                raise credit_err from e
            raise

        # Stream content chunks and extract usage from chunks
        usage = TokenUsage()
        generation_id = None

        for chunk in response:
            generation_id = generation_id or getattr(chunk, "id", None)
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

            # Check if this chunk contains usage info (usually the last chunk)
            if hasattr(chunk, "usage") and chunk.usage:
                cache_read, cache_write = _extract_cache_tokens(chunk.usage)
                usage = TokenUsage(
                    prompt_tokens=chunk.usage.prompt_tokens or 0,
                    completion_tokens=chunk.usage.completion_tokens or 0,
                    total_tokens=chunk.usage.total_tokens or 0,
                    cache_read_tokens=cache_read,
                    cache_write_tokens=cache_write,
                )

        _attach_generation_id(usage, generation_id, kwargs["model"])
        return usage, response
