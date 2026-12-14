# Jupyter + PySpark (Spark 3.5.x) for Iceberg learning.
# Iceberg and S3A client libraries are loaded via spark.jars.packages in spark-defaults.conf.
FROM jupyter/pyspark-notebook:python-3.11

# PySpark ships as zip archives under SPARK_HOME; expose them to Python & Jupyter kernels.
# (spark-submit sets this via spark-env.sh, but `python` / ipykernel do not.)
ARG SPARK_HOME=/usr/local/spark
ENV SPARK_HOME=${SPARK_HOME}
ENV PYTHONPATH=${SPARK_HOME}/python:${SPARK_HOME}/python/lib/py4j-0.10.9.7-src.zip

USER root

# Install curl for optional health checks / debugging in the container.
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY conf/spark-defaults.conf /usr/local/spark/conf/spark-defaults.conf
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

USER ${NB_UID}
WORKDIR /home/jovyan/work

# Default command from base image starts Jupyter on port 8888.
# Token URL is printed to the container logs on startup.
