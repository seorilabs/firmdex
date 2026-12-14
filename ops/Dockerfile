FROM python:3.14-slim-trixie@sha256:43563e7576dd8e2cf3dc78d604c1cc09b0c3d7e1c0d344ec64ded97e8dd9a338
RUN apt-get update && apt-get install -y --no-install-recommends age && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY scripts/ scripts/
COPY src/reports.json src/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
USER 10001:10001
ENTRYPOINT ["python","scripts/operations.py"]
