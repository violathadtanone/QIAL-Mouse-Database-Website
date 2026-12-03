from pathlib import Path

import polars as pl

from .config import REPOSITORY_ROOT


SQL_ANALYSIS_DIR = REPOSITORY_ROOT / "sql" / "analysis"


def execute_analysis_queries(
    tables: dict[str, pl.DataFrame],
) -> dict[str, pl.DataFrame]:
    context = pl.SQLContext()
    for table_name, frame in tables.items():
        context.register(table_name, frame)

    results: dict[str, pl.DataFrame] = {}
    for path in sorted(SQL_ANALYSIS_DIR.glob("*.sql")):
        query = path.read_text(encoding="utf-8").strip().rstrip(";")
        try:
            results[path.stem] = context.execute(query).collect()
        except pl.exceptions.PolarsError as error:
            raise RuntimeError(
                f"Polars SQL could not execute {path.name}: {error}"
            ) from error
    return results
