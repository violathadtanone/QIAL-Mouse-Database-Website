"""Provider configuration safeguards tested with synthetic values only."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import pytest

from validation.compose_config import (
    PRIVATE_VALUES,
    environment_overrides,
    validate_compose_mapping,
    verify_configuration,
)
from validation.http_client import ROOT


def _environment() -> dict[str, str]:
    return {
        "VITE_SUPABASE_URL": "https://synthetic-project.supabase.co",
        "VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_synthetic-public-key",
        "OPENAI_API_KEY": "synthetic-openai-private-value-123456789",
        "NEO4J_URI": "neo4j+s://synthetic.example.invalid",
        "NEO4J_USERNAME": "synthetic-reader-name",
        "NEO4J_PASSWORD": "synthetic-neo4j-private-value-123456",
    }


def _compose(environment: dict[str, str]) -> dict[str, object]:
    return {
        "services": {
            "backend": {"environment": dict(environment)},
            "frontend": {
                "build": {
                    "args": {
                        "VITE_SUPABASE_URL": environment["VITE_SUPABASE_URL"],
                        "VITE_SUPABASE_PUBLISHABLE_KEY": environment[
                            "VITE_SUPABASE_PUBLISHABLE_KEY"
                        ],
                    }
                },
                "environment": {},
            },
        }
    }


def test_public_build_settings_and_private_runtime_values_are_separated() -> None:
    environment = _environment()

    assert validate_compose_mapping(_compose(environment), environment) == []


def test_private_frontend_value_is_rejected_without_echoing_it() -> None:
    environment = _environment()
    compose = _compose(environment)
    frontend = compose["services"]["frontend"]
    frontend["build"]["args"]["OPENAI_API_KEY"] = environment["OPENAI_API_KEY"]

    findings = validate_compose_mapping(compose, environment)

    assert any("OPENAI_API_KEY" in item for item in findings)
    assert environment["OPENAI_API_KEY"] not in json.dumps(findings)


def test_backend_configuration_mismatch_is_reported_by_name_only() -> None:
    environment = _environment()
    compose = _compose(environment)
    compose["services"]["backend"]["environment"]["NEO4J_PASSWORD"] = "wrong-private-value"

    findings = validate_compose_mapping(compose, environment)

    assert "backend runtime value does not match NEO4J_PASSWORD." in findings
    assert "wrong-private-value" not in json.dumps(findings)


def test_shell_overrides_are_reported_by_variable_name_only() -> None:
    environment = _environment()
    overrides = environment_overrides(
        environment,
        {"OPENAI_API_KEY": "different-synthetic-private-value"},
    )

    assert overrides == [
        "shell environment overrides environment-file setting: OPENAI_API_KEY"
    ]
    assert environment["OPENAI_API_KEY"] not in json.dumps(overrides)


def test_env_example_compose_configuration_uses_placeholders() -> None:
    findings = verify_configuration(
        ROOT / ".env.example",
        allow_placeholders=True,
    )

    assert findings == []


def test_missing_compose_configuration_fails_fast_without_a_local_env_file() -> None:
    docker = shutil.which("docker")
    if not docker:
        pytest.skip("Docker Compose CLI is unavailable.")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as empty_env:
        empty_env.flush()
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": os.environ.get("HOME", ""),
        }
        result = subprocess.run(
            [
                docker,
                "compose",
                "--env-file",
                empty_env.name,
                "-f",
                str(ROOT / "compose.yaml"),
                "config",
                "--quiet",
            ],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    assert result.returncode != 0
    assert any(name in result.stderr for name in PRIVATE_VALUES)
