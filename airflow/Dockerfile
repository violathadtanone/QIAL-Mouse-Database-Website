FROM apache/airflow:2.10.5-python3.12

ARG AIRFLOW_VERSION=2.10.5
ARG PYTHON_VERSION=3.12
ENV PIP_CONSTRAINT=https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt

COPY --chown=airflow:root python /opt/airflow/python
COPY --chown=airflow:root frontend/public/data/analysis /opt/airflow/frontend/public/data/analysis
COPY --chown=airflow:root airflow/requirements.txt /opt/airflow/airflow/requirements.txt
COPY --chown=airflow:root airflow/dags /opt/airflow/airflow/dags

WORKDIR /opt/airflow/airflow
RUN pip install --no-cache-dir -r requirements.txt
