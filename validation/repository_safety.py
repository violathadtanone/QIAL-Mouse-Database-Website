"""Check protected-file hashes, ignored environment files, logo integrity and secret patterns.

Before changes: python -m validation.repository_safety --record-baseline
After changes:  python -m validation.repository_safety
Baselines and reports remain in the ignored artifacts directory.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
from .http_client import ROOT, write_report

TEXT_SUFFIXES = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".mjs",
    ".cjs",
    ".json",
    ".css",
    ".html",
    ".yaml",
    ".yml",
    ".toml",
    ".sql",
    ".txt",
    ".sh",
}


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def protected_files():
    files = [
        ROOT / name
        for name in (
            "README.md",
            "production-qial-backup.sql",
            "qial-supabase.sql",
            "qial_log0-768x478.jpg",
        )
    ]
    files.extend(
        path for path in (ROOT / "QIAL-DB-main_ChaiaEran").rglob("*") if path.is_file()
    )
    return {
        str(path.relative_to(ROOT)): digest(path) for path in files if path.exists()
    }


def secret_patterns(text):
    patterns = (
        r"sb_secret_[A-Za-z0-9_-]{40,}",
        r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
        r"^-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        r"postgres(?:ql)?://[^:\s]+:[^@\s]+@",
    )
    if any(re.search(pattern, text, re.MULTILINE) for pattern in patterns):
        return True
    for token in re.findall(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", text):
        try:
            payload = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "==="))
            if payload.get("role") == "service_role":
                return True
        except (ValueError, UnicodeDecodeError):
            continue
    return False


def git(*arguments):
    return subprocess.run(
        ["git", *arguments], cwd=ROOT, capture_output=True, text=True, check=False
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--baseline", default="artifacts/validation/protected-baseline.json"
    )
    parser.add_argument("--record-baseline", action="store_true")
    parser.add_argument(
        "--output", default="artifacts/validation/repository-safety.json"
    )
    args = parser.parse_args()
    baseline = Path(args.baseline)
    if args.record_baseline:
        if baseline.exists():
            raise ValueError(
                "Refusing to overwrite an existing protected-file baseline"
            )
        write_report(protected_files(), baseline)
        return
    expected = json.loads(baseline.read_text())
    changed = [
        name
        for name, value in expected.items()
        if not (ROOT / name).is_file() or digest(ROOT / name) != value
    ]
    listed = git("ls-files", "-co", "--exclude-standard", "-z")
    if listed.returncode:
        raise RuntimeError("Could not inspect Git candidates")
    candidates = [ROOT / name for name in listed.stdout.split("\0") if name]
    source_paths = [
        path
        for directory in ("frontend/src", "frontend/tests", "validation")
        for path in (ROOT / directory).rglob("*")
        if path.is_file() and path.suffix in TEXT_SUFFIXES
    ]
    ignored_check = subprocess.run(
        ["git", "check-ignore", "--stdin"],
        cwd=ROOT,
        input="\n".join(str(path.relative_to(ROOT)) for path in source_paths),
        capture_output=True,
        text=True,
        check=False,
    )
    if ignored_check.returncode not in (0, 1):
        raise RuntimeError("Could not verify source-file Git inclusion")
    ignored_source = ignored_check.stdout.splitlines()
    build = list((ROOT / "frontend/dist").rglob("*"))
    flagged = []
    for path in candidates + build:
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            if secret_patterns(path.read_text(encoding="utf-8", errors="replace")):
                flagged.append(str(path.relative_to(ROOT)))
    env_ignored = git("check-ignore", "--quiet", ".env.local").returncode == 0
    env_untracked = not git("ls-files", ".env.local").stdout.strip()
    logo = ROOT / "frontend/public/branding/qial-db-logo.jpg"
    logo_unchanged = logo.is_file() and digest(logo) == digest(ROOT / "qial_log0-768x478.jpg")
    unexpected = [
        str(path.relative_to(ROOT))
        for path in build
        if path.is_file() and (path.name.startswith(".env") or path.suffix == ".sql")
    ]
    passed = (
        not changed
        and not flagged
        and env_ignored
        and env_untracked
        and logo_unchanged
        and not unexpected
        and not ignored_source
    )
    write_report(
        {
            "passed": passed,
            "protected_files_checked": len(expected),
            "changed_protected_files": changed,
            "environment_ignored": env_ignored,
            "environment_untracked": env_untracked,
            "logo_copy_identical": logo_unchanged,
            "secret_pattern_matches": sorted(set(flagged)),
            "unexpected_build_files": unexpected,
            "ignored_source_files": ignored_source,
            "scope": "Pattern scan of Git candidates and built text assets; not a complete security audit",
        },
        args.output,
    )
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
