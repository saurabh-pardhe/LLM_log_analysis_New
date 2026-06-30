# RAGAS Evaluation - Quick Start Guide

Get up and running with RAGAS evaluation in 5 minutes! ⚡

## Prerequisites

1. **Running services:**
   ```bash
   # Start your services
   docker-compose up -d qdrant clickhouse
   ```

2. **Indexed logs in Qdrant:**
   - Your pipeline should have already indexed anomalous logs to Qdrant
   - Check: `curl http://localhost:6333/collections`

3. **OpenAI API key:**
   ```bash
   export OPENAI_API_KEY="sk-your-key-here"
   ```

## Installation

```bash
cd src/evaluation
pip install -r requirements.txt
```

## 🚀 Run Your First Evaluation (30 seconds)

```bash
# Simple evaluation with 5 samples
python examples/simple_evaluation.py
```

This will:
1. ✅ Sample 5 anomalous logs from Qdrant
2. ✅ Generate questions automatically
3. ✅ Run your LangGraph agent
4. ✅ Compute RAGAS metrics
5. ✅ Show results

Expected output:
```
RAGAS EVALUATION RESULTS
================================================================
Samples Evaluated: 5

FAITHFULNESS:
  Mean:  0.7850
  Min:   0.5000
  Max:   1.0000

ANSWER_RELEVANCY:
  Mean:  0.8420
  ...
```

## 📊 Full Evaluation (Production-ready)

```bash
# Generate 50 samples and evaluate
python run_evaluation.py --num-samples 50 --batch-size 5
```

Results saved to `evaluation_results/`:
- `dataset_*.jsonl` - Test questions
- `results_*.json` - Detailed scores
- `report_*.txt` - Human-readable summary

## 🎯 Common Use Cases

### 1. Test Specific Log Sources

```bash
python run_evaluation.py \
  --num-samples 30 \
  --source-files HDFS.log Spark.log \
  --levels ERROR CRITICAL
```

### 2. Generate Dataset Only (No Evaluation)

```bash
python examples/generate_dataset_only.py
```

Then review/edit the dataset before evaluation:
```bash
python run_evaluation.py --dataset evaluation_results/generated_dataset.jsonl
```

### 3. Evaluate Existing Dataset

```bash
python run_evaluation.py --dataset my_custom_dataset.jsonl
```

## 🔍 Understanding Results

| Metric | What it Measures | Good Score |
|--------|-----------------|------------|
| **Faithfulness** | No hallucination (answers match retrieved logs) | >0.7 |
| **Answer Relevancy** | Answers address the question | >0.8 |
| **Context Precision** | Retrieved logs are relevant | >0.7 |
| **Context Recall** | All relevant logs retrieved | >0.8 |

## 🐛 Troubleshooting

### "No samples generated"
```bash
# Check if Qdrant has data
curl http://localhost:6333/collections/log_vectors

# If empty, run your log ingestion pipeline first
```

### "Agent initialization failed"
```bash
# Check all services are running
docker-compose ps

# Test Ollama connection
curl http://gpu6.fin.uni-magdeburg.de
```

### "OpenAI API key not found"
```bash
export OPENAI_API_KEY="sk-your-key-here"
# or add to your .env file
```

## 📈 Next Steps

1. **Review the full README**: `src/evaluation/README.md`
2. **Customize question types**: Edit `dataset_generator.py`
3. **Add custom metrics**: Extend `evaluator.py`
4. **CI/CD Integration**: See README for GitHub Actions example

## 💡 Pro Tips

- Start with **5-10 samples** to validate your setup
- Use **--batch-size 3** for faster evaluation (processes 3 questions concurrently)
- Filter by **--source-files** to focus on specific systems (HDFS, Spark, etc.)
- Review **ground_truth** in generated datasets to improve quality

## 📚 Examples

All examples are in `src/evaluation/examples/`:
- `simple_evaluation.py` - Quick 5-sample test
- `generate_dataset_only.py` - Dataset generation without evaluation

## 🎉 That's It!

You now have a working RAGAS evaluation pipeline. Happy evaluating! 🚀

For questions, check the full [README.md](README.md) or open an issue.

