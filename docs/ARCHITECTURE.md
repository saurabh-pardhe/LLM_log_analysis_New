# Full System Architecture

This diagram covers the end-to-end log ingestion, storage, retrieval, evaluation, and monitoring flow (current stack: ClickHouse-only for logs, Qdrant for vectors).

```mermaid
flowchart LR
  subgraph Sources["Log Sources (LogHub datasets)"]
    RawLogs["Raw log files (datasets/raw/*)"]
  end

  subgraph Preprocess["Preprocessing & Streaming"]
    Streamer["LogStreamer CLI\n(src/data_preprocessing/preprocessing/main.py)"]
    Parsers["Parsers + timestamp normalization\n(src/data_preprocessing/preprocessing/parsers)"]
    OtelInstr["OpenTelemetry instrumentation\n(OTLP logs)"]
  end

  subgraph Routing["Telemetry Routing"]
    OtelCollector["OTEL Collector\n(otel/collector-config.yaml)"]
    OtelSink["OTEL Log Sink\n(src/otel_log_sink/app.py)"]
  end

  subgraph Storage["Storage"]
    ClickHouse["ClickHouse\nAll logs (INFO/WARN/ERROR/FATAL)"]
    Qdrant["Qdrant\nWARNING/ERROR/FATAL vectors"]
  end

  subgraph Serving["Serving & Retrieval"]
    ApiAgents["FastAPI API Agents\n(src/api_agents/agents/main.py)"]
    Ollama["Ollama LLM"]
  end

  subgraph Monitoring["Monitoring & Dashboards"]
    Grafana["Grafana Dashboards"]
    Prometheus["Prometheus\n(metrics store)"]
    DockerStats["docker-stats-exporter\n(container metrics)"]
  end

  subgraph Evaluation["RAGAS Evaluation"]
    EvalSvc["RAGAS Evaluator\n(src/evaluation)"]
    PushGateway["Prometheus Pushgateway"]
  end

  RawLogs --> Streamer --> Parsers --> OtelInstr --> OtelCollector --> OtelSink
  OtelSink --> ClickHouse
  OtelSink --> Qdrant

  ApiAgents -->|"semantic search"| Qdrant
  ApiAgents -->|"timeline/context"| ClickHouse
  ApiAgents -->|"chat/completions"| Ollama

  EvalSvc -->|"metrics"| PushGateway --> Prometheus --> Grafana
  DockerStats --> Prometheus
  ClickHouse --> Grafana
```

Notes:
- OTEL Collector forwards logs to the OTEL Log Sink only (Loki removed).
- OTEL Log Sink writes **all** logs to ClickHouse and indexes WARNING/ERROR/FATAL in Qdrant.
- API Agents retrieve semantic context from Qdrant and timeline logs from ClickHouse, then call Ollama.
- RAGAS evaluation pushes metrics to Prometheus via Pushgateway; Grafana visualizes metrics and logs.




