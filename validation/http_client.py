"""Small, bounded GET-only client shared by the public-data validators."""

import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


class ReadError(RuntimeError):
    """A public resource could not be read within the validation budget."""


def read_bytes(url, *, headers=None, max_bytes=8 * 1024 * 1024):
    request = Request(url, headers=headers or {}, method="GET")
    try:
        with urlopen(request, timeout=30) as response:
            if int(response.headers.get("Content-Length", "0")) > max_bytes:
                raise ReadError("Resource exceeds the selected byte budget")
            body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise ReadError("Resource exceeds the selected byte budget")
            return body, dict(response.headers.items())
    except HTTPError as error:
        raise ReadError(f"Public resource returned HTTP {error.code}") from None
    except URLError:
        raise ReadError("Public resource unavailable; check network access") from None


def read_json(url, **options):
    body, headers = read_bytes(url, **options)
    return json.loads(body), headers


def write_report(report, output):
    """Write summaries to ignored artifacts, never raw research extracts."""
    destination = Path(output).resolve()
    if not destination.is_relative_to((ROOT / "artifacts").resolve()):
        raise ValueError(
            "Reports must be written beneath the ignored artifacts/ directory"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
