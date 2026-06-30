#!/usr/bin/env python3
"""
Example: Generate evaluation dataset without running evaluation.
Useful for creating datasets to review or annotate manually.
"""

import os
import sys
from pathlib import Path

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from evaluation.dataset_generator import LogDatasetGenerator


def main():
    """Generate and save evaluation dataset."""
    
    print("\n" + "="*60)
    print("GENERATE EVALUATION DATASET")
    print("="*60)
    
    # Initialize generator
    generator = LogDatasetGenerator(
        qdrant_host=os.getenv("QDRANT_HOST", "localhost"),
        qdrant_port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    
    # Generate dataset with different question types
    print("\n[1/2] Generating dataset...")
    samples = generator.generate_dataset(
        num_samples=30,
        levels=["ERROR", "WARN", "CRITICAL"],
        question_types=["what_happened", "troubleshooting", "similarity"],
        include_ground_truth=True,
    )
    
    if not samples:
        print("\n⚠️  ERROR: No samples generated.")
        print("Make sure Qdrant is running and has indexed logs.\n")
        return
    
    print(f"✓ Generated {len(samples)} samples")
    
    # Show statistics
    print("\nDataset Statistics:")
    print("-" * 60)
    
    question_types = {}
    source_files = {}
    log_levels = {}
    
    for sample in samples:
        metadata = sample.metadata or {}
        
        # Count question types
        q_type = metadata.get("question_type", "unknown")
        question_types[q_type] = question_types.get(q_type, 0) + 1
        
        # Count source files
        src_file = metadata.get("source_file", "unknown")
        if src_file:
            file_name = Path(src_file).name
            source_files[file_name] = source_files.get(file_name, 0) + 1
        
        # Count log levels
        level = metadata.get("log_level", "unknown")
        log_levels[level] = log_levels.get(level, 0) + 1
    
    print(f"\nQuestion Types:")
    for q_type, count in sorted(question_types.items()):
        print(f"  {q_type}: {count}")
    
    print(f"\nLog Levels:")
    for level, count in sorted(log_levels.items()):
        print(f"  {level}: {count}")
    
    print(f"\nTop Source Files:")
    for src_file, count in sorted(source_files.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {src_file}: {count}")
    
    # Show sample questions
    print("\nSample Questions:")
    print("-" * 60)
    for i, sample in enumerate(samples[:3], 1):
        print(f"\n{i}. {sample.question}")
        if sample.ground_truth:
            print(f"   Ground truth: {sample.ground_truth[:100]}...")
    
    # Save dataset
    print("\n[2/2] Saving dataset...")
    output_path = Path("evaluation_results") / "generated_dataset.jsonl"
    output_path.parent.mkdir(exist_ok=True)
    
    generator.save_dataset(samples, str(output_path))
    
    print(f"\n✓ Dataset saved to: {output_path}")
    print("\nNext steps:")
    print("  1. Review the dataset for quality")
    print("  2. Optionally edit ground_truth answers")
    print("  3. Run evaluation: python run_evaluation.py --dataset " + str(output_path))
    print()


if __name__ == "__main__":
    main()

