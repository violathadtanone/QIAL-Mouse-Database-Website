from __future__ import annotations

import asyncio
import json

import backend.app.main as main_module
from backend.app.config import AppSettings
from backend.app.schemas import ChatResponse
from fastapi.testclient import TestClient


class _FakeAssistant:
    def __init__(self) -> None:
        self.calls = 0

    def answer(self, request) -> ChatResponse:
        self.calls += 1
        return ChatResponse(answer="Verified response.", conversation_id="test-id")


def test_chat_is_public_without_an_access_code_and_enforces_daily_limit(
    monkeypatch,
) -> None:
    settings = AppSettings(
        chat_requests_per_minute=5,
        daily_chat_request_limit=2,
    )
    monkeypatch.setattr(main_module, "settings", settings)
    assistant = _FakeAssistant()
    monkeypatch.setattr(main_module.app.state, "assistant", assistant)
    monkeypatch.setattr(
        main_module.app.state,
        "chat_limiter",
        main_module.ChatRequestLimiter(5, 2),
    )
    client = TestClient(main_module.app)

    health = client.get("/api/health").json()
    assert health["assistant_access_required"] is False
    first = client.post(
        "/api/research/chat",
        json={"message": "Summarize the available MRI records."},
    )
    second = client.post(
        "/api/research/chat",
        json={"message": "Summarize the available MRI records."},
    )
    over_limit = client.post(
        "/api/research/chat",
        json={"message": "Summarize the available MRI records."},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert assistant.calls == 2
    assert over_limit.status_code == 429
    assert over_limit.json()["detail"] == "The assistant has reached its daily request limit."


def test_chat_rate_limit_applies_to_public_requests(monkeypatch) -> None:
    assistant = _FakeAssistant()
    monkeypatch.setattr(
        main_module,
        "settings",
        AppSettings(
            chat_requests_per_minute=1,
            daily_chat_request_limit=10,
        ),
    )
    monkeypatch.setattr(main_module.app.state, "assistant", assistant)
    monkeypatch.setattr(
        main_module.app.state,
        "chat_limiter",
        main_module.ChatRequestLimiter(1, 10),
    )
    client = TestClient(main_module.app)

    first = client.post(
        "/api/research/chat",
        json={"message": "Read the research records."},
    )
    rate_limited = client.post(
        "/api/research/chat",
        json={"message": "Read the research records."},
    )

    assert first.status_code == 200
    assert rate_limited.status_code == 429
    assert rate_limited.headers["Retry-After"] == "60"
    assert assistant.calls == 1


def test_chat_cors_preflight_allows_only_configured_frontend_origin() -> None:
    from backend.app.main import app, settings

    client = TestClient(app)
    allowed_origin = settings.allowed_origins[0]
    allowed = client.options(
        "/api/research/chat",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    denied = client.options(
        "/api/research/chat",
        headers={
            "Origin": "https://unapproved.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == allowed_origin
    assert "content-type" in allowed.headers["access-control-allow-headers"].lower()
    assert "authorization" not in allowed.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-origin" not in denied.headers


def test_streaming_post_body_is_limited_without_content_length() -> None:
    incoming = iter(
        [
            {"type": "http.request", "body": b"x" * 65_536, "more_body": True},
            {"type": "http.request", "body": b"x", "more_body": False},
        ]
    )
    outgoing = []

    async def receive():
        return next(incoming)

    async def send(message):
        outgoing.append(message)

    async def app(scope, receive, send):
        while (await receive()).get("more_body", False):
            pass
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = main_module.RequestBodyLimitMiddleware(
        app, max_body_bytes=65_536
    )
    asyncio.run(
        middleware(
            {"type": "http", "method": "POST", "headers": []},
            receive,
            send,
        )
    )

    assert outgoing[0]["status"] == 413
    assert json.loads(outgoing[1]["body"]) == {
        "detail": "Request body exceeds the 64 KiB limit."
    }
