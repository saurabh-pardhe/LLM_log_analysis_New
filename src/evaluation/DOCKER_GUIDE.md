# RAGAS Evaluation - Docker vs Host Machine

## Quick Answer: **Use Host Machine** (Recommended) ✅

Run evaluations on your local machine, not in Docker. It's simpler and faster.

---

## Comparison

| Aspect | Host Machine ✅ | Docker Container |
|--------|----------------|------------------|
| **Setup** | `pip install -r requirements.txt` | Build image, manage compose files |
| **Iteration** | Edit & run instantly | Rebuild container each change |
| **Results access** | Direct filesystem access | Need volume mounts |
| **Debugging** | Easy with IDE | More complex |
| **CI/CD** | Run in CI environment | ✅ Better for automated pipelines |
| **Isolation** | Shares host Python | ✅ Isolated dependencies |

---

## Option 1: Host Machine (Recommended for Development)

### Setup

```bash
# 1. Start required services
docker-compose -f docker-compose.services.yml up -d qdrant clickhouse

# 2. Install evaluation dependencies
cd src/evaluation
pip install -r requirements.txt

# 3. Configure environment
export OPENAI_API_KEY="sk-your-key-here"
export QDRANT_HOST=localhost        # Note: localhost, not qdrant
export QDRANT_PORT=6333
export CLICKHOUSE_HOST=localhost    # Note: localhost, not clickhouse
export CLICKHOUSE_PORT=8123

# 4. Verify setup
python check_setup.py

# 5. Run evaluation
python run_evaluation.py --num-samples 20
```

### Pros
- ✅ Fast iteration during development
- ✅ Easy debugging with your IDE
- ✅ Results saved directly to filesystem
- ✅ No container rebuild needed
- ✅ Simpler dependency management

### Cons
- ❌ Requires Python environment on host
- ❌ Less reproducible across machines
- ❌ Potential dependency conflicts

---

## Option 2: Docker Container (For Production/CI)

### When to Use

Use Docker container if you need:
- **CI/CD Integration** - Automated evaluations in GitHub Actions
- **Scheduled Evaluations** - Weekly/daily runs via cron
- **Reproducibility** - Same environment everywhere
- **Isolation** - Don't want to install dependencies locally

### Setup

```bash
# 1. Build evaluation container
docker-compose -f docker-compose.evaluation.yml build

# 2. Run evaluation (one-time)
export OPENAI_API_KEY="sk-your-key-here"
docker-compose -f docker-compose.evaluation.yml run evaluation

# 3. With custom parameters
docker-compose -f docker-compose.evaluation.yml run evaluation \
  python run_evaluation.py --num-samples 50 --batch-size 5

# 4. Check results (saved to ./evaluation_results/)
ls -lh evaluation_results/
```

### Configuration

The container automatically connects to:
- `qdrant:6333` (via Docker network)
- `clickhouse:8123` (via Docker network)
- `gpu6.fin.uni-magdeburg.de` (Ollama - external)
- OpenAI API (from `$OPENAI_API_KEY` env var)

### Pros
- ✅ Reproducible environment
- ✅ Isolated dependencies
- ✅ Easy CI/CD integration
- ✅ Same setup everywhere

### Cons
- ❌ Slower iteration (rebuild needed)
- ❌ More complex debugging
- ❌ Extra maintenance overhead

---

## Option 3: Hybrid Approach (Best of Both Worlds)

Use host machine for development, Docker for production:

```bash
# Development: Host machine
python src/evaluation/run_evaluation.py --num-samples 5

# Production: Docker
docker-compose -f docker-compose.evaluation.yml run evaluation \
  python run_evaluation.py --num-samples 100
```

---

## CI/CD Integration Examples

### GitHub Actions (No Docker needed)

```yaml
# .github/workflows/rag_evaluation.yml
name: RAG Evaluation

on:
  pull_request:
  schedule:
    - cron: '0 0 * * 0'  # Weekly

jobs:
  evaluate:
    runs-on: ubuntu-latest
    
    services:
      qdrant:
        image: qdrant/qdrant:latest
        ports:
          - 6333:6333
      
      clickhouse:
        image: clickhouse/clickhouse-server:latest
        ports:
          - 8123:8123
    
    steps:
      - uses: actions/checkout@v3
      
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r src/evaluation/requirements.txt
          pip install -r src/api_agents/agents/requirements.txt
      
      - name: Run evaluation
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
          QDRANT_HOST: localhost
          CLICKHOUSE_HOST: localhost
        run: |
          python src/evaluation/run_evaluation.py --num-samples 20
      
      - name: Upload results
        uses: actions/upload-artifact@v3
        with:
          name: evaluation-results
          path: evaluation_results/
```

### With Docker Compose in CI

```yaml
# .github/workflows/rag_evaluation_docker.yml
name: RAG Evaluation (Docker)

on: [pull_request]

jobs:
  evaluate:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Start services
        run: docker-compose -f docker-compose.services.yml up -d qdrant clickhouse
      
      - name: Run evaluation
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: |
          docker-compose -f docker-compose.evaluation.yml run evaluation
      
      - name: Upload results
        uses: actions/upload-artifact@v3
        with:
          name: evaluation-results
          path: evaluation_results/
```

---

## Scheduled Evaluations (Cron)

### Host Machine

```bash
# crontab -e
0 0 * * 0 cd /path/to/project && python src/evaluation/run_evaluation.py --num-samples 50 > /var/log/rag_eval.log 2>&1
```

### Docker

```bash
# crontab -e
0 0 * * 0 cd /path/to/project && docker-compose -f docker-compose.evaluation.yml run evaluation > /var/log/rag_eval.log 2>&1
```

---

## Troubleshooting

### Issue: "Cannot connect to Qdrant at localhost:6333"

**Host Machine:**
```bash
# Check if services are running
docker ps | grep qdrant

# If not, start them
docker-compose -f docker-compose.services.yml up -d qdrant

# Test connection
curl http://localhost:6333/collections
```

**Docker Container:**
```bash
# Container should use service names, not localhost
# In docker-compose.evaluation.yml, ensure:
environment:
  - QDRANT_HOST=qdrant  # NOT localhost
  - CLICKHOUSE_HOST=clickhouse  # NOT localhost
```

### Issue: "OpenAI API key not found"

**Host Machine:**
```bash
export OPENAI_API_KEY="sk-your-key-here"
python run_evaluation.py
```

**Docker Container:**
```bash
# Pass from host
export OPENAI_API_KEY="sk-your-key-here"
docker-compose -f docker-compose.evaluation.yml run evaluation
```

---

## Recommendation

**For your project, use:**

1. **Development/Testing**: Host machine (faster iteration)
   ```bash
   python src/evaluation/run_evaluation.py --num-samples 5
   ```

2. **Production/Scheduled**: Docker (reproducibility)
   ```bash
   docker-compose -f docker-compose.evaluation.yml run evaluation
   ```

3. **CI/CD**: GitHub Actions without Docker (simpler)
   - Services as GitHub Actions services
   - Install Python dependencies directly
   - Run evaluation script

**Start with host machine** - only containerize if you need scheduled/automated runs!

---

## Summary

| Use Case | Recommended Approach |
|----------|---------------------|
| Quick test | Host: `python examples/simple_evaluation.py` |
| Development | Host: `python run_evaluation.py` |
| CI/CD | Host with GitHub Actions services |
| Scheduled evals | Docker: `docker-compose run evaluation` |
| Production pipeline | Docker: Integrated in compose stack |

**Bottom line:** Start with host machine. Add Docker only when you need it! 🚀

