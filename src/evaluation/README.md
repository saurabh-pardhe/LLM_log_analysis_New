# RAGAS Evaluation for Log Analysis RAG System

This module provides comprehensive evaluation of the Log Analysis RAG system using [RAGAS](https://github.com/explodinggradients/ragas) (Retrieval Augmented Generation Assessment).

## 📋 Overview

The evaluation pipeline consists of:

1. **Dataset Generator** - Samples anomalous logs from Qdrant and generates question-answer pairs
2. **RAGAS Evaluator** - Runs your LangGraph agent and computes RAG quality metrics
3. **Results Analysis** - Provides detailed reports on system performance

## 🎯 RAGAS Metrics

The system evaluates four key metrics:

| Metric | Description | Range | Target |
|--------|-------------|-------|--------|
| **Faithfulness** | Answers are grounded in retrieved contexts (no hallucination) | 0-1 | >0.7 |
| **Answer Relevancy** | Answers actually address the user's question | 0-1 | >0.8 |
| **Context Precision** | Retrieved logs are relevant to the question | 0-1 | >0.7 |
| **Context Recall** | All relevant logs were retrieved | 0-1 | >0.8 |

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd src/evaluation
pip install -r requirements.txt
```

### 2. Set OpenAI API Key

RAGAS uses OpenAI's GPT-4 as an LLM judge for evaluation:

```bash
export OPENAI_API_KEY="your-api-key-here"
```

### 3. Run Evaluation

**Basic usage (generates 20 samples automatically):**

```bash
python run_evaluation.py
```

**Advanced usage:**

```bash
python run_evaluation.py \
  --num-samples 50 \
  --levels ERROR WARN CRITICAL \
  --batch-size 5 \
  --output-dir my_evaluation_results \
  --qdrant-host localhost \
  --qdrant-port 6333
```

**Evaluate from existing dataset:**

```bash
python run_evaluation.py \
  --dataset evaluation_results/dataset_20260127_143022.jsonl \
  --batch-size 3
```

## 📁 Output Files

After running evaluation, you'll get:

```
evaluation_results/
├── dataset_20260127_143022.jsonl              # Generated test questions
├── samples_with_answers_20260127_143022.jsonl # Questions + agent answers
├── results_20260127_143022.json               # Detailed RAGAS scores
└── report_20260127_143022.txt                 # Human-readable summary
```

## 🔧 Usage Examples

### Example 1: Generate Dataset Only

```python
from evaluation.dataset_generator import LogDatasetGenerator

generator = LogDatasetGenerator(
    qdrant_host="localhost",
    qdrant_port=6333,
)

# Generate 30 samples from HDFS and Spark logs
samples = generator.generate_dataset(
    num_samples=30,
    source_files=["HDFS.log", "Spark.log"],
    levels=["ERROR", "CRITICAL"],
    include_ground_truth=True,
)

# Save dataset
generator.save_dataset(samples, "my_dataset.jsonl")
```

### Example 2: Evaluate Existing Dataset

```python
import asyncio
from evaluation.evaluator import RAGASEvaluator
from evaluation.dataset_generator import LogDatasetGenerator
from api_agents.agents.agents import LogRAGLangGraphAgent, GraphConfig

# Load dataset
samples = LogDatasetGenerator.load_dataset("my_dataset.jsonl")

# Initialize agent
config = GraphConfig()
agent = LogRAGLangGraphAgent(config)

# Run evaluation
evaluator = RAGASEvaluator(agent=agent)
results = asyncio.run(
    evaluator.evaluate_dataset(samples, run_agent=True, batch_size=3)
)

# Print results
evaluator.print_results(results)
```

### Example 3: Custom Question Types

```python
from evaluation.dataset_generator import LogDatasetGenerator

generator = LogDatasetGenerator()

# Generate only troubleshooting and similarity questions
samples = generator.generate_dataset(
    num_samples=20,
    question_types=["troubleshooting", "similarity"],
    levels=["ERROR"],
)

generator.save_dataset(samples, "troubleshooting_dataset.jsonl")
```

## 🎨 Question Types

The dataset generator supports 5 question types:

1. **`what_happened`** - "What error occurred in HDFS.log?"
2. **`when`** - "When did connection errors occur?"
3. **`frequency`** - "How many times did this error occur?"
4. **`similarity`** - "Find logs similar to this error"
5. **`troubleshooting`** - "What caused this error? How do I fix it?"

## 🔍 Interpreting Results

### Example Output

```
RAGAS EVALUATION RESULTS
================================================================

Samples Evaluated: 20

Metric Summary:
----------------------------------------------------------------

FAITHFULNESS:
  Mean:  0.7850
  Min:   0.5000
  Max:   1.0000
  Count: 20

ANSWER_RELEVANCY:
  Mean:  0.8420
  Min:   0.6500
  Max:   0.9800
  Count: 20
```

### What Do These Scores Mean?

- **Faithfulness 0.78**: Your agent's answers are 78% grounded in retrieved logs (good, but some hallucination)
- **Answer Relevancy 0.84**: Answers are relevant to questions 84% of the time (excellent)
- **Context Precision 0.72**: Retrieved logs are relevant 72% of the time (acceptable)
- **Context Recall 0.65**: Missing some relevant logs (needs improvement)

### Improvement Actions

| Score < Target | Likely Issue | Fix |
|----------------|--------------|-----|
| Low Faithfulness | Agent hallucinating | Improve prompt: "Only use provided context" |
| Low Answer Relevancy | Agent off-topic | Better intent classification |
| Low Context Precision | Noisy retrieval | Tune embedding model, adjust top_k |
| Low Context Recall | Missing relevant logs | Increase retrieval window, check indexing |

## 🛠️ Configuration

### Environment Variables

```bash
# Qdrant connection
export QDRANT_HOST=localhost
export QDRANT_PORT=6333
export QDRANT_COLLECTION=log_vectors

# ClickHouse connection
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_PORT=8123
export CLICKHOUSE_DATABASE=default

# OpenAI for RAGAS
export OPENAI_API_KEY=sk-...

# Agent configuration
export OLLAMA_HOST=
export OLLAMA_USER=
export OLLAMA_PASS=
```

### Command Line Options

```bash
python run_evaluation.py --help
```

Key options:
- `--dataset`: Use existing dataset file
- `--num-samples`: Number of samples to generate (default: 20)
- `--levels`: Log levels to include (default: ERROR WARN)
- `--source-files`: Filter by specific log files
- `--batch-size`: Concurrent agent runs (default: 3)
- `--skip-agent`: Skip agent run (use pre-populated answers)

## 📊 CI/CD Integration

### GitHub Actions Example

```yaml
name: RAG Evaluation

on:
  pull_request:
  schedule:
    - cron: '0 0 * * 0'  # Weekly

jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Start services
        run: docker-compose up -d
      
      - name: Run RAGAS evaluation
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: |
          pip install -r src/evaluation/requirements.txt
          python src/evaluation/run_evaluation.py --num-samples 10
      
      - name: Upload results
        uses: actions/upload-artifact@v3
        with:
          name: evaluation-results
          path: evaluation_results/
```

## 🐛 Troubleshooting

### Issue: "No samples generated"

**Solution**: Ensure Qdrant is running and has indexed logs
```bash
docker-compose ps  # Check if qdrant is running
curl http://localhost:6333/collections  # Check collections
```

### Issue: "OpenAI API key not found"

**Solution**: Set the environment variable
```bash
export OPENAI_API_KEY="sk-your-key-here"
```

### Issue: "Agent initialization failed"

**Solution**: Ensure all services are running
```bash
docker-compose up -d qdrant clickhouse
# Check if Ollama proxy is accessible
curl http://gpu6.fin.uni-magdeburg.de
```

### Issue: "RAGAS evaluation failed"

**Solution**: Check OpenAI API quota and connectivity
```bash
# Test OpenAI connection
python -c "from openai import OpenAI; client = OpenAI(); print(client.models.list())"
```

## 📚 References

- [RAGAS Documentation](https://docs.ragas.io/)
- [RAGAS Paper](https://arxiv.org/abs/2309.15217)
- [Evaluation Best Practices](https://docs.ragas.io/en/latest/concepts/metrics/index.html)

## 🤝 Contributing

To add custom metrics:

1. Import from RAGAS: `from ragas.metrics import your_metric`
2. Pass to evaluator: `RAGASEvaluator(metrics=[your_metric])`

To add custom question templates:

1. Edit `dataset_generator.py`
2. Add to `LogDatasetGenerator.TEMPLATES` dict
3. Regenerate dataset

## 📧 Support

For issues specific to:
- RAGAS metrics: Check [RAGAS issues](https://github.com/explodinggradients/ragas/issues)
- Log pipeline: Check your project documentation
- This evaluation module: Open an issue in your repo

