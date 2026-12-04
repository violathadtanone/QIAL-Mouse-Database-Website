from __future__ import annotations

import asyncio
import json

import backend.app.main as main_module
from backend.app.config import AppSettings
from backend.app.schemas import ChatResponse
from fastapi.testclient import TestClient


class _FakeAssistant:
    def answer(self, request) -> ChatResponse:
        return ChatResponse(answer="Verified response.", conversation_id="test-id")


def test_chat_requires_access_code_and_enforces_daily_limit(monkeypatch) -> None:
    settings = AppSettings(
        assistant_access_token="test-access-code",
        chat_requests_per_minute=5,
        daily_chat_request_limit=1,
    )
    monkeypatch.setattr(main_module, "settings", settings)
    monkeypatch.setattr(main_module.app.state, "assistant", _FakeAssistant())
    monkeypatch.setattr(
        main_module.app.state,
        "chat_limiter",
        main_module.ChatRequestLimiter(5, 1),
    )
    client = TestClient(main_module.app)

    health = client.get("/api/health").json()
    assert health["assistant_access_required"] is True
    assert health["assistant_access_configured"] is True
    unauthorized = client.post(
        "/api/research/chat",
        json={"message": "Summarize the available MRI records."},
    )
    authorized = client.post(
        "/api/research/chat",
        headers={"Authorization": "Bearer test-access-code"},
        json={"message": "Summarize the available MRI records."},
    )
    over_limit = client.post(
        "/api/research/chat",
        headers={"Authorization": "Bearer test-access-code"},
        json={"message": "Summarize the available MRI records."},
    )

    assert unauthorized.status_code == 401
    assert authorized.status_code == 200
    assert authorized.json()["answer"] == "Verified response."
    assert over_limit.status_code == 429
    assert over_limit.json()["detail"] == "The assistant has reached its daily request limit."


def test_chat_fails_closed_when_access_is_required_but_unconfigured(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        main_module,
        "settings",
        AppSettings(require_assistant_access=True),
    )
    client = TestClient(main_module.app)

    health = client.get("/api/health").json()
    assert health["assistant_access_required"] is True
    assert health["assistant_access_configured"] is False

    response = client.post(
        "/api/research/chat",
        json={"message": "Summarize the available MRI records."},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Assistant access is not configured."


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
