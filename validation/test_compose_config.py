"""Provider configuration safeguards tested with synthetic values only."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any

import pytest

from validation.compose_config import (
    REQUIRED_VALUES,
    environment_overrides,
    validate_compose_mapping,
    validate_container_paths,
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


def _compose(environment: dict[str, str]) -> dict[str, Any]:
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


def test_missing_startup_script_is_reported_for_a_dashboard_like_reference(
    tmp_path: Path,
) -> None:
    (tmp_path / "pipeline").mkdir()
    (tmp_path / "pipeline" / "dashboard.py").write_text("", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text(
        'FROM python:3.12\nCOPY . /app\nCMD ["python", "pipeline/dashboard/app.py"]\n',
        encoding="utf-8",
    )
    compose = {
        "services": {
            "synthetic-dashboard": {
                "build": {"context": ".", "dockerfile": "Dockerfile"}
            }
        }
    }

    findings = validate_container_paths(compose, root=tmp_path)

    assert (
        "service 'synthetic-dashboard' startup script is missing: "
        "pipeline/dashboard/app.py"
    ) in findings


def test_missing_dockerfile_copy_source_is_reported(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text(
        "FROM python:3.12\nCOPY pipeline/dashboard/app.py /app/app.py\n"
        'CMD ["python", "main.py"]\n',
        encoding="utf-8",
    )
    compose = {
        "services": {
            "synthetic-dashboard": {
                "build": {"context": ".", "dockerfile": "Dockerfile"}
            }
        }
    }

    findings = validate_container_paths(compose, root=tmp_path)

    assert (
        "service 'synthetic-dashboard' Dockerfile COPY/ADD source is missing: "
        "pipeline/dashboard/app.py"
    ) in findings


def test_missing_build_context_is_reported(tmp_path: Path) -> None:
    compose = {
        "services": {
            "synthetic-dashboard": {
                "build": {"context": "missing", "dockerfile": "Dockerfile"}
            }
        }
    }

    findings = validate_container_paths(compose, root=tmp_path)

    assert (
        "service 'synthetic-dashboard' build context does not exist: missing"
    ) in findings


def test_missing_startup_module_is_reported(tmp_path: Path) -> None:
    (tmp_path / "pipeline").mkdir()
    (tmp_path / "pipeline" / "dashboard.py").write_text("", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text(
        "FROM python:3.12\nCOPY . /app\n"
        'CMD ["uvicorn", "pipeline.dashboard.app:app"]\n',
        encoding="utf-8",
    )
    compose = {
        "services": {
            "synthetic-dashboard": {
                "build": {"context": ".", "dockerfile": "Dockerfile"}
            }
        }
    }

    findings = validate_container_paths(compose, root=tmp_path)

    assert (
        "service 'synthetic-dashboard' startup module is missing: "
        "pipeline.dashboard.app"
    ) in findings


def test_required_frontend_file_cannot_be_ignored_by_git_or_docker(
    tmp_path: Path,
) -> None:
    (tmp_path / "src").mkdir()
    for relative_path in (
        "package.json",
        "package-lock.json",
        "index.html",
        "nginx.conf",
        "src/main.tsx",
    ):
        file_path = tmp_path / relative_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text("", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text(
        "FROM nginx:alpine\nCOPY . /usr/share/nginx/html\n",
        encoding="utf-8",
    )
    (tmp_path / ".gitignore").write_text("src/main.tsx\n", encoding="utf-8")
    (tmp_path / ".dockerignore").write_text("src/main.tsx\n", encoding="utf-8")
    if not shutil.which("git"):
        pytest.skip("Git is unavailable for the ignore-rule fixture.")
    subprocess.run(
        ["git", "init", "--quiet", str(tmp_path)],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    compose = {
        "services": {
            "frontend": {"build": {"context": ".", "dockerfile": "Dockerfile"}}
        }
    }

    findings = validate_container_paths(compose, root=tmp_path)

    assert any("excluded by .dockerignore: src/main.tsx" in item for item in findings)
    assert any("Git-ignored: src/main.tsx" in item for item in findings)


def test_env_example_compose_configuration_uses_placeholders() -> None:
    findings = verify_configuration(
        ROOT / ".env.example",
        allow_placeholders=True,
    )

    assert findings == []


def test_missing_compose_configuration_fails_fast_without_a_local_env_file() -> None:
    docker = shutil.which("docker")
    if docker is None:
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
    diagnostics = result.stdout + result.stderr
    assert any(
        f"required variable {name} is missing a value: Set {name} in .env.local"
        in diagnostics
        for name in REQUIRED_VALUES
    )
