"""Synthetic, isolated tests for read-only repository safety validation."""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
import subprocess
import tarfile

from validation.repository_safety import (
    CRITICAL_SOURCE_PATHS,
    _saved_image_credential_matches,
    scan_repository,
    secret_patterns,
)


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def _write(root: Path, relative: str, content: str) -> None:
    destination = root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content, encoding="utf-8")


def _repository(root: Path, *, with_local_env: bool = True) -> str:
    root.mkdir(parents=True, exist_ok=True)
    _write(root, ".gitignore", ".env\n.env.*\n!.env.example\n")
    _write(root, ".env.example", "\n".join([
        "VITE_SUPABASE_URL=https://replace-project.supabase.co",
        "VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_replace-with-public-key",
        "OPENAI_API_KEY=replace-with-server-side-key",
        "NEO4J_URI=neo4j+s://replace-with-aura-host",
        "NEO4J_USERNAME=replace-with-read-only-username",
        "NEO4J_PASSWORD=replace-with-server-side-password",
    ]))
    for path in CRITICAL_SOURCE_PATHS:
        _write(root, path, f"# Synthetic test source: {path}\n" + "x" * 256)
    _write(root, ".dockerignore", ".env\n.env*\nnode_modules\n")
    _write(root, "frontend/.dockerignore", ".env\n.env*\nnode_modules\n")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "safety-test@example.invalid")
    _git(root, "config", "user.name", "Repository Safety Test")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "synthetic safety baseline")
    secret = "synthetic-openai-credential-value-1234567890"
    if with_local_env:
        _write(root, ".env.local", f"OPENAI_API_KEY={secret}\n")
    return secret


def test_placeholders_public_supabase_and_known_synthetic_fixtures_pass(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    _repository(root)
    _write(
        root,
        "frontend/src/data/researchOverview.test.ts",
        "const key = 'sb_secret_do_not_display'\n",
    )
    _write(
        root,
        "validation/test_read_only_validation.py",
        'private = "sb_secret_this_must_not_appear_in_errors"\n',
    )

    report = scan_repository(root)

    assert report["passed"] is True
    assert report["credential_value_scan"] == "complete"
    assert report["credential_value_matches"] == []
    assert report["credential_pattern_matches"] == []
    assert secret_patterns("sb_secret_this_must_not_appear_in_errors") is False
    assert secret_patterns("OPENAI_API_KEY=replace-with-server-side-key") is False


def test_secret_manager_resource_references_are_not_treated_as_credentials() -> None:
    secret_references = [
        ("OPENAI_API_KEY", "qial-openai-key:latest"),
        ("NEO4J_PASSWORD", "qial-neo4j-password:latest"),
        ("QIAL_ASSISTANT_ACCESS_TOKEN", "qial-assistant-access:2"),
    ]
    references = (
        'gcloud run deploy --set-secrets "'
        + ",".join("=".join(reference) for reference in secret_references)
        + '"'
    )
    literal_credential = (
        'gcloud run deploy --set-secrets "OPENAI_API_KEY='
        + "synthetic-private-value-with-enough-length-123"
        + '"'
    )

    assert secret_patterns(references) is False
    assert secret_patterns(literal_credential) is True


def test_saved_docker_layer_scan_finds_exact_values_without_echoing_them() -> None:
    secret = "synthetic-" + "docker-layer-credential-1234567890"
    layer_bytes = BytesIO()
    payload = b"x" * (1024 * 1024 - 10) + f"OPENAI_API_KEY={secret}".encode()
    with tarfile.open(fileobj=layer_bytes, mode="w") as layer:
        entry = tarfile.TarInfo("app/config.txt")
        entry.size = len(payload)
        layer.addfile(entry, BytesIO(payload))

    image_bytes = BytesIO()
    with tarfile.open(fileobj=image_bytes, mode="w") as image:
        entry = tarfile.TarInfo("sha256/example/layer.tar")
        entry.size = len(layer_bytes.getvalue())
        image.addfile(entry, BytesIO(layer_bytes.getvalue()))

    matches = _saved_image_credential_matches(
        BytesIO(image_bytes.getvalue()), {"OPENAI_API_KEY": secret}
    )

    assert matches == {"OPENAI_API_KEY"}


def test_local_credential_match_names_files_and_variables_without_echoing_values(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    secret = _repository(root)
    _write(root, "frontend/src/config.ts", f"const configured = '{secret}'\n")

    report = scan_repository(root)

    assert report["passed"] is False
    assert report["credential_value_matches"] == [
        {
            "path": "frontend/src/config.ts",
            "variables": ["OPENAI_API_KEY"],
        }
    ]
    assert secret not in json.dumps(report)


def test_nonempty_short_private_values_are_still_compared(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _repository(root)
    _write(root, ".env.local", "OPENAI_API_KEY=short\n")
    _write(root, "frontend/src/config.ts", "const value = 'short'\n")

    report = scan_repository(root)

    assert report["credential_value_matches"] == [
        {"path": "frontend/src/config.ts", "variables": ["OPENAI_API_KEY"]}
    ]


def test_staged_scanner_uses_index_content_not_working_tree_content(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    secret = _repository(root)
    _write(root, "src/provider.py", f"OPENAI_API_KEY={secret}\n")
    _git(root, "add", "src/provider.py")
    _write(root, "src/provider.py", "OPENAI_API_KEY=not-a-real-key\n")
    status_before = _git(root, "status", "--short")
    staged_before = _git(root, "diff", "--cached", "--name-only")

    working = scan_repository(root)
    staged = scan_repository(root, staged=True)

    assert working["credential_value_matches"] == []
    assert staged["passed"] is False
    assert staged["credential_value_matches"] == [
        {"path": "src/provider.py", "variables": ["OPENAI_API_KEY"]}
    ]
    assert secret not in json.dumps(staged)
    assert _git(root, "status", "--short") == status_before
    assert _git(root, "diff", "--cached", "--name-only") == staged_before


def test_prohibited_staged_dataset_fails_without_changing_the_index(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    _repository(root)
    dataset = root / "small-study.nii.gz"
    dataset.write_bytes(b"synthetic test bytes")
    _git(root, "add", "small-study.nii.gz")
    staged_before = _git(root, "diff", "--cached", "--name-only")

    report = scan_repository(root, staged=True)

    assert report["passed"] is False
    assert any("unapproved research dataset" in item for item in report["prohibited_files"])
    assert _git(root, "diff", "--cached", "--name-only") == staged_before


def test_staged_final_report_is_allowed_but_other_pdfs_are_prohibited(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    _repository(root)
    approved_pdf = root / "docs/IDS 706 - Final Project Documentation.pdf"
    unapproved_pdf = root / "docs/another-report.pdf"
    approved_pdf.parent.mkdir(parents=True)
    approved_pdf.write_bytes(b"%PDF-1.4 synthetic approved report")
    unapproved_pdf.write_bytes(b"%PDF-1.4 synthetic unapproved report")
    _git(root, "add", approved_pdf.relative_to(root).as_posix())
    _git(root, "add", unapproved_pdf.relative_to(root).as_posix())

    report = scan_repository(root, staged=True)

    assert report["passed"] is False
    assert report["prohibited_files"] == [
        "docs/another-report.pdf: unapproved research or office document"
    ]


def test_staged_private_environment_file_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _repository(root)
    _write(root, ".env.local", "OPENAI_API_KEY=synthetic-staged-value\n")
    _git(root, "add", "-f", ".env.local")

    report = scan_repository(root, staged=True)

    assert report["passed"] is False
    assert ".env.local" in report["private_environment_findings"]
    assert "synthetic-staged-value" not in json.dumps(report)


def test_private_docker_build_argument_is_rejected_by_variable_name(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    _repository(root)
    _write(root, "backend/Dockerfile", "FROM scratch\nARG OPENAI_API_KEY\n")

    report = scan_repository(root)

    assert report["passed"] is False
    assert report["dockerfile_findings"] == [
        "backend/Dockerfile declares private build-time or image environment variable: OPENAI_API_KEY"
    ]


def test_missing_working_or_empty_staged_critical_source_fails(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    _repository(root)
    (root / "backend/app/main.py").unlink()
    working = scan_repository(root)
    assert working["passed"] is False
    assert any(
        "missing critical source in working tree" in item
        for item in working["critical_source_findings"]
    )

    _write(root, "backend/app/main.py", "")
    _git(root, "add", "backend/app/main.py")
    _write(root, "backend/app/main.py", "restored working copy\n")
    staged = scan_repository(root, staged=True)
    assert staged["passed"] is False
    assert any(
        "empty critical source" in item
        for item in staged["critical_source_findings"]
    )


def test_missing_local_environment_skips_value_scan_but_keeps_other_checks(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repo"
    _repository(root, with_local_env=False)

    report = scan_repository(root)

    assert report["passed"] is True
    assert report["credential_value_scan"] == "skipped"
    assert any(".env.local" in item for item in report["warnings"])
