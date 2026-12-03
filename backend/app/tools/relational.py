from __future__ import annotations

import re
from typing import Any

import httpx

from backend.app.config import AppSettings, get_settings
from backend.app.retrieval.schema_catalog import table_spec_map
from qial_pipeline.config import load_settings as load_pipeline_settings
from qial_pipeline.schemas import EMPTY_TABLES


class ResearchSourceUnavailable(RuntimeError):
    pass


_VALUE_PATTERN = re.compile(r"^[A-Za-z0-9 _.\-]{1,100}$")
_IMAGE_SELECT = (
    "image_id,animal_id,img_source,thumbnail_l,thumbnail_f,thumbnail_r,"
    "image_type,label,vivo_status,file_type,label_image,precomputed,study_id"
)


class RelationalRepository:
    def __init__(
        self,
        settings: AppSettings | None = None,
        client: httpx.Client | None = None,
        project_url: str | None = None,
        publishable_key: str | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        if project_url is None and publishable_key is None:
            try:
                pipeline_settings = load_pipeline_settings()
            except RuntimeError as error:
                raise ResearchSourceUnavailable(
                    "The configured read-only research database is unavailable."
                ) from error
            project_url = pipeline_settings.supabase_url
            publishable_key = pipeline_settings.publishable_key
        if not project_url or not publishable_key:
            raise ResearchSourceUnavailable(
                "The configured read-only research database is unavailable."
            )
        self._url = project_url.rstrip("/")
        self._key = publishable_key
        self._client = client or httpx.Client(
            timeout=self._settings.request_timeout_seconds
        )
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _headers(self, *, count: bool = False) -> dict[str, str]:
        headers = {
            "apikey": self._key,
            "Authorization": f"Bearer {self._key}",
            "Accept": "application/json",
        }
        if count:
            headers["Prefer"] = "count=exact"
            headers["Range-Unit"] = "items"
            headers["Range"] = "0-0"
        return headers

    def _request(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, str] | None = None,
        count: bool = False,
    ) -> httpx.Response:
        try:
            response = self._client.request(
                method,
                f"{self._url}/rest/v1/{table}",
                params=params,
                headers=self._headers(count=count),
            )
            response.raise_for_status()
            return response
        except httpx.TimeoutException as error:
            raise ResearchSourceUnavailable(
                "The read-only research database request timed out."
            ) from error
        except httpx.HTTPStatusError as error:
            raise ResearchSourceUnavailable(
                f"The read-only research database rejected the request (HTTP {error.response.status_code})."
            ) from error
        except httpx.RequestError as error:
            raise ResearchSourceUnavailable(
                "The read-only research database could not be reached."
            ) from error

    def read_records(
        self,
        table: str,
        filters: dict[str, str | list[str]],
        limit: int,
    ) -> dict[str, Any]:
        specs = table_spec_map()
        if table in EMPTY_TABLES:
            return {
                "table": table,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "truncated": False,
                "note": EMPTY_TABLES[table],
            }
        spec = specs.get(table)
        if spec is None:
            raise ValueError(f"Table '{table}' is not on the retrieval allowlist.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
            raise ValueError("Record limit must be between 1 and 20.")
        if table in {
            "MWM",
            "NOR",
            "NOR Objects",
            "FC",
            "Metadata",
            "Metadata Chunks",
            "DEG",
        } and not filters:
            raise ValueError(
                f"Provide at least one exact filter before reading the large {table} table."
            )
        params = {
            "select": ",".join(spec.columns),
            "limit": str(limit + 1),
        }
        for column, value in filters.items():
            if column not in spec.columns:
                raise ValueError(f"Filter column '{column}' is not available in {table}.")
            values = value if isinstance(value, list) else [value]
            if not values or len(values) > 20:
                raise ValueError("A filter must contain between 1 and 20 values.")
            if any(not isinstance(item, str) or not _VALUE_PATTERN.fullmatch(item) for item in values):
                raise ValueError("Filter values contain unsupported characters or length.")
            if len(values) == 1:
                params[column] = f"eq.{values[0]}"
            else:
                params[column] = "in.(" + ",".join(values) + ")"
        rows = self._request("GET", table, params=params).json()
        if not isinstance(rows, list):
            raise ResearchSourceUnavailable("The research database returned an invalid response.")
        truncated = len(rows) > limit
        bounded_rows = rows[:limit]
        return {
            "table": table,
            "columns": list(spec.columns),
            "rows": bounded_rows,
            "row_count": len(bounded_rows) if not truncated else None,
            "truncated": truncated,
            "note": (
                "Records are returned from the current read-only Supabase API policy."
                if not truncated
                else f"Showing the first {limit} records; additional matches may exist."
            ),
        }

    def count_records(self, table: str, filters: dict[str, str]) -> dict[str, Any]:
        if table in EMPTY_TABLES:
            return {
                "table": table,
                "count": 0,
                "count_scope": "validated extraction report; live table not queried",
                "note": EMPTY_TABLES[table],
            }
        specs = table_spec_map()
        spec = specs.get(table)
        if spec is None:
            raise ValueError(f"Table '{table}' is not on the retrieval allowlist.")
        params = {"select": spec.columns[0]}
        for column, value in filters.items():
            if column not in spec.columns:
                raise ValueError(f"Filter column '{column}' is not available in {table}.")
            if not isinstance(value, str) or not _VALUE_PATTERN.fullmatch(value):
                raise ValueError("Filter values contain unsupported characters or length.")
            params[column] = f"eq.{value}"
        response = self._request("HEAD", table, params=params, count=True)
        content_range = response.headers.get("content-range", "")
        total = content_range.rpartition("/")[2]
        if not total.isdigit():
            raise ResearchSourceUnavailable(
                "The research database did not provide an exact count for this query."
            )
        note = "Exact count under the current publishable-key read policy."
        if table == "Metadata Chunks":
            note += (
                " The repository extraction snapshot is a bounded sample of 500 metadata IDs, "
                "not the complete table."
            )
        return {
            "table": table,
            "count": int(total),
            "count_scope": "live read-only API count",
            "note": note,
        }

    def image_records(self, image_ids: list[str]) -> list[dict[str, Any]]:
        unique_ids = list(dict.fromkeys(image_ids))
        if not unique_ids:
            return []
        if len(unique_ids) > 80 or any(
            not _VALUE_PATTERN.fullmatch(image_id) for image_id in unique_ids
        ):
            raise ValueError("Image identifiers exceed the allowed query bounds.")
        params = {
            "select": _IMAGE_SELECT,
            "image_id": "in.(" + ",".join(unique_ids) + ")",
            "limit": str(min(100, len(unique_ids))),
        }
        rows = self._request("GET", "Image", params=params).json()
        if not isinstance(rows, list):
            raise ResearchSourceUnavailable("The research database returned an invalid image response.")
        return rows
