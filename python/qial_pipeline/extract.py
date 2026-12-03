import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
import polars as pl

from . import TRANSFORMATION_VERSION
from .config import Settings
from .schemas import (
    DEFAULT_MAX_ROWS_PER_TABLE,
    EMPTY_TABLES,
    PAGE_SIZE,
    TABLE_SPECS,
    TableSpec,
)

METADATA_CHUNK_ID_SAMPLE_SIZE = 500
METADATA_CHUNK_ID_BATCH_SIZE = 40


def _check_response(response: httpx.Response, table: str) -> None:
    if not response.is_success:
        raise RuntimeError(
            f"Supabase retrieval failed for {table} (HTTP {response.status_code})."
        )


def fetch_table(
    client: httpx.Client,
    supabase_url: str,
    spec: TableSpec,
    max_rows: int = DEFAULT_MAX_ROWS_PER_TABLE,
    page_size: int = PAGE_SIZE,
    filters: dict[str, str] | None = None,
) -> list[dict[str, object]]:
    if max_rows < 1 or page_size < 1:
        raise ValueError("max_rows and page_size must be positive.")
    endpoint = f"{supabase_url}/rest/v1/{quote(spec.table, safe='')}"
    params = {
        "select": ",".join(spec.columns),
        "order": ",".join(f"{column}.asc" for column in spec.order),
    }
    if filters:
        params.update(filters)
    rows: list[dict[str, object]] = []
    offset = 0
    while offset < max_rows:
        requested = min(page_size, max_rows - offset)
        try:
            response = client.get(
                endpoint,
                params=params,
                headers={
                    "Range-Unit": "items",
                    "Range": f"{offset}-{offset + requested - 1}",
                },
            )
        except httpx.HTTPError as error:
            raise RuntimeError(
                f"Supabase retrieval failed for {spec.table}; check network connectivity."
            ) from error
        _check_response(response, spec.table)
        try:
            page = response.json()
        except ValueError as error:
            raise RuntimeError(
                f"Supabase returned invalid JSON for {spec.table}."
            ) from error
        if not isinstance(page, list) or any(not isinstance(row, dict) for row in page):
            raise RuntimeError(
                f"Supabase returned an unexpected response for {spec.table}."
            )
        if len(page) > requested:
            raise RuntimeError(
                f"Supabase returned more than the requested page size for {spec.table}."
            )
        rows.extend(page)
        if len(page) < requested:
            return rows
        offset += len(page)

    try:
        response = client.get(
            endpoint,
            params=params,
            headers={
                "Range-Unit": "items",
                "Range": f"{max_rows}-{max_rows + page_size - 1}",
            },
        )
    except httpx.HTTPError as error:
        raise RuntimeError(
            f"Could not verify the row limit for {spec.table}; check network connectivity."
        ) from error
    _check_response(response, spec.table)
    try:
        overflow_page = response.json()
    except ValueError as error:
        raise RuntimeError(
            f"Supabase returned invalid JSON while verifying the limit for {spec.table}."
        ) from error
    if not isinstance(overflow_page, list):
        raise RuntimeError(
            f"Supabase returned an unexpected limit-check response for {spec.table}."
        )
    if overflow_page:
        raise RuntimeError(
            f"{spec.table} exceeds the {max_rows:,}-row safety limit; rerun with a reviewed higher --max-rows value."
        )
    return rows


def _postgrest_in_filter(values: list[str]) -> str:
    escaped = [
        '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
        for value in values
    ]
    return f"in.({','.join(escaped)})"


def fetch_metadata_chunk_sample(
    client: httpx.Client,
    supabase_url: str,
    spec: TableSpec,
    metadata_table_path: Path,
    max_rows: int,
    page_size: int,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    metadata = pl.read_parquet(metadata_table_path)
    if "metadata_id" not in metadata.columns:
        raise RuntimeError("The Metadata extract has no metadata_id column.")
    eligible_ids = (
        metadata.get_column("metadata_id")
        .cast(pl.String, strict=False)
        .drop_nulls()
        .unique()
        .to_list()
    )
    sample_ids = sorted(
        eligible_ids,
        key=lambda value: hashlib.sha256(value.encode("utf-8")).hexdigest(),
    )[:METADATA_CHUNK_ID_SAMPLE_SIZE]
    rows: list[dict[str, object]] = []
    for start in range(0, len(sample_ids), METADATA_CHUNK_ID_BATCH_SIZE):
        id_batch = sample_ids[start : start + METADATA_CHUNK_ID_BATCH_SIZE]
        remaining = max_rows - len(rows)
        if remaining <= 0:
            raise RuntimeError(
                "The sampled Metadata Chunks rows exceed the safety limit; lower the sampled ID count or raise --max-rows."
            )
        rows.extend(
            fetch_table(
                client,
                supabase_url,
                spec,
                max_rows=remaining,
                page_size=page_size,
                filters={"metadata_id": _postgrest_in_filter(id_batch)},
            )
        )
    return rows, {
        "sampling_unit": "metadata_id",
        "sampling_method": f"Deterministically select up to {METADATA_CHUNK_ID_SAMPLE_SIZE} eligible IDs with the lowest SHA-256 digest; query only their child summary rows.",
        "eligible_metadata_ids": len(eligible_ids),
        "sampled_metadata_ids": len(sample_ids),
        "sampled_chunk_rows": len(rows),
    }


def records_frame(rows: list[dict[str, object]], columns: tuple[str, ...]) -> pl.DataFrame:
    if not rows:
        return pl.DataFrame(schema={column: pl.String for column in columns})
    return pl.DataFrame(
        [{column: row.get(column) for column in columns} for row in rows],
        infer_schema_length=None,
        strict=False,
    )


def extract_tables(
    settings: Settings,
    max_rows: int = DEFAULT_MAX_ROWS_PER_TABLE,
    page_size: int = PAGE_SIZE,
    resume: bool = False,
) -> dict[str, object]:
    raw_dir = settings.data_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    table_counts: dict[str, int] = {}
    metadata_chunk_sample: dict[str, object] | None = None
    with httpx.Client(
        timeout=httpx.Timeout(45.0),
        headers={
            "apikey": settings.publishable_key,
            "Authorization": f"Bearer {settings.publishable_key}",
            "Accept": "application/json",
        },
    ) as client:
        for spec in TABLE_SPECS:
            path = raw_dir / f"{spec.table.lower().replace(' ', '_')}.parquet"
            reused = resume and path.is_file()
            if reused:
                frame = pl.read_parquet(path)
                if tuple(frame.columns) != spec.columns:
                    raise RuntimeError(
                        f"Cannot resume {spec.table}; extracted columns do not match the current schema."
                    )
                print(f"Reused {spec.table}: {frame.height:,} rows")
            else:
                if spec.table == "Metadata Chunks":
                    metadata_path = raw_dir / "metadata.parquet"
                    rows, metadata_chunk_sample = fetch_metadata_chunk_sample(
                        client,
                        settings.supabase_url,
                        spec,
                        metadata_path,
                        max_rows=max_rows,
                        page_size=page_size,
                    )
                else:
                    rows = fetch_table(
                        client,
                        settings.supabase_url,
                        spec,
                        max_rows=max_rows,
                        page_size=page_size,
                    )
                frame = records_frame(rows, spec.columns)
                temporary_path = path.with_suffix(".parquet.tmp")
                frame.write_parquet(temporary_path, compression="zstd")
                temporary_path.replace(path)
            table_counts[spec.table] = frame.height
            if not reused:
                print(f"Extracted {spec.table}: {frame.height:,} rows")

    manifest: dict[str, object] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "transformation_version": TRANSFORMATION_VERSION,
        "supabase_project_host": httpx.URL(settings.supabase_url).host,
        "page_size": page_size,
        "maximum_rows_per_table": max_rows,
        "source_tables": {
            spec.table: {
                "columns": list(spec.columns),
                "rows_extracted": table_counts[spec.table],
                "row_cap_reached": (
                    spec.table != "Metadata Chunks"
                    and table_counts[spec.table] == max_rows
                ),
            }
            for spec in TABLE_SPECS
        },
        "not_queried": EMPTY_TABLES,
        "metadata_chunks_sample": metadata_chunk_sample
        or {
            "sampling_unit": "metadata_id",
            "sampling_method": "Reused an existing bounded local sample.",
            "sampled_chunk_rows": table_counts.get("Metadata Chunks", 0),
        },
        "limitations": [
            "Data was read through the public Supabase REST API using reviewed columns.",
            "Each table is paginated and capped; a cap breach stops extraction.",
            "FC Batch and RNAseq were reported empty and were not queried.",
            "Study membership and direct Image.study_id assignment are distinct relationships.",
            "DEG rows are group comparisons and are not individual-animal expression data.",
        ],
    }
    (raw_dir / "extraction_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest
