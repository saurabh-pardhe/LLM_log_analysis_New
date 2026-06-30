"""
Dataset generator for RAGAS evaluation.
Samples anomalous logs from LogHub datasets and generates question-answer pairs.
"""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from qdrant_client import QdrantClient, models


@dataclass
class EvaluationSample:
    """Single evaluation sample for RAGAS."""
    question: str
    ground_truth: Optional[str] = None
    contexts: Optional[List[str]] = None
    answer: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class LogDatasetGenerator:
    """Generate evaluation datasets from LogHub anomalous logs."""

    # Question templates for different query types
    TEMPLATES = {
        "what_happened": [
            "What error occurred in {source_file}?",
            "What is the meaning of this log message: {message_snippet}?",
            "What happened around {timestamp}?",
            "Explain this error: {message_snippet}",
        ],
        "when": [
            "When did {error_type} errors occur in {source_file}?",
            "What time did this error appear: {message_snippet}?",
            "Show me the timeline of errors in {source_file}",
        ],
        "frequency": [
            "How many times did this error occur: {message_snippet}?",
            "What is the frequency of {error_type} errors?",
            "Count the occurrences of errors in {source_file}",
        ],
        "similarity": [
            "Find logs similar to: {message_snippet}",
            "What other errors are related to {error_type}?",
            "Show me errors similar to this one: {message_snippet}",
        ],
        "troubleshooting": [
            "What caused the {error_type} error in {source_file}?",
            "How do I fix this error: {message_snippet}?",
            "What is the root cause of failures in {source_file}?",
        ],
    }

    def __init__(
        self,
        qdrant_host: str = "qdrant",
        qdrant_port: int = 6333,
        qdrant_collection: str = "log_vectors",
        datasets_path: Optional[str] = None,
    ):
        """
        Initialize dataset generator.

        Args:
            qdrant_host: Qdrant host
            qdrant_port: Qdrant port
            qdrant_collection: Collection name
            datasets_path: Path to LogHub datasets (defaults to datasets/raw)
        """
        self.qdrant_client = QdrantClient(host=qdrant_host, port=qdrant_port)
        self.collection = qdrant_collection
        self.datasets_path = Path(datasets_path or "datasets/raw")

    def sample_from_qdrant(
        self,
        num_samples: int = 50,
        source_files: Optional[List[str]] = None,
        levels: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Sample anomalous logs from Qdrant.

        Args:
            num_samples: Number of samples to retrieve
            source_files: Filter by source files (e.g., ["HDFS.log", "Spark.log"])
            levels: Filter by log levels (e.g., ["ERROR", "WARN"])

        Returns:
            List of log payloads
        """
        filters = []
        
        if source_files:
            filters.append(
                models.FieldCondition(
                    key="source_file",
                    match=models.MatchAny(any=source_files)
                )
            )
        
        if levels:
            filters.append(
                models.FieldCondition(
                    key="level",
                    match=models.MatchAny(any=levels)
                )
            )

        filter_obj = models.Filter(must=filters) if filters else None

        try:
            # Scroll through collection to get diverse samples
            points, _ = self.qdrant_client.scroll(
                collection_name=self.collection,
                scroll_filter=filter_obj,
                limit=num_samples * 2,  # Get more than needed for diversity
                with_payload=True,
                with_vectors=False,
            )

            # Randomly sample to avoid bias
            if len(points) > num_samples:
                points = random.sample(points, num_samples)

            return [p.payload for p in points if p.payload]

        except Exception as e:
            print(f"Warning: Failed to sample from Qdrant: {e}")
            return []

    def generate_question(
        self,
        log_payload: Dict[str, Any],
        question_type: Optional[str] = None,
    ) -> str:
        """
        Generate a question based on log payload.

        Args:
            log_payload: Log data from Qdrant
            question_type: Type of question (what_happened, when, frequency, similarity, troubleshooting)

        Returns:
            Generated question string
        """
        if question_type is None:
            question_type = random.choice(list(self.TEMPLATES.keys()))

        template = random.choice(self.TEMPLATES[question_type])
        
        # Extract info from payload
        message = log_payload.get("message", "")
        source_file = log_payload.get("source_file", "unknown")
        timestamp = log_payload.get("timestamp", "")
        level = log_payload.get("level", "ERROR")

        # Truncate message for snippet
        message_snippet = message[:100] + "..." if len(message) > 100 else message

        # Infer error type from message
        error_type = "connection" if "connection" in message.lower() else \
                     "timeout" if "timeout" in message.lower() else \
                     "permission" if "permission" in message.lower() else \
                     "null pointer" if "null" in message.lower() else \
                     level.lower()

        # Fill template
        question = template.format(
            message_snippet=message_snippet,
            source_file=source_file.split("/")[-1],  # Get filename only
            timestamp=timestamp,
            error_type=error_type,
        )

        return question

    def generate_ground_truth(
        self,
        log_payload: Dict[str, Any],
        question: str,
    ) -> str:
        """
        Generate ground truth answer based on log payload and question.

        Args:
            log_payload: Log data from Qdrant
            question: Generated question

        Returns:
            Ground truth answer (simplified - ideally human-labeled)
        """
        message = log_payload.get("message", "")
        source_file = log_payload.get("source_file", "unknown")
        timestamp = log_payload.get("timestamp", "")
        level = log_payload.get("level", "ERROR")
        trace_id = log_payload.get("trace_id", "")

        # Simple ground truth based on question type
        question_lower = question.lower()

        if "what" in question_lower and ("error" in question_lower or "happened" in question_lower):
            return (
                f"At {timestamp}, a {level} level log was recorded in {source_file}. "
                f"The message indicates: {message[:200]}"
            )
        
        elif "when" in question_lower:
            return f"This error occurred at {timestamp} in {source_file}."
        
        elif "how many" in question_lower or "frequency" in question_lower:
            return f"This specific error pattern appears in the logs. Check the {source_file} file for exact counts."
        
        elif "similar" in question_lower or "related" in question_lower:
            return f"Similar errors can be found by searching for the same error pattern in {source_file} or related log files."
        
        elif "cause" in question_lower or "fix" in question_lower or "root cause" in question_lower:
            return (
                f"The error in {source_file} at {timestamp} needs investigation. "
                f"Check the trace_id {trace_id} for related context and timeline of events."
            )
        
        else:
            return f"Log entry from {source_file} at {timestamp}: {message[:200]}"

    def generate_dataset(
        self,
        num_samples: int = 50,
        source_files: Optional[List[str]] = None,
        levels: Optional[List[str]] = None,
        question_types: Optional[List[str]] = None,
        include_ground_truth: bool = True,
    ) -> List[EvaluationSample]:
        """
        Generate complete evaluation dataset.

        Args:
            num_samples: Number of samples to generate
            source_files: Filter by source files
            levels: Filter by log levels
            question_types: Types of questions to generate
            include_ground_truth: Whether to generate ground truth answers

        Returns:
            List of EvaluationSample objects
        """
        # Sample logs from Qdrant
        logs = self.sample_from_qdrant(
            num_samples=num_samples,
            source_files=source_files,
            levels=levels or ["ERROR", "WARN", "CRITICAL"],
        )

        if not logs:
            print("Warning: No logs retrieved from Qdrant. Ensure logs are indexed.")
            return []

        samples = []
        available_types = question_types or list(self.TEMPLATES.keys())

        for log_payload in logs:
            # Generate question
            q_type = random.choice(available_types)
            question = self.generate_question(log_payload, q_type)

            # Generate ground truth
            ground_truth = None
            if include_ground_truth:
                ground_truth = self.generate_ground_truth(log_payload, question)

            # Create sample
            sample = EvaluationSample(
                question=question,
                ground_truth=ground_truth,
                contexts=None,  # Will be filled during evaluation
                answer=None,  # Will be filled during evaluation
                metadata={
                    "question_type": q_type,
                    "source_file": log_payload.get("source_file"),
                    "log_level": log_payload.get("level"),
                    "timestamp": log_payload.get("timestamp"),
                    "trace_id": log_payload.get("trace_id"),
                }
            )
            samples.append(sample)

        print(f"Generated {len(samples)} evaluation samples")
        return samples

    def save_dataset(
        self,
        samples: List[EvaluationSample],
        output_path: str,
        format: str = "jsonl",
    ) -> None:
        """
        Save dataset to file.

        Args:
            samples: List of evaluation samples
            output_path: Output file path
            format: Output format (jsonl or csv)
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if format == "jsonl":
            with open(output_path, "w") as f:
                for sample in samples:
                    data = {
                        "question": sample.question,
                        "ground_truth": sample.ground_truth,
                        "contexts": sample.contexts,
                        "answer": sample.answer,
                        "metadata": sample.metadata,
                    }
                    f.write(json.dumps(data) + "\n")
            print(f"Saved {len(samples)} samples to {output_path}")

        elif format == "csv":
            data = []
            for sample in samples:
                data.append({
                    "question": sample.question,
                    "ground_truth": sample.ground_truth,
                    "contexts": json.dumps(sample.contexts) if sample.contexts else None,
                    "answer": sample.answer,
                    "metadata": json.dumps(sample.metadata) if sample.metadata else None,
                })
            df = pd.DataFrame(data)
            df.to_csv(output_path, index=False)
            print(f"Saved {len(samples)} samples to {output_path}")

        else:
            raise ValueError(f"Unsupported format: {format}")

    @staticmethod
    def load_dataset(input_path: str) -> List[EvaluationSample]:
        """
        Load dataset from file.

        Args:
            input_path: Input file path

        Returns:
            List of EvaluationSample objects
        """
        input_path = Path(input_path)
        samples = []

        if input_path.suffix == ".jsonl":
            with open(input_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    sample = EvaluationSample(
                        question=data["question"],
                        ground_truth=data.get("ground_truth"),
                        contexts=data.get("contexts"),
                        answer=data.get("answer"),
                        metadata=data.get("metadata"),
                    )
                    samples.append(sample)

        elif input_path.suffix == ".csv":
            df = pd.read_csv(input_path)
            for _, row in df.iterrows():
                sample = EvaluationSample(
                    question=row["question"],
                    ground_truth=row.get("ground_truth"),
                    contexts=json.loads(row["contexts"]) if pd.notna(row.get("contexts")) else None,
                    answer=row.get("answer"),
                    metadata=json.loads(row["metadata"]) if pd.notna(row.get("metadata")) else None,
                )
                samples.append(sample)

        print(f"Loaded {len(samples)} samples from {input_path}")
        return samples


if __name__ == "__main__":
    # Example usage
    generator = LogDatasetGenerator(
        qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
        qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
    )

    # Generate dataset
    samples = generator.generate_dataset(
        num_samples=20,
        levels=["ERROR", "WARN"],
        include_ground_truth=True,
    )

    # Save dataset
    generator.save_dataset(
        samples,
        output_path="evaluation_dataset.jsonl",
        format="jsonl",
    )

