# Data Preprocessing Module

This module provides log data preprocessing capabilities including dataset management, log streaming, and preprocessing pipeline infrastructure for MLOps workflows.

## What Was Implemented

### 1. Dataset Directory Structure

Created an organized directory structure for storing log datasets:

```
datasets/
├── raw/              # Raw, unprocessed log files from LogHub
│   ├── hdfs/         # HDFS log files
│   ├── spark/        # Spark log files
│   ├── apache/       # Apache web server logs
│   ├── windows/      # Windows event logs
│   ├── android/      # Android framework logs
│   └── linux/        # Linux system logs
│
└── processed/        # Processed and cleaned log files ready for ML training
    ├── hdfs/         # Processed HDFS logs
    ├── spark/        # Processed Spark logs
    ├── apache/       # Processed Apache logs
    ├── windows/      # Processed Windows logs
    ├── android/      # Processed Android logs
    └── linux/        # Processed Linux logs
```

**Features:**
- Organized by log type (hdfs, spark, apache, etc.)
- Separated raw and processed data
- `.gitkeep` files preserve directory structure
- Large files excluded from git via `.gitignore`

### 2. Downloaded Log Datasets

Downloaded log datasets from [LogHub](https://github.com/logpai/loghub):

| Dataset | Size | Lines | Location |
|---------|------|-------|----------|
| **Apache** | 4.9 MB | 56,482 | `datasets/raw/apache/Apache.log` |
| **Linux** | 2.2 MB | 25,568 | `datasets/raw/linux/Linux.log` |
| **Zookeeper** | 9.9 MB | ~74,380 | `datasets/raw/zookeeper/Zookeeper.log` |
| **Android v1** | 184 MB | ~1.5M | `datasets/raw/android/Android.log` |
| **HDFS v1** | 1.7 GB | ~11M | `datasets/raw/hdfs/HDFS.log` |
| **Spark** | 2.7 GB | Multiple files | `datasets/raw/spark/` |

**Total**: ~4.6 GB of log data ready for preprocessing

### 3. Log Streaming System

Implemented a comprehensive log streaming system to simulate real-time log ingestion from live sources.

#### Core Components

**`utils/log_streamer.py`** - Core streaming functionality:
- `LogStreamer`: Single-file streaming with multiple modes
- `MultiFileLogStreamer`: Multi-file interleaved streaming
- Supports fixed-rate, real-time (timestamp-based), and random modes
- Callback support for processing logs as they stream
- Statistics tracking

**`main.py`** - CLI interface:
- Command-line tool for streaming logs
- Supports single file, multiple files, or all files
- Configurable rate, mode, and output options

#### Streaming Modes

1. **Fixed-Rate**: Streams at constant lines per second
2. **Real-Time**: Uses actual timestamps from log entries (supports Linux syslog, Apache, Android, Zookeeper formats)
3. **Random**: Random delays between lines

#### Usage Examples

**Stream a single file:**
```bash
python -m src.data_preprocessing.preprocessing.main datasets/raw/linux/Linux.log --rate 10
```

**Stream all log files:**
```bash
# Stream main log files (5 files)
python -m src.data_preprocessing.preprocessing.main --all --rate 10

# Stream all files including Spark logs (3857+ files)
python -m src.data_preprocessing.preprocessing.main --all --recursive --rate 5
```

**Stream in real-time mode:**
```bash
python -m src.data_preprocessing.preprocessing.main datasets/raw/apache/Apache.log --mode real-time
```

**Stream multiple files:**
```bash
python -m src.data_preprocessing.preprocessing.main "datasets/raw/linux/Linux.log,datasets/raw/apache/Apache.log" --multi-file
```

**Programmatic usage:**
```python
from preprocessing.utils.log_streamer import LogStreamer

streamer = LogStreamer(
    log_file="datasets/raw/linux/Linux.log",
    rate=10.0,
    mode="fixed-rate"
)

for line in streamer.stream():
    process_log(line)
```

### 4. OpenTelemetry Integration

Integrated OpenTelemetry for observability, providing:
- **Distributed Tracing**: Track log streaming operations with spans
- **Metrics**: Monitor log streaming performance (lines streamed, duration, file sizes)
- **Log Export**: Export logs in OTLP format to observability backends

**Features:**
- Automatic instrumentation of log streaming operations
- Metrics for lines streamed, streaming duration, and file sizes
- Support for console export (for debugging) and OTLP export (for production)
- Graceful degradation if OpenTelemetry is not installed

**Usage:**
```bash
# Enable OpenTelemetry with console export
python -m src.data_preprocessing.preprocessing.main datasets/raw/linux/Linux.log --otel --otel-console

# Enable OpenTelemetry with OTLP export
python -m src.data_preprocessing.preprocessing.main datasets/raw/linux/Linux.log --otel --otel-endpoint http://localhost:4317 --otel-logs

# Multi-process mode: Separate process per category, all send to same OTEL collector
python -m src.data_preprocessing.preprocessing.main --all --multi-process --otel-endpoint http://localhost:4317
```

**Multi-Process Streaming:**
Run each log category (android, hdfs, linux, apache, etc.) in a separate process. All processes send telemetry to the same OpenTelemetry collector.

**Architecture:**
```
┌─────────────────┐
│  Main Process   │
│  (Orchestrator) │
└────────┬────────┘
         │
         ├───► Process 1: log-streamer-android  ──┐
         ├───► Process 2: log-streamer-hdfs      ─┤
         ├───► Process 3: log-streamer-linux     ─┤
         ├───► Process 4: log-streamer-apache     ─┤
         └───► Process 5: log-streamer-zookeeper  ─┤
                                                   │
                                                   ▼
                                    ┌──────────────────────┐
                                    │  OTEL Collector      │
                                    │  (localhost:4317)    │
                                    └──────────────────────┘
```

**Benefits:**
- Process different log types in parallel
- Scale processing independently per category
- Monitor each category separately in your observability platform
- Each process gets its own service name: `log-streamer-{category}`

**Service Names:**
- `log-streamer-android`
- `log-streamer-hdfs`
- `log-streamer-linux`
- `log-streamer-apache`
- `log-streamer-zookeeper`
- `log-streamer-spark`

**Example:**
```bash
# Stream all categories, each in separate process, to OTEL collector
python -m src.data_preprocessing.preprocessing.main --all --multi-process --otel-endpoint http://localhost:4317 --rate 10

# With custom rate and mode
python -m src.data_preprocessing.preprocessing.main --all --multi-process --otel-endpoint http://localhost:4317 --rate 5 --mode real-time

# Limit parallel processes
python -m src.data_preprocessing.preprocessing.main --all --multi-process --otel-endpoint http://localhost:4317 --rate 10 --max-workers 3
```

**What Gets Sent to OTEL Collector:**
Each process sends:
- **Traces**: Spans for log streaming operations with attributes (`log.file.path`, `log.streaming.mode`)
- **Metrics**: `log_lines_streamed_total`, `log_streaming_duration_seconds`, `log_file_size_bytes`
- **Attributes**: `log.type`, `log.source.file`, `service.name`

**Metrics Provided:**
- `log_lines_streamed_total`: Counter of total log lines streamed
- `log_streaming_duration_seconds`: Histogram of streaming operation durations
- `log_file_size_bytes`: File sizes being processed

**Dependencies:**
```bash
pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp
```

### 5. Command Line Interface

The `main.py` provides a full CLI with the following options:

```
usage: log-streamer [-h] [--rate RATE] [--mode {fixed-rate,real-time,random}]
                    [--loop] [--output OUTPUT] [--all] [--dir DIR]
                    [--recursive] [--multi-file] [--shuffle] [--stats]
                    [log_file]

positional arguments:
  log_file              Path to log file(s) to stream

options:
  --rate RATE           Streaming rate in lines per second (default: 10.0)
  --mode MODE           Streaming mode: fixed-rate, real-time, or random
  --loop                Loop back to start when file ends
  --output OUTPUT       Output file to write streamed logs
  --all                 Stream all .log files from datasets/raw directory
  --dir DIR             Directory to search when using --all (default: datasets/raw)
  --recursive           Search subdirectories recursively
  --multi-file          Stream multiple files interleaved
  --shuffle             Shuffle order when streaming multiple files
  --stats               Print statistics after streaming
  --otel                Enable OpenTelemetry instrumentation
  --otel-endpoint URL   OTLP endpoint URL for OpenTelemetry export
  --otel-console        Export OpenTelemetry traces/metrics to console
  --otel-logs           Export log lines via OpenTelemetry (OTLP logs)
  --multi-process       Run separate process per log category (all to same OTEL collector)
  --max-workers N       Maximum number of parallel processes

## Project Structure

```
src/data_preprocessing/
├── preprocessing/
│   ├── main.py                    # CLI entry point
│   ├── parsers/                   # Log parsers (to be implemented)
│   │   ├── __init__.py
│   │   └── your_parser.py
│   ├── processors/                 # Log processors (to be implemented)
│   │   ├── __init__.py
│   │   └── your_processors.py
│   ├── utils/                      # Utility functions
│   │   ├── __init__.py
│   │   ├── log_streamer.py        # Log streaming functionality
│   │   ├── otel_instrumentation.py # OpenTelemetry integration
│   │   └── multi_process_streamer.py # Multi-process streaming
│   └── examples/                   # Example scripts
│       ├── __init__.py
│       ├── stream_example.py
│       └── otel_example.py        # OpenTelemetry usage examples
├── pyproject.toml                  # Package configuration
└── requirements.txt                 # Dependencies
```

## Use Cases

1. **Testing Preprocessing Pipelines**: Stream logs into preprocessing pipeline to test real-time processing
2. **Simulating Production**: Simulate production log streams for development/testing
3. **Load Testing**: Test systems with realistic log volumes
4. **ML Training**: Prepare log data for small language model training
5. **Integration Testing**: Test integrations with log streaming services
6. **Observability**: Use OpenTelemetry to monitor and trace log processing in production
7. **Performance Monitoring**: Track metrics and performance of log streaming operations

## Next Steps

The infrastructure is ready for:
1. **Implementing Parsers**: Add parsers in `parsers/` to handle different log formats
2. **Implementing Processors**: Add processors in `processors/` to clean and normalize logs
3. **Building Pipeline**: Create preprocessing pipeline in `main.py` to chain parsers → processors
4. **ML Integration**: Connect processed logs to ML training pipeline

## References

- **LogHub Repository**: https://github.com/logpai/loghub
- **Zenodo Dataset**: https://zenodo.org/records/8196385
- **Citation**: Jieming Zhu, et al. "Loghub: A Large Collection of System Log Datasets for AI-driven Log Analytics." ISSRE, 2023.

## Installation & Setup

### Prerequisites

1. **Install OpenTelemetry dependencies** (for observability):
```bash
pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp
```

2. **Start OpenTelemetry Collector** (optional, for testing):
```bash
# Using Docker
docker run -p 4317:4317 -p 4318:4318 \
  -v $(pwd)/otel-collector-config.yaml:/etc/otel-collector-config.yaml \
  otel/opentelemetry-collector:latest \
  --config=/etc/otel-collector-config.yaml
```

## Troubleshooting

### "OpenTelemetry not installed" Warning
This is normal if OpenTelemetry packages aren't installed. The processes will still run and stream logs, but won't send telemetry. Install with:
```bash
pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp
```

### Processes Not Starting (Multi-Process Mode)
Check that:
1. Log files exist in `datasets/raw/`
2. OTLP endpoint is accessible
3. Python path is correct (run from project root)

### No Telemetry in Collector
Verify:
1. OpenTelemetry packages are installed
2. Collector is running and accessible at the endpoint
3. Network connectivity to collector
4. Check collector logs for incoming connections

## Quick Start

See `QUICKSTART.md` in the project root for detailed instructions on how to run all components.

**Basic example:**
```bash
# Install dependencies
pip install -e .

# Stream logs
python -m src.data_preprocessing.preprocessing.main --all --rate 10

# Multi-process mode with OTEL
python -m src.data_preprocessing.preprocessing.main --all --multi-process --otel-endpoint http://localhost:4317
```

## Notes

- Large dataset files are excluded from git (see `.gitignore`)
- Directory structure is preserved with `.gitkeep` files
- Streaming supports UTF-8 encoding with error handling
- Keyboard interrupt (Ctrl+C) gracefully stops streaming
- Timestamps are automatically updated to today's date (use `--no-update-timestamps` to keep original)
- OpenTelemetry connection errors are expected if collector isn't running (processes continue normally)

