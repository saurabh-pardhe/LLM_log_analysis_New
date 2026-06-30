FROM python:3.11-slim

WORKDIR /app

COPY src /app/src

RUN pip install --no-cache-dir /app/src/otel_log_sink

ENV PYTHONPATH=/app/src

EXPOSE 4319

CMD ["uvicorn", "otel_log_sink.app:app", "--host", "0.0.0.0", "--port", "4319"]

