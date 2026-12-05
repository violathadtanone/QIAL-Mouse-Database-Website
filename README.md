![Node.js](https://img.shields.io/badge/Node.js-22%2B-43853D?logo=node.js&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-087EA4?logo=react&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-336791?logo=postgresql&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow-2.10.5-017CEE?logo=apacheairflow&logoColor=white)

![Docker](https://img.shields.io/badge/Docker-Enabled-2496ED?logo=docker&logoColor=white)
[![CI](https://github.com/violathadtanone/QIAL-Mouse-Database-Website/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/violathadtanone/QIAL-Mouse-Database-Website/actions/workflows/ci.yml)
[![GitHub Pages](https://github.com/violathadtanone/QIAL-Mouse-Database-Website/actions/workflows/deploy-github-pages.yml/badge.svg)](https://violathadtanone.github.io/QIAL-Mouse-Database-Website/)
[![Cloud Run](https://github.com/violathadtanone/QIAL-Mouse-Database-Website/actions/workflows/deploy-cloud-run.yml/badge.svg)](https://github.com/violathadtanone/QIAL-Mouse-Database-Website/actions/workflows/deploy-cloud-run.yml)

# Quantitative Imaging and Analysis  Reimagined: Modernizing Biomedical Imaging Platform

## Project Overview

The Quantitative Imaging and Analysis Lab (QIAL) at Duke University developed a biomedical imaging platform to share MRI scans and associated scientific data from genetically modified mouse studies for research and educational purposes.

Following reported issues with its previous hosting infrastructure, the original website became unavailable, creating an opportunity to restore research data access and modernize the platform.

QIAL-DB Reimagined is a proof of concept developed as an individual academic project for IDS 706: Data Engineering at Duke University's Master in Interdisciplinary Data Science (MIDS) program.

The project focuses on:

- Recovering existing biomedical research data and developing reproducible data engineering pipelines.
- Modernizing the research website with interactive imaging visualization and AI-assisted research discovery.
- Establishing a reliable and maintainable platform through orchestration, containerization, CI/CD, and automated testing.
- Incorporating researcher feedback to guide future development.

**[Explore the QIAL-DB Research Website](https://violathadtanone.github.io/QIAL-Mouse-Database-Website/)**

## Project Structure
```
QIAL-Mouse-Database-Website/
├── .github/
│   └── workflows/                   # Automated testing, CI/CD, and deployment
├── airflow/                         # Data pipeline orchestration
│   ├── dags/                        # Airflow workflows and task dependencies
│   ├── Dockerfile                   # Airflow container configuration
│   └── requirements.txt             # Airflow dependencies
├── backend/                         # Backend API and AI Research Assistant
│   ├── app/                         # FastAPI, Neo4j, and RAG retrieval services
│   ├── tests/                       # Backend and API tests
│   └── Dockerfile                   # Backend container configuration
├── docs/                            # Supporting project documentation
│   └── deployment-security-runbook.md
├── frontend/                        # Modernized QIAL research website
│   ├── public/                      # Static assets and published analytical outputs
│   ├── src/                         # React/TypeScript application and visualization
│   ├── tests/                       # Playwright browser and integration tests
│   ├── Dockerfile                   # Frontend container configuration
│   ├── package.json                 # Frontend dependencies and commands
│   └── package-lock.json            # Reproducible dependency installation
├── images/                          # Architecture diagrams and project screenshots
├── python/                          # Research data engineering and analysis
│   ├── qial_pipeline/               # Ingestion, transformation, validation, and graph ingestion
│   ├── tests/                       # Data pipeline and analytical tests
│   ├── notebooks/                   # Exploratory analysis and PCA
│   └── pyproject.toml               # Python package and dependency configuration
├── sql/                             # Reusable research data queries
├── validation/                      # Repository security and system integration checks
├── .dockerignore                    # Docker build exclusions
├── .env.example                     # Environment configuration template
├── .gitignore                       # Git exclusions and local file protection
├── compose.yaml                     # Multi-container application orchestration
├── Makefile                         # Standardized setup, execution, and testing commands
├── README.md                        # Project overview and setup instructions
└── requirements.txt                 # Python dependency installation
```
<br><br>

## Research Data and Sources

The project integrates two primary data sources:

- **PostgreSQL / Supabase:** Historical research records recovered from the original QIAL-DB database.
- **Google Cloud Storage (GCS):** Biomedical imaging files in NIfTI format and preprocessed imaging and segmentation data.

The recovered database contains 15 research tables covering multiple types of scientific data.

| Research Data | Records |
|---|---:|
| Animal characteristics | 1,307 |
| Study memberships | 2,391 |
| Biomedical imaging and segmentation | 1,167 |
| Morris Water Maze (MWM) | 12,007 |
| Novel Object Recognition (NOR) | 3,426 |
| Fear Conditioning (FC) | 1,210 |
| Regional anatomical measurements | 36,852 |
| Differential gene expression | 22,948 |

For this proof of concept, 46 imaging records were selected for interactive visualization through Neuroglancer. Original imaging files remain hosted on Google Cloud Storage to avoid unnecessary migration and duplication.

![Simplified QIAL Database ERD](images/QIAL-DB%20Entity%20Relationship%20Diagram.png)
<br><br>


## System Architecture

The platform adopts a modular architecture integrating existing research data, automated data processing, analytical outputs, intelligent retrieval, and the modernized research website.

![QIAL-DB System Architecture](images/QIAL-DB%20Research%20Architecture%20Pipeline.png)

The architecture consists of four key layers:

- **Data Sources:** Supabase and Google Cloud Storage.
- **Data Engineering:** Python, SQL, Polars, NiBabel, and Apache Airflow.
- **Data Products and Intelligent Retrieval:** Parquet, JSON, Neo4j, FastAPI, and OpenAI.
- **Research Platform:** React, Neuroglancer, analytical dashboards, and AI-assisted research discovery.

The frontend is hosted on GitHub Pages, while the containerized FastAPI backend is hosted on Google Cloud Run.

Docker and GitHub Actions support reproducible development, automated testing, and continuous deployment. Artifact Registry stores backend container images, Secret Manager protects provider credentials, and Workload Identity Federation enables secure deployment authentication.

The research website accesses Supabase and GCS directly, while FastAPI supports AI-assisted retrieval from the relational database, knowledge graph, and analytical outputs.


## Technology Stack

| Component | Technology |
|---|---|
| Database and cloud storage | PostgreSQL, Supabase, Google Cloud Storage |
| Data engineering | Python, SQL, Polars, Parquet, JSON |
| Imaging and analytical processing | NiBabel, Scikit-learn, Jupyter Notebook |
| Data orchestration | Apache Airflow |
| Knowledge graph and AI | Neo4j, FastAPI, OpenAI |
| Research website | React, TypeScript, Vite, Neuroglancer |
| Containerization | Docker, Docker Compose |
| Testing | Vitest, Pytest, Playwright |
| CI/CD and hosting | GitHub Actions, GitHub Pages, Google Cloud Run |
| Cloud infrastructure and security | Artifact Registry, Secret Manager, Workload Identity Federation |


## Key Features

- **Research Database:** Browse animal characteristics, study memberships, behavioral assessments, anatomical measurements, and associated imaging records.
- **Interactive MRI Visualization:** Explore selected MRI scans and segmentation data through Neuroglancer.
- **Data Visualization:** Access analytical dashboards, Graph Maker, and a SQL Query Workbench.
- **Exploratory Analysis:** Examine regional anatomical variation through Principal Component Analysis (PCA).
- **AI Research Assistant:** Discover relevant research records through natural language queries using retrieval-augmented generation (RAG), supported by Supabase, Neo4j, and OpenAI.

![Modernized QIAL Website](images/website_interface.png)

![Neuroglancer](images/neuroglancer.png)

![AI](images/AI_assistant.png)

The website is hosted on GitHub Pages, with a FastAPI backend hosted on Google Cloud Run. The AI Research Assistant is designed for public access without login, with responses restricted to QIAL research data and related scientific topics.

## Data Engineering and Orchestration

A Python-based pipeline extracts research records from Supabase and imaging metadata from Google Cloud Storage. SQL and Polars support data transformation, validation, and analytical processing.

Apache Airflow coordinates seven sequential tasks:

1. Extract or reuse research data snapshots.
2. Validate source data and schemas.
3. Retrieve or reuse cloud imaging metadata.
4. Inspect or reuse bounded NIfTI imaging data.
5. Execute Polars transformations and analysis.
6. Validate generated datasets.
7. Publish validated analytical outputs.

![Successful Apache Airflow Pipeline Execution](images/qial-research-pipeline-run-grid.png)

![Apache Airflow Artifact Publication Logs](images/qial-research-pipeline-publish-log.png)

### Implementation Results

| Component | Result |
|---|---:|
| Recovered database tables | 15 |
| Tables included in extraction | 13 |
| Reusable SQL queries | 13 |
| Processed Parquet datasets | 32 |
| Selected imaging records | 46 |
| Original NIfTI files inspected | 3 |
| Neo4j nodes | 2,837 |
| Neo4j relationships | 49,221 |
| Mice included in PCA | 111 |
| Anatomical features included in PCA | 331 |
| Variance explained by PC1 and PC2 | 52.91% |

All seven Airflow tasks successfully completed on December 3, 2026, using existing research data and imaging caches.

Data-quality validation identified 193 unmatched animal-study membership records and no duplicates across 12 reviewed candidate-key checks. These findings are documented without altering the original research records.

![PCA](images/PCA_graph.png)
<br><br>

## Setup and Execution

### Prerequisites

- Git, Docker, and Docker Compose
- Python 3.10+ (Python 3.12 for Airflow)
- Node.js 22.12+ and npm
- Approved Supabase, Neo4j, and OpenAI configuration

### Clone and Configure

```bash
git clone https://github.com/violathadtanone/QIAL-Mouse-Database-Website.git
cd QIAL-Mouse-Database-Website

cp .env.example .env.local
chmod 600 .env.local
```

Populate `.env.local` with the required configuration for Supabase, Neo4j, and OpenAI using the supplied environment template. Airflow configuration is optional.

Private credentials must remain server-side and must not be committed to GitHub.

### Install Dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci --prefix frontend
```

### Run the Application with Docker

```bash
make build
make up
```

Access the research website at http://127.0.0.1:8080.

To stop the application:

```bash
make down
```

### Run the Data Engineering Pipeline

Transform existing local research data:

```bash
qial-pipeline transform
```

Extract and process a new bounded research data snapshot:

```bash
qial-pipeline run
```

A fresh extraction requires approved provider configuration and may retrieve research records and selected NIfTI files. Raw and processed research caches are excluded from Git, while validated website artifacts are included.

### Run Apache Airflow

Airflow is optional and is not required to start the website. The verified local environment uses Python 3.12 and Apache Airflow 2.10.5.

**Install and configure Airflow:**

```bash
python3.12 -m venv airflow/.venv
source airflow/.venv/bin/activate

cd airflow
python -m pip install -r requirements.txt
cd ..

export AIRFLOW_HOME="$PWD/airflow/.airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/airflow/dags"
```

**Initialize a fresh installation only:**

```bash
airflow db migrate

airflow users create \
  --username local-admin \
  --firstname Local \
  --lastname Admin \
  --role Admin \
  --email local-admin@example.invalid \
  --use-random-password
```

Preserve the metadata database and existing accounts when reusing an existing installation.

**Prepare the research caches:**

| Directory | Contents |
|---|---|
| `python/data/raw/` | Extracted Parquet datasets and extraction manifest |
| `python/data/imaging/` | Imaging metadata, voxel analysis, and associated manifests |
| `python/data/processed/` | Generated analytical outputs |

Restore validated caches from an approved backup or prepare them through an authorized pipeline execution. Do not create empty placeholder datasets.

**Start Airflow:**

```bash
airflow webserver --hostname 127.0.0.1 --port 8081
```

In a separate terminal, activate the Airflow environment and configure the same `AIRFLOW_HOME` and DAG directory before starting the scheduler:

```bash
airflow scheduler
```

For existing installations, check for unfinished runs before starting the scheduler to avoid unintended execution.

**Execute the pipeline manually:**

```bash
airflow dags trigger qial_research_pipeline
```

Access the Airflow interface at http://127.0.0.1:8081 to review DAG execution, task states, durations, and publication logs.

The DAG defaults to reusing validated caches and has no automatic schedule.

An optional Docker-based Airflow environment is also provided:

```bash
make airflow-up
make airflow-down
```

Successful pipeline execution was demonstrated using the local Python-based Airflow environment. The optional Docker-based Airflow webserver requires further operational validation.



## Testing and CI/CD

Docker and GitHub Actions support reproducible development, automated testing, system verification, and continuous deployment.

| Testing Framework | Purpose |
|---|---|
| Vitest | Frontend component testing |
| Pytest | Backend, data pipeline, and validation testing |
| Playwright | Browser-based integration testing |
| Docker smoke tests | Application startup, connectivity, and system verification |
| Repository validation | Security and runtime configuration checks |

### Run Tests

Run automated tests and repository security validation:

```bash
make test
make security-check
```

Install Chromium and execute browser tests with the local application running:

```bash
npm --prefix frontend exec -- playwright install chromium
make test-browser
```

Run isolated Docker system verification:

```bash
make clean-checkout-smoke
```

System integration tests use synthetic configuration and isolated containers without overwriting the existing `.env.local` file.

### Continuous Integration and Deployment

GitHub Actions automates testing, production builds, security validation, and deployment following successful CI execution on the `main` branch.

- **GitHub Pages:** Hosts the React-based research website.
- **Google Cloud Run:** Hosts the containerized FastAPI backend and AI Research Assistant.
- **Artifact Registry:** Stores backend Docker images.
- **Secret Manager:** Securely stores private provider credentials.
- **Workload Identity Federation:** Enables secure authentication between GitHub Actions and Google Cloud without permanent service account keys.

Backend deployment is triggered when relevant application code, dependencies, or deployment configurations change. Documentation-only changes do not trigger unnecessary backend deployments.

### Deployment Configuration

Configure GitHub Pages to use GitHub Actions as its deployment source.

The following GitHub repository variables are required for the hosted frontend and backend:

| Configuration | Repository Variables |
|---|---|
| Supabase | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` |
| Neo4j | `NEO4J_URI`, `NEO4J_DATABASE` |
| OpenAI | `OPENAI_MODEL` |
| Google Cloud | `GCP_PROJECT_ID`, `GCP_REGION`, `GCP_CLOUD_RUN_SERVICE`, `GCP_ARTIFACT_REPOSITORY` |
| Deployment authentication | `GCP_DEPLOYER_SERVICE_ACCOUNT`, `GCP_RUNTIME_SERVICE_ACCOUNT`, `GCP_WORKLOAD_IDENTITY_PROVIDER` |
| Frontend connectivity | `PAGES_ORIGIN`, `VITE_API_BASE_URL` |

Configure the following secrets in Google Secret Manager:

- `QIAL_OPENAI_API_KEY`
- `QIAL_NEO4J_USERNAME`
- `QIAL_NEO4J_PASSWORD`

The deployment environment requires an Artifact Registry repository, dedicated deployment and runtime service accounts, appropriate IAM permissions, and a configured Workload Identity Federation provider.

For the initial deployment, deploy the Cloud Run backend and configure `VITE_API_BASE_URL` with the deployed service URL followed by `/api`.

Subsequent deployments are automated through GitHub Actions. Manual deployment workflows remain available when required.

### Public Access and Security

The research website and AI Research Assistant are designed for public access without login. The Assistant incorporates backend research scope screening, bounded retrieval tools, request limits, restricted browser origins, and server-side credential management.

Cloud Run uses scale-to-zero configuration to reduce unnecessary resource consumption. Request limits are currently process-local rather than globally enforced.

Public deployment requires authorization to publish the associated research data and analytical artifacts.

Further setup and deployment details can be seen from [Deployment and Security Runbook](docs/deployment-security-runbook.md)

## Undercurrents of Data Engineering

The project demonstrates eight fundamental principles of data engineering.

| Principle | Implementation and Examples |
|---|---|
| **Scalability** | Paginated extraction, bounded imaging processing, batched graph ingestion, remote imaging access, and Cloud Run autoscaling support larger workloads. |
| **Modularity** | Extraction, transformation, analysis, orchestration, backend services, and frontend components are organized independently. |
| **Reusability** | Reusable Python modules, 13 SQL queries, Parquet datasets, Jupyter Notebook analysis, and standardized Makefile commands support repeatable processing. |
| **Observability** | Airflow execution histories, task logs, extraction manifests, data-quality summaries, API health checks, and GitHub Actions provide visibility into system execution. |
| **Data Governance** | Schema validation, data provenance, documented sampling, and separation of raw and processed datasets preserve research data integrity. Unmatched records are documented rather than silently removed. |
| **Reliability** | Automated component and system testing, Docker health checks, controlled artifact publication, and CI-gated deployment reduce processing and deployment failures. |
| **Efficiency** | Polars, compressed Parquet storage, cache reuse, selective imaging processing, precomputed outputs, and Cloud Run scale-to-zero minimize unnecessary resource consumption. |
| **Security** | Supabase read-only permissions, row-level security, Google Secret Manager, Workload Identity Federation, bounded AI retrieval, research scope restrictions, and automated repository checks reduce security risks. Neo4j read-only retrieval is enforced at the application level. |

<br><br>

## Current Limitations

The current implementation is a proof of concept rather than a production-ready replacement for the original QIAL-DB platform.

- Interactive imaging visualization focuses on 46 selected records.
- Analytical visualizations primarily utilize precomputed datasets.
- Airflow execution is manual, and the optional Docker-based webserver requires further validation.
- The public AI Research Assistant is restricted to QIAL-related research topics. Scope screening and request limits reduce misuse but do not provide a guaranteed global usage or spending cap.
- Neo4j AuraDB Free credentials retain database-level write privileges, with read-only retrieval enforced at the application level.
- Formal scalability benchmarking and production monitoring remain future considerations.

## Phase 2 Considerations

Following feedback from the professor, future development will focus on:

- **Expanded imaging support:** Modality-specific Neuroglancer configurations, including material decomposition, Single Energy CT (SECT), T1, perfusion, anatomical, and diffusion maps.
- **Interactive visualization:** On-the-fly graph generation and comparative analysis across mouse cohorts, including behavioral and volcano plots.
- **Data enhancement:** Integration of updated behavioral and transcriptomic datasets.
- **Data engineering:** Automated ingestion, calculation, transformation, and validation of newly supplied raw research data.
- **Integrated scientific analysis:** Exploration of relationships across imaging, anatomical measurements, behavioral outcomes, and differential gene expression.
<br><br>

## Acknowledgments

Special thanks to Professor Alexandra Badea and the Quantitative Imaging and Analysis Lab at Duke University for providing the research data, scientific context, and feedback that guided the development of the prototype.

Developed as an individual academic project for IDS 706: Data Engineering, Duke University.

## Deriverables

The final project report provides a comprehensive overview of the
research background, system architecture, data engineering implementation,
testing results, and Phase 2 considerations.

- [Final Project Report](INSERT_FILE_PATH)
