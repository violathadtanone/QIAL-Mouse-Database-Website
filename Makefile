ENV_FILE := $(if $(wildcard .env.local),.env.local,.env.example)
COMPOSE = docker compose --env-file $(ENV_FILE) -f compose.yaml
PYTHON ?= $(if $(VIRTUAL_ENV),$(VIRTUAL_ENV)/bin/python,$(if $(wildcard python/.venv/bin/python),python/.venv/bin/python,python3))
AIRFLOW_UID := $(shell id -u)
export AIRFLOW_UID
export AIRFLOW_DB_PASSWORD AIRFLOW_ADMIN_PASSWORD AIRFLOW_FERNET_KEY AIRFLOW_SECRET_KEY

.DEFAULT_GOAL := help
.PHONY: help build up down status logs test test-python test-frontend test-browser \
  require-local-config security-check security-check-staged clean-checkout-smoke \
  airflow-up airflow-down

help:
	@printf '%s\n' \
	  'make build        Build the frontend and backend images' \
	  'make up           Start the local website in detached mode' \
	  'make down         Stop the website without deleting volumes' \
	  'make status       Show Compose service health' \
	  'make logs         Follow frontend and backend logs' \
	  'make test         Run frontend, backend, pipeline, and validation tests' \
	  'make security-check        Validate repository and working-tree safety' \
	  'make security-check-staged Validate the actual Git index before committing' \
	  'make clean-checkout-smoke Build and smoke-test Docker with synthetic settings' \
	  'make test-browser Run browser integration and accessibility tests' \
	  'make airflow-up   Start the optional Airflow profile (requires local caches)' \
	  'make airflow-down Stop Airflow without deleting its metadata volume'

require-local-config:
	@test -s .env.local || { echo 'Missing .env.local; copy .env.example and configure existing local providers first.'; exit 1; }
	$(PYTHON) -m validation.compose_config --env-file .env.local

build: require-local-config
	$(COMPOSE) build frontend backend

up: build
	$(COMPOSE) up --detach frontend backend

down:
	$(COMPOSE) down

status:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs --follow --tail=100 frontend backend

test-frontend:
	npm --prefix frontend test -- --maxWorkers=1

test-python:
	$(PYTHON) -m pytest backend/tests python/tests validation

test: test-frontend test-python

test-browser:
	QIAL_PREVIEW_URL="$${QIAL_PREVIEW_URL:-http://127.0.0.1:8080}" npm --prefix frontend run test:browser -- --workers=1

security-check:
	$(PYTHON) -m validation.repository_safety --working-tree
	$(PYTHON) -m validation.compose_config --env-file .env.example --allow-placeholders

security-check-staged:
	$(PYTHON) -m validation.repository_safety --staged
	$(PYTHON) -m validation.compose_config --env-file .env.example --allow-placeholders

clean-checkout-smoke:
	bash validation/clean_checkout_smoke.sh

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
