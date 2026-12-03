"""Run: python -m validation.supabase_validation [--output artifacts/validation/database.json]."""

import argparse
import os
import shlex
from urllib.parse import quote, urlencode, urlparse
from .http_client import ROOT, read_json, write_report
from .study_relationships import summarize_relationships

TABLES = (
    "Animal",
    "AnimalStudiesJoin",
    "DEG",
    "FC",
    "FC Batch",
    "FC Component",
    "Gene",
    "Image",
    "MWM",
    "Metadata",
    "Metadata Chunks",
    "NOR",
    "NOR Objects",
    "RNAseq",
    "Studies",
)
FIELDS = {
    "Animal": "animal_id,genotype,sex,diet,lifestyle",
    "AnimalStudiesJoin": "animal_id,study_id",
    "Image": "image_id,animal_id,img_source,label_image,study_id,file_type,thumbnail_l,thumbnail_f,thumbnail_r,label,image_type,vivo_status,precomputed",
    "Studies": "study_id,study_name",
}
ORDER = {
    "Animal": "animal_id",
    "AnimalStudiesJoin": "animal_id,study_id",
    "Image": "image_id",
    "Studies": "study_id",
}


def configuration():
    """Read only the two approved public settings. Never log their values."""
    names = ("VITE_SUPABASE_URL", "VITE_SUPABASE_PUBLISHABLE_KEY")
    settings = {}
    path = ROOT / ".env.local"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            name, separator, raw = line.partition("=")
            name = name.strip().removeprefix("export ")
            if separator and name in names:
                tokens = shlex.split(raw, comments=True)
                settings[name] = tokens[0] if tokens else ""
    settings.update({name: os.environ[name] for name in names if name in os.environ})
    return validate_configuration(settings)


def validate_configuration(settings):
    url = settings.get("VITE_SUPABASE_URL", "").rstrip("/")
    key = settings.get("VITE_SUPABASE_PUBLISHABLE_KEY", "")
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or not (parsed.hostname or "").endswith(".supabase.co")
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "Configure the HTTPS Supabase project URL in the root .env.local file"
        )
    if not key.startswith("sb_publishable_"):
        raise ValueError(
            "A browser-safe Supabase publishable key is required; private keys are refused"
        )
    return url, {"apikey": key, "Origin": "http://localhost:5173"}


def read_table(table, fields, *, page_size=500):
    if table not in ORDER:
        raise ValueError("Only the four bounded metadata collections are supported")
    url, headers = configuration()
    rows = []
    for page in range(100):
        parameters = urlencode(
            {
                "select": fields,
                "order": ORDER[table],
                "limit": page_size,
                "offset": page * page_size,
            }
        )
        batch, _ = read_json(
            f"{url}/rest/v1/{quote(table, safe='')}?{parameters}", headers=headers
        )
        if not isinstance(batch, list):
            raise ValueError("Unexpected metadata response")
        rows.extend(batch)
        if len(batch) < page_size:
            return rows
    raise ValueError("Metadata pagination budget exceeded; refusing a partial result")


def read_collections():
    return {name: read_table(name, fields) for name, fields in FIELDS.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="artifacts/validation/database.json")
    args = parser.parse_args()
    url, headers = configuration()
    counts = {}
    for table in TABLES:
        _, response_headers = read_json(
            f"{url}/rest/v1/{quote(table, safe='')}?select=*&limit=1",
            headers={**headers, "Prefer": "count=exact"},
        )
        content_range = next(
            (
                value
                for name, value in response_headers.items()
                if name.lower() == "content-range"
            ),
            "",
        )
        counts[table] = int(content_range.rsplit("/", 1)[1])
    collections = read_collections()
    write_report(
        {
            "table_counts": counts,
            "relationships": summarize_relationships(collections),
            "access_tested": "SELECT only; write permissions require a catalog audit",
        },
        args.output,
    )


if __name__ == "__main__":
    main()
