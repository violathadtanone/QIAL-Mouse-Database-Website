ENV_FILE := $(if $(wildcard .env.local),.env.local,.env.example)
COMPOSE = docker compose --env-file $(ENV_FILE) -f compose.yaml
PYTHON ?= python3
AIRFLOW_UID := $(shell id -u)
export AIRFLOW_UID
export AIRFLOW_DB_PASSWORD AIRFLOW_ADMIN_PASSWORD AIRFLOW_FERNET_KEY AIRFLOW_SECRET_KEY

.DEFAULT_GOAL := help
.PHONY: help build up down status logs test airflow-up airflow-down

help:
	@printf '%s\n' \
	  'make build        Build the frontend and backend images' \
	  'make up           Start the local website in detached mode' \
	  'make down         Stop the website without deleting volumes' \
	  'make status       Show Compose service health' \
	  'make logs         Follow frontend and backend logs' \
	  'make test         Run frontend, backend, and pipeline tests' \
	  'make airflow-up   Start the optional Airflow profile (requires local caches)' \
	  'make airflow-down Stop Airflow without deleting its metadata volume'

build:
	$(COMPOSE) build frontend backend

up:
	$(COMPOSE) up --build --detach frontend

down:
	$(COMPOSE) down

status:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs --follow --tail=100 frontend backend

test:
	npm --prefix frontend test
	$(PYTHON) -m pytest backend/tests python/tests

airflow-up:
	@for variable in AIRFLOW_DB_PASSWORD AIRFLOW_ADMIN_PASSWORD AIRFLOW_FERNET_KEY AIRFLOW_SECRET_KEY; do \
	  if ! grep -Eq "^$$variable=.{20,}$$" "$(ENV_FILE)" && \
	     [ "$$(printenv "$$variable" 2>/dev/null | wc -c)" -lt 21 ]; then \
	    echo "$$variable must be set to a value of at least 20 characters in $(ENV_FILE)."; \
	    exit 1; \
	  fi; \
	done
	@for path in python/data/raw python/data/processed python/data/imaging; do \
	  if [ ! -d "$$path" ]; then \
	    echo "Missing local Airflow cache directory: $$path"; \
	    exit 1; \
	  fi; \
	done
	@for path in \
	  python/data/raw/extraction_manifest.json \
	  python/data/raw/animal.parquet \
	  python/data/raw/animalstudiesjoin.parquet \
	  python/data/raw/studies.parquet \
	  python/data/raw/image.parquet \
	  python/data/raw/mwm.parquet \
	  python/data/raw/nor.parquet \
	  python/data/raw/fc.parquet \
	  python/data/raw/metadata.parquet \
	  python/data/raw/gene.parquet \
	  python/data/raw/deg.parquet \
	  python/data/raw/metadata_chunks.parquet \
	  python/data/raw/fc_component.parquet \
	  python/data/raw/nor_objects.parquet \
	  python/data/imaging/metadata_manifest.json \
	  python/data/imaging/prototype_cloud_metadata.parquet \
	  python/data/imaging/voxel_analysis_manifest.json \
	  python/data/imaging/voxel_analysis.parquet; do \
	  if [ ! -f "$$path" ]; then \
	    echo "Missing cached Airflow prerequisite: $$path"; \
	    exit 1; \
	  fi; \
	done
	$(COMPOSE) --profile airflow up --build --detach airflow-webserver airflow-scheduler

airflow-down:
	$(COMPOSE) --profile airflow stop airflow-webserver airflow-scheduler airflow-init airflow-db
