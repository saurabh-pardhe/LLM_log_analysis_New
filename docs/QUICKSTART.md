# Quick Start Guide

This guide shows you how to run all components of the MLOps pipeline.

## Prerequisites

1. **Python 3.10+** installed
2. **Install dependencies**:
```bash
pip install -e .
```

Or install manually:
```bash
pip install requests ollama langchain-ollama opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp fastapi uvicorn pydantic httpx
```

## Downloading Datasets

Before streaming logs, you need to download the datasets from LogHub.

**Note:** The download script works on **Windows, macOS, and Linux** - it uses Python libraries instead of system commands.

### Download All Datasets

**Using the script (recommended):**
```bash
# Windows, macOS, Linux
python scripts/download_datasets.py
```

Or after installing the package:
```bash
download-datasets
```

### Download Specific Datasets

```bash
# Download only Apache and Linux logs
python scripts/download_datasets.py --datasets apache linux

# Download a single dataset
python scripts/download_datasets.py --datasets android
```

### Available Datasets

- `apache` - Apache web server logs (4.9 MB)
- `linux` - Linux system logs (2.2 MB)
- `zookeeper` - Zookeeper logs (9.9 MB)
- `android` - Android framework logs (184 MB)
- `hdfs` - HDFS logs (1.7 GB)
- `spark` - Spark logs (2.7 GB)

### Force Re-download

To re-download datasets even if they already exist:
```bash
python scripts/download_datasets.py --force
```

**Note:** Datasets are downloaded to `datasets/raw/` directory. Large files are excluded from git (see `.gitignore`).

## Running Log Streaming

### Basic Usage

**Stream a single log file:**
```bash
python -m src.data_preprocessing.preprocessing.main datasets/raw/linux/Linux.log --rate 10
```

**Stream all log files:**
```bash
python -m src.data_preprocessing.preprocessing.main --all --rate 10
```

**Stream with updated timestamps (default):**
```bash
python -m src.data_preprocessing.preprocessing.main datasets/raw/apache/Apache.log --rate 5
# Timestamps are automatically updated to today's date
```

**Stream with original timestamps:**
```bash
python -m src.data_preprocessing.preprocessing.main datasets/raw/apache/Apache.log --rate 5 --no-update-timestamps
```

### Multi-Process Mode (Separate Process per Category)

**Stream all categories in separate processes to OTEL collector:**
```bash
python -m src.data_preprocessing.preprocessing.main \
  --all \
  --multi-process \
  --otel-endpoint http://localhost:4317 \
  --rate 10
```

This will:
- Start separate processes for: android, hdfs, linux, apache, zookeeper
- Each process streams its category independently
- All processes send telemetry to the same OTEL collector

### With OpenTelemetry

**Console export (for debugging):**
```bash
python -m src.data_preprocessing.preprocessing.main \
  datasets/raw/linux/Linux.log \
  --otel \
  --otel-console \
  --rate 10
```

**OTLP export (to collector):**
```bash
python -m src.data_preprocessing.preprocessing.main \
  datasets/raw/linux/Linux.log \
  --otel \
  --otel-endpoint http://localhost:4317 \
  --otel-logs \
  --rate 10
```

### Docker Compose (Streamer + OTEL Collector + Grafana)

This starts:
- A log streamer container (streams a sample dataset file)
- An OpenTelemetry Collector (receives OTLP data)
- Grafana + Loki (visualize log lines)

```bash
docker compose up --build
```

Then open Grafana at http://localhost:3000 and view the **Log Streaming / Log Streamer Logs** dashboard.
You can also use **Explore** with the Loki datasource.

To stream a different file, edit the `streamer` command in `docker-compose.yml`.

## Running API Agents (FastAPI Server)

**Start the FastAPI server:**
```bash
python -m src.api_agents.agents.main
```

Or using uvicorn directly:
```bash
uvicorn src.api_agents.agents.main:app --host 0.0.0.0 --port 8000
```

**Test the API:**
```bash
# Health check
curl http://localhost:8000/health

# List models
curl http://localhost:8000/v1/models

# Chat completion
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "llama3",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

## Running HTTP Client

```bash
python -m src.https_client.httpsclient.main \
  --host http://gpu6.fin.uni-magdeburg.de \
  --model llama3 \
  --prompt "Your prompt here"
```

## Running Ollama Client

```bash
python -m src.ollama_client.ollamclient.main \
  --host http://gpu6.fin.uni-magdeburg.de \
  --model llama3 \
  --prompt "Your prompt here"
```

## Running LangChain Client

```bash
python -m src.langchain_client.langchainclient.main \
  --host http://gpu6.fin.uni-magdeburg.de \
  --model llama3 \
  --prompt "Your prompt here" \
  --stream
```

## Common Workflows

### 1. Stream Logs and Process Them

```bash
# Stream logs and save to file
python -m src.data_preprocessing.preprocessing.main \
  --all \
  --rate 10 \
  --output processed_logs.txt

# Stream with statistics
python -m src.data_preprocessing.preprocessing.main \
  datasets/raw/linux/Linux.log \
  --rate 10 \
  --stats
```

### 2. Multi-Process Streaming with Observability

```bash
# Start OpenTelemetry Collector (optional)
docker run -p 4317:4317 -p 4318:4318 otel/opentelemetry-collector:latest

# Stream all categories in separate processes
python -m src.data_preprocessing.preprocessing.main \
  --all \
  --multi-process \
  --otel-endpoint http://localhost:4317 \
  --rate 10
```

### 3. Real-Time Log Streaming

```bash
# Stream using actual log timestamps
python -m src.data_preprocessing.preprocessing.main \
  datasets/raw/apache/Apache.log \
  --mode real-time
```

### 4. Continuous Streaming (Loop)

```bash
# Stream and loop back to start when file ends
python -m src.data_preprocessing.preprocessing.main \
  datasets/raw/linux/Linux.log \
  --rate 5 \
  --loop
```

## Command Reference

### Log Streaming Options

| Option | Description | Example |
|--------|-------------|---------|
| `--rate` | Lines per second | `--rate 10` |
| `--mode` | Streaming mode (fixed-rate/real-time/random) | `--mode real-time` |
| `--all` | Stream all log files | `--all` |
| `--recursive` | Include subdirectories | `--all --recursive` |
| `--output` | Save to file | `--output logs.txt` |
| `--stats` | Show statistics | `--stats` |
| `--loop` | Loop when file ends | `--loop` |
| `--multi-process` | Separate process per category | `--multi-process` |
| `--otel` | Enable OpenTelemetry | `--otel` |
| `--otel-endpoint` | OTEL collector URL | `--otel-endpoint http://localhost:4317` |
| `--otel-console` | Export OTEL to console | `--otel-console` |
| `--otel-logs` | Export log lines via OTEL | `--otel-logs` |

## Troubleshooting

### Import Errors

If you get import errors, add `src/` to PYTHONPATH:
```bash
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"
```

Or install the package:
```bash
pip install -e .
```

### OpenTelemetry Warnings

If you see connection errors to `localhost:4317`, this is normal if the collector isn't running. The processes will still work, but telemetry won't be exported.

To suppress warnings, the exporter is configured to:
- Export metrics every 60 seconds (instead of 5)
- Suppress connection warning messages
- Continue working even if collector is unavailable

### Port Already in Use

If port 8000 is already in use (for FastAPI):
```bash
uvicorn src.api_agents.agents.main:app --port 8001
```

## Examples

See example scripts in:
- `src/data_preprocessing/preprocessing/examples/stream_example.py`
- `src/data_preprocessing/preprocessing/examples/otel_example.py`
- `src/data_preprocessing/preprocessing/examples/multi_process_example.py`

Run examples:
```bash
python src/data_preprocessing/preprocessing/examples/stream_example.py
```

