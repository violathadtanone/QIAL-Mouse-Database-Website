"""Validate the backend health response used by local and deployment smoke tests."""

from __future__ import annotations

import json
import sys

REQUIRED_PROVIDERS = (
    "openai_configured",
    "neo4j_configured",
    "supabase_publishable_key_configured",
)


def validate_health_response(payload: str) -> None:
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as error:
        raise ValueError(f"Health response is not valid JSON: {error}") from error

    if not isinstance(data, dict) or data.get("status") != "ok":
        raise ValueError("Health response did not report status=ok.")
    if data.get("assistant_access_required") is not True:
        raise ValueError("Assistant access protection is not required.")
    if data.get("assistant_access_configured") is not True:
        raise ValueError("Assistant access protection is not configured.")

    providers = data.get("providers")
    if not isinstance(providers, dict):
        raise ValueError("Health response providers must be an object.")
    missing = [name for name in REQUIRED_PROVIDERS if providers.get(name) is not True]
    if missing:
        raise ValueError(
            "Required backend providers are not configured: "
            + ", ".join(missing)
            + "."
        )


def main() -> int:
    try:
        validate_health_response(sys.stdin.read())
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
