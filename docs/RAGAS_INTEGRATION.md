# RAGAS Integration - Complete Guide

This document provides a complete overview of the RAGAS evaluation system integrated into your Log Analysis RAG pipeline.

## 📁 Project Structure

```
src/evaluation/
├── __init__.py                           # Module exports
├── requirements.txt                      # RAGAS dependencies
├── dataset_generator.py                  # Generate test datasets from LogHub
├── evaluator.py                          # RAGAS evaluation runner
├── run_evaluation.py                     # Complete evaluation pipeline (CLI)
├── README.md                             # Detailed documentation
├── QUICKSTART.md                         # 5-minute quick start
└── examples/
    ├── __init__.py
    ├── simple_evaluation.py              # Quick test (5 samples)
    └── generate_dataset_only.py          # Dataset generation only
```

## 🎯 What is RAGAS?

**RAGAS** (Retrieval Augmented Generation Assessment) is a framework for evaluating RAG systems using LLM-as-judge metrics. It measures:

1. **Faithfulness** - Are answers grounded in retrieved contexts? (No hallucination)
2. **Answer Relevancy** - Do answers address the question?
3. **Context Precision** - Are retrieved documents relevant?
4. **Context Recall** - Were all relevant documents retrieved?

## 🚀 Getting Started

### 1. Quick Installation

```bash
cd src/evaluation
pip install -r requirements.txt
```

### 2. Set OpenAI API Key

RAGAS uses OpenAI GPT-4 as a judge:

```bash
export OPENAI_API_KEY="sk-your-api-key-here"
```

### 3. Run Your First Evaluation

**Option A: Simple test (5 samples)**
```bash
python examples/simple_evaluation.py
```

**Option B: Full evaluation (50 samples)**
```bash
python run_evaluation.py --num-samples 50
```

## 🔧 How It Works

### Architecture Integration

```
┌─────────────────────────────────────────────────────┐
│  1. Dataset Generator                               │
│     └─ Samples anomalous logs from Qdrant          │
│     └─ Generates questions from templates          │
│     └─ Creates ground truth answers                │
└─────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────┐
│  2. Your LangGraph Agent                            │
│     └─ Receives questions                           │
│     └─ Queries Qdrant (semantic search)            │
│     └─ Queries ClickHouse (structured data)        │
│     └─ Returns answer + contexts                   │
└─────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────┐
│  3. RAGAS Evaluator                                 │
│     └─ Compares answers to ground truth            │
│     └─ Evaluates context relevance                 │
│     └─ Computes metrics using GPT-4 judge          │
│     └─ Generates detailed report                   │
└─────────────────────────────────────────────────────┘
```

### Data Flow

```python
# 1. Sample logs from Qdrant
logs = sample_from_qdrant(num_samples=50, levels=["ERROR", "WARN"])

# 2. Generate questions
questions = [generate_question(log) for log in logs]

# 3. Run agent on each question
for question in questions:
    answer, contexts = await agent.run(question)
    
# 4. Evaluate with RAGAS
results = ragas.evaluate(
    questions=questions,
    answers=answers,
    contexts=contexts,
    ground_truths=ground_truths,
)
```

## 📊 Understanding Metrics

### Faithfulness (Factual Consistency)

**What it measures:** Are answers grounded in retrieved contexts?

**Example:**
- **Context:** "HDFS block blk_12345 is corrupted"
- **✅ Good Answer:** "Block blk_12345 in HDFS is corrupted"
- **❌ Bad Answer:** "HDFS has multiple corrupted blocks including blk_99999" (hallucination)

**Target Score:** >0.7

### Answer Relevancy

**What it measures:** Does the answer address the question?

**Example:**
- **Question:** "What caused the connection timeout?"
- **✅ Good Answer:** "Connection timeout was caused by network latency exceeding 30s"
- **❌ Bad Answer:** "There are multiple error types in the logs" (off-topic)

**Target Score:** >0.8

### Context Precision

**What it measures:** Are retrieved contexts relevant to the question?

**Example:**
- **Question:** "What HDFS errors occurred?"
- **✅ Good Contexts:** Top results are HDFS error logs
- **❌ Bad Contexts:** Top results are Spark info logs (noise)

**Target Score:** >0.7

### Context Recall

**What it measures:** Were all relevant contexts retrieved?

**Example:**
- **Ground Truth:** "Error occurred at 10:00 AM in HDFS and 10:05 AM in Spark"
- **✅ Good Retrieval:** Both HDFS and Spark error logs retrieved
- **❌ Bad Retrieval:** Only HDFS log retrieved (incomplete)

**Target Score:** >0.8

## 💡 Use Cases

### 1. Regression Testing

Add to CI/CD to catch quality degradation:

```yaml
# .github/workflows/rag_eval.yml
name: RAG Quality Check
on: [pull_request]
jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - run: python src/evaluation/run_evaluation.py --num-samples 20
      - run: python scripts/check_metrics.py  # Fail if metrics drop
```

### 2. A/B Testing

Compare different configurations:

```bash
# Test baseline
python run_evaluation.py --output-dir results/baseline

# Test with different embedding model
# (modify agent config)
python run_evaluation.py --output-dir results/new_model

# Compare results
python scripts/compare_results.py results/baseline results/new_model
```

### 3. Dataset Quality Analysis

Identify weak spots:

```bash
# Generate large dataset
python run_evaluation.py --num-samples 100

# Analyze results
# - Which question types perform worst?
# - Which log sources have low scores?
# - What patterns cause hallucination?
```

### 4. Continuous Monitoring

Weekly evaluation to track drift:

```bash
# Cron job: every Sunday at midnight
0 0 * * 0 python run_evaluation.py --num-samples 50 --output-dir weekly_results/$(date +\%Y\%m\%d)
```

## 🎨 Customization

### Add Custom Question Types

Edit `dataset_generator.py`:

```python
class LogDatasetGenerator:
    TEMPLATES = {
        # ... existing templates ...
        "performance": [
            "What is causing slow performance in {source_file}?",
            "Which component has the highest latency?",
        ],
    }
```

### Add Custom Metrics

Edit `evaluator.py`:

```python
from ragas.metrics import answer_correctness  # New metric

class RAGASEvaluator:
    def __init__(self, agent=None):
        self.metrics = [
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall,
            answer_correctness,  # Add custom metric
        ]
```

### Filter by Specific Datasets

Focus on specific log sources:

```bash
python run_evaluation.py \
  --num-samples 30 \
  --source-files HDFS.log Spark.log BGL.log \
  --levels ERROR CRITICAL
```

## 📈 Interpreting Results

### Example Output

```
RAGAS EVALUATION RESULTS
================================================================
Samples Evaluated: 50

FAITHFULNESS:
  Mean:  0.7850
  Min:   0.5000
  Max:   1.0000
  Count: 50

ANSWER_RELEVANCY:
  Mean:  0.8420
  Min:   0.6500
  Max:   0.9800
  Count: 50

CONTEXT_PRECISION:
  Mean:  0.7200
  Min:   0.4000
  Max:   0.9500
  Count: 50

CONTEXT_RECALL:
  Mean:  0.6800
  Min:   0.3000
  Max:   1.0000
  Count: 50
```

### Action Items Based on Scores

| Metric | Score | Issue | Fix |
|--------|-------|-------|-----|
| Faithfulness | <0.6 | High hallucination | Strengthen prompt: "Only use provided context" |
| Faithfulness | 0.6-0.7 | Moderate hallucination | Improve context formatting, add source attribution |
| Answer Relevancy | <0.7 | Off-topic responses | Better intent classification, refine system prompt |
| Context Precision | <0.6 | Noisy retrieval | Tune embedding model, adjust similarity threshold |
| Context Recall | <0.6 | Missing relevant logs | Increase top_k, expand time window |

## 🐛 Troubleshooting

### Issue: Low Faithfulness Scores

**Diagnosis:** Agent is hallucinating information not in contexts.

**Solutions:**
1. Strengthen system prompt in `agents.py`:
   ```python
   LOG_QUERY_SYSTEM_PROMPT = """
   You MUST only use information from the provided context.
   If the context doesn't contain the answer, say "I don't have enough information."
   """
   ```

2. Improve context quality (better retrieval)

3. Use chain-of-thought prompting

### Issue: Low Context Recall

**Diagnosis:** Agent is missing relevant logs during retrieval.

**Solutions:**
1. Increase `top_k` in agent config:
   ```python
   config = GraphConfig(
       qdrant_top_k=10,  # Increase from 5
   )
   ```

2. Expand time window:
   ```python
   config = GraphConfig(
       time_window_minutes=20,  # Increase from 10
   )
   ```

3. Check if logs are properly indexed in Qdrant

### Issue: "No samples generated"

**Diagnosis:** Qdrant collection is empty or unreachable.

**Solutions:**
```bash
# Check Qdrant is running
docker-compose ps qdrant

# Check collection exists
curl http://localhost:6333/collections

# Check collection has data
curl http://localhost:6333/collections/log_vectors

# Re-run log ingestion pipeline if empty
```

### Issue: OpenAI Rate Limits

**Diagnosis:** Evaluating too many samples too quickly.

**Solutions:**
1. Reduce batch size:
   ```bash
   python run_evaluation.py --batch-size 1  # Process one at a time
   ```

2. Add delays between batches (edit `evaluator.py`):
   ```python
   import asyncio
   await asyncio.sleep(1)  # 1 second delay
   ```

3. Use OpenAI organization with higher limits

## 📚 Best Practices

### 1. Start Small, Scale Up

```bash
# First run: 5 samples (validate setup)
python examples/simple_evaluation.py

# Second run: 20 samples (quick feedback)
python run_evaluation.py --num-samples 20

# Production: 50-100 samples (comprehensive)
python run_evaluation.py --num-samples 100
```

### 2. Version Your Datasets

```bash
evaluation_results/
├── v1_baseline_20260127.jsonl
├── v2_improved_prompt_20260128.jsonl
└── v3_new_embeddings_20260129.jsonl
```

### 3. Review Low-Scoring Samples

```python
# Load results and find worst performers
import json
with open("evaluation_results/results_*.json") as f:
    results = json.load(f)

# Analyze samples with faithfulness < 0.5
low_scores = [s for s in samples if s["faithfulness"] < 0.5]
# Manually review these samples
```

### 4. Ground Truth Quality Matters

The auto-generated ground truths are basic. For production:

1. Generate dataset with auto ground truths
2. Manually review and improve 10-20 key samples
3. Use these as your "golden set" for tracking

## 🔗 Integration Points

### With Grafana

Export metrics to Grafana for visualization:

```python
# Add to evaluator.py
import requests

def push_to_grafana(results):
    metrics = results["summary"]
    requests.post(
        "http://grafana:3000/api/metrics",
        json={
            "faithfulness": metrics["faithfulness"]["mean"],
            "answer_relevancy": metrics["answer_relevancy"]["mean"],
            "timestamp": time.time(),
        }
    )
```

### With MLflow

Track experiments:

```python
import mlflow

mlflow.start_run()
mlflow.log_params({"num_samples": 50, "top_k": 5})
mlflow.log_metrics(results["summary"])
mlflow.end_run()
```

## 📖 References

- **RAGAS Documentation:** https://docs.ragas.io/
- **RAGAS Paper:** https://arxiv.org/abs/2309.15217
- **Your Agent Code:** `src/api_agents/agents/agents.py`
- **Qdrant Client:** `src/db/qdrant/client.py`

## 🎓 Learning Path

1. **Week 1:** Run `simple_evaluation.py` to understand metrics
2. **Week 2:** Run full evaluation, analyze results
3. **Week 3:** Create custom question types for your domain
4. **Week 4:** Integrate into CI/CD pipeline

## 🤝 Contributing

To add features:

1. **New Metrics:** Add to `evaluator.py` from `ragas.metrics`
2. **New Question Types:** Add to `dataset_generator.py` TEMPLATES
3. **New Formats:** Add to `dataset_generator.save_dataset()`

## 📧 Support

- **RAGAS Issues:** https://github.com/explodinggradients/ragas/issues
- **Project Issues:** Open issue in your repo
- **Quick Questions:** Check QUICKSTART.md

---

**Next Steps:**
1. Read [QUICKSTART.md](src/evaluation/QUICKSTART.md) for immediate usage
2. Read [README.md](src/evaluation/README.md) for detailed documentation
3. Run `python examples/simple_evaluation.py` to get started

Happy evaluating! 🚀

