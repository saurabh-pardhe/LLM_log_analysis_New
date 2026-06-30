FROM python:3.11-slim

WORKDIR /app

COPY src /app/src

RUN pip install --no-cache-dir /app/src/data_preprocessing

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

CMD ["python", "-m", "preprocessing.main", "--help"]

