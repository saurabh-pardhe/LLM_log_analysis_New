#!/usr/bin/env python3
"""
Scheduled evaluation service for continuous monitoring.
Runs evaluations periodically and exports metrics to dashboards.
"""

import asyncio
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from evaluation.dataset_generator import LogDatasetGenerator
from evaluation.evaluator import RAGASEvaluator
from evaluation.metrics_exporter import MetricsExporter

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ScheduledEvaluationService:
    """Run RAGAS evaluations on a schedule and export metrics."""

    def __init__(
        self,
        num_samples: int = 20,
        batch_size: int = 3,
        interval_hours: int = 6,
        prometheus_gateway: str = None,
    ):
        """
        Initialize scheduled evaluation service.

        Args:
            num_samples: Number of samples per evaluation
            batch_size: Batch size for agent runs
            interval_hours: Hours between evaluations
            prometheus_gateway: Prometheus Pushgateway URL
        """
        self.num_samples = num_samples
        self.batch_size = batch_size
        self.interval_seconds = interval_hours * 3600
        self.prometheus_gateway = prometheus_gateway or os.getenv(
            "PROMETHEUS_PUSHGATEWAY", "prometheus-pushgateway:9091"
        )

        # Initialize components
        self.dataset_generator = LogDatasetGenerator(
            qdrant_host=os.getenv("QDRANT_HOST", "qdrant"),
            qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
        )

        self.metrics_exporter = MetricsExporter(
            prometheus_gateway=self.prometheus_gateway,
            metrics_dir="evaluation_results/metrics",
        )

        self.agent = None
        self.evaluator = None

    def _initialize_agent(self):
        """Initialize LangGraph agent (lazy initialization)."""
        if self.agent is None:
            from api_agents.agents.agents import LogRAGLangGraphAgent, GraphConfig

            config = GraphConfig(
                qdrant_host=os.getenv("QDRANT_HOST", "qdrant"),
                qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
                clickhouse_host=os.getenv("CLICKHOUSE_HOST", "clickhouse"),
            )
            self.agent = LogRAGLangGraphAgent(config)
            self.evaluator = RAGASEvaluator(agent=self.agent)

    async def run_single_evaluation(self) -> dict:
        """
        Run a single evaluation cycle.

        Returns:
            Evaluation results dictionary
        """
        start_time = time.time()
        logger.info("="*60)
        logger.info("Starting scheduled evaluation")
        logger.info("="*60)

        try:
            # Generate dataset
            logger.info(f"Generating {self.num_samples} samples...")
            samples = self.dataset_generator.generate_dataset(
                num_samples=self.num_samples,
                levels=["ERROR", "WARN"],
                include_ground_truth=True,
            )

            if not samples:
                logger.warning("No samples generated. Skipping evaluation.")
                return {"error": "No samples generated"}

            # Initialize agent if needed
            self._initialize_agent()

            # Run evaluation
            logger.info("Running RAGAS evaluation...")
            results = await self.evaluator.evaluate_dataset(
                samples=samples,
                run_agent=True,
                batch_size=self.batch_size,
            )

            duration = time.time() - start_time

            # Export metrics
            logger.info("Exporting metrics...")
            self.metrics_exporter.export_metrics(
                results,
                duration_seconds=duration,
                job_name="rag_evaluation",
                instance=os.getenv("HOSTNAME", "default"),
            )

            # Log summary
            logger.info("\nEvaluation Summary:")
            for metric_name, stats in results.get("summary", {}).items():
                logger.info(f"  {metric_name}: {stats['mean']:.4f}")

            logger.info(f"\nEvaluation completed in {duration:.1f}s")
            logger.info("="*60)

            return results

        except Exception as e:
            logger.error(f"Evaluation failed: {e}", exc_info=True)
            return {"error": str(e)}

    async def run_forever(self):
        """Run evaluations continuously on schedule."""
        logger.info("Starting scheduled evaluation service")
        logger.info(f"  Samples per run: {self.num_samples}")
        logger.info(f"  Interval: {self.interval_seconds / 3600:.1f} hours")
        logger.info(f"  Prometheus gateway: {self.prometheus_gateway}")

        run_count = 0
        while True:
            run_count += 1
            logger.info(f"\n*** Evaluation run #{run_count} ***")

            try:
                await self.run_single_evaluation()
            except Exception as e:
                logger.error(f"Run failed: {e}", exc_info=True)

            # Wait for next interval
            next_run = datetime.now().timestamp() + self.interval_seconds
            next_run_time = datetime.fromtimestamp(next_run).strftime("%Y-%m-%d %H:%M:%S")
            logger.info(f"\nNext evaluation at: {next_run_time}")
            logger.info(f"Sleeping for {self.interval_seconds / 3600:.1f} hours...")

            await asyncio.sleep(self.interval_seconds)

    async def run_once(self):
        """Run a single evaluation and exit."""
        return await self.run_single_evaluation()


async def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Scheduled RAGAS evaluation service")
    parser.add_argument(
        "--num-samples",
        type=int,
        default=int(os.getenv("EVAL_NUM_SAMPLES", "20")),
        help="Number of samples per evaluation",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=int(os.getenv("EVAL_BATCH_SIZE", "3")),
        help="Batch size for agent runs",
    )
    parser.add_argument(
        "--interval-hours",
        type=float,
        default=float(os.getenv("EVAL_INTERVAL_HOURS", "6")),
        help="Hours between evaluations",
    )
    parser.add_argument(
        "--prometheus-gateway",
        type=str,
        default=os.getenv("PROMETHEUS_PUSHGATEWAY"),
        help="Prometheus Pushgateway URL",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit (no scheduling)",
    )

    args = parser.parse_args()

    # Validate LLM configuration
    use_ollama = os.getenv("RAGAS_LLM_PROVIDER", "openai").lower() == "ollama"
    
    if use_ollama:
        logger.info("Using Ollama for RAGAS evaluation")
        ollama_host = os.getenv("OLLAMA_HOST")
        if not ollama_host:
            logger.error("OLLAMA_HOST environment variable not set!")
            sys.exit(1)
    else:
        logger.info("Using OpenAI for RAGAS evaluation")
        if not os.getenv("OPENAI_API_KEY"):
            logger.error("OPENAI_API_KEY environment variable not set!")
            sys.exit(1)

    # Create service
    service = ScheduledEvaluationService(
        num_samples=args.num_samples,
        batch_size=args.batch_size,
        interval_hours=args.interval_hours,
        prometheus_gateway=args.prometheus_gateway,
    )

    # Run
    if args.once:
        logger.info("Running single evaluation (--once mode)")
        await service.run_once()
    else:
        logger.info("Running in continuous mode (use Ctrl+C to stop)")
        await service.run_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\nShutting down gracefully...")
        sys.exit(0)

