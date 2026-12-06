FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV DATABASE_PATH=/tmp/ap_employee.db
ENV UPLOAD_DIR=/tmp/uploads

CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}
