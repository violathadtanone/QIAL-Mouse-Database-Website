import argparse
import json

from .cloud_metadata import extract_cloud_metadata
from .config import load_settings
from .extract import extract_tables
from .inspect_imaging import inspect_imaging_subset
from .transform import transform_extracted


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qial-pipeline",
        description="Extract bounded public QIAL-DB data and generate reproducible analytical outputs.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    extract = commands.add_parser("extract", help="Paginate source tables and bounded GCS metadata.")
    extract.add_argument("--max-rows", type=int, default=100_000)
    extract.add_argument("--page-size", type=int, default=500)
    extract.add_argument("--resume", action="store_true", help="Reuse complete local Parquet tables after an interrupted extraction.")
    commands.add_parser("transform", help="Build analysis Parquet and website JSON outputs.")
    imaging = commands.add_parser("inspect-imaging", help="Inspect at most three original NIfTI files.")
    imaging.add_argument("--max-files", type=int, default=3)
    run = commands.add_parser("run", help="Run extraction, NIfTI inspection and transformations.")
    run.add_argument("--max-rows", type=int, default=100_000)
    run.add_argument("--page-size", type=int, default=500)
    run.add_argument("--max-nifti-files", type=int, default=3)
    run.add_argument("--resume", action="store_true")
    graph = commands.add_parser(
        "graph-ingest",
        help="Idempotently ingest validated local Parquet outputs into Neo4j.",
    )
    graph.add_argument("--batch-size", type=int, default=500)
    return parser


def main() -> None:
    args = _parser().parse_args()
    if args.command == "graph-ingest":
        from .graph_ingest import ingest_graph, load_graph_connection

        result = ingest_graph(
            load_graph_connection(),
            batch_size=args.batch_size,
        )
        print(json.dumps(result, indent=2))
        return
    settings = load_settings()
    if args.command == "extract":
        extract_tables(
            settings,
            max_rows=args.max_rows,
            page_size=args.page_size,
            resume=args.resume,
        )
        extract_cloud_metadata(settings)
    elif args.command == "transform":
        result = transform_extracted(settings)
        print(json.dumps({"generated_at": result["generated_at"], "processed_datasets": result["processed_datasets"]}, indent=2))
    elif args.command == "inspect-imaging":
        result = inspect_imaging_subset(settings, max_files=args.max_files)
        print(json.dumps({"files_inspected_or_skipped": result["files_inspected_or_skipped"], "results": result["results"]}, indent=2))
    elif args.command == "run":
        extract_tables(
            settings,
            max_rows=args.max_rows,
            page_size=args.page_size,
            resume=args.resume,
        )
        extract_cloud_metadata(settings)
        imaging = inspect_imaging_subset(settings, max_files=args.max_nifti_files)
        result = transform_extracted(settings)
        print(
            json.dumps(
                {
                    "generated_at": result["generated_at"],
                    "source_row_counts": result["source_row_counts"],
                    "processed_datasets": result["processed_datasets"],
                    "nifti_files_inspected_or_skipped": imaging["files_inspected_or_skipped"],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
