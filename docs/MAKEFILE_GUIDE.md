# Makefile Command Reference

Quick reference for all Makefile commands.

## 🚀 Quick Start

```bash
# Show all available commands
make help

# Quick demo (best for first-time)
make demo

# Development setup
make dev

# Production setup (full pipeline)
make prod
```

---

## 📋 Command Categories

### Services

| Command | Description |
|---------|-------------|
| `make services` | Start core services (Qdrant, ClickHouse, Prometheus, Grafana) |
| `make services-full` | Start all services including monitoring |
| `make services-stop` | Stop all services |
| `make restart` | Restart all services |

### Streamers (Log Ingestion)

| Command | Description |
|---------|-------------|
| `make streamers-menu` | **Interactive menu** to select streamers |
| `make streamer-hdfs` | Run HDFS streamer only |
| `make streamer-spark` | Run Spark streamer only |
| `make streamer-linux` | Run Linux streamer only |
| `make streamer-apache` | Run Apache streamer only |
| `make streamer-windows` | Run Windows streamer only |
| `make streamer-android` | Run Android streamer only |
| `make streamer-zookeeper` | Run Zookeeper streamer only |
| `make streamers-all` | Run all streamers |
| `make streamers-custom` | Custom selection (interactive) |
| `make streamers-stop` | Stop all streamers |

### Evaluation

| Command | Description |
|---------|-------------|
| `make evaluation-quick` | Quick test (5 samples, ~2 min) |
| `make evaluation-once` | Standard evaluation (20 samples) |
| `make evaluation-full` | Full evaluation (50 samples) |
| `make evaluation-dataset` | Generate dataset only |
| `make evaluation-check` | Verify setup |

### Monitoring

| Command | Description |
|---------|-------------|
| `make monitoring` | Start monitoring stack |
| `make monitoring-stop` | Stop monitoring stack |
| `make dashboard` | Open Grafana in browser |
| `make prometheus` | Open Prometheus in browser |

### Pipeline (Combined Workflows)

| Command | Description |
|---------|-------------|
| `make pipeline-start` | Full pipeline (services + streamers + monitoring) |
| `make pipeline-stop` | Stop everything |
| `make dev` | Development setup (services only) |
| `make prod` | Production setup (full pipeline) |
| `make demo` | Quick demo |

### Monitoring & Logs

| Command | Description |
|---------|-------------|
| `make status` | Show service status |
| `make logs` | Show all service logs |
| `make logs-evaluation` | Show evaluation logs |
| `make logs-streamers` | Show streamer logs |

### Testing

| Command | Description |
|---------|-------------|
| `make test` | Run basic connectivity tests |
| `make health` | Check service health |
| `make quick-test` | Quick end-to-end test |

### Cleanup

| Command | Description |
|---------|-------------|
| `make clean-logs` | Remove evaluation results |
| `make clean-docker` | Remove Docker containers/volumes |
| `make clean-all` | Clean everything |

---

## 🎯 Common Workflows

### First Time Setup

```bash
# 1. Check dependencies
make check-deps

# 2. Install Python packages
make install

# 3. Start services
make services

# 4. Select streamers interactively
make streamers-menu
# Choose option 8 (All datasets)

# 5. Wait for logs to index (30 seconds)
sleep 30

# 6. Run quick evaluation
make evaluation-quick

# 7. Open dashboard
make dashboard
```

### Daily Development

```bash
# Start development environment
make dev

# Run specific streamer
make streamer-linux

# Run quick evaluation
make evaluation-quick

# Check status
make status
```

### Production Deployment

```bash
# Start full production pipeline
make prod

# Monitor logs
make logs-evaluation

# Open dashboard
make dashboard
```

### Running Evaluations

```bash
# Quick test (5 samples)
make evaluation-quick

# Standard evaluation (20 samples)
make evaluation-once

# Full evaluation (50 samples)
make evaluation-full

# Generate dataset for review
make evaluation-dataset
```

### Selecting Streamers

```bash
# Interactive menu (recommended)
make streamers-menu

# Or run specific ones
make streamer-hdfs
make streamer-spark

# Or run all
make streamers-all
```

### Monitoring & Debugging

```bash
# Check service status
make status

# View evaluation logs
make logs-evaluation

# View all logs
make logs

# Test connectivity
make test

# Check health
make health
```

### Cleanup

```bash
# Clean evaluation results
make clean-logs

# Stop everything
make pipeline-stop

# Remove Docker volumes (careful!)
make clean-docker
```

---

## 🎨 Interactive Menus

### Streamers Menu

```bash
make streamers-menu
```

Shows:
```
========================================
  Select Log Streamers to Run
========================================

Available datasets:
  1) HDFS
  2) Spark
  3) Linux
  4) Apache
  5) Windows
  6) Android
  7) Zookeeper
  8) All datasets
  9) Custom selection (comma-separated)

Select option [1-9]:
```

### Custom Streamers

```bash
make streamers-custom
```

Example:
```
Enter streamer names (comma-separated):
Options: hdfs, spark, linux, apache, windows, android, zookeeper
Streamers: hdfs,spark,linux
```

---

## 📊 Output Examples

### Status Output

```bash
$ make status

========================================
  Service Status
========================================

Core Services:
NAME                    STATUS              PORTS
qdrant                  Up 5 minutes        6333-6334->6333-6334/tcp
clickhouse              Up 5 minutes        8123->8123/tcp, 9000->9000/tcp
prometheus              Up 5 minutes        9090->9090/tcp
grafana                 Up 5 minutes        3000->3000/tcp

Streamers:
NAME                    STATUS
linux-streamer          Up 2 minutes
hdfs-streamer           Up 2 minutes
```

### Test Output

```bash
$ make test

Running tests...
1. Checking Qdrant...
✓ Qdrant OK
2. Checking ClickHouse...
✓ ClickHouse OK
3. Checking Prometheus...
✓ Prometheus OK
4. Checking Grafana...
✓ Grafana OK
```

---

## 🔧 Advanced Usage

### Chaining Commands

```bash
# Start services and run evaluation
make services && sleep 5 && make evaluation-quick

# Start pipeline and open dashboard
make pipeline-start && make dashboard
```

### Background Execution

```bash
# Start services in background
make services &

# Check when ready
watch -n 2 make status
```

### Custom Parameters

Edit the Makefile to change defaults:

```makefile
# In evaluation-once target
evaluation-once:
	@source venv/bin/activate && python src/evaluation/run_evaluation.py --num-samples 30  # Changed from 20
```

---

## 🐛 Troubleshooting

### Command Not Found

```bash
# Install make
# macOS:
brew install make

# Linux:
sudo apt-get install make
```

### Permission Denied

```bash
# Make scripts executable
chmod +x setup_evaluation.sh start_monitoring.sh
```

### Docker Issues

```bash
# Check Docker is running
docker ps

# Restart Docker service
# macOS: Restart Docker Desktop
# Linux: sudo systemctl restart docker
```

### Services Not Starting

```bash
# Check logs
make logs

# Try restarting
make restart

# Clean and restart
make clean-docker && make services
```

---

## 📚 Help

```bash
# Show all commands
make help

# Show system info
make info

# Check service status
make status
```

---

## 🎓 Learning Path

### Day 1: Getting Started
```bash
make check-deps
make install
make demo
make dashboard
```

### Day 2: Exploration
```bash
make dev
make streamers-menu
make evaluation-quick
make status
```

### Day 3: Production
```bash
make prod
make logs-evaluation
make test
```

### Day 4: Customization
- Edit Makefile for your needs
- Create custom targets
- Automate your workflow

---

## 💡 Tips

1. **Always run `make help` first** - See all available commands
2. **Use `make status`** - Quick way to see what's running
3. **Use interactive menus** - Easier than remembering commands
4. **Check logs often** - `make logs-evaluation`
5. **Clean periodically** - `make clean-logs`

---

## 🔗 Related Documentation

- **Full Setup:** `MONITORING_SETUP.md`
- **Dashboard Guide:** `DASHBOARD_SUMMARY.md`
- **Ollama Config:** `OLLAMA_RAGAS_UPDATE.md`
- **Architecture:** `ARCHITECTURE.md`

---

**Quick Reference Card:**

```bash
make help              # Show all commands
make dev               # Start development
make prod              # Start production
make streamers-menu    # Select streamers
make evaluation-quick  # Quick test
make dashboard         # Open Grafana
make status            # Check services
make logs-evaluation   # View logs
make clean-all         # Clean everything
```

