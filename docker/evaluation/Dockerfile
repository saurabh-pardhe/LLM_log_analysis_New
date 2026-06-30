# Dockerfile for RAGAS evaluation container with monitoring

FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy and install evaluation requirements
COPY src/evaluation/requirements.txt /app/evaluation_requirements.txt
RUN pip install --no-cache-dir -r /app/evaluation_requirements.txt

# Copy source code
COPY src/ /app/src/

# Install the custom langchain client package
RUN pip install --no-cache-dir -e /app/src/langchain_client

# Set Python path
ENV PYTHONPATH=/app/src:/app

WORKDIR /app/src/evaluation

# Default command
CMD ["python", "scheduled_evaluation.py"]

