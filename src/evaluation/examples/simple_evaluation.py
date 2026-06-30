#!/usr/bin/env python3
"""
Simple example: Generate dataset and run RAGAS evaluation.
Perfect for getting started quickly.
"""

import asyncio
import os
import sys
from pathlib import Path

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from evaluation.dataset_generator import LogDatasetGenerator
from evaluation.evaluator import RAGASEvaluator
from api_agents.agents.agents import LogRAGLangGraphAgent, GraphConfig


async def main():
    """Simple evaluation example."""
    
    print("\n" + "="*60)
    print("SIMPLE RAGAS EVALUATION EXAMPLE")
    print("="*60)
    
    # Check for OpenAI API key
    if not os.getenv("OPENAI_API_KEY"):
        print("\n⚠️  ERROR: OPENAI_API_KEY environment variable not set")
        print("Set it with: export OPENAI_API_KEY='your-key-here'\n")
        return
    
    # Step 1: Generate dataset
    print("\n[1/3] Generating evaluation dataset...")
    generator = LogDatasetGenerator(
        qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
        qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    
    samples = generator.generate_dataset(
        num_samples=5,  # Small number for quick testing
        levels=["ERROR", "WARN"],
        include_ground_truth=True,
    )
    
    if not samples:
        print("\n⚠️  ERROR: No samples generated.")
        print("Make sure Qdrant is running and has indexed logs.\n")
        return
    
    print(f"✓ Generated {len(samples)} evaluation samples")
    
    # Show a sample question
    print(f"\nExample question: {samples[0].question}")
    
    # Step 2: Initialize agent
    print("\n[2/3] Initializing LangGraph agent...")
    try:
        config = GraphConfig(
            qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
            qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
            clickhouse_host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        )
        agent = LogRAGLangGraphAgent(config)
        print("✓ Agent initialized")
    except Exception as e:
        print(f"\n⚠️  ERROR: Failed to initialize agent: {e}")
        return
    
    # Step 3: Run evaluation
    print("\n[3/3] Running RAGAS evaluation...")
    print("(This may take a few minutes...)\n")
    
    evaluator = RAGASEvaluator(agent=agent)
    
    try:
        results = await evaluator.evaluate_dataset(
            samples=samples,
            run_agent=True,
            batch_size=2,  # Process 2 at a time
        )
        
        # Display results
        evaluator.print_results(results)
        
        # Save samples with answers
        output_path = Path("evaluation_results") / "simple_example_samples.jsonl"
        output_path.parent.mkdir(exist_ok=True)
        generator.save_dataset(samples, str(output_path))
        print(f"\n✓ Samples saved to: {output_path}")
        
    except Exception as e:
        print(f"\n⚠️  ERROR: Evaluation failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

