"""Verify that Compose receives public and private configuration in the right places."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
import fnmatch
import glob
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess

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
REQUIRED_BUILD_FILES_BY_SERVICE = {
    "backend": (
        "backend/app/main.py",
        "python/qial_pipeline/__init__.py",
        "python/qial_pipeline/graph_ingest.py",
        "frontend/public/data/analysis/analysis_manifest.json",
    ),
    "frontend": (
        "package.json",
        "package-lock.json",
        "index.html",
        "nginx.conf",
        "src/main.tsx",
    ),
    "airflow-init": (
        "airflow/requirements.txt",
        "airflow/dags/qial_research_pipeline.py",
        "python/qial_pipeline/cli.py",
        "python/qial_pipeline/sql_runner.py",
        "sql/analysis/relationship_integrity.sql",
        "frontend/public/data/analysis/analysis_manifest.json",
    ),
    "airflow-scheduler": (
        "airflow/requirements.txt",
        "airflow/dags/qial_research_pipeline.py",
        "python/qial_pipeline/cli.py",
        "python/qial_pipeline/sql_runner.py",
        "sql/analysis/relationship_integrity.sql",
        "frontend/public/data/analysis/analysis_manifest.json",
    ),
    "airflow-webserver": (
        "airflow/requirements.txt",
        "airflow/dags/qial_research_pipeline.py",
        "python/qial_pipeline/cli.py",
        "python/qial_pipeline/sql_runner.py",
        "sql/analysis/relationship_integrity.sql",
        "frontend/public/data/analysis/analysis_manifest.json",
    ),
}


def _dockerfile_instructions(dockerfile: Path) -> list[str]:
    instructions: list[str] = []
    pending = ""
    for line in dockerfile.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        continued = stripped.endswith("\\")
        pending += stripped[:-1].strip() + " " if continued else stripped
        if not continued:
            instructions.append(pending.strip())
            pending = ""
    if pending:
        instructions.append(pending.strip())
    return instructions


def _instruction_tokens(value: str) -> list[str]:
    if value.startswith("["):
        parsed = json.loads(value)
        if isinstance(parsed, list) and all(
            isinstance(item, str) for item in parsed
        ):
            return parsed
        raise ValueError("JSON instruction must contain only strings.")
    return shlex.split(value)


def _dockerfile_copy_sources(instructions: list[str]) -> tuple[list[str], list[str]]:
    sources: list[str] = []
    findings: list[str] = []
    for instruction in instructions:
        match = re.match(r"^(?:COPY|ADD)\s+(.+)$", instruction, re.IGNORECASE)
        if not match:
            continue
        try:
            tokens = _instruction_tokens(match.group(1))
        except (json.JSONDecodeError, ValueError):
            findings.append(f"could not parse Dockerfile instruction: {instruction}")
            continue

        if any(token == "--from" or token.startswith("--from=") for token in tokens):
            continue
        while tokens and tokens[0].startswith("--"):
            option = tokens.pop(0)
            if "=" not in option and option in {"--chown", "--chmod", "--exclude"}:
                if tokens:
                    tokens.pop(0)
        if len(tokens) < 2:
            findings.append(f"Dockerfile COPY/ADD needs a source and destination: {instruction}")
            continue
        sources.extend(tokens[:-1])
    return sources, findings


def _dockerignore_matches(context: Path, relative_path: Path) -> bool:
    dockerignore = context / ".dockerignore"
    if not dockerignore.is_file():
        return False
    parts = relative_path.as_posix().split("/")
    candidates = ["/".join(parts[:index]) for index in range(1, len(parts) + 1)]
    included = True
    for raw_pattern in dockerignore.read_text(encoding="utf-8").splitlines():
        pattern = raw_pattern.strip()
        if not pattern or pattern.startswith("#") or pattern == ".":
            continue
        negated = pattern.startswith("!")
        pattern = pattern[1:] if negated else pattern
        pattern = pattern.strip("/").replace("\\", "/")
        matched = any(
            fnmatch.fnmatchcase(candidate, pattern)
            or (
                pattern.startswith("**/")
                and fnmatch.fnmatchcase(candidate, pattern[3:])
            )
            or (
                "/" not in pattern
                and fnmatch.fnmatchcase(candidate.rsplit("/", 1)[-1], pattern)
            )
            for candidate in candidates
        )
        if matched:
            included = negated
    return not included


def _git_ignored(root: Path, source: Path) -> bool:
    git_executable = shutil.which("git")
    if not (root / ".git").exists() or git_executable is None:
        return False
    try:
        relative = source.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    result = subprocess.run(
        [git_executable, "check-ignore", "--quiet", "--", relative.as_posix()],
        cwd=root,
        capture_output=True,
        check=False,
        timeout=5,
    )
    return result.returncode == 0


def _copy_covers(relative_path: Path, sources: list[str]) -> bool:
    target = relative_path.as_posix()
    for source in sources:
        normalized = Path(source).as_posix().removeprefix("./").rstrip("/")
        if normalized in {"", "."}:
            return True
        if any(character in normalized for character in "*?["):
            if fnmatch.fnmatchcase(target, normalized):
                return True
        elif target == normalized or target.startswith(normalized + "/"):
            return True
    return False


def validate_container_paths(
    compose: Mapping[str, object],
    *,
    root: Path = ROOT,
) -> list[str]:
    """Validate Compose build inputs and the files referenced by image startup commands."""
    findings: list[str] = []
    root = root.resolve()
    services = compose.get("services")
    if not isinstance(services, dict):
        return ["Compose services are unavailable for container path validation."]

    for service_name, service in services.items():
        if not isinstance(service, dict):
            continue
        build = service.get("build")
        if not isinstance(build, dict):
            continue
        context_value = build.get("context")
        if not isinstance(context_value, str) or not context_value:
            findings.append(f"service '{service_name}' has no Docker build context.")
            continue
        context = Path(context_value)
        if not context.is_absolute():
            context = root / context
        context = context.resolve()
        try:
            context.relative_to(root)
        except ValueError:
            findings.append(f"service '{service_name}' build context is outside the repository.")
            continue
        if not context.is_dir():
            findings.append(
                f"service '{service_name}' build context does not exist: {context_value}"
            )
            continue

        dockerfile_value = build.get("dockerfile", "Dockerfile")
        dockerfile = Path(str(dockerfile_value))
        if not dockerfile.is_absolute():
            dockerfile = context / dockerfile
        dockerfile = dockerfile.resolve()
        try:
            dockerfile.relative_to(context)
        except ValueError:
            findings.append(
                f"service '{service_name}' Dockerfile is outside its build context."
            )
            continue
        if not dockerfile.is_file():
            findings.append(
                f"service '{service_name}' Dockerfile does not exist: {dockerfile_value}"
            )
            continue

        instructions = _dockerfile_instructions(dockerfile)
        copy_sources, parse_findings = _dockerfile_copy_sources(instructions)
        findings.extend(
            f"service '{service_name}': {finding}" for finding in parse_findings
        )
        for source in copy_sources:
            if source.startswith(("http://", "https://", "$")):
                continue
            source_path = (context / source).resolve()
            try:
                source_path.relative_to(context)
            except ValueError:
                findings.append(
                    f"service '{service_name}' Dockerfile source escapes its build context: {source}"
                )
                continue
            if not glob.glob(str(source_path), recursive=True):
                findings.append(
                    f"service '{service_name}' Dockerfile COPY/ADD source is missing: {source}"
                )

        required_files = REQUIRED_BUILD_FILES_BY_SERVICE.get(service_name, ())
        for relative_name in required_files:
            relative_path = Path(relative_name)
            source_path = context / relative_path
            if not source_path.is_file():
                findings.append(
                    f"service '{service_name}' required startup/runtime file is missing: {relative_name}"
                )
                continue
            if _dockerignore_matches(context, relative_path):
                findings.append(
                    f"service '{service_name}' required runtime file is excluded by .dockerignore: {relative_name}"
                )
            if (root / ".git").exists() and shutil.which("git") is None:
                findings.append(
                    f"service '{service_name}' cannot verify Git ignore status for required runtime file: {relative_name}"
                )
            elif _git_ignored(root, source_path):
                findings.append(
                    f"service '{service_name}' required runtime file is Git-ignored: {relative_name}"
                )
            if not _copy_covers(relative_path, copy_sources):
                findings.append(
                    f"service '{service_name}' Dockerfile does not copy required runtime file: {relative_name}"
                )

        for instruction in instructions:
            match = re.match(r"^(?:CMD|ENTRYPOINT)\s+(.+)$", instruction, re.IGNORECASE)
            if not match:
                continue
            try:
                tokens = _instruction_tokens(match.group(1))
            except (json.JSONDecodeError, ValueError):
                findings.append(
                    f"service '{service_name}' has an unreadable CMD/ENTRYPOINT: {instruction}"
                )
                continue
            for token in tokens:
                module_match = re.fullmatch(
                    r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+):[A-Za-z_]\w*",
                    token,
                )
                if module_match:
                    module_path = Path(*module_match.group(1).split(".")).with_suffix(
                        ".py"
                    )
                    if not (context / module_path).is_file():
                        findings.append(
                            f"service '{service_name}' startup module is missing: {module_match.group(1)}"
                        )
                elif token.endswith(".py") and not token.startswith("/"):
                    if not (context / token).is_file():
                        findings.append(
                            f"service '{service_name}' startup script is missing: {token}"
                        )

        for field in ("command", "entrypoint"):
            command = service.get(field)
            if isinstance(command, str):
                try:
                    command_tokens = _instruction_tokens(command)
                except (json.JSONDecodeError, ValueError):
                    findings.append(
                        f"service '{service_name}' has an unreadable {field} for startup path validation."
                    )
                    continue
            elif isinstance(command, list) and all(
                isinstance(token, str) for token in command
            ):
                command_tokens = command
            else:
                continue
            for token in command_tokens:
                module_match = re.fullmatch(
                    r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+):[A-Za-z_]\w*",
                    token,
                )
                if module_match:
                    module_path = Path(*module_match.group(1).split(".")).with_suffix(
                        ".py"
                    )
                    if not (context / module_path).is_file():
                        findings.append(
                            f"service '{service_name}' startup module is missing: {module_match.group(1)}"
                        )
                elif token.endswith(".py") and not token.startswith("/"):
                    if not (context / token).is_file():
                        findings.append(
                            f"service '{service_name}' startup script is missing: {token}"
                        )

    for service_name, service in services.items():
        if not isinstance(service, dict):
            continue
        dependencies = service.get("depends_on", {})
        if isinstance(dependencies, list):
            dependencies = {name: {} for name in dependencies}
        if not isinstance(dependencies, dict):
            findings.append(f"service '{service_name}' has invalid depends_on configuration.")
            continue
        for dependency_name, dependency in dependencies.items():
            target = services.get(dependency_name)
            if not isinstance(target, dict):
                findings.append(
                    f"service '{service_name}' depends on missing service '{dependency_name}'."
                )
                continue
            condition = (
                dependency.get("condition")
                if isinstance(dependency, dict)
                else None
            )
            if condition == "service_healthy" and not isinstance(
                target.get("healthcheck"), dict
            ):
                findings.append(
                    f"service '{service_name}' waits for '{dependency_name}' health, but that service has no healthcheck."
                )

    return list(dict.fromkeys(findings))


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
    compose_base = [
        "docker",
        "compose",
        "--env-file",
        str(env_file),
        "-f",
        "compose.yaml",
    ]
    command = [
        *compose_base,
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

    profile_command = [
        *compose_base,
        "--profile",
        "airflow",
        "config",
        "--format",
        "json",
    ]
    try:
        profile_result = subprocess.run(
            profile_command,
            cwd=root,
            env=compose_environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ["Docker Compose Airflow profile validation could not run."]
    if profile_result.returncode:
        return ["Docker Compose rejected the optional Airflow profile configuration."]
    try:
        profile_compose = json.loads(profile_result.stdout)
    except json.JSONDecodeError:
        return ["Docker Compose returned unreadable Airflow profile configuration."]

    return (
        override_findings
        + validate_compose_mapping(
        compose,
        environment,
        allow_placeholders=allow_placeholders,
        )
        + validate_container_paths(profile_compose, root=root)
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
        "Compose configuration and runtime paths verified for the default "
        "services and optional Airflow profile; frontend public settings and "
        "backend provider values are separated."
    )


if __name__ == "__main__":
    main()
