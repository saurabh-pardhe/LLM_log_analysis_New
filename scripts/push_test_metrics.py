#!/usr/bin/env python3
"""Push test RAGAS metrics to Prometheus for Grafana visualization."""

from prometheus_client import CollectorRegistry, Gauge, push_to_gateway
import time

def main():
    registry = CollectorRegistry()
    
    # Create metric gauges
    faithfulness = Gauge('rag_faithfulness_score', 'RAG faithfulness', ['job', 'instance'], registry=registry)
    answer_relevancy = Gauge('rag_answer_relevancy_score', 'Answer relevancy', ['job', 'instance'], registry=registry)
    context_precision = Gauge('rag_context_precision_score', 'Context precision', ['job', 'instance'], registry=registry)
    context_recall = Gauge('rag_context_recall_score', 'Context recall', ['job', 'instance'], registry=registry)
    samples = Gauge('rag_evaluation_samples_total', 'Samples evaluated', ['job', 'instance'], registry=registry)
    duration = Gauge('rag_evaluation_duration_seconds', 'Duration', ['job', 'instance'], registry=registry)
    timestamp_gauge = Gauge('rag_evaluation_last_run_timestamp', 'Last run', ['job', 'instance'], registry=registry)
    
    # Set test values (good typical scores)
    labels = {'job': 'rag_evaluation', 'instance': 'demo'}
    faithfulness.labels(**labels).set(0.85)
    answer_relevancy.labels(**labels).set(0.88)
    context_precision.labels(**labels).set(0.75)
    context_recall.labels(**labels).set(0.72)
    samples.labels(**labels).set(20)
    duration.labels(**labels).set(45.5)
    timestamp_gauge.labels(**labels).set(time.time())
    
    # Push to Prometheus Pushgateway
    try:
        push_to_gateway('localhost:9091', job='rag_evaluation', registry=registry)
        print("✓ Test metrics pushed successfully!")
        print("\nMetrics:")
        print(f"  Faithfulness: 0.85")
        print(f"  Answer Relevancy: 0.88")
        print(f"  Context Precision: 0.75")
        print(f"  Context Recall: 0.72")
        print(f"\nRefresh Grafana: http://localhost:3000/d/rag-evaluation")
    except Exception as e:
        print(f"✗ Failed to push metrics: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())

