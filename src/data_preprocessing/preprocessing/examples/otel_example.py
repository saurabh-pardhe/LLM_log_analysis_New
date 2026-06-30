"""
Example: Using OpenTelemetry with log streaming.

This demonstrates how to use OpenTelemetry for observability when streaming logs.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from preprocessing.utils.log_streamer import LogStreamer
from preprocessing.utils.otel_instrumentation import initialize_otel, get_instrumentation


def example_with_console_export():
    """Example 1: Stream logs with OpenTelemetry console export."""
    print("=" * 60)
    print("Example 1: OpenTelemetry Console Export")
    print("=" * 60)
    
    # Initialize OpenTelemetry with console export
    initialize_otel(
        service_name="log-streamer-example",
        enable_console_export=True,
        enable_otlp_export=False
    )
    
    log_file = Path(__file__).parent.parent.parent.parent.parent / "datasets" / "raw" / "linux" / "Linux.log"
    
    if not log_file.exists():
        print(f"Log file not found: {log_file}")
        return
    
    streamer = LogStreamer(
        log_file=log_file,
        rate=5.0,
        mode="fixed-rate"
    )
    
    print(f"Streaming {log_file.name} with OpenTelemetry instrumentation...\n")
    count = 0
    for line in streamer.stream():
        print(f"[{count+1}] {line[:80]}...")
        count += 1
        if count >= 5:
            break
    
    # Shutdown OpenTelemetry
    otel = get_instrumentation()
    if otel:
        otel.shutdown()
    
    print(f"\nStreamed {count} lines with observability")


def example_with_otlp_export():
    """Example 2: Stream logs with OpenTelemetry OTLP export."""
    print("\n" + "=" * 60)
    print("Example 2: OpenTelemetry OTLP Export")
    print("=" * 60)
    
    # Initialize OpenTelemetry with OTLP export
    # Replace with your OTLP endpoint (e.g., Jaeger, Tempo, etc.)
    initialize_otel(
        service_name="log-streamer-example",
        otlp_endpoint="http://localhost:4317",  # Default OTLP gRPC endpoint
        enable_console_export=True,  # Also export to console for demo
        enable_otlp_export=True
    )
    
    log_file = Path(__file__).parent.parent.parent.parent.parent / "datasets" / "raw" / "apache" / "Apache.log"
    
    if not log_file.exists():
        print(f"Log file not found: {log_file}")
        return
    
    streamer = LogStreamer(
        log_file=log_file,
        rate=3.0,
        mode="fixed-rate"
    )
    
    print(f"Streaming {log_file.name} with OTLP export...\n")
    print("(Traces and metrics will be exported to OTLP endpoint)")
    
    count = 0
    for line in streamer.stream():
        count += 1
        if count >= 3:
            break
    
    # Shutdown OpenTelemetry
    otel = get_instrumentation()
    if otel:
        otel.shutdown()
    
    print(f"\nStreamed {count} lines")


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("OpenTelemetry Integration Examples")
    print("=" * 60 + "\n")
    
    try:
        example_with_console_export()
        # Uncomment to test OTLP export (requires OTLP collector running)
        # example_with_otlp_export()
        
        print("\n" + "=" * 60)
        print("Examples completed!")
        print("=" * 60)
        print("\nNote: Install OpenTelemetry dependencies:")
        print("  pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp")
        
    except KeyboardInterrupt:
        print("\n\nExamples interrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()

