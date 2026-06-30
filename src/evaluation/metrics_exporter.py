"""
Export RAGAS evaluation metrics to Prometheus and other systems.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

try:
    from prometheus_client import CollectorRegistry, Gauge, push_to_gateway
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


class MetricsExporter:
    """Export evaluation metrics to various monitoring systems."""

    def __init__(
        self,
        prometheus_gateway: Optional[str] = None,
        metrics_dir: Optional[str] = None,
    ):
        """
        Initialize metrics exporter.

        Args:
            prometheus_gateway: Prometheus Pushgateway URL (e.g., "localhost:9091")
            metrics_dir: Directory to save JSON metrics (default: evaluation_results/metrics)
        """
        self.prometheus_gateway = prometheus_gateway or os.getenv("PROMETHEUS_PUSHGATEWAY")
        self.metrics_dir = Path(metrics_dir or "evaluation_results/metrics")
        self.metrics_dir.mkdir(parents=True, exist_ok=True)

        # Initialize Prometheus metrics
        if PROMETHEUS_AVAILABLE and self.prometheus_gateway:
            self.registry = CollectorRegistry()
            self._init_prometheus_metrics()
        else:
            self.registry = None

    def _init_prometheus_metrics(self) -> None:
        """Initialize Prometheus metric gauges."""
        self.faithfulness_gauge = Gauge(
            'rag_faithfulness_score',
            'RAG system faithfulness score (0-1)',
            ['job', 'instance'],
            registry=self.registry
        )
        self.answer_relevancy_gauge = Gauge(
            'rag_answer_relevancy_score',
            'RAG system answer relevancy score (0-1)',
            ['job', 'instance'],
            registry=self.registry
        )
        self.context_precision_gauge = Gauge(
            'rag_context_precision_score',
            'RAG system context precision score (0-1)',
            ['job', 'instance'],
            registry=self.registry
        )
        self.context_recall_gauge = Gauge(
            'rag_context_recall_score',
            'RAG system context recall score (0-1)',
            ['job', 'instance'],
            registry=self.registry
        )
        self.samples_evaluated_gauge = Gauge(
            'rag_evaluation_samples_total',
            'Number of samples evaluated',
            ['job', 'instance'],
            registry=self.registry
        )
        self.evaluation_duration_gauge = Gauge(
            'rag_evaluation_duration_seconds',
            'Duration of evaluation run in seconds',
            ['job', 'instance'],
            registry=self.registry
        )
        self.last_evaluation_timestamp = Gauge(
            'rag_evaluation_last_run_timestamp',
            'Timestamp of last evaluation run',
            ['job', 'instance'],
            registry=self.registry
        )

    def export_metrics(
        self,
        results: Dict[str, Any],
        duration_seconds: Optional[float] = None,
        job_name: str = "rag_evaluation",
        instance: str = "default",
    ) -> None:
        """
        Export metrics to all configured systems.

        Args:
            results: RAGAS evaluation results dictionary
            duration_seconds: Evaluation duration in seconds
            job_name: Job name for Prometheus
            instance: Instance identifier
        """
        timestamp = datetime.now()
        
        # Extract metric values
        summary = results.get("summary", {})
        
        metrics_data = {
            "timestamp": timestamp.isoformat(),
            "job_name": job_name,
            "instance": instance,
            "samples_evaluated": results.get("samples_evaluated", 0),
            "duration_seconds": duration_seconds,
            "metrics": {}
        }

        # Extract each metric
        for metric_name, stats in summary.items():
            if stats:
                metrics_data["metrics"][metric_name] = {
                    "mean": stats.get("mean", 0),
                    "min": stats.get("min", 0),
                    "max": stats.get("max", 0),
                    "count": stats.get("count", 0),
                }

        # Export to Prometheus
        if self.registry and self.prometheus_gateway:
            self._export_to_prometheus(metrics_data, job_name, instance)

        # Export to JSON
        self._export_to_json(metrics_data)

        # Export to InfluxDB line protocol (for optional InfluxDB integration)
        self._export_to_influxdb_format(metrics_data)

    def _export_to_prometheus(
        self,
        metrics_data: Dict[str, Any],
        job_name: str,
        instance: str,
    ) -> None:
        """Export metrics to Prometheus Pushgateway."""
        if not PROMETHEUS_AVAILABLE:
            print("Warning: prometheus_client not installed")
            return

        try:
            # Set gauge values
            metrics = metrics_data.get("metrics", {})
            labels = {'job': job_name, 'instance': instance}

            if "faithfulness" in metrics:
                self.faithfulness_gauge.labels(**labels).set(
                    metrics["faithfulness"]["mean"]
                )
            
            if "answer_relevancy" in metrics:
                self.answer_relevancy_gauge.labels(**labels).set(
                    metrics["answer_relevancy"]["mean"]
                )
            
            if "context_precision" in metrics:
                self.context_precision_gauge.labels(**labels).set(
                    metrics["context_precision"]["mean"]
                )
            
            if "context_recall" in metrics:
                self.context_recall_gauge.labels(**labels).set(
                    metrics["context_recall"]["mean"]
                )
            
            self.samples_evaluated_gauge.labels(**labels).set(
                metrics_data.get("samples_evaluated", 0)
            )
            
            if metrics_data.get("duration_seconds"):
                self.evaluation_duration_gauge.labels(**labels).set(
                    metrics_data["duration_seconds"]
                )
            
            self.last_evaluation_timestamp.labels(**labels).set(time.time())

            # Push to gateway
            push_to_gateway(
                self.prometheus_gateway,
                job=job_name,
                registry=self.registry
            )
            
            print(f"✓ Metrics pushed to Prometheus at {self.prometheus_gateway}")

        except Exception as e:
            print(f"Warning: Failed to push to Prometheus: {e}")

    def _export_to_json(self, metrics_data: Dict[str, Any]) -> None:
        """Export metrics to JSON file (for Grafana JSON datasource)."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save individual run
        json_path = self.metrics_dir / f"metrics_{timestamp}.json"
        with open(json_path, "w") as f:
            json.dump(metrics_data, f, indent=2)
        
        # Update latest metrics
        latest_path = self.metrics_dir / "latest.json"
        with open(latest_path, "w") as f:
            json.dump(metrics_data, f, indent=2)
        
        # Append to historical log
        history_path = self.metrics_dir / "history.jsonl"
        with open(history_path, "a") as f:
            f.write(json.dumps(metrics_data) + "\n")
        
        print(f"✓ Metrics saved to {json_path}")

    def _export_to_influxdb_format(self, metrics_data: Dict[str, Any]) -> None:
        """Export metrics in InfluxDB line protocol format."""
        lines = []
        timestamp_ns = int(time.time() * 1e9)
        
        job_name = metrics_data.get("job_name", "rag_evaluation")
        instance = metrics_data.get("instance", "default")
        
        for metric_name, stats in metrics_data.get("metrics", {}).items():
            if stats:
                # Create InfluxDB line protocol
                line = (
                    f"rag_evaluation,job={job_name},instance={instance},"
                    f"metric={metric_name} "
                    f"mean={stats['mean']},min={stats['min']},max={stats['max']},"
                    f"count={stats['count']} {timestamp_ns}"
                )
                lines.append(line)
        
        # Save to file
        influx_path = self.metrics_dir / "metrics.influx"
        with open(influx_path, "w") as f:
            f.write("\n".join(lines))
        
        print(f"✓ InfluxDB format saved to {influx_path}")

    def get_historical_metrics(self, limit: int = 100) -> list[Dict[str, Any]]:
        """
        Load historical metrics from JSON log.

        Args:
            limit: Maximum number of records to return

        Returns:
            List of historical metric records
        """
        history_path = self.metrics_dir / "history.jsonl"
        
        if not history_path.exists():
            return []
        
        metrics = []
        with open(history_path, "r") as f:
            for line in f:
                if line.strip():
                    metrics.append(json.loads(line))
        
        return metrics[-limit:]


def export_to_grafana_json(results: Dict[str, Any], output_path: str) -> None:
    """
    Export metrics in Grafana JSON API format.

    Args:
        results: RAGAS evaluation results
        output_path: Output file path
    """
    timestamp_ms = int(time.time() * 1000)
    summary = results.get("summary", {})
    
    # Format for Grafana SimpleJSON datasource
    grafana_data = []
    
    for metric_name, stats in summary.items():
        if stats:
            grafana_data.append({
                "target": f"{metric_name}_mean",
                "datapoints": [[stats["mean"], timestamp_ms]]
            })
            grafana_data.append({
                "target": f"{metric_name}_min",
                "datapoints": [[stats["min"], timestamp_ms]]
            })
            grafana_data.append({
                "target": f"{metric_name}_max",
                "datapoints": [[stats["max"], timestamp_ms]]
            })
    
    with open(output_path, "w") as f:
        json.dump(grafana_data, f, indent=2)
    
    print(f"✓ Grafana JSON export saved to {output_path}")


if __name__ == "__main__":
    # Example usage
    example_results = {
        "summary": {
            "faithfulness": {"mean": 0.85, "min": 0.6, "max": 1.0, "count": 20},
            "answer_relevancy": {"mean": 0.88, "min": 0.7, "max": 0.98, "count": 20},
            "context_precision": {"mean": 0.75, "min": 0.5, "max": 0.95, "count": 20},
            "context_recall": {"mean": 0.72, "min": 0.4, "max": 1.0, "count": 20},
        },
        "samples_evaluated": 20,
    }
    
    exporter = MetricsExporter(
        prometheus_gateway="localhost:9091",
        metrics_dir="evaluation_results/metrics"
    )
    
    exporter.export_metrics(example_results, duration_seconds=120.5)
    print("\nExample export complete!")

