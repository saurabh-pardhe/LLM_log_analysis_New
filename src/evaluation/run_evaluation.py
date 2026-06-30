#!/usr/bin/env python3
"""
Complete evaluation pipeline for Log Analysis RAG system.
Generates dataset, runs agent, and computes RAGAS metrics.
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from evaluation.dataset_generator import LogDatasetGenerator
from evaluation.evaluator import RAGASEvaluator


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Run RAGAS evaluation on Log Analysis RAG system"
    )
    
    # Dataset options
    parser.add_argument(
        "--dataset",
        type=str,
        help="Path to existing dataset file (jsonl or csv). If not provided, generates new dataset."
    )
    parser.add_argument(
        "--num-samples",
        type=int,
        default=20,
        help="Number of samples to generate (if --dataset not provided)"
    )
    parser.add_argument(
        "--source-files",
        type=str,
        nargs="+",
        help="Filter by source files (e.g., HDFS.log Spark.log)"
    )
    parser.add_argument(
        "--levels",
        type=str,
        nargs="+",
        default=["ERROR", "WARN"],
        help="Log levels to include (default: ERROR WARN)"
    )
    
    # Evaluation options
    parser.add_argument(
        "--batch-size",
        type=int,
        default=3,
        help="Batch size for agent runs (default: 3)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="evaluation_results",
        help="Output directory for results (default: evaluation_results)"
    )
    
    # Database connections
    parser.add_argument(
        "--qdrant-host",
        type=str,
        default=os.getenv("QDRANT_HOST", "localhost"),
        help="Qdrant host (default: localhost or QDRANT_HOST env)"
    )
    parser.add_argument(
        "--qdrant-port",
        type=int,
        default=int(os.getenv("QDRANT_PORT", "6333")),
        help="Qdrant port (default: 6333 or QDRANT_PORT env)"
    )
    parser.add_argument(
        "--clickhouse-host",
        type=str,
        default=os.getenv("CLICKHOUSE_HOST", "localhost"),
        help="ClickHouse host (default: localhost or CLICKHOUSE_HOST env)"
    )
    
    # API keys
    parser.add_argument(
        "--openai-api-key",
        type=str,
        default=os.getenv("OPENAI_API_KEY"),
        help="OpenAI API key for RAGAS evaluation (default: OPENAI_API_KEY env)"
    )
    
    # Skip agent run (use pre-populated answers)
    parser.add_argument(
        "--skip-agent",
        action="store_true",
        help="Skip running agent (requires dataset with pre-populated answers)"
    )
    
    return parser.parse_args()


async def main():
    """Main evaluation pipeline."""
    args = parse_args()
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    print("="*70)
    print("LOG ANALYSIS RAG - RAGAS EVALUATION PIPELINE")
    print("="*70)
    
    # Step 1: Load or generate dataset
    if args.dataset:
        print(f"\n[1/4] Loading dataset from {args.dataset}...")
        samples = LogDatasetGenerator.load_dataset(args.dataset)
    else:
        print(f"\n[1/4] Generating new dataset...")
        print(f"  - Number of samples: {args.num_samples}")
        print(f"  - Log levels: {args.levels}")
        if args.source_files:
            print(f"  - Source files: {args.source_files}")
        
        generator = LogDatasetGenerator(
            qdrant_host=args.qdrant_host,
            qdrant_port=args.qdrant_port,
        )
        
        samples = generator.generate_dataset(
            num_samples=args.num_samples,
            source_files=args.source_files,
            levels=args.levels,
            include_ground_truth=True,
        )
        
        if not samples:
            print("\nERROR: No samples generated. Check if Qdrant is running and has indexed logs.")
            return 1
        
        # Save generated dataset
        dataset_path = output_dir / f"dataset_{timestamp}.jsonl"
        generator.save_dataset(samples, str(dataset_path))
        print(f"  - Dataset saved to: {dataset_path}")
    
    print(f"\n  ✓ Loaded {len(samples)} samples")
    
    # Step 2: Initialize agent
    if not args.skip_agent:
        print("\n[2/4] Initializing LangGraph agent...")
        try:
            from api_agents.agents.agents import LogRAGLangGraphAgent, GraphConfig
            
            config = GraphConfig(
                qdrant_host=args.qdrant_host,
                qdrant_port=args.qdrant_port,
                clickhouse_host=args.clickhouse_host,
            )
            agent = LogRAGLangGraphAgent(config)
            print("  ✓ Agent initialized")
        except Exception as e:
            print(f"\n  ERROR: Failed to initialize agent: {e}")
            print("  Make sure all services (Qdrant, ClickHouse, Ollama) are running.")
            return 1
    else:
        print("\n[2/4] Skipping agent initialization (using pre-populated answers)...")
        agent = None
    
    # Step 3: Run RAGAS evaluation
    print("\n[3/4] Running RAGAS evaluation...")
    
    if not args.openai_api_key:
        print("\n  WARNING: No OpenAI API key provided. RAGAS requires OpenAI for LLM-as-judge metrics.")
        print("  Set OPENAI_API_KEY environment variable or use --openai-api-key flag.")
        return 1
    
    evaluator = RAGASEvaluator(
        agent=agent,
        openai_api_key=args.openai_api_key,
    )
    
    try:
        results = await evaluator.evaluate_dataset(
            samples=samples,
            run_agent=not args.skip_agent,
            batch_size=args.batch_size,
        )
    except Exception as e:
        print(f"\n  ERROR: Evaluation failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    # Step 4: Save and display results
    print("\n[4/4] Saving results...")
    
    # Save detailed results
    results_path = output_dir / f"results_{timestamp}.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"  - Results saved to: {results_path}")
    
    # Save samples with answers
    samples_path = output_dir / f"samples_with_answers_{timestamp}.jsonl"
    generator = LogDatasetGenerator(
        qdrant_host=args.qdrant_host,
        qdrant_port=args.qdrant_port,
    )
    generator.save_dataset(samples, str(samples_path))
    print(f"  - Samples saved to: {samples_path}")
    
    # Display results
    evaluator.print_results(results)
    
    # Generate summary report
    report_path = output_dir / f"report_{timestamp}.txt"
    with open(report_path, "w") as f:
        f.write("="*70 + "\n")
        f.write("LOG ANALYSIS RAG - RAGAS EVALUATION REPORT\n")
        f.write("="*70 + "\n\n")
        f.write(f"Timestamp: {timestamp}\n")
        f.write(f"Samples Evaluated: {results.get('samples_evaluated', 0)}\n")
        f.write(f"Batch Size: {args.batch_size}\n")
        f.write(f"Log Levels: {args.levels}\n\n")
        
        f.write("METRIC SUMMARY\n")
        f.write("-"*70 + "\n\n")
        
        summary = results.get("summary", {})
        for metric_name, stats in summary.items():
            f.write(f"{metric_name.upper()}:\n")
            f.write(f"  Mean:  {stats['mean']:.4f}\n")
            f.write(f"  Min:   {stats['min']:.4f}\n")
            f.write(f"  Max:   {stats['max']:.4f}\n")
            f.write(f"  Count: {stats['count']}\n\n")
        
        f.write("\nINTERPRETATION\n")
        f.write("-"*70 + "\n\n")
        
        # Add interpretation guidance
        f.write("Faithfulness: Measures if answers are grounded in retrieved contexts.\n")
        f.write("  - Score range: 0-1 (higher is better)\n")
        f.write("  - Target: >0.7 indicates good factual grounding\n\n")
        
        f.write("Answer Relevancy: Measures if answers address the question.\n")
        f.write("  - Score range: 0-1 (higher is better)\n")
        f.write("  - Target: >0.8 indicates relevant responses\n\n")
        
        f.write("Context Precision: Measures if retrieved contexts are relevant.\n")
        f.write("  - Score range: 0-1 (higher is better)\n")
        f.write("  - Target: >0.7 indicates good retrieval precision\n\n")
        
        f.write("Context Recall: Measures if all relevant contexts were retrieved.\n")
        f.write("  - Score range: 0-1 (higher is better)\n")
        f.write("  - Target: >0.8 indicates comprehensive retrieval\n\n")
    
    print(f"  - Report saved to: {report_path}")
    
    print("\n" + "="*70)
    print("✓ Evaluation complete!")
    print("="*70)
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

