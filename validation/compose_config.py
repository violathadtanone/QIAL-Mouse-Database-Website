"""Verify that Compose receives public and private configuration in the right places."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from .http_client import ROOT
from .repository_safety import _is_placeholder, _parse_env

REQUIRED_VALUES = (
    "VITE_SUPABASE_URL",
    "VITE_SUPABASE_PUBLISHABLE_KEY",
    "OPENAI_API_KEY",
    "NEO4J_URI",
    "NEO4J_USERNAME",
    "NEO4J_PASSWORD",
)
PRIVATE_VALUES = (
    "OPENAI_API_KEY",
    "NEO4J_URI",
    "NEO4J_USERNAME",
    "NEO4J_PASSWORD",
)
FRONTEND_PUBLIC_VALUES = (
    "VITE_SUPABASE_URL",
    "VITE_SUPABASE_PUBLISHABLE_KEY",
)


def validate_compose_mapping(
    compose: dict[str, object],
    environment: dict[str, str],
    *,
    allow_placeholders: bool = False,
) -> list[str]:
    findings: list[str] = []
    for name in REQUIRED_VALUES:
        value = environment.get(name, "").strip()
        if not value:
            findings.append(f"required variable is empty: {name}")
        elif not allow_placeholders and _is_placeholder(value):
            findings.append(f"required variable is still a placeholder: {name}")

    services = compose.get("services")
    if not isinstance(services, dict):
        return findings + ["Compose services are unavailable."]
    backend = services.get("backend")
    frontend = services.get("frontend")
    if not isinstance(backend, dict) or not isinstance(frontend, dict):
        return findings + ["Frontend or backend service is unavailable."]

    backend_environment = backend.get("environment")
    frontend_build = frontend.get("build")
    frontend_environment = frontend.get("environment", {})
    if not isinstance(backend_environment, dict):
        findings.append("backend runtime environment is unavailable.")
        backend_environment = {}
    if not isinstance(frontend_build, dict):
        findings.append("frontend build configuration is unavailable.")
        frontend_build = {}
    frontend_args = frontend_build.get("args")
    if not isinstance(frontend_args, dict):
        findings.append("frontend build arguments are unavailable.")
        frontend_args = {}

    for name in FRONTEND_PUBLIC_VALUES:
        if environment.get(name) and frontend_args.get(name) != environment[name]:
            findings.append(f"frontend build argument does not match {name}.")
    for name in PRIVATE_VALUES:
        if environment.get(name) and backend_environment.get(name) != environment[name]:
            findings.append(f"backend runtime value does not match {name}.")
    if not isinstance(frontend_environment, dict):
        findings.append("frontend runtime environment must be an object.")
        frontend_environment = {}

    frontend_serialized = json.dumps(
        {"build": frontend_build, "environment": frontend_environment},
        ensure_ascii=True,
    )
    for name in PRIVATE_VALUES:
        value = environment.get(name, "")
        if value and value in frontend_serialized:
            findings.append(f"private backend value is present in frontend configuration: {name}.")
        if name in frontend_args or name in frontend_environment:
            findings.append(f"private backend variable is exposed to the frontend: {name}.")
    return list(dict.fromkeys(findings))


def environment_overrides(
    environment: dict[str, str],
    process_environment: dict[str, str],
) -> list[str]:
    return [
        f"shell environment overrides environment-file setting: {name}"
        for name, value in environment.items()
        if name in process_environment and process_environment[name] != value
    ]


def verify_configuration(
    env_file: Path,
    *,
    root: Path = ROOT,
    allow_placeholders: bool = False,
) -> list[str]:
    env_file = env_file.resolve()
    if not env_file.is_file():
        return [f"environment file is unavailable: {env_file.name}"]
    environment = _parse_env(
        env_file.read_text(encoding="utf-8", errors="replace")
    )
    override_findings = (
        []
        if allow_placeholders
        else environment_overrides(environment, dict(os.environ))
    )
    command = [
        "docker",
        "compose",
        "--env-file",
        str(env_file),
        "-f",
        "compose.yaml",
        "config",
        "--format",
        "json",
    ]
    compose_environment = os.environ.copy()
    for name in environment:
        compose_environment.pop(name, None)
    try:
        result = subprocess.run(
            command,
            cwd=root,
            env=compose_environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ["Docker Compose configuration validation could not run."]
    if result.returncode:
        return [
            "Docker Compose rejected the environment configuration; verify the required variable names."
        ]
    try:
        compose = json.loads(result.stdout)
    except json.JSONDecodeError:
        return ["Docker Compose returned an unreadable configuration."]
    return override_findings + validate_compose_mapping(
        compose,
        environment,
        allow_placeholders=allow_placeholders,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env.local")
    parser.add_argument("--allow-placeholders", action="store_true")
    args = parser.parse_args()
    findings = verify_configuration(
        ROOT / args.env_file,
        allow_placeholders=args.allow_placeholders,
    )
    if findings:
        for finding in findings:
            print(f"FAIL: {finding}")
        raise SystemExit(1)
    print(
        "Compose configuration verified: frontend public build settings and "
        "backend provider runtime settings are present; private provider values "
        "are absent from frontend configuration."
    )


if __name__ == "__main__":
    main()
