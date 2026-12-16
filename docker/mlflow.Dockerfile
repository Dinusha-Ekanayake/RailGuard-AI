# MLflow tracking server for RailGuard AI experiments (local use).
FROM python:3.12-slim
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 MLFLOW_DISABLE_TELEMETRY=true
RUN pip install "mlflow==3.18.1" && useradd --create-home --uid 10001 mlflow \
    && mkdir /mlflow && chown mlflow /mlflow
USER mlflow
EXPOSE 5000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=6 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2)"
CMD ["mlflow", "server", "--host=0.0.0.0", "--port=5000", \
     "--backend-store-uri=sqlite:////mlflow/mlflow.db", \
     "--artifacts-destination=/mlflow/artifacts", "--serve-artifacts", \
     "--allowed-hosts=localhost,localhost:*,127.0.0.1,127.0.0.1:*,mlflow,mlflow:*"]
