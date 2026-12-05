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


def test_chat_requires_access_code_and_enforces_daily_limit(monkeypatch) -> None:
    settings = AppSettings(
        assistant_access_token="test-access-code-that-is-long-enough",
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
    assert health["assistant_access_required"] is True
    assert health["assistant_access_configured"] is True
    unauthorized = client.post(
        "/api/research/chat",
        json={"message": "Summarize the available MRI records."},
    )
    authorized = client.post(
        "/api/research/chat",
        headers={"Authorization": "Bearer test-access-code-that-is-long-enough"},
        json={"message": "Summarize the available MRI records."},
    )
    over_limit = client.post(
        "/api/research/chat",
        headers={"Authorization": "Bearer test-access-code-that-is-long-enough"},
        json={"message": "Summarize the available MRI records."},
    )

    assert unauthorized.status_code == 401
    assert assistant.calls == 1
    assert authorized.status_code == 200
    assert authorized.json()["answer"] == "Verified response."
    assert over_limit.status_code == 429
    assert over_limit.json()["detail"] == "The assistant has reached its daily request limit."


def test_short_access_code_fails_closed_before_provider_access(monkeypatch) -> None:
    assistant = _FakeAssistant()
    monkeypatch.setattr(
        main_module,
        "settings",
        AppSettings(
            assistant_access_token="too-short",
            require_assistant_access=True,
        ),
    )
    monkeypatch.setattr(main_module.app.state, "assistant", assistant)
    client = TestClient(main_module.app)

    response = client.post(
        "/api/research/chat",
        headers={"Authorization": "Bearer too-short"},
        json={"message": "Read the research records."},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Assistant access is not configured."
    assert assistant.calls == 0


def test_chat_rate_limit_applies_to_unauthorized_access_attempts(monkeypatch) -> None:
    assistant = _FakeAssistant()
    monkeypatch.setattr(
        main_module,
        "settings",
        AppSettings(
            assistant_access_token="a" * 32,
            require_assistant_access=True,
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

    unauthorized = client.post(
        "/api/research/chat",
        headers={"Authorization": "Bearer wrong-code"},
        json={"message": "Read the research records."},
    )
    rate_limited = client.post(
        "/api/research/chat",
        headers={"Authorization": "Bearer wrong-code"},
        json={"message": "Read the research records."},
    )

    assert unauthorized.status_code == 401
    assert rate_limited.status_code == 429
    assert rate_limited.headers["Retry-After"] == "60"
    assert assistant.calls == 0


def test_chat_cors_preflight_allows_only_configured_frontend_origin() -> None:
    from backend.app.main import app, settings

    client = TestClient(app)
    allowed_origin = settings.allowed_origins[0]
    allowed = client.options(
        "/api/research/chat",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    denied = client.options(
        "/api/research/chat",
        headers={
            "Origin": "https://unapproved.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == allowed_origin
    assert "authorization" in allowed.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-origin" not in denied.headers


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
