"""
Main entry point for data preprocessing package.

Provides CLI interface for streaming and processing log files.
"""

import argparse
import logging
import sys
from pathlib import Path

try:
    from .utils.log_streamer import LogStreamer, MultiFileLogStreamer
    from .utils.otel_instrumentation import initialize_otel, get_instrumentation
    from .utils.multi_process_streamer import run_multi_process_streaming
except ImportError:
    from utils.log_streamer import LogStreamer, MultiFileLogStreamer
    try:
        from utils.otel_instrumentation import initialize_otel, get_instrumentation
    except ImportError:
        def initialize_otel(*args, **kwargs):
            return None
        def get_instrumentation():
            return None
    try:
        from utils.multi_process_streamer import run_multi_process_streaming
    except ImportError:
        run_multi_process_streaming = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Stream log files as if they were coming from a live source",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument(
        'log_file',
        type=str,
        nargs='?',
        help='Path to log file(s) to stream. Can specify multiple files separated by commas, or a directory to stream all .log files.'
    )
    
    parser.add_argument(
        '--all',
        action='store_true',
        help='Stream all .log files from datasets/raw directory (or specify directory with --dir)'
    )
    
    parser.add_argument(
        '--dir',
        type=str,
        default='datasets/raw',
        help='Directory to search for log files when using --all option'
    )
    
    parser.add_argument(
        '--recursive',
        action='store_true',
        help='Recursively search for log files in subdirectories'
    )
    
    parser.add_argument(
        '--rate',
        type=float,
        default=10.0,
        help='Streaming rate in lines per second (for fixed-rate mode)'
    )
    
    parser.add_argument(
        '--mode',
        type=str,
        choices=['fixed-rate', 'real-time', 'random'],
        default='fixed-rate',
        help='Streaming mode: fixed-rate (constant speed), real-time (use log timestamps), random (random delays)'
    )
    
    parser.add_argument(
        '--loop',
        action='store_true',
        help='Loop back to start when file ends'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        help='Output file to write streamed logs (default: stdout)'
    )
    
    parser.add_argument(
        '--multi-file',
        action='store_true',
        help='Stream multiple files interleaved (use comma-separated file list)'
    )
    
    parser.add_argument(
        '--shuffle',
        action='store_true',
        help='Shuffle order when streaming multiple files'
    )
    
    parser.add_argument(
        '--stats',
        action='store_true',
        help='Print statistics after streaming'
    )
    
    parser.add_argument(
        '--no-update-timestamps',
        action='store_true',
        help='Keep original timestamps (by default timestamps are updated to today)'
    )
    
    parser.add_argument(
        '--otel',
        action='store_true',
        help='Enable OpenTelemetry instrumentation'
    )
    
    parser.add_argument(
        '--otel-endpoint',
        type=str,
        help='OTLP endpoint URL for OpenTelemetry export (e.g., http://localhost:4317)'
    )
    
    parser.add_argument(
        '--otel-console',
        action='store_true',
        help='Export OpenTelemetry traces/metrics to console'
    )

    parser.add_argument(
        '--otel-logs',
        action='store_true',
        help='Export log lines via OpenTelemetry (OTLP logs)'
    )
    
    parser.add_argument(
        '--otel-skip-connection-check',
        action='store_true',
        help='Skip connection check to OTEL collector (useful when collector may not be running)'
    )
    
    parser.add_argument(
        '--multi-process',
        action='store_true',
        help='Run separate process for each log category (android, hdfs, linux, etc.). All send to same OTEL collector.'
    )
    
    parser.add_argument(
        '--max-workers',
        type=int,
        help='Maximum number of parallel processes (for --multi-process mode)'
    )
    
    return parser.parse_args()


def stream_callback(line: str, metadata: dict):
    """Callback function called for each log line."""
    # Can be customized to process logs, send to API, etc.
    pass


def find_all_log_files(directory: str, recursive: bool = False) -> list[Path]:
    """
    Find all .log files in a directory.
    
    Args:
        directory: Directory to search
        recursive: Whether to search recursively
        
    Returns:
        List of Path objects to log files
    """
    dir_path = Path(directory)
    if not dir_path.exists():
        logger.error(f"Directory not found: {directory}")
        return []
    
    if recursive:
        log_files = list(dir_path.rglob("*.log"))
    else:
        log_files = list(dir_path.glob("*.log"))
        # Also check immediate subdirectories
        for subdir in dir_path.iterdir():
            if subdir.is_dir():
                log_files.extend(subdir.glob("*.log"))
    
    # Filter out very small files (likely empty or headers)
    log_files = [f for f in log_files if f.stat().st_size > 100]
    
    return sorted(log_files)


def main():
    """Main entry point."""
    args = parse_args()
    
    # Initialize OpenTelemetry if requested
    if args.otel:
        initialize_otel(
            service_name="log-streamer",
            otlp_endpoint=args.otel_endpoint,
            enable_console_export=args.otel_console,
            enable_otlp_export=bool(args.otel_endpoint),
            enable_log_export=args.otel_logs
        )
        logger.info("OpenTelemetry instrumentation enabled")
    
    # Handle --all option
    if args.all:
        log_files = find_all_log_files(args.dir, recursive=args.recursive)
        if not log_files:
            logger.error(f"No log files found in {args.dir}")
            sys.exit(1)
        logger.info(f"Found {len(log_files)} log files in {args.dir}")
        for log_file in log_files:
            logger.info(f"  - {log_file}")
    elif args.log_file:
        # Parse log files from argument
        log_files = [f.strip() for f in args.log_file.split(',')]
    else:
        logger.error("Either specify log_file(s) or use --all option")
        parser = argparse.ArgumentParser()
        parser.print_help()
        sys.exit(1)
    
    # Validate files exist
    for log_file in log_files:
        file_path = Path(log_file)
        if not file_path.exists():
            logger.error(f"Log file not found: {log_file}")
            sys.exit(1)
    
    # Convert to Path objects
    log_files = [Path(f) for f in log_files]
    
    # Handle multi-process mode (separate process per category, all to same OTEL collector)
    if args.multi_process:
        if not run_multi_process_streaming:
            logger.error("Multi-process streaming not available")
            sys.exit(1)
        
        if not args.otel_endpoint:
            logger.error("--multi-process requires --otel-endpoint to specify the OTEL collector")
            logger.error("Example: --multi-process --otel-endpoint http://localhost:4317")
            sys.exit(1)
        
        logger.info(f"Multi-process mode: Each category will run in separate process")
        logger.info(f"All processes will send telemetry to: {args.otel_endpoint}")
        
        run_multi_process_streaming(
            log_files=log_files,
            otlp_endpoint=args.otel_endpoint,
            rate=args.rate,
            mode=args.mode,
            max_workers=args.max_workers,
            enable_log_export=args.otel_logs
        )
        return
    
    # If multiple files, automatically use multi-file mode
    use_multi_file = len(log_files) > 1
    
    # Setup output
    output_file = None
    if args.output:
        output_file = open(args.output, 'w', encoding='utf-8')
    
    try:
        if use_multi_file or (args.multi_file and len(log_files) > 1):
            # Multi-file streaming
            logger.info(f"Streaming {len(log_files)} files in {args.mode} mode...")
            streamer = MultiFileLogStreamer(
                log_files=[str(f) for f in log_files],
                rate=args.rate,
                mode=args.mode,
                shuffle=args.shuffle
            )
            
            for source_file, line in streamer.stream():
                output = f"[{Path(source_file).name}] {line}\n"
                if output_file:
                    output_file.write(output)
                else:
                    print(output, end='')
        else:
            # Single file streaming
            log_file = log_files[0]
            logger.info(f"Streaming {log_file} in {args.mode} mode at {args.rate} lines/sec...")
            
            streamer = LogStreamer(
                log_file=log_file,
                rate=args.rate,
                mode=args.mode,
                loop=args.loop,
                callback=stream_callback,
                update_timestamps=not args.no_update_timestamps
            )
            
            for line in streamer.stream():
                if output_file:
                    output_file.write(line + '\n')
                else:
                    print(line)
        
        # Print statistics
        if args.stats:
            if isinstance(streamer, LogStreamer):
                stats = streamer.get_stats()
                logger.info("\n=== Streaming Statistics ===")
                for key, value in stats.items():
                    logger.info(f"{key}: {value}")
    
    except KeyboardInterrupt:
        logger.info("\nStreaming interrupted by user")
        if args.stats and isinstance(streamer, LogStreamer):
            stats = streamer.get_stats()
            logger.info("\n=== Streaming Statistics ===")
            for key, value in stats.items():
                logger.info(f"{key}: {value}")
    except Exception as e:
        logger.error(f"Error during streaming: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if output_file:
            output_file.close()
        
        # Shutdown OpenTelemetry
        if args.otel:
            otel = get_instrumentation()
            if otel:
                otel.shutdown()


if __name__ == "__main__":
    main()
