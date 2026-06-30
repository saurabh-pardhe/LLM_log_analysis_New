FROM python:3.11-slim

WORKDIR /app

COPY src /app/src
COPY src/data_preprocessing/requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir -r /app/requirements.txt

ENV PYTHONPATH=/app/src

CMD ["python", "-m", "src.data_preprocessing.preprocessing.main", "--help"]

