from __future__ import annotations

import hmac
import json
import time
from collections import deque
from datetime import datetime, timezone
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.app.config import get_settings
from backend.app.schemas import ChatRequest, ChatResponse
from backend.app.services.agent import AgentUnavailable, ResearchAssistant
from qial_pipeline.graph_ingest import load_graph_connection
from qial_pipeline.config import load_settings as load_pipeline_settings


settings = get_settings()
MIN_ASSISTANT_ACCESS_TOKEN_LENGTH = 32


class ChatRequestLimiter:
    def __init__(self, requests_per_minute: int, daily_limit: int) -> None:
        if requests_per_minute < 1 or daily_limit < 1:
            raise ValueError("Chat request limits must be positive integers.")
        self._requests_per_minute = requests_per_minute
        self._daily_limit = daily_limit
        self._minute_requests: deque[float] = deque()
        self._daily_count = 0
        self._current_day = datetime.now(timezone.utc).date()
        self._lock = Lock()

    def consume(self) -> str | None:
        now = time.monotonic()
        today = datetime.now(timezone.utc).date()
        with self._lock:
            if today != self._current_day:
                self._current_day = today
                self._daily_count = 0
            while self._minute_requests and now - self._minute_requests[0] >= 60:
                self._minute_requests.popleft()
            if self._daily_count >= self._daily_limit:
                return "daily"
            if len(self._minute_requests) >= self._requests_per_minute:
                return "minute"
            self._daily_count += 1
            self._minute_requests.append(now)
        return None


class RequestBodyLimitMiddleware:
    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self._app = app
        self._max_body_bytes = max_body_bytes

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self._app(scope, receive, send)
            return

        headers = dict(scope["headers"])
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                body_size = int(content_length)
            except ValueError:
                await self._send_error(
                    send, 400, "Invalid Content-Length header."
                )
                return
            if body_size > self._max_body_bytes:
                await self._send_error(
                    send, 413, "Request body exceeds the 64 KiB limit."
                )
                return

        received_bytes = 0
        body_too_large = False
        response_started = False

        async def receive_limited() -> Message:
            nonlocal received_bytes, body_too_large
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > self._max_body_bytes:
                    body_too_large = True
                    return {
                        "type": "http.request",
                        "body": b"",
                        "more_body": False,
                    }
            return message

        async def send_limited(message: Message) -> None:
            nonlocal response_started
            if body_too_large:
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        await self._app(scope, receive_limited, send_limited)
        if body_too_large and not response_started:
            await self._send_error(
                send, 413, "Request body exceeds the 64 KiB limit."
            )

    @staticmethod
    async def _send_error(send: Send, status_code: int, detail: str) -> None:
        body = json.dumps({"detail": detail}).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


app = FastAPI(
    title="QIAL-DB Research Assistant",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url=None,
)
app.add_middleware(RequestBodyLimitMiddleware, max_body_bytes=65_536)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.state.assistant = ResearchAssistant(settings)
app.state.chat_limiter = ChatRequestLimiter(
    settings.chat_requests_per_minute,
    settings.daily_chat_request_limit,
)


@app.get("/api/health")
def health() -> dict[str, object]:
    try:
        load_graph_connection()
        graph_configured = True
    except RuntimeError:
        graph_configured = False
    try:
        load_pipeline_settings()
        relational_configured = True
    except RuntimeError:
        relational_configured = False
    access_required = bool(settings.assistant_access_token) or settings.require_assistant_access
    access_configured = len(settings.assistant_access_token) >= MIN_ASSISTANT_ACCESS_TOKEN_LENGTH
    return {
        "status": "ok",
        "service": "qial-research-assistant",
        "model": settings.model,
        "providers": {
            "openai_configured": bool(settings.openai_api_key),
            "neo4j_configured": graph_configured,
            "supabase_publishable_key_configured": relational_configured,
        },
        "assistant_access_required": access_required,
        "assistant_access_configured": not access_required or access_configured,
        "neo4j_access_mode": "application-enforced read-only session",
    }


@app.post("/api/research/chat", response_model=ChatResponse)
def research_chat(request: ChatRequest, http_request: Request) -> ChatResponse:
    access_token = settings.assistant_access_token
    access_required = bool(access_token) or settings.require_assistant_access
    access_configured = len(access_token) >= MIN_ASSISTANT_ACCESS_TOKEN_LENGTH
    if access_required and not access_configured:
        raise HTTPException(
            status_code=503,
            detail="Assistant access is not configured.",
        )

    limit = app.state.chat_limiter.consume()
    if limit == "minute":
        raise HTTPException(
            status_code=429,
            detail="The assistant is receiving requests too quickly. Please wait a minute.",
            headers={"Retry-After": "60"},
        )
    if limit == "daily":
        raise HTTPException(
            status_code=429,
            detail="The assistant has reached its daily request limit.",
        )

    if access_required:
        authorization = http_request.headers.get("authorization", "")
        supplied_token = (
            authorization.removeprefix("Bearer ").strip()
            if authorization.startswith("Bearer ")
            else ""
        )
        if not hmac.compare_digest(supplied_token, access_token):
            raise HTTPException(
                status_code=401,
                detail="A valid assistant access code is required.",
            )

    try:
        return app.state.assistant.answer(request)
    except AgentUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
