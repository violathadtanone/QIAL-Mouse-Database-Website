"""Tests for deployment and local smoke-test health validation."""

from __future__ import annotations

import json

import pytest

from validation.health_response import validate_health_response


def _healthy_response() -> dict[str, object]:
    return {
        "status": "ok",
        "assistant_access_required": True,
        "assistant_access_configured": True,
        "providers": {
            "openai_configured": True,
            "neo4j_configured": True,
            "supabase_publishable_key_configured": True,
        },
    }


def test_accepts_complete_configured_health_response() -> None:
    validate_health_response(json.dumps(_healthy_response()))


def test_rejects_a_missing_provider_even_when_remaining_providers_are_true() -> None:
    response = _healthy_response()
    providers = response["providers"]
    assert isinstance(providers, dict)
    providers.pop("neo4j_configured")

    with pytest.raises(ValueError, match="neo4j_configured"):
        validate_health_response(json.dumps(response))


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ("not-json", "not valid JSON"),
        ("[]", "status=ok"),
    ],
)
def test_rejects_malformed_or_non_object_health_responses(
    payload: str,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        validate_health_response(payload)


def test_rejects_unprotected_assistant() -> None:
    response = _healthy_response()
    response["assistant_access_required"] = False

    with pytest.raises(ValueError, match="not required"):
        validate_health_response(json.dumps(response))
