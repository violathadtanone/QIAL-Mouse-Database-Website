import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


PYTHON_DIR = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = PYTHON_DIR.parent
DEFAULT_DATA_DIR = PYTHON_DIR / "data"
DEFAULT_WEBSITE_OUTPUT_DIR = (
    REPOSITORY_ROOT / "frontend" / "public" / "data" / "analysis"
)


def _read_local_environment(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("export "):
            entry = entry.removeprefix("export ").strip()
        key, separator, value = entry.partition("=")
        if not separator or not key.strip():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    publishable_key: str
    data_dir: Path
    website_output_dir: Path


def load_settings() -> Settings:
    _read_local_environment(REPOSITORY_ROOT / ".env.local")
    url = os.environ.get("VITE_SUPABASE_URL", "").strip()
    key = os.environ.get("VITE_SUPABASE_PUBLISHABLE_KEY", "").strip()
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise RuntimeError(
            "Set VITE_SUPABASE_URL to the existing HTTPS project URL in .env.local."
        )
    if not key.startswith("sb_publishable_"):
        raise RuntimeError(
            "Set VITE_SUPABASE_PUBLISHABLE_KEY to the browser-safe publishable key in .env.local."
        )
    return Settings(
        supabase_url=url.rstrip("/"),
        publishable_key=key,
        data_dir=Path(os.environ.get("QIAL_PIPELINE_DATA_DIR", DEFAULT_DATA_DIR)),
        website_output_dir=Path(
            os.environ.get("QIAL_ANALYSIS_OUTPUT_DIR", DEFAULT_WEBSITE_OUTPUT_DIR)
        ),
    )
