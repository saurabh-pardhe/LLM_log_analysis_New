
End-to-end log analytics stack with streaming, storage, semantic retrieval, RAG agent, evaluation (RAGAS), and monitoring dashboards.

## Quick Start (Recommended)

### Prerequisites
- Docker + Docker Compose
- Python 3.10+ (only if you run tools locally outside Docker)

### 1) Start the full stack
```bash
make fresh-start
```
This starts: ClickHouse, Qdrant, OTEL Collector, otel-log-sink, Grafana, Prometheus, OpenWebUI, and API Agents.

### 2) Start a streamer
```bash
make streamer-android
```
Other streamers are available via:
```bash
make streamers-menu
```

### 3) Open dashboards
```bash
make dashboard-logs       # Log streaming dashboard
make dashboard-services   # Container CPU/RAM dashboard
make dashboard-ragas      # RAGAS metrics
```

### 4) Use the agent
- OpenWebUI: http://localhost:3001  
- API: http://localhost:8000/v1/chat/completions

Example:
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"mistral:7b","messages":[{"role":"user","content":"Show me recent errors"}]}'
```

## Architecture (Current Stack)

```
LogHub Datasets → Streamers → OTEL Collector → OTEL Log Sink
                 → ClickHouse (all logs)
                 → Qdrant (warning/error vectors)

Agent → Qdrant (semantic context) + ClickHouse (timeline)
     → Ollama (final response)

RAGAS → Pushgateway → Prometheus → Grafana
Docker stats → Prometheus → Grafana
```

Full diagram: **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**

## Core Services

| Service | Purpose | URL |
|--------|---------|-----|
| Grafana | Dashboards | http://localhost:3000 |
| OpenWebUI | Chat UI | http://localhost:3001 |
| API Agents | LLM gateway | http://localhost:8000 |
| ClickHouse | Log storage | http://localhost:8123 |
| Qdrant | Vector search | http://localhost:6333 |
| Prometheus | Metrics | http://localhost:9090 |

## Log Streaming

### Docker (recommended)
```bash
make streamer-android
make streamer-linux
make streamer-apache
```

### Local CLI (optional)
```bash
python -m src.data_preprocessing.preprocessing.main \
  datasets/raw/linux/Linux.log \
  --rate 10 \
  --otel \
  --otel-endpoint http://localhost:4317 \
  --otel-logs
```

## Evaluation (RAGAS)

Run evaluation locally or in Docker:
```bash
make evaluation
```
Metrics are pushed to Prometheus and shown in Grafana.

Docs: **[docs/RAGAS_INTEGRATION.md](docs/RAGAS_INTEGRATION.md)**

## Monitoring Dashboards

- **Log Streaming**: `make dashboard-logs`
- **Service Monitoring**: `make dashboard-services`
- **RAGAS Metrics**: `make dashboard-ragas`

## Useful Makefile Commands

```bash
make help
make fresh-start
make status
make streamer-android
make evaluation
make logs-agent        # follow agent logs
```

Full list: **[docs/MAKEFILE_GUIDE.md](docs/MAKEFILE_GUIDE.md)**

## Datasets

LogHub datasets are stored under `datasets/raw/`.  
Use the downloader in `docs/QUICKSTART.md` if you need to re-fetch datasets.

## Troubleshooting

- **No logs in Grafana**: ensure a streamer is running and OTEL collector is up.
- **Agent returns “no evidence”**: expand time range or check ingestion.
- **Model downloads repeatedly**: FastEmbed cache volume is enabled (`fastembed-cache`).

## Documentation

- **Quick Start**: `docs/QUICKSTART.md`
- **Architecture**: `docs/ARCHITECTURE.md`
- **RAGAS**: `docs/RAGAS_INTEGRATION.md`
- **Makefile**: `docs/MAKEFILE_GUIDE.md`
- **Index**: `docs/README.md`


