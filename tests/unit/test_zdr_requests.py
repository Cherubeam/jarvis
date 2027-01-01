"""Every OpenRouter request asks for a zero-data-retention route (suite threat model TM-10).

The wire tests let the pinned LiteLLM talk to a local HTTP server and read the JSON it
really sends: for embeddings and images an ``extra_body`` argument is accepted but ends up
nested, where OpenRouter would never see it.
"""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, ClassVar
from unittest.mock import MagicMock, patch

import litellm
import pytest

from packages.core.card_renderer import PatternData, generate_pattern_image
from packages.core.llm_client import LLMClient
from packages.core.model_resolver import AUTO_MODEL_ID, ZDR_PROVIDER, session_extra_body, zdr_params
from packages.core.rag.card_indexer import CardIndexer, CardSearcher
from packages.core.rag.outcome_indexer import OutcomeIndexer, OutcomeSearcher
from packages.core.settings import ModelsSettings, PatternCardImageGenerationSettings

LUNA = "openrouter/openai/gpt-6-luna"
EMBEDDING = "openrouter/openai/text-embedding-3-small"
ZDR = {"zdr": True, "data_collection": "deny"}
MESSAGES = [{"role": "user", "content": "synthetic text"}]


class _FakeOpenRouter(BaseHTTPRequestHandler):
    bodies: ClassVar[list[dict[str, Any]]] = []
    refuse: ClassVar[bool] = False

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.bodies.append(body)
        status, content_type = 200, "application/json"
        if self.refuse:
            status = 404
            message = "No endpoints found matching your data policy (Zero data retention)"
            reply = json.dumps({"error": {"message": message, "code": 404}})
        elif self.path.endswith("/embeddings"):
            item = {"object": "embedding", "index": 0, "embedding": [0.1, 0.2]}
            reply = json.dumps({"object": "list", "model": "m", "data": [item], "usage": {"prompt_tokens": 1}})
        elif body.get("stream"):
            chunk = {"id": "g", "object": "chat.completion.chunk", "created": 1, "model": "m"}
            chunk["choices"] = [{"index": 0, "delta": {"role": "assistant", "content": "hi"}, "finish_reason": "stop"}]
            content_type, reply = "text/event-stream", f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n"
        else:
            choice = {"index": 0, "message": {"role": "assistant", "content": "hi"}, "finish_reason": "stop"}
            usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
            reply = json.dumps({"id": "g", "object": "chat.completion", "choices": [choice], "usage": usage})
        self.send_response(status)
        self.send_header("content-type", content_type)
        self.send_header("content-length", str(len(reply.encode())))
        self.end_headers()
        self.wfile.write(reply.encode())

    def log_message(self, *args: Any) -> None:
        pass


@pytest.fixture
def openrouter(monkeypatch: pytest.MonkeyPatch) -> Iterator[type[_FakeOpenRouter]]:
    """A local stand-in for OpenRouter; yields the handler, whose ``bodies`` are the requests."""
    server = HTTPServer(("127.0.0.1", 0), _FakeOpenRouter)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_API_BASE", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(_FakeOpenRouter, "bodies", [])
    monkeypatch.setattr(_FakeOpenRouter, "refuse", False)
    yield _FakeOpenRouter
    server.shutdown()
    server.server_close()


def _rag(cls: type, model: str = EMBEDDING) -> Any:
    """An indexer or searcher without its ChromaDB store."""
    instance = cls.__new__(cls)
    instance.embedding_model = model
    instance.api_key = "test-key"
    instance.api_base = None
    instance._collection = MagicMock()
    instance._collection.count.return_value = 1
    empty = {"documents": [[]], "metadatas": [[]], "distances": [[]]}
    instance._collection.query.return_value = empty
    return instance


@pytest.mark.unit
class TestZdrParams:
    def test_openrouter_model_gets_the_block(self) -> None:
        assert zdr_params(LUNA) == {"provider": ZDR}

    def test_other_providers_get_nothing(self) -> None:
        assert zdr_params("anthropic/claude-opus-5.5") == {}
        assert zdr_params("gemini/imagen-4.0-generate-001") == {}

    def test_other_preferences_are_kept_but_zdr_cannot_be_switched_off(self) -> None:
        preferences = {"order": ["azure"], "zdr": False, "data_collection": "allow"}
        assert zdr_params(LUNA, preferences) == {"provider": {"order": ["azure"], **ZDR}}
        assert preferences["zdr"] is False  # the caller's settings are not modified
        assert ZDR_PROVIDER == ZDR


@pytest.mark.unit
class TestRequestBodies:
    """What the pinned LiteLLM puts on the wire."""

    def test_complete(self, openrouter: type[_FakeOpenRouter]) -> None:
        LLMClient({"openrouter": "test-key"}, LUNA).complete(MESSAGES)
        assert openrouter.bodies[0]["model"] == "openai/gpt-6-luna"
        assert openrouter.bodies[0]["provider"] == ZDR

    def test_both_stream_paths(self, openrouter: type[_FakeOpenRouter]) -> None:
        client = LLMClient({"openrouter": "test-key"}, LUNA)
        assert "".join(client.chat_stream(MESSAGES)) == "hi"
        client.stream_with_tool_detection(MESSAGES)
        assert [body["provider"] for body in openrouter.bodies] == [ZDR, ZDR]

    def test_reasoning_settings_survive(self, openrouter: type[_FakeOpenRouter]) -> None:
        extra_body = {LUNA: {"reasoning": {"effort": "none"}}}
        LLMClient({"openrouter": "test-key"}, LUNA, extra_body).complete(MESSAGES)
        assert openrouter.bodies[0]["reasoning"] == {"effort": "none"}
        assert openrouter.bodies[0]["provider"] == ZDR
        assert extra_body == {LUNA: {"reasoning": {"effort": "none"}}}

    def test_auto_router_block_survives(self, openrouter: type[_FakeOpenRouter]) -> None:
        models = ModelsSettings(extra_body={AUTO_MODEL_ID: {"provider": {"max_price": {"prompt": 1}}}})
        client = LLMClient({"openrouter": "test-key"}, AUTO_MODEL_ID, session_extra_body(models, "conv-1"))
        client.complete(MESSAGES)
        body = openrouter.bodies[0]
        assert body["plugins"] == [{"id": "auto-router", "cost_tier": "low"}]
        assert body["session_id"] == "conv-1"
        assert body["provider"] == {"max_price": {"prompt": 1}, **ZDR}

    def test_indexing_embeddings(self, openrouter: type[_FakeOpenRouter]) -> None:
        _rag(CardIndexer)._embed_batch(["synthetic"])
        _rag(OutcomeIndexer)._embed_batch(["synthetic"])
        assert [body["provider"] for body in openrouter.bodies] == [ZDR, ZDR]
        assert all("extra_body" not in body for body in openrouter.bodies)

    def test_query_embeddings(self, openrouter: type[_FakeOpenRouter]) -> None:
        _rag(CardSearcher).search("synthetic")
        _rag(OutcomeSearcher).search("synthetic")
        assert [body["provider"] for body in openrouter.bodies] == [ZDR, ZDR]

    def test_no_zdr_route_is_an_error_that_says_so(self, openrouter: type[_FakeOpenRouter]) -> None:
        openrouter.refuse = True
        with pytest.raises(litellm.NotFoundError, match="data policy"):
            LLMClient({"openrouter": "test-key"}, LUNA).complete(MESSAGES)
        with pytest.raises(litellm.NotFoundError, match="data policy"):
            _rag(OutcomeSearcher).search("synthetic")


@pytest.mark.unit
class TestImages:
    def _kwargs(self, tmp_path: Path, model: str) -> dict[str, Any]:
        config = PatternCardImageGenerationSettings(enabled=True, model=model)
        response = MagicMock(data=[MagicMock(b64_json="aGk=")])
        with patch("litellm.image_generation", return_value=response) as mock_generate:
            generate_pattern_image(PatternData(name="Synthetic"), tmp_path, config)
        kwargs: dict[str, Any] = mock_generate.call_args.kwargs
        return kwargs

    def test_openrouter_image_model_gets_the_block(self, tmp_path: Path) -> None:
        assert self._kwargs(tmp_path, "openrouter/google/gemini-3-pro-image")["provider"] == ZDR

    def test_default_gemini_route_does_not(self, tmp_path: Path) -> None:
        """Google's own API has no such request field; see docs/engineering/deployment.md."""
        model = PatternCardImageGenerationSettings().model
        assert model == "gemini/imagen-4.0-generate-001"
        assert "provider" not in self._kwargs(tmp_path, model)
