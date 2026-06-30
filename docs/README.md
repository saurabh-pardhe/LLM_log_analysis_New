# Documentation Index

Welcome to the MLOps for Small Language Models documentation!

## 📚 Documentation Structure

### Getting Started
- **[QUICKSTART.md](QUICKSTART.md)** - Get up and running in 5 minutes
- **[../README.md](../README.md)** - Main project README

### Architecture & Design
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - System architecture overview
- **[RAGAS_INTEGRATION.md](RAGAS_INTEGRATION.md)** - Complete RAGAS integration guide

### Monitoring & Dashboards
- **[MONITORING_SETUP.md](MONITORING_SETUP.md)** - Complete monitoring setup guide
- **[DASHBOARD_SUMMARY.md](DASHBOARD_SUMMARY.md)** - Dashboard overview and quick reference
- **[OLLAMA_RAGAS_UPDATE.md](OLLAMA_RAGAS_UPDATE.md)** - Ollama integration for RAGAS

### Command Line Interface
- **[MAKEFILE_GUIDE.md](MAKEFILE_GUIDE.md)** - Complete Makefile command reference
- **[../MAKEFILE_QUICKREF.txt](../MAKEFILE_QUICKREF.txt)** - Quick reference card

### Development
- **[.shellscripts-info.md](.shellscripts-info.md)** - Shell scripts information

---

## 🎯 Quick Links by Use Case

### I want to...

#### Start Using the System
1. Read [QUICKSTART.md](QUICKSTART.md)
2. Run `make demo`
3. Open the dashboard: `make dashboard`

#### Understand the Architecture
1. Read [ARCHITECTURE.md](ARCHITECTURE.md)
2. Review `../arch.mmd` (Mermaid diagram)

#### Set Up Monitoring
1. Read [MONITORING_SETUP.md](MONITORING_SETUP.md)
2. Run `make monitoring`
3. Check [DASHBOARD_SUMMARY.md](DASHBOARD_SUMMARY.md)

#### Evaluate RAG Quality
1. Read [RAGAS_INTEGRATION.md](RAGAS_INTEGRATION.md)
2. Run `make evaluation-quick`
3. View results: `make dashboard`

#### Use Ollama Instead of OpenAI
1. Read [OLLAMA_RAGAS_UPDATE.md](OLLAMA_RAGAS_UPDATE.md)
2. Already configured by default!

#### Learn Makefile Commands
1. Quick reference: `cat ../MAKEFILE_QUICKREF.txt`
2. Detailed guide: [MAKEFILE_GUIDE.md](MAKEFILE_GUIDE.md)
3. Interactive help: `make help`

---

## 📖 Documentation by Component

### Core System
| Component | Documentation |
|-----------|---------------|
| Overall Architecture | [ARCHITECTURE.md](ARCHITECTURE.md) |
| RAG Evaluation | [RAGAS_INTEGRATION.md](RAGAS_INTEGRATION.md) |
| Monitoring Stack | [MONITORING_SETUP.md](MONITORING_SETUP.md) |

### Interfaces
| Interface | Documentation |
|-----------|---------------|
| Makefile Commands | [MAKEFILE_GUIDE.md](MAKEFILE_GUIDE.md) |
| Quick Reference | [../MAKEFILE_QUICKREF.txt](../MAKEFILE_QUICKREF.txt) |
| Grafana Dashboard | [DASHBOARD_SUMMARY.md](DASHBOARD_SUMMARY.md) |

### Configuration
| Topic | Documentation |
|-------|---------------|
| Ollama Setup | [OLLAMA_RAGAS_UPDATE.md](OLLAMA_RAGAS_UPDATE.md) |
| Shell Scripts | [.shellscripts-info.md](.shellscripts-info.md) |

---

## 🔍 Finding Information

### By Topic

**Evaluation:**
- Setup: [RAGAS_INTEGRATION.md](RAGAS_INTEGRATION.md)
- Running: [MAKEFILE_GUIDE.md](MAKEFILE_GUIDE.md)
- Results: [DASHBOARD_SUMMARY.md](DASHBOARD_SUMMARY.md)

**Monitoring:**
- Setup: [MONITORING_SETUP.md](MONITORING_SETUP.md)
- Dashboard: [DASHBOARD_SUMMARY.md](DASHBOARD_SUMMARY.md)
- Metrics: [MONITORING_SETUP.md](MONITORING_SETUP.md)

**Development:**
- Commands: [MAKEFILE_GUIDE.md](MAKEFILE_GUIDE.md)
- Architecture: [ARCHITECTURE.md](ARCHITECTURE.md)
- Scripts: [.shellscripts-info.md](.shellscripts-info.md)

---

## 🎓 Learning Path

### Day 1: Getting Started
1. ✅ [QUICKSTART.md](QUICKSTART.md)
2. ✅ Run `make demo`
3. ✅ Explore dashboard

### Day 2: Understanding the System
1. ✅ [ARCHITECTURE.md](ARCHITECTURE.md)
2. ✅ [RAGAS_INTEGRATION.md](RAGAS_INTEGRATION.md)
3. ✅ Run `make evaluation-quick`

### Day 3: Deep Dive
1. ✅ [MONITORING_SETUP.md](MONITORING_SETUP.md)
2. ✅ [MAKEFILE_GUIDE.md](MAKEFILE_GUIDE.md)
3. ✅ Set up continuous monitoring

### Day 4: Customization
1. ✅ [OLLAMA_RAGAS_UPDATE.md](OLLAMA_RAGAS_UPDATE.md)
2. ✅ Customize dashboards
3. ✅ Create custom evaluation metrics

---

## 📝 Document Descriptions

### QUICKSTART.md
**5-minute getting started guide**
- Installation steps
- First evaluation
- Dashboard access
- Common issues

### ARCHITECTURE.md
**System architecture documentation**
- Component overview
- Data flow
- Technology stack
- Design decisions

### RAGAS_INTEGRATION.md
**Complete RAGAS evaluation guide**
- What is RAGAS
- Setup instructions
- Dataset generation
- Metric interpretation
- Best practices

### MONITORING_SETUP.md
**Comprehensive monitoring guide**
- Infrastructure setup
- Prometheus configuration
- Grafana dashboards
- Alert configuration
- Troubleshooting

### DASHBOARD_SUMMARY.md
**Dashboard quick reference**
- Panel descriptions
- Metric meanings
- Usage examples
- Configuration options

### OLLAMA_RAGAS_UPDATE.md
**Ollama integration guide**
- Why use Ollama
- Migration from OpenAI
- Configuration
- Performance comparison

### MAKEFILE_GUIDE.md
**Complete Makefile documentation**
- All commands
- Usage examples
- Workflows
- Tips and tricks

---

## 🛠️ Quick Commands

```bash
# View any documentation
less docs/MONITORING_SETUP.md

# Quick reference
cat MAKEFILE_QUICKREF.txt

# Interactive help
make help

# System info
make info
```

---

## 💡 Tips

1. **Use search:** `grep -r "keyword" docs/`
2. **Quick ref:** Keep `MAKEFILE_QUICKREF.txt` handy
3. **Start simple:** Begin with QUICKSTART.md
4. **Deep dive:** Move to component-specific docs as needed

---

## 📧 Need Help?

1. Check relevant documentation above
2. Run `make help` for commands
3. Run `make info` for system info
4. Check troubleshooting sections in each guide

---

**Last Updated:** 2026-01-27

**Documentation Version:** 1.0

