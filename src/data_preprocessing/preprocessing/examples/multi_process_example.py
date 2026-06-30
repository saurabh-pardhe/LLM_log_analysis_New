"""
Example: Multi-process streaming with OpenTelemetry collector.

Each log category (android, hdfs, linux, etc.) runs in a separate process,
and all processes send telemetry to a single OpenTelemetry collector.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from preprocessing.utils.multi_process_streamer import run_multi_process_streaming, categorize_log_files


def example_multi_process_streaming():
    """Example: Stream all log categories in separate processes."""
    print("=" * 70)
    print("Multi-Process Streaming Example")
    print("=" * 70)
    
    base_path = Path(__file__).parent.parent.parent.parent.parent / "datasets" / "raw"
    
    # Find all log files
    log_files = []
    for category_dir in ['linux', 'apache', 'android', 'hdfs', 'zookeeper']:
        category_path = base_path / category_dir
        if category_path.exists():
            log_files.extend(category_path.glob("*.log"))
    
    if not log_files:
        print("No log files found")
        return
    
    print(f"\nFound {len(log_files)} log files")
    
    # Show categorization
    categories = categorize_log_files(log_files)
    print("\nCategories:")
    for category, files in categories.items():
        print(f"  {category}: {len(files)} file(s)")
    
    # OTLP endpoint (your OpenTelemetry collector)
    otlp_endpoint = "http://localhost:4317"  # Default OTLP gRPC endpoint
    
    print(f"\nStarting multi-process streaming...")
    print(f"All processes will send telemetry to: {otlp_endpoint}")
    print("\nEach category runs in its own process:")
    print("  - log-streamer-android")
    print("  - log-streamer-hdfs")
    print("  - log-streamer-linux")
    print("  - log-streamer-apache")
    print("  - log-streamer-zookeeper")
    print("\nPress Ctrl+C to stop all processes\n")
    
    try:
        run_multi_process_streaming(
            log_files=log_files,
            otlp_endpoint=otlp_endpoint,
            rate=5.0,  # 5 lines per second per process
            mode="fixed-rate"
        )
    except KeyboardInterrupt:
        print("\n\nStopped by user")


if __name__ == "__main__":
    example_multi_process_streaming()

