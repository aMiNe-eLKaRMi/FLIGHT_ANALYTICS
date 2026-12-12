ARG PYTHON_IMAGE=python:3.11.17-slim-bookworm
FROM ${PYTHON_IMAGE} AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 FLIGHT_DATA=/data
WORKDIR /app
COPY docker/api-requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && groupadd --gid 10001 flight && useradd --uid 10001 --gid 10001 -m flight
FROM runtime AS api
COPY flight ./flight
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "flight.api:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "15"]

FROM runtime AS spark
COPY docker/spark-requirements.txt /tmp/spark-requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r /tmp/spark-requirements.txt
ENV FLIGHT_GRAPHX_JAR=/opt/flight/graphx/flight-graphx.jar
COPY flight ./flight
COPY graphx ./graphx
COPY scripts ./scripts
COPY tests ./tests
RUN mkdir -p /opt/flight/graphx && python -m flight.graphx compile --output "$FLIGHT_GRAPHX_JAR"
USER 10001:10001
CMD ["python", "-m", "flight.batch"]
