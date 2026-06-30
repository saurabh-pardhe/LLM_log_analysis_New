"""
RAGAS evaluator for Log Analysis RAG system.
Integrates with LangGraph agent and computes RAG metrics.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List, Optional

from datasets import Dataset
from ragas import evaluate
from ragas.metrics import (
    answer_relevancy,
    context_precision,
    context_recall,
    faithfulness,
)
from tqdm import tqdm

from .dataset_generator import EvaluationSample


class RAGASEvaluator:
    """Evaluate RAG system using RAGAS metrics."""

    def __init__(
        self,
        agent=None,
        metrics: Optional[List[Any]] = None,
        openai_api_key: Optional[str] = None,
        use_ollama: bool = None,
        ollama_model: str = None,
    ):
        """
        Initialize RAGAS evaluator.

        Args:
            agent: LangGraph agent instance (LogRAGLangGraphAgent)
            metrics: List of RAGAS metrics to evaluate (defaults to all)
            openai_api_key: OpenAI API key for RAGAS LLM judge (uses env var if not provided)
            use_ollama: Use Ollama instead of OpenAI (defaults to checking RAGAS_LLM_PROVIDER env)
            ollama_model: Ollama model to use (defaults to RAGAS_LLM_MODEL env or mistral:7b)
        """
        self.agent = agent
        self.metrics = metrics or [
            faithfulness,
            answer_relevancy,
            context_precision,
            context_recall,
        ]
        
        # Determine LLM provider
        if use_ollama is None:
            use_ollama = os.getenv("RAGAS_LLM_PROVIDER", "openai").lower() == "ollama"
        
        self.use_ollama = use_ollama
        self.ollama_model = ollama_model or os.getenv("RAGAS_LLM_MODEL", "mistral:7b")
        
        # Configure LLM for RAGAS
        if self.use_ollama:
            self._configure_ollama_for_ragas()
        else:
            # Set OpenAI API key for RAGAS
            if openai_api_key:
                os.environ["OPENAI_API_KEY"] = openai_api_key

    def _configure_ollama_for_ragas(self):
        """Configure RAGAS to use Ollama instead of OpenAI."""
        try:
            from langchain_ollama import ChatOllama
            from ragas.llms import LangchainLLMWrapper
            
            # Get Ollama configuration from environment
            ollama_host = os.getenv("OLLAMA_HOST", "")
            ollama_user = os.getenv("OLLAMA_USER", "")
            ollama_pass = os.getenv("OLLAMA_PASS", "")
            
            # Create authenticated Ollama client
            from langchainclient.simple_langchain_ollama_connection.simple_langchain_client import LangChainClient
            
            lc = LangChainClient(
                host=ollama_host,
                username=ollama_user,
                password=ollama_pass,
                model_name=self.ollama_model,
                temperature=0.0,
            )
            headers = lc.get_headers()
            ollama_llm = lc.initialize_authenticated_chat_ollama_client(headers)
            
            # Wrap for RAGAS
            self.ragas_llm = LangchainLLMWrapper(ollama_llm)
            
            print(f"✓ RAGAS configured to use Ollama ({self.ollama_model})")
            
        except Exception as e:
            print(f"Warning: Failed to configure Ollama for RAGAS: {e}")
            print("Falling back to default RAGAS LLM configuration")
            self.ragas_llm = None

    async def run_agent_on_sample(
        self,
        sample: EvaluationSample,
    ) -> tuple[str, List[str]]:
        """
        Run the LangGraph agent on a single sample and extract answer + contexts.

        Args:
            sample: Evaluation sample

        Returns:
            Tuple of (answer, contexts)
        """
        if self.agent is None:
            raise ValueError("Agent not provided. Initialize evaluator with an agent instance.")

        # Prepare messages for agent
        messages = [
            {"role": "user", "content": sample.question}
        ]

        # Run agent
        try:
            # Get full state to extract contexts
            state = await self.agent.graph.ainvoke({"messages": messages})
            
            # Extract answer
            answer = state.get("answer", "")
            
            # Extract contexts from both Qdrant and ClickHouse hits
            contexts = []
            
            # Qdrant contexts (semantic/anomalous logs)
            qdrant_hits = state.get("qdrant_hits", [])
            for hit in qdrant_hits:
                payload = hit.get("payload", {})
                message = payload.get("message", "")
                if message:
                    # Format context with metadata
                    context = (
                        f"[{payload.get('level', 'UNKNOWN')}] "
                        f"{payload.get('timestamp', '')} - "
                        f"{message}"
                    )
                    contexts.append(context)
            
            # ClickHouse contexts (timeline/structured logs)
            clickhouse_hits = state.get("clickhouse_hits", [])
            for hit in clickhouse_hits[:5]:  # Limit to top 5 to avoid context bloat
                message = hit.get("message", "")
                if message:
                    context = (
                        f"[{hit.get('level', 'INFO')}] "
                        f"{hit.get('timestamp', '')} - "
                        f"{message}"
                    )
                    contexts.append(context)
            
            return answer, contexts

        except Exception as e:
            print(f"Error running agent on sample: {e}")
            return f"Error: {str(e)}", []

    async def evaluate_samples(
        self,
        samples: List[EvaluationSample],
        batch_size: int = 5,
    ) -> List[EvaluationSample]:
        """
        Run agent on all samples and populate answers + contexts.

        Args:
            samples: List of evaluation samples
            batch_size: Number of samples to process concurrently

        Returns:
            Updated samples with answers and contexts
        """
        updated_samples = []

        # Process in batches to avoid overwhelming the system
        for i in tqdm(range(0, len(samples), batch_size), desc="Running agent"):
            batch = samples[i:i + batch_size]
            
            # Run agent on batch concurrently
            tasks = [self.run_agent_on_sample(sample) for sample in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Update samples
            for sample, result in zip(batch, results):
                if isinstance(result, Exception):
                    print(f"Error processing sample: {result}")
                    sample.answer = f"Error: {str(result)}"
                    sample.contexts = []
                else:
                    answer, contexts = result
                    sample.answer = answer
                    sample.contexts = contexts
                
                updated_samples.append(sample)

        return updated_samples

    def prepare_ragas_dataset(
        self,
        samples: List[EvaluationSample],
    ) -> Dataset:
        """
        Convert evaluation samples to RAGAS dataset format.

        Args:
            samples: List of evaluation samples with answers and contexts populated

        Returns:
            HuggingFace Dataset for RAGAS evaluation
        """
        data = {
            "question": [],
            "answer": [],
            "contexts": [],
            "ground_truth": [],
        }

        for sample in samples:
            # Skip samples without required fields
            if not sample.question or not sample.answer:
                continue
            
            data["question"].append(sample.question)
            data["answer"].append(sample.answer or "")
            data["contexts"].append(sample.contexts or [])
            data["ground_truth"].append(sample.ground_truth or "")

        if not data["question"]:
            raise ValueError("No valid samples found. Ensure samples have questions and answers.")

        return Dataset.from_dict(data)

    async def evaluate_dataset(
        self,
        samples: List[EvaluationSample],
        run_agent: bool = True,
        batch_size: int = 5,
    ) -> Dict[str, Any]:
        """
        Complete evaluation pipeline: run agent + compute RAGAS metrics.

        Args:
            samples: List of evaluation samples
            run_agent: Whether to run agent on samples (False if already populated)
            batch_size: Batch size for agent runs

        Returns:
            Dictionary with evaluation results and metrics
        """
        # Step 1: Run agent if needed
        if run_agent:
            print("Running agent on evaluation samples...")
            samples = await self.evaluate_samples(samples, batch_size=batch_size)
        else:
            print("Using pre-populated answers and contexts...")

        # Step 2: Prepare RAGAS dataset
        print("Preparing RAGAS dataset...")
        ragas_dataset = self.prepare_ragas_dataset(samples)

        # Step 3: Run RAGAS evaluation
        print("Running RAGAS evaluation...")
        print(f"Evaluating with metrics: {[m.name for m in self.metrics]}")
        
        if self.use_ollama:
            print(f"Using Ollama LLM: {self.ollama_model}")
        
        try:
            # Pass custom LLM if using Ollama
            if self.use_ollama and hasattr(self, 'ragas_llm') and self.ragas_llm:
                print(f"✓ RAGAS configured to use Ollama ({self.ollama_model})")
                result = evaluate(
                    dataset=ragas_dataset,
                    metrics=self.metrics,
                    llm=self.ragas_llm,
                )
            else:
                result = evaluate(
                    dataset=ragas_dataset,
                    metrics=self.metrics,
                )
            
            print(f"✓ RAGAS evaluation completed")
            print(f"Result type: {type(result)}")
            print(f"Result keys: {result.keys() if hasattr(result, 'keys') else 'N/A'}")
            
            # Convert result to dict for easier handling
            result_dict = result.to_pandas().to_dict()
            print(f"Result dict keys: {list(result_dict.keys())}")
            
            # Compute summary statistics
            summary = {}
            for metric in self.metrics:
                metric_name = metric.name
                print(f"Processing metric: {metric_name}")
                values = [v for v in result_dict.get(metric_name, {}).values() if v is not None]
                print(f"  Found {len(values)} values: {values[:3] if values else 'none'}")
                if values:
                    summary[metric_name] = {
                        "mean": sum(values) / len(values),
                        "min": min(values),
                        "max": max(values),
                        "count": len(values),
                    }
            
            print(f"✓ Summary computed: {list(summary.keys())}")
            
            return {
                "summary": summary,
                "detailed_results": result_dict,
                "samples_evaluated": len(samples),
            }

        except Exception as e:
            import traceback
            print(f"✗ Error during RAGAS evaluation: {e}")
            print(f"Traceback:\n{traceback.format_exc()}")
            return {
                "error": str(e),
                "summary": {},
                "detailed_results": {},
                "samples_evaluated": len(samples),
            }

    def print_results(self, results: Dict[str, Any]) -> None:
        """
        Pretty print evaluation results.

        Args:
            results: Results dictionary from evaluate_dataset
        """
        print("\n" + "="*60)
        print("RAGAS EVALUATION RESULTS")
        print("="*60)
        
        if "error" in results:
            print(f"\nError: {results['error']}")
            return
        
        summary = results.get("summary", {})
        
        print(f"\nSamples Evaluated: {results.get('samples_evaluated', 0)}")
        print("\nMetric Summary:")
        print("-" * 60)
        
        for metric_name, stats in summary.items():
            print(f"\n{metric_name.upper()}:")
            print(f"  Mean:  {stats['mean']:.4f}")
            print(f"  Min:   {stats['min']:.4f}")
            print(f"  Max:   {stats['max']:.4f}")
            print(f"  Count: {stats['count']}")
        
        print("\n" + "="*60)


def evaluate_from_file(
    dataset_path: str,
    agent,
    output_path: Optional[str] = None,
    batch_size: int = 5,
    openai_api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Convenience function to evaluate from a dataset file.

    Args:
        dataset_path: Path to dataset file (jsonl or csv)
        agent: LangGraph agent instance
        output_path: Optional path to save results
        batch_size: Batch size for agent runs
        openai_api_key: OpenAI API key for RAGAS

    Returns:
        Evaluation results dictionary
    """
    from .dataset_generator import LogDatasetGenerator
    import json

    # Load dataset
    samples = LogDatasetGenerator.load_dataset(dataset_path)

    # Run evaluation
    evaluator = RAGASEvaluator(agent=agent, openai_api_key=openai_api_key)
    results = asyncio.run(
        evaluator.evaluate_dataset(samples, run_agent=True, batch_size=batch_size)
    )

    # Print results
    evaluator.print_results(results)

    # Save results if output path provided
    if output_path:
        with open(output_path, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to {output_path}")

    return results


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python evaluator.py <dataset_path> [output_path]")
        sys.exit(1)
    
    dataset_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    # Initialize agent (you'll need to import and configure your agent)
    from api_agents.agents.agents import LogRAGLangGraphAgent, GraphConfig
    
    config = GraphConfig()
    agent = LogRAGLangGraphAgent(config)
    
    # Run evaluation
    evaluate_from_file(
        dataset_path=dataset_path,
        agent=agent,
        output_path=output_path,
    )

