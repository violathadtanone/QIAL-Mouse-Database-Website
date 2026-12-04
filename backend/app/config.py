from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from qial_pipeline.config import REPOSITORY_ROOT, _read_local_environment


_read_local_environment(REPOSITORY_ROOT / ".env.local")


@dataclass(frozen=True)
class AppSettings:
    repository_root: Path = REPOSITORY_ROOT
    model: str = field(
        default_factory=lambda: os.environ.get("OPENAI_MODEL", "gpt-5.4-mini")
    )
    openai_api_key: str = field(default_factory=lambda: os.environ.get("OPENAI_API_KEY", ""))
    supabase_url: str = field(default_factory=lambda: os.environ.get("VITE_SUPABASE_URL", ""))
    supabase_publishable_key: str = field(
        default_factory=lambda: os.environ.get("VITE_SUPABASE_PUBLISHABLE_KEY", "")
    )
    assistant_access_token: str = field(
        default_factory=lambda: os.environ.get("QIAL_ASSISTANT_ACCESS_TOKEN", "")
    )
    require_assistant_access: bool = field(
        default_factory=lambda: os.environ.get(
            "QIAL_REQUIRE_ASSISTANT_ACCESS", "false"
        ).strip().lower()
        in {"1", "true", "yes"}
    )
    chat_requests_per_minute: int = field(
        default_factory=lambda: int(os.environ.get("QIAL_CHAT_REQUESTS_PER_MINUTE", "5"))
    )
    daily_chat_request_limit: int = field(
        default_factory=lambda: int(
            os.environ.get("QIAL_DAILY_CHAT_REQUEST_LIMIT", "20")
        )
    )
    allowed_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip()
            for origin in os.environ.get(
                "QIAL_ALLOWED_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            ).split(",")
            if origin.strip()
        )
    )
    request_timeout_seconds: float = 12.0
    max_history_messages: int = 8
    max_tool_rounds: int = 3
    max_tool_calls: int = 6
    max_output_tokens: int = 1200
    max_chat_message_chars: int = 4000


def get_settings() -> AppSettings:
    return AppSettings()
