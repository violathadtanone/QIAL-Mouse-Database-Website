[![CI](https://github.com/violathadtanone/QIAL-Mouse-Database-Website/actions/workflows/ci.yml/badge.svg)](https://github.com/violathadtanone/QIAL-Mouse-Database-Website/actions/workflows/ci.yml)

# QIAL-DB Reimagined

## 1. Project Overview

QIAL-DB Reimagined is an individual academic data-engineering project that modernizes a research database developed by Duke University's Quantitative Imaging and Analysis Lab (QIAL). The platform addresses the challenge of making small-animal research data—relational animal and study records, behavioral and anatomical measurements, and large imaging files—accessible through reproducible processing and a research-focused interface.

The project combines a bounded, repeatable data pipeline with a database explorer, imaging tools, analysis views, and a constrained research assistant. It is a proof of concept for academic research and education, not a replacement for the QIAL laboratory website or a clinical/diagnostic system.

## 2. Data Sources and Key Components

- **Recovered research records:** Historical PostgreSQL data is available through Supabase. The reviewed snapshot contains 13 queried tables, including 1,307 Animal rows, 1,167 Image rows, and 36,852 Metadata rows. Metadata Chunks is a deterministic sample. An owner-reviewed live catalog audit confirmed SELECT-only API roles and RLS on all 15 research tables.
- **Imaging:** Google Cloud Storage (GCS) holds original NIfTI files and precomputed imaging/segmentation data. The curated prototype covers 46 imaging sources; the analytical pipeline inspected at most three original NIfTI files.
- **Data engineering:** Python extraction and validation, Polars transformations, 13 snapshot-based SQL analyses, NiBabel inspection, and exploratory PCA produce Parquet datasets and compact website artifacts.
- **Orchestration and graph:** A manually triggered, cache-aware Apache Airflow DAG coordinates validation, transformation, and publication. Idempotent graph ingestion builds a Neo4j graph (2,837 nodes; 49,221 relationships); AuraDB Free credentials remain database-write-capable, so bounded read-only behavior is enforced by the application.
- **Research application:** The React/Vite website reads reviewed relational data directly from Supabase, accesses imaging from GCS, displays precomputed analysis, and provides Neuroglancer, CSV/NIfTI access, and a bounded FastAPI AI Research Assistant.

## 3. System Architecture and Technology Stack

```mermaid
flowchart LR
  PG["Historical PostgreSQL backup"] -. restored in earlier work .-> S["Supabase relational store"]
  S -->|direct public reads| UI["React/Vite research website"]
  S -->|repeatable extraction| X["Supabase extraction"]
  G["Google Cloud Storage<br/>NIfTI and precomputed volumes"] --> M["GCS metadata snapshot"]
  G -->|at most three files| I["Bounded NIfTI inspection"]
  X --> R["Raw relational source snapshots"]
  M --> R
  I --> R
  R --> V["Validation and transformation"]
  V --> D["Processed Parquet datasets"]
  V --> J["Compact website JSON artifacts"]
  D --> P["Validated artifact publication"]
  J --> P
  P -->|published outputs| UI
  G -->|remote viewing and downloads| UI
  D --> GI["Separate graph-ingestion execution"]
  M --> GI
  GI --> N["Neo4j"]
  A["Manual Apache Airflow DAG<br/>(orchestration/control)"] -.-> X
  A -.-> M
  A -.-> I
  A -.-> V
  A -.-> P
  UI -->|assistant requests only| API["FastAPI bounded retrieval API"]
  API --> S
  API --> N
  API --> J
  API --> L["OpenAI API"]
```

The frontend's Supabase and GCS connections are direct; the FastAPI backend serves the Assistant and retrieves only through allowlisted, bounded tools and approved artifacts. The Airflow DAG is manual and can reuse local caches. Docker Compose supports local development. GitHub Pages now supports a frontend-only artifact deployment; no deployment of the latest implementation is yet verified. Hosted Assistant deployment remains separately gated.

| Technology | Purpose |
|---|---|
| Supabase/PostgreSQL and Google Cloud Storage | Relational records and remote imaging objects |
| Python, Polars, SQL, NiBabel, scikit-learn | Extraction, transformation, validation, imaging inspection, and exploratory PCA |
| Apache Airflow | Manual orchestration of the cache-aware pipeline |
| Neo4j | Derived graph representation for bounded animal and study discovery |
| React, TypeScript, Vite, Neuroglancer | Research browsing and interactive imaging |
| FastAPI and OpenAI | Bounded retrieval-based research assistant |
| Docker Compose and GitHub Actions | Reproducible local services and automated checks |

## 4. Setup and Execution

### Prerequisites

- Docker with the Compose plugin.
- Python 3.10 or later (CI uses Python 3.12).
- Node.js 22.12 or later and npm.
- Approved Supabase, Neo4j, and OpenAI configuration for the full local application. Never put private credentials in frontend build variables or commit them.

### Install and start locally

```sh
git clone https://github.com/violathadtanone/QIAL-Mouse-Database-Website.git
cd QIAL-Mouse-Database-Website
cp .env.example .env.local

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci --prefix frontend

# Configure the existing provider settings in the ignored .env.local file.
make up
```

Make targets use the active Python virtual environment; otherwise they prefer `python/.venv` when present, then `python3`. Open <http://127.0.0.1:8080>. `make up` builds and starts the frontend and backend containers; the backend is internal to the Compose network. Stop the services with `make down`. Persistent volumes are retained.

### Tests and repository checks

```sh
make test
make security-check
make clean-checkout-smoke
```

`make test` runs frontend and Python tests. Browser checks use Playwright Chromium; install it once with `cd frontend && npx playwright install chromium`. The regular browser suite expects the local site to be running:

```sh
make test-browser
```

`make clean-checkout-smoke` builds and tests the Docker services using a private temporary environment file, an isolated Compose project, and an available loopback port. It never reads, overwrites, or removes `.env.local`; it also runs the frontend-only Pages asset and Assistant checks. It requires the frontend npm dependencies and the same Playwright Chromium installation.

### Pipeline and optional Airflow

After installing the Python requirements and configuring `.env.local`, `qial-pipeline transform` transforms existing local caches only. `qial-pipeline run` accesses Supabase and GCS, extracts a bounded snapshot, and may download up to three NIfTI files (each capped at 100 MiB). The CLI reads `.env.local` from the repository root itself; it does not require the file to be sourced or the command to run from a particular working directory. Review network and data-refresh effects before running `qial-pipeline run`.

Airflow is optional and is not started by `make up`. Before `make airflow-up`, set `AIRFLOW_DB_PASSWORD`, `AIRFLOW_ADMIN_PASSWORD`, `AIRFLOW_FERNET_KEY`, and `AIRFLOW_SECRET_KEY` to values of at least 20 characters in `.env.local` or the environment. The Make target requires `python/data/raw/`, `python/data/processed/`, and `python/data/imaging/`; the raw cache must contain `extraction_manifest.json` and Parquet files for Animal, AnimalStudiesJoin, Studies, Image, MWM, NOR, FC, Metadata, Gene, DEG, Metadata Chunks, FC Component, and NOR Objects. The imaging cache must contain `metadata_manifest.json`, `prototype_cloud_metadata.parquet`, `voxel_analysis_manifest.json`, and `voxel_analysis.parquet`. Optional user/port settings default to `airflow`/`qialadmin` and port `8081`. The DAG is manual, not a scheduled refresh. Its local UI is available at <http://127.0.0.1:8081>; `make airflow-down` stops the services without deleting the metadata volume.

For deployment and security gates, see the [deployment and security runbook](docs/deployment-security-runbook.md).

## 5. Undercurrents of Data Engineering

1. **Scalability:** Pagination, row and imaging bounds, chunk sampling, and batched graph ingestion make resource limits explicit. Large-scale throughput and concurrent-user capacity have not been benchmarked.
2. **Modularity:** Extraction, schemas, transformation, SQL, imaging inspection, graph ingestion, orchestration, API, and UI are separate components.
3. **Reusability:** Versioned Parquet/JSON outputs, standalone SQL files, a CLI, Docker Compose, and an idempotent graph import support reuse. Snapshot outputs are not automatically refreshed in production.
4. **Observability:** Manifests, row counts, hashes, task logs, API health checks, and CI results expose key processing and service status. There is no configured production metrics/alerting system.
5. **Data governance:** Reviewed source columns, explicit sampling, provenance, source semantics, and data-quality checks are documented. Live audit confirmed RLS and SELECT-only privileges for current API roles; future table defaults and GraphQL exposure still require review. Supabase Security Advisor was unavailable.
6. **Reliability:** Pipeline validation, cache checks, bounded retries, staged publication with rollback, deterministic tests, and Docker smoke testing reduce failure risk. They do not constitute a production availability guarantee.
7. **Efficiency:** Cache reuse, deterministic sampling, Polars processing, bounded NIfTI access, and compact website artifacts reduce repeated work and data transfer. No formal performance benchmark is claimed.
8. **Security:** Supabase's existing research tables enforce read-only API access through verified grants and RLS. Secrets remain server-side, Assistant tools are allowlisted, and request caps are per process. Neo4j AuraDB Free credentials remain write-capable at the database layer; CORS and the Assistant access code do not replace Cloud Run IAM or verified provider spend controls.

**Accessibility note:** White text on the retained cyan call-to-action background measures 2.28:1 contrast, below the WCAG AA requirement for normal text.

## 6. Project Links and References

- **Repository:** [violathadtanone/QIAL-Mouse-Database-Website](https://github.com/violathadtanone/QIAL-Mouse-Database-Website)
- **Published demonstration:** [GitHub Pages preview](https://violathadtanone.github.io/QIAL-Mouse-Database-Website/). This is an earlier preview, not the latest `main` implementation; artifact-based publishing is configured but has not completed a replacement deployment. Frontend-only mode does not require the hosted Assistant.
- **Laboratory:** [Duke Quantitative Imaging and Analysis Lab](https://sites.duke.edu/qial/)
- **Scientific context:** Badea et al., *An Image Centric Database for Small Animal Models*, manuscript supplied to the project as `qialdb011426.docx`. Historical capabilities in the manuscript are not assumed to be available in the recovered snapshot.
- **Technical references:** [Polars](https://docs.pola.rs/), [Apache Airflow](https://airflow.apache.org/docs/), [NiBabel](https://nipy.org/nibabel/), [Neo4j](https://neo4j.com/docs/), [Neuroglancer](https://github.com/google/neuroglancer), and [Supabase](https://supabase.com/docs).

The project acknowledges Professor Alexandra Badea and the QIAL research community for the scientific context and supplied manuscript.
