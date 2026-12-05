"""Read-only Git-aware repository and credential checks.

Run ``make security-check`` before staging and ``make security-check-staged``
against the exact Git index before committing. Local credential-value matching
uses only variable names and never includes values in reports.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
from typing import BinaryIO, Iterable

from .http_client import ROOT

MAX_SCAN_BYTES = 5 * 1024 * 1024
MAX_PRIVATE_ENV_BYTES = 1024 * 1024
MAX_REPOSITORY_FILE_BYTES = 25 * 1024 * 1024
MAX_CANDIDATES = 5000

TEXT_SUFFIXES = {
    ".cfg",
    ".conf",
    ".css",
    ".csv",
    ".html",
    ".ini",
    ".js",
    ".json",
    ".lock",
    ".md",
    ".mjs",
    ".py",
    ".rst",
    ".sh",
    ".sql",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}
PUBLIC_ENVIRONMENT = {
    "VITE_SUPABASE_URL",
    "VITE_SUPABASE_PUBLISHABLE_KEY",
    "VITE_API_BASE_URL",
    "OPENAI_MODEL",
    "NEO4J_DATABASE",
    "QIAL_FRONTEND_PORT",
    "QIAL_AIRFLOW_PORT",
    "QIAL_ALLOWED_ORIGINS",
    "QIAL_REQUIRE_ASSISTANT_ACCESS",
    "QIAL_CHAT_REQUESTS_PER_MINUTE",
    "QIAL_DAILY_CHAT_REQUEST_LIMIT",
    "AIRFLOW_DB_USER",
    "AIRFLOW_ADMIN_USERNAME",
    "AIRFLOW_ADMIN_EMAIL",
}
PRIVATE_ENV_NAMES = {
    "OPENAI_API_KEY",
    "NEO4J_URI",
    "NEO4J_USERNAME",
    "NEO4J_PASSWORD",
    "QIAL_ASSISTANT_ACCESS_TOKEN",
    "AIRFLOW_DB_PASSWORD",
    "AIRFLOW_ADMIN_PASSWORD",
    "AIRFLOW_FERNET_KEY",
    "AIRFLOW_SECRET_KEY",
    "DATABASE_URL",
    "SUPABASE_DB_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "SUPABASE_SECRET_KEY",
}
PRIVATE_ENV_PATTERN = re.compile(
    r"(?:API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY|SERVICE_ROLE_KEY|"
    r"DATABASE_URL|DB_URL)$",
    re.IGNORECASE,
)
ENV_ASSIGNMENT = re.compile(
    r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$"
)
DOCKER_BUILD_ENV = re.compile(
    r"^\s*(?:ARG|ENV)\s+([A-Za-z_][A-Za-z0-9_]*)",
    re.IGNORECASE | re.MULTILINE,
)
PLACEHOLDER_PREFIXES = (
    "replace-with",
    "your-",
    "your_",
    "change-me",
    "changeme",
    "example-",
    "example-value",
    "placeholder",
    "redacted",
    "dummy-",
    "test-",
)
SECRET_PATTERNS = (
    re.compile(r"\bsb_secret_[A-Za-z0-9_-]{40,}\b"),
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b"),
    re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{30,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(
        r"\b(?:postgres(?:ql)?|neo4j(?:\+s|\+ssc)?|mysql|mongodb(?:\+srv)?)"
        r"://[^/\s:@]+:[^@\s/]+@",
        re.IGNORECASE,
    ),
    re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
        re.IGNORECASE,
    ),
)
GENERIC_SECRET_ASSIGNMENT = re.compile(
    r"\b([A-Z][A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY|"
    r"SERVICE_ROLE_KEY))[ \t]*[:=][ \t]*['\"]?"
    r"([A-Za-z0-9_./+=:-]{24,})"
)
SECRET_MANAGER_OPTION = re.compile(r"--set-secrets(?:=|\s+)(['\"])(.*?)\1")
SECRET_MANAGER_BINDING = re.compile(
    r"\b([A-Z][A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY|"
    r"SERVICE_ROLE_KEY))=([A-Za-z0-9_-]+:(?:latest|[0-9]+))(?=,|$)"
)
PRIVATE_ENV_FILES = (
    ".env",
    ".env.local",
    ".env.development",
    ".env.production",
    ".env.test",
    ".envrc",
    "airflow.env",
)
ENV_SEARCH_DIRECTORIES = ("", "backend", "frontend", "python", "airflow")
APPROVED_BRANDING = {
    "duke-reserach-saves-lives.png",
    "duke-reserach-saves-lives_300x223.png",
}
APPROVED_FINAL_REPORT_PATH = "docs/IDS 706 - Final Project Documentation.pdf"
APPROVED_ASSET_PREFIXES = (
    "frontend/public/branding/",
    "frontend/public/imaging/",
    "frontend/public/data/analysis/",
)
CRITICAL_SOURCE_PATHS = (
    "Makefile",
    "compose.yaml",
    ".dockerignore",
    "backend/Dockerfile",
    "backend/app/config.py",
    "backend/app/main.py",
    "backend/app/schemas.py",
    "backend/app/services/agent.py",
    "backend/app/tools/graph.py",
    "backend/app/tools/relational.py",
    "frontend/Dockerfile",
    "frontend/src/data/researchCatalog.ts",
    "frontend/src/data/supabaseClient.ts",
    "frontend/src/pages/Assistant.tsx",
    "frontend/src/pages/Database.tsx",
    "python/qial_pipeline/config.py",
    "python/qial_pipeline/graph_queries.py",
    "validation/repository_safety.py",
)
PROTECTED_BASELINE = "artifacts/validation/protected-baseline.json"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def protected_files(root: Path = ROOT) -> dict[str, str]:
    files = [
        root / name
        for name in (
            "README.md",
            "production-qial-backup.sql",
            "qial-supabase.sql",
            "qial_log0-768x478.jpg",
        )
    ]
    legacy = root / "QIAL-DB-main_ChaiaEran"
    if legacy.is_dir():
        files.extend(path for path in legacy.rglob("*") if path.is_file())
    return {
        path.relative_to(root).as_posix(): digest(path)
        for path in files
        if path.is_file()
    }


def secret_patterns(text: str | bytes) -> bool:
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="ignore")
    if any(pattern.search(text) for pattern in SECRET_PATTERNS):
        return True
    for line in text.splitlines():
        for option in reversed(list(SECRET_MANAGER_OPTION.finditer(line))):
            bindings = SECRET_MANAGER_BINDING.sub(r"\1=placeholder", option.group(2))
            line = line[: option.start(2)] + bindings + line[option.end(2) :]
        for match in GENERIC_SECRET_ASSIGNMENT.finditer(line):
            if not _is_placeholder(match.group(2)):
                return True
    for token in re.findall(
        r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b", text
    ):
        try:
            payload = json.loads(
                base64.urlsafe_b64decode(token.split(".")[1] + "===")
            )
            if payload.get("role") == "service_role":
                return True
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            continue
    return False


def _git(
    root: Path, *arguments: str, input_bytes: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *arguments],
        cwd=root,
        input=input_bytes,
        capture_output=True,
        check=False,
    )


def _git_text(root: Path, *arguments: str) -> str:
    result = _git(root, *arguments)
    if result.returncode:
        raise RuntimeError(f"Git inspection failed: git {' '.join(arguments)}")
    return result.stdout.decode("utf-8", errors="replace")


def _parse_env(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        match = ENV_ASSIGNMENT.match(line)
        if not match:
            continue
        name, raw_value = match.groups()
        value = raw_value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        values[name] = value
    return values


def _is_placeholder(value: str) -> bool:
    normalized = value.strip().casefold()
    return not normalized or normalized.startswith(PLACEHOLDER_PREFIXES) or (
        normalized.startswith("<") and normalized.endswith(">")
    ) or bool(
        re.search(
            r"(?:^|[/:@])(?:replace-with|example|placeholder|redacted|dummy)(?:[-./:]|$)",
            normalized,
        )
    )


def _private_credentials(env_path: Path) -> dict[str, str]:
    if not env_path.is_file() or env_path.stat().st_size > MAX_PRIVATE_ENV_BYTES:
        return {}
    values = _parse_env(env_path.read_text(encoding="utf-8", errors="replace"))
    credentials = {}
    for name, value in values.items():
        upper_name = name.upper()
        is_private = upper_name in PRIVATE_ENV_NAMES or (
            upper_name not in PUBLIC_ENVIRONMENT
            and PRIVATE_ENV_PATTERN.search(upper_name) is not None
        )
        if is_private and value and not _is_placeholder(value):
            credentials[name] = value
    return credentials


def _private_env_file(path: str) -> bool:
    name = PurePosixPath(path).name
    if name == ".env.example":
        return False
    return (
        name in PRIVATE_ENV_FILES
        or (name.startswith(".env.") and name != ".env.example")
        or name.endswith(".env")
    )


def _environment_file_paths(root: Path) -> set[str]:
    found = set()
    for directory in ENV_SEARCH_DIRECTORIES:
        parent = root / directory
        if not parent.is_dir():
            continue
        for candidate in (*parent.glob(".env*"), *parent.glob("*.env")):
            if candidate.is_file():
                found.add(candidate.relative_to(root).as_posix())
    return found


def _dockerignore_is_safe(text: str) -> bool:
    rules = {
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    return (
        any(rule in {".env", ".env*"} for rule in rules)
        and not any(
            rule.lstrip().startswith("!")
            and (
                ".env" in rule
                or "env.local" in rule
            )
            for rule in rules
        )
    )


def _dockerfile_private_directives(
    content: dict[str, bytes],
) -> list[str]:
    findings = []
    for path in ("backend/Dockerfile", "frontend/Dockerfile", "airflow/Dockerfile"):
        data = content.get(path)
        if data is None:
            continue
        text = data.decode("utf-8", errors="replace")
        for match in DOCKER_BUILD_ENV.finditer(text):
            name = match.group(1).upper()
            if name in PRIVATE_ENV_NAMES or (
                name not in PUBLIC_ENVIRONMENT
                and PRIVATE_ENV_PATTERN.search(name) is not None
            ):
                findings.append(
                    f"{path} declares private build-time or image environment variable: {name}"
                )
    return findings


def _stream_credential_matches(
    stream: BinaryIO, credentials: dict[str, str]
) -> set[str]:
    needles = {
        name: value.encode("utf-8")
        for name, value in credentials.items()
        if value
    }
    if not needles:
        return set()
    overlap = max(map(len, needles.values())) - 1
    tail = b""
    matches = set()
    while chunk := stream.read(1024 * 1024):
        data = tail + chunk
        matches.update(name for name, value in needles.items() if value in data)
        tail = data[-overlap:] if overlap else b""
    return matches


def _saved_image_credential_matches(
    stream: BinaryIO, credentials: dict[str, str]
) -> set[str]:
    matches = set()
    with tarfile.open(fileobj=stream, mode="r|*") as image_archive:
        for entry in image_archive:
            if not entry.isfile():
                continue
            member = image_archive.extractfile(entry)
            if member is None:
                continue
            if PurePosixPath(entry.name).name == "layer.tar":
                with tarfile.open(fileobj=member, mode="r|*") as layer_archive:
                    for layer_entry in layer_archive:
                        if not layer_entry.isfile():
                            continue
                        layer_member = layer_archive.extractfile(layer_entry)
                        if layer_member is not None:
                            matches.update(
                                _stream_credential_matches(layer_member, credentials)
                            )
                while member.read(1024 * 1024):
                    pass
            else:
                matches.update(_stream_credential_matches(member, credentials))
    return matches


def _docker_image_layer_scan(
    root: Path, credentials: dict[str, str]
) -> dict[str, object]:
    skipped: list[str] = []
    failures: list[str] = []
    checked: list[str] = []
    matches: list[dict[str, object]] = []
    docker = shutil.which("docker")
    if not credentials:
        skipped.append("local private credential values are unavailable")
    elif docker is None:
        skipped.append("Docker CLI is unavailable")
    else:
        env_file = root / (".env.local" if (root / ".env.local").is_file() else ".env.example")
        try:
            configured = subprocess.run(
                [
                    docker,
                    "compose",
                    "--env-file",
                    str(env_file),
                    "-f",
                    str(root / "compose.yaml"),
                    "config",
                    "--images",
                ],
                cwd=root,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=20,
            )
        except subprocess.TimeoutExpired:
            failures.append("Compose image list inspection timed out")
        else:
            if configured.returncode:
                failures.append("Compose image list inspection failed")
            else:
                images = sorted(
                    {
                        line.strip()
                        for line in configured.stdout.decode(
                            "utf-8", errors="replace"
                        ).splitlines()
                        if line.strip()
                    }
                )
                if not images:
                    skipped.append("Compose defines no images to inspect")
                for image in images:
                    try:
                        inspected = subprocess.run(
                            [docker, "image", "inspect", image],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            check=False,
                            timeout=20,
                        )
                    except subprocess.TimeoutExpired:
                        failures.append(f"Docker image inspection timed out: {image}")
                        continue
                    if inspected.returncode:
                        skipped.append(f"Docker image is not built locally: {image}")
                        continue

                    process: subprocess.Popen[bytes] | None = None
                    try:
                        process = subprocess.Popen(
                            [docker, "image", "save", image],
                            stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL,
                        )
                        if process.stdout is None:
                            failures.append(f"Docker image stream unavailable: {image}")
                            continue
                        with process.stdout as archive:
                            found = _saved_image_credential_matches(
                                archive, credentials
                            )
                        if process.wait(timeout=120):
                            failures.append(f"Docker image layer scan failed: {image}")
                        elif found:
                            matches.append(
                                {"image": image, "variables": sorted(found)}
                            )
                        else:
                            checked.append(image)
                    except (OSError, tarfile.TarError, subprocess.TimeoutExpired):
                        if process is not None and process.poll() is None:
                            process.kill()
                            process.wait()
                        failures.append(f"Docker image layer scan failed: {image}")

    return {
        "status": "complete" if checked and not skipped and not failures else "partial",
        "checked_images": checked,
        "credential_matches": matches,
        "failures": failures,
        "skipped": skipped,
    }


def _prohibited_reason(path: str, size: int) -> str | None:
    normalized = path.replace("\\", "/")
    parts = {part.casefold() for part in PurePosixPath(normalized).parts}
    name = PurePosixPath(normalized).name.casefold()
    if _private_env_file(normalized):
        return "private environment file"
    if normalized.startswith("QIAL-DB-main_ChaiaEran/"):
        return "protected read-only legacy source"
    if parts & {
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        "coverage",
        "artifacts",
        "checkpoints",
        "recovery-copies",
        "recovered-backend",
    }:
        return "generated, cached, or recovery artifact"
    if name == ".ds_store" or name.endswith((".pyc", ".pyo", ".bak", ".backup", ".old")):
        return "generated or recovery artifact"
    if any(
        term in name
        for term in ("confidential", "unpublished", "manuscript", "recovery-copy")
    ):
        return "confidential or recovery document"
    if name.endswith((".doc", ".docx", ".pdf", ".ppt", ".pptx", ".xls", ".xlsx")) and (
        normalized != APPROVED_FINAL_REPORT_PATH
    ):
        return "unapproved research or office document"
    if name.endswith((".nii", ".nii.gz", ".nifti", ".dcm", ".parquet", ".h5", ".hdf5")):
        return "unapproved research dataset"
    if name.endswith((".sql", ".sql.gz", ".dump")) and not (
        normalized.startswith("sql/analysis/")
        or normalized.startswith("sql/security/")
        or normalized.startswith("python/qial_pipeline/")
        or normalized.startswith("python/tests/fixtures/")
        or normalized.startswith("validation/sql/")
    ):
        return "unapproved SQL dump or database backup"
    if name.endswith(".csv") and not normalized.startswith("validation/fixtures/"):
        return "unapproved data extract"
    if size > MAX_REPOSITORY_FILE_BYTES:
        return "unexpected large file"
    if (
        PurePosixPath(normalized).parent == PurePosixPath(".")
        and name in {item.casefold() for item in APPROVED_BRANDING}
    ):
        return None
    return None


def _index_entries(root: Path) -> tuple[dict[str, tuple[str, int, int]], list[str]]:
    result = _git(root, "ls-files", "--stage", "-z")
    if result.returncode:
        raise RuntimeError("Could not inspect the Git index.")
    entries: dict[str, tuple[str, int, int]] = {}
    conflicts = []
    for entry in result.stdout.split(b"\0"):
        if not entry:
            continue
        header, raw_path = entry.split(b"\t", 1)
        mode, object_id, stage = header.decode("ascii").split()
        path = os.fsdecode(raw_path)
        stage_number = int(stage)
        if stage_number:
            conflicts.append(path)
        else:
            entries[path] = (object_id, int(mode, 8), stage_number)
    return entries, conflicts


def _working_candidates(root: Path, index_paths: set[str]) -> tuple[list[str], list[str]]:
    listed = _git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    if listed.returncode:
        raise RuntimeError("Could not enumerate Git repository files.")
    paths = {os.fsdecode(item) for item in listed.stdout.split(b"\0") if item}

    skipped = []
    dist = root / "frontend" / "dist"
    if dist.is_dir():
        count = 0
        for candidate in dist.rglob("*"):
            if candidate.is_file() and candidate.suffix.lower() in {
                ".css",
                ".html",
                ".js",
                ".json",
                ".txt",
            }:
                paths.add(candidate.relative_to(root).as_posix())
                count += 1
                if count >= MAX_CANDIDATES:
                    skipped.append("frontend/dist: candidate enumeration limit reached")
                    break
    return sorted(paths), skipped


def _working_bytes(root: Path, path: str) -> tuple[bytes | None, str | None, int]:
    candidate = root / path
    try:
        size = candidate.stat().st_size
        if size > MAX_SCAN_BYTES:
            return None, "file exceeds the bounded text-scan size", size
        return candidate.read_bytes(), None, size
    except FileNotFoundError:
        return None, "file is missing from the working tree", 0
    except OSError:
        return None, "file could not be read", 0


def _staged_bytes(
    root: Path, path: str, entry: tuple[str, int, int]
) -> tuple[bytes | None, str | None, int]:
    object_id, _mode, _stage = entry
    size_result = _git(root, "cat-file", "-s", object_id)
    if size_result.returncode:
        return None, "Git index object could not be read", 0
    size = int(size_result.stdout.strip() or b"0")
    if size > MAX_SCAN_BYTES:
        return None, "staged blob exceeds the bounded text-scan size", size
    blob = _git(root, "cat-file", "blob", object_id)
    if blob.returncode:
        return None, "Git index blob could not be read", size
    return blob.stdout, None, size


def _base_size(root: Path, path: str) -> int:
    result = _git(root, "cat-file", "-s", f"HEAD:{path}")
    if result.returncode:
        return 0
    try:
        return int(result.stdout.strip())
    except ValueError:
        return 0


def _source_integrity(
    root: Path,
    staged: bool,
    candidates: dict[str, bytes],
    index_entries: dict[str, tuple[str, int, int]],
) -> list[str]:
    findings = []
    for path in CRITICAL_SOURCE_PATHS:
        if staged:
            entry = index_entries.get(path)
            if entry is None:
                findings.append(f"missing critical source in Git index: {path}")
                continue
            data = candidates.get(path, b"")
            source_size = len(data)
        else:
            source_path = root / path
            if not source_path.is_file():
                findings.append(f"missing critical source in working tree: {path}")
                continue
            try:
                source_size = source_path.stat().st_size
                data = source_path.read_bytes() if source_size <= MAX_SCAN_BYTES else b"x"
            except OSError:
                findings.append(f"critical source cannot be read: {path}")
                continue
        if not data or source_size == 0:
            findings.append(f"empty critical source: {path}")
            continue
        baseline_size = _base_size(root, path)
        if baseline_size:
            minimum = max(1, min(1024, int(baseline_size * 0.25)))
            if source_size < minimum:
                findings.append(f"critical source appears truncated: {path}")
    return findings


def _protected_integrity(
    root: Path, staged: bool, index_paths: set[str]
) -> tuple[list[str], list[str], int, bool]:
    baseline_path = root / PROTECTED_BASELINE
    if not baseline_path.is_file():
        return [], [], 0, False
    try:
        expected = json.loads(baseline_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ["protected-file baseline is unreadable"], [], 0, True
    changed = []
    stale = []
    checked = 0
    deleted_from_index: set[str] = set()
    if staged:
        deletions = _git(root, "diff", "--cached", "--diff-filter=D", "--name-only", "-z")
        if deletions.returncode == 0:
            deleted_from_index = {
                os.fsdecode(item) for item in deletions.stdout.split(b"\0") if item
            }
    for path, expected_hash in expected.items():
        if path == "README.md":
            continue
        file_path = root / path
        if staged:
            if path in deleted_from_index:
                changed.append(path)
                continue
            if path not in index_paths:
                continue
            entry = _git(root, "show", f":{path}")
            if entry.returncode:
                changed.append(path)
                continue
            current_hash = hashlib.sha256(entry.stdout).hexdigest()
        else:
            if not file_path.is_file():
                tracked = _git(root, "cat-file", "-e", f"HEAD:{path}").returncode == 0
                if tracked or path in index_paths:
                    changed.append(path)
                else:
                    stale.append(path)
                continue
            current_hash = digest(file_path)
        checked += 1
        if current_hash != expected_hash:
            changed.append(path)
    return changed, stale, checked, True


def _summary_diff(root: Path, staged: bool) -> tuple[list[str], str]:
    changed_args = ["diff", "--cached", "--name-only", "-z"]
    if staged:
        changed = _git(root, *changed_args)
        stat = _git(root, "diff", "--cached", "--stat")
    else:
        changed = _git(root, "status", "--short", "-z")
        stat = _git(root, "diff", "--stat")
    if changed.returncode or stat.returncode:
        raise RuntimeError("Could not summarize Git changes.")
    if staged:
        paths = [os.fsdecode(item) for item in changed.stdout.split(b"\0") if item]
    else:
        paths = [
            item.decode("utf-8", errors="replace")
            for item in changed.stdout.split(b"\0")
            if item
        ]
    return paths, stat.stdout.decode("utf-8", errors="replace").strip()


def _check_diff_integrity(root: Path, staged: bool) -> list[str]:
    commands = [("diff", "--cached", "--check")] if staged else [
        ("diff", "--check"),
        ("diff", "--cached", "--check"),
    ]
    failures = []
    for command in commands:
        result = _git(root, *command)
        if result.returncode:
            failures.append(f"Git diff integrity check failed: {' '.join(command)}")
    return failures


def scan_repository(
    root: Path = ROOT,
    *,
    staged: bool = False,
) -> dict[str, object]:
    root = root.resolve()
    index_entries, conflicts = _index_entries(root)
    index_paths = set(index_entries)
    if staged:
        paths = sorted(index_paths)
        enumeration_skips: list[str] = []
    else:
        paths, enumeration_skips = _working_candidates(root, index_paths)
    if len(paths) > MAX_CANDIDATES:
        enumeration_skips.append(
            f"{len(paths) - MAX_CANDIDATES} paths skipped after the candidate limit"
        )
        paths = paths[:MAX_CANDIDATES]

    local_env = root / ".env.local"
    local_env_present = local_env.is_file()
    local_env_scan_skipped = (
        not local_env_present or local_env.stat().st_size > MAX_PRIVATE_ENV_BYTES
    )
    credentials = _private_credentials(local_env)
    placeholder_findings: list[str] = []
    exact_matches: dict[str, set[str]] = {}
    pattern_matches: set[str] = set()
    prohibited: list[str] = []
    skipped_files: list[str] = list(enumeration_skips)
    scanned_content: dict[str, bytes] = {}
    blocked_large: set[str] = set()

    for path in paths:
        if staged:
            entry = index_entries[path]
            size_result = _git(root, "cat-file", "-s", entry[0])
            size = (
                int(size_result.stdout.strip() or b"0")
                if size_result.returncode == 0
                else 0
            )
            reason = _prohibited_reason(path, size)
            if reason:
                prohibited.append(f"{path}: {reason}")
            if size > MAX_REPOSITORY_FILE_BYTES:
                blocked_large.add(path)
            if size > MAX_SCAN_BYTES:
                skipped_files.append(f"{path}: staged blob exceeds the bounded text-scan size")
                continue
            data, skip_reason, _ = _staged_bytes(root, path, entry)
        else:
            file_path = root / path
            if not file_path.is_file():
                if path in CRITICAL_SOURCE_PATHS:
                    prohibited.append(f"{path}: missing from working tree")
                continue
            try:
                size = file_path.stat().st_size
            except OSError:
                skipped_files.append(f"{path}: file metadata could not be read")
                continue
            ignored = _git(root, "check-ignore", "--quiet", "--", path).returncode == 0
            if not ignored or path in index_paths:
                reason = _prohibited_reason(path, size)
                if reason:
                    prohibited.append(f"{path}: {reason}")
            if size > MAX_REPOSITORY_FILE_BYTES:
                blocked_large.add(path)
            data, skip_reason, _ = _working_bytes(root, path)

        if data is None:
            if skip_reason:
                skipped_files.append(f"{path}: {skip_reason}")
            continue
        scanned_content[path] = data
        for variable_name, value in credentials.items():
            encoded = value.encode("utf-8")
            if encoded and encoded in data:
                exact_matches.setdefault(path, set()).add(variable_name)
        if b"\0" in data:
            skipped_files.append(f"{path}: binary or unsupported format")
        elif secret_patterns(data):
            pattern_matches.add(path)

    environment_paths = _environment_file_paths(root)
    environment_failures = []
    for path in sorted(environment_paths):
        if not _private_env_file(path):
            continue
        ignored = _git(root, "check-ignore", "--quiet", "--", path).returncode == 0
        if path in index_paths or not ignored:
            environment_failures.append(path)
    if ".env.local" in index_paths:
        environment_failures.append(".env.local")

    example_bytes = scanned_content.get(".env.example")
    if example_bytes is None and not staged and (root / ".env.example").is_file():
        try:
            example_bytes = (root / ".env.example").read_bytes()
        except OSError:
            example_bytes = None
    if example_bytes is None:
        placeholder_findings.append(".env.example is missing from the checked tree")
    elif len(example_bytes) > MAX_SCAN_BYTES:
        placeholder_findings.append(".env.example exceeds the bounded scan size")
    else:
        example_values = _parse_env(
            example_bytes.decode("utf-8", errors="replace")
        )
        for name, value in example_values.items():
            if (
                name.upper() in PRIVATE_ENV_NAMES
                or (
                    name.upper() not in PUBLIC_ENVIRONMENT
                    and PRIVATE_ENV_PATTERN.search(name) is not None
                )
            ) and not _is_placeholder(value):
                placeholder_findings.append(
                    f".env.example contains a non-placeholder private value: {name}"
                )
        publishable = example_values.get("VITE_SUPABASE_PUBLISHABLE_KEY", "")
        if (
            publishable
            and not _is_placeholder(publishable)
            and not publishable.startswith("sb_publishable_")
        ):
            placeholder_findings.append(
                ".env.example VITE_SUPABASE_PUBLISHABLE_KEY is not a public placeholder"
            )
        for name in ("VITE_SUPABASE_URL",):
            value = example_values.get(name, "")
            if value and not _is_placeholder(value) and "replace-project" not in value:
                placeholder_findings.append(
                    f".env.example {name} must use a placeholder URL"
                )

    dockerignore_failures = []
    for relative in (".dockerignore", "frontend/.dockerignore"):
        data = scanned_content.get(relative)
        if data is None and not staged and (root / relative).is_file():
            try:
                data = (root / relative).read_bytes()
            except OSError:
                data = None
        if data is None or not _dockerignore_is_safe(
            data.decode("utf-8", errors="replace")
        ):
            dockerignore_failures.append(
                f"{relative} does not exclude private environment files"
            )
    dockerfile_findings = _dockerfile_private_directives(scanned_content)

    exact_match_report = [
        {
            "path": path,
            "variables": sorted(names),
        }
        for path, names in sorted(exact_matches.items())
    ]
    source_failures = _source_integrity(
        root, staged, scanned_content, index_entries
    )
    protected_changes, protected_stale, protected_checked, protected_available = _protected_integrity(
        root, staged, index_paths
    )
    diff_failures = _check_diff_integrity(root, staged)
    changed_paths, diff_stat = _summary_diff(root, staged)
    failures = (
        [f"private environment file tracked or not ignored: {path}" for path in environment_failures]
        + [f"private credential value found in {item['path']}: {', '.join(item['variables'])}" for item in exact_match_report]
        + [f"credential pattern detected in {path}" for path in sorted(pattern_matches)]
        + prohibited
        + placeholder_findings
        + dockerignore_failures
        + dockerfile_findings
        + source_failures
        + [f"protected source changed: {path}" for path in protected_changes]
        + diff_failures
        + [f"unmerged Git index entry: {path}" for path in conflicts]
    )
    warnings = []
    if local_env_scan_skipped:
        warnings.append(
            "Local credential-value comparison skipped because .env.local is unavailable or exceeds the size limit."
        )
    if not protected_available:
        warnings.append(
            "Protected-file hash baseline unavailable; essential source presence and size checks still ran."
        )
    warnings.extend(
        f"Baseline-only protected artifact is unavailable and not tracked: {path}"
        for path in protected_stale
    )

    return {
        "passed": not failures,
        "mode": "staged-index" if staged else "working-tree",
        "checked_files": len(paths),
        "credential_value_scan": (
            "skipped"
            if local_env_scan_skipped
            else "complete"
        ),
        "credential_value_matches": exact_match_report,
        "credential_pattern_matches": sorted(pattern_matches),
        "private_environment_findings": environment_failures,
        "placeholder_configuration_findings": placeholder_findings,
        "dockerignore_findings": dockerignore_failures,
        "dockerfile_findings": dockerfile_findings,
        "prohibited_files": prohibited,
        "large_files": sorted(blocked_large),
        "skipped_files": sorted(set(skipped_files)),
        "critical_source_findings": source_failures,
        "protected_files_checked": protected_checked,
        "protected_file_changes": protected_changes,
        "protected_baseline_stale_paths": protected_stale,
        "changed_files": changed_paths,
        "diff_summary": diff_stat,
        "warnings": warnings,
        "failures": failures,
        "summary": {
            "passed": 0 if failures else 1,
            "failed": len(failures),
            "warnings": len(warnings),
            "skipped": len(skipped_files) + int(local_env_scan_skipped),
        },
    }


def _print_report(report: dict[str, object]) -> None:
    summary = report["summary"]
    print(
        "Security check "
        + ("PASSED" if report["passed"] else "FAILED")
        + f" — passed={summary['passed']} failed={summary['failed']} "
        + f"warnings={summary['warnings']} skipped={summary['skipped']}"
    )
    print(f"Mode: {report['mode']}; files enumerated: {report['checked_files']}")
    if report["credential_value_scan"] == "skipped":
        print("SKIP: local credential-value comparison (.env.local unavailable)")
    image_scan = report.get("docker_image_scan")
    if isinstance(image_scan, dict):
        if image_scan["status"] == "complete":
            print(
                "Docker image layers scanned: "
                f"{len(image_scan['checked_images'])} image(s)"
            )
        elif image_scan["status"] == "skipped":
            print("SKIP: Docker image layer credential comparison")
    for key in (
        "credential_value_matches",
        "credential_pattern_matches",
        "private_environment_findings",
        "placeholder_configuration_findings",
        "dockerignore_findings",
        "dockerfile_findings",
        "prohibited_files",
        "large_files",
        "critical_source_findings",
        "protected_file_changes",
        "failures",
        "warnings",
        "skipped_files",
    ):
        values = report[key]
        if values:
            for value in values:
                if isinstance(value, dict):
                    print(
                        f"credential match: {value['path']} "
                        f"({', '.join(value['variables'])})"
                    )
                else:
                    print(f"{key}: {value}")
    changed = report["changed_files"]
    print(
        "Staged files: "
        + (", ".join(changed) if changed else "none")
        if report["mode"] == "staged-index"
        else "Working-tree change inventory: "
        + (", ".join(changed) if changed else "clean")
    )
    if report["diff_summary"]:
        print(f"Diff summary:\n{report['diff_summary']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--staged",
        action="store_true",
        help="Inspect Git index blobs only, without using working-tree file contents.",
    )
    mode.add_argument(
        "--working-tree",
        action="store_true",
        help="Inspect Git-aware working-tree candidates (the default).",
    )
    args = parser.parse_args()
    report = scan_repository(staged=args.staged)
    if args.staged:
        image_scan: dict[str, object] = {
            "status": "skipped",
            "checked_images": [],
            "credential_matches": [],
            "failures": [],
            "skipped": ["staged index is not represented by current Docker images"],
        }
    else:
        image_scan = _docker_image_layer_scan(
            ROOT, _private_credentials(ROOT / ".env.local")
        )
    report["docker_image_scan"] = image_scan
    failures = report["failures"]
    warnings = report["warnings"]
    summary = report["summary"]
    if isinstance(failures, list) and isinstance(warnings, list):
        for item in image_scan["failures"]:
            failures.append(item)
        for item in image_scan["credential_matches"]:
            failures.append(
                "private credential value found in Docker image layer: "
                f"{item['image']} ({', '.join(item['variables'])})"
            )
        warnings.extend(f"Docker image scan skipped: {item}" for item in image_scan["skipped"])
    if isinstance(summary, dict) and isinstance(failures, list) and isinstance(warnings, list):
        summary["passed"] = 0 if failures else 1
        summary["failed"] = len(failures)
        summary["warnings"] = len(warnings)
        summary["skipped"] += len(image_scan["skipped"])
    report["passed"] = not failures if isinstance(failures, list) else report["passed"]
    _print_report(report)
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
