"""
Example: How to use the LogStreamer to simulate real-time log streaming.

This demonstrates different ways to use the streaming functionality.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from preprocessing.utils.log_streamer import LogStreamer, MultiFileLogStreamer


def example_simple_streaming():
    """Example 1: Simple streaming with fixed rate."""
    print("=" * 60)
    print("Example 1: Simple Fixed-Rate Streaming")
    print("=" * 60)
    
    log_file = Path(__file__).parent.parent.parent.parent.parent / "datasets" / "raw" / "linux" / "Linux.log"
    
    if not log_file.exists():
        print(f"Log file not found: {log_file}")
        return
    
    streamer = LogStreamer(
        log_file=log_file,
        rate=5.0,  # 5 lines per second
        mode="fixed-rate"
    )
    
    print(f"Streaming {log_file.name} at 5 lines/sec...\n")
    count = 0
    for line in streamer.stream():
        print(f"[{count+1}] {line[:80]}...")  # Print first 80 chars
        count += 1
        if count >= 10:  # Stop after 10 lines for demo
            break
    
    print(f"\nStreamed {count} lines")
    print(streamer.get_stats())


def example_real_time_streaming():
    """Example 2: Real-time streaming using log timestamps."""
    print("\n" + "=" * 60)
    print("Example 2: Real-Time Streaming (using log timestamps)")
    print("=" * 60)
    
    log_file = Path(__file__).parent.parent.parent.parent.parent / "datasets" / "raw" / "apache" / "Apache.log"
    
    if not log_file.exists():
        print(f"Log file not found: {log_file}")
        return
    
    streamer = LogStreamer(
        log_file=log_file,
        rate=1.0,  # Fallback rate if timestamps not parseable
        mode="real-time"  # Use actual timestamps from logs
    )
    
    print(f"Streaming {log_file.name} in real-time mode...\n")
    count = 0
    for line in streamer.stream():
        print(f"[{count+1}] {line[:80]}...")
        count += 1
        if count >= 5:  # Stop after 5 lines for demo
            break


def example_with_callback():
    """Example 3: Streaming with callback function."""
    print("\n" + "=" * 60)
    print("Example 3: Streaming with Callback Function")
    print("=" * 60)
    
    log_file = Path(__file__).parent.parent.parent.parent.parent / "datasets" / "raw" / "zookeeper" / "Zookeeper.log"
    
    if not log_file.exists():
        print(f"Log file not found: {log_file}")
        return
    
    def process_log(line: str, metadata: dict):
        """Custom callback to process each log line."""
        # Example: Extract log level, count lines, etc.
        if 'ERROR' in line:
            print(f"  ⚠️  ERROR detected: {line[:60]}...")
        elif 'WARN' in line:
            print(f"  ⚠️  WARNING detected: {line[:60]}...")
    
    streamer = LogStreamer(
        log_file=log_file,
        rate=10.0,
        mode="fixed-rate",
        callback=process_log
    )
    
    print(f"Streaming {log_file.name} with callback...\n")
    count = 0
    for line in streamer.stream():
        count += 1
        if count >= 20:  # Stop after 20 lines
            break
    
    print(f"\nProcessed {count} lines")


def example_multi_file_streaming():
    """Example 4: Streaming multiple files simultaneously."""
    print("\n" + "=" * 60)
    print("Example 4: Multi-File Streaming")
    print("=" * 60)
    
    base_path = Path(__file__).parent.parent.parent.parent.parent / "datasets" / "raw"
    
    log_files = [
        base_path / "linux" / "Linux.log",
        base_path / "apache" / "Apache.log",
        base_path / "zookeeper" / "Zookeeper.log"
    ]
    
    # Filter to only existing files
    log_files = [f for f in log_files if f.exists()]
    
    if not log_files:
        print("No log files found")
        return
    
    streamer = MultiFileLogStreamer(
        log_files=log_files,
        rate=5.0,
        mode="fixed-rate",
        shuffle=False
    )
    
    print(f"Streaming {len(log_files)} files interleaved...\n")
    count = 0
    for source_file, line in streamer.stream():
        source_name = Path(source_file).name
        print(f"[{source_name}] {line[:70]}...")
        count += 1
        if count >= 15:  # Stop after 15 lines
            break
    
    print(f"\nStreamed {count} lines from {len(log_files)} files")


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Log Streaming Examples")
    print("=" * 60 + "\n")
    
    try:
        example_simple_streaming()
        example_real_time_streaming()
        example_with_callback()
        example_multi_file_streaming()
        
        print("\n" + "=" * 60)
        print("All examples completed!")
        print("=" * 60)
        
    except KeyboardInterrupt:
        print("\n\nExamples interrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()

