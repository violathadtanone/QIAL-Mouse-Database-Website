FROM apache/airflow:2.10.5-python3.12

ARG AIRFLOW_VERSION=2.10.5
ARG PYTHON_VERSION=3.12

COPY --chown=airflow:root python /opt/airflow/python
COPY --chown=airflow:root sql /opt/airflow/sql
COPY --chown=airflow:root frontend/public/data/analysis /opt/airflow/frontend/public/data/analysis
COPY --chown=airflow:root airflow/requirements.txt /opt/airflow/airflow/requirements.txt
COPY --chown=airflow:root airflow/dags /opt/airflow/airflow/dags

WORKDIR /opt/airflow/airflow
# Airflow pins Neo4j 5, while the pipeline requires Neo4j 6.
RUN python -c 'import sys; from pathlib import Path; from urllib.request import urlopen; url = "https://raw.githubusercontent.com/apache/airflow/constraints-" + sys.argv[1] + "/constraints-" + sys.argv[2] + ".txt"; lines = urlopen(url, timeout=30).read().decode().splitlines(); pins = [line for line in lines if line.lower().startswith("neo4j==")]; assert len(pins) == 1, f"Expected one Airflow Neo4j constraint, found {len(pins)}"; Path("/tmp/airflow-constraints.txt").write_text("\n".join(line for line in lines if not line.lower().startswith("neo4j==")) + "\n")' "$AIRFLOW_VERSION" "$PYTHON_VERSION" \
    && PIP_CONSTRAINT=/tmp/airflow-constraints.txt pip install --no-cache-dir -r requirements.txt \
    && rm /tmp/airflow-constraints.txt
