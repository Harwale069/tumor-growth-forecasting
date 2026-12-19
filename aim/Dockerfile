FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp PYTHONPATH=/opt/mlflow-compat
RUN pip install --no-cache-dir "aim==3.29.1" "mlflow==3.18.2"
COPY aim/sitecustomize.py /opt/mlflow-compat/sitecustomize.py
COPY aim/import_mlflow.py /app/aim/import_mlflow.py
WORKDIR /aimdata
EXPOSE 43800
USER 1000:1000
ENTRYPOINT ["aim"]
CMD ["up", "--host", "0.0.0.0", "--port", "43800", "--repo", "/aimdata"]
