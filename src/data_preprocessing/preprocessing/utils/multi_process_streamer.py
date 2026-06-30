"""
Multi-process log streaming - Run separate processes for each log category.

Each category (android, hdfs, linux, apache, etc.) runs in its own process
and sends telemetry to a single OpenTelemetry collector.
"""

import multiprocessing
import logging
from pathlib import Path
from typing import List, Dict, Optional
import signal
import sys

logger = logging.getLogger(__name__)


def stream_category_process(
    category: str,
    log_files: List[str],
    rate: float,
    mode: str,
    otlp_endpoint: str,
    service_name_prefix: str = "log-streamer",
    enable_log_export: bool = False
):
    """
    Stream logs for a single category in a separate process.
    Each process has its own OpenTelemetry instrumentation sending to the collector.
    
    Args:
        category: Log category name (e.g., 'android', 'hdfs', 'linux')
        log_files: List of log file paths for this category
        rate: Streaming rate
        mode: Streaming mode
        otlp_endpoint: OTLP endpoint URL (shared collector)
        service_name_prefix: Prefix for service name in OTEL
    """
    # Add project root to path for multiprocessing
    import sys
    from pathlib import Path
    
    # Get the project root (assuming we're in src/data_preprocessing/preprocessing/utils/)
    current_file = Path(__file__).resolve()
    project_root = current_file.parent.parent.parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    
    # Import modules using absolute path from project root
    from src.data_preprocessing.preprocessing.utils.log_streamer import LogStreamer, MultiFileLogStreamer
    from src.data_preprocessing.preprocessing.utils.otel_instrumentation import initialize_otel, get_instrumentation
    
    # Setup process-specific logging
    logging.basicConfig(
        level=logging.INFO,
        format=f'[%(asctime)s] [{category.upper()}] %(levelname)s - %(message)s'
    )
    process_logger = logging.getLogger(__name__)
    
    process_logger.info(f"Process started for category: {category}")
    process_logger.info(f"Streaming {len(log_files)} file(s) to OTLP endpoint: {otlp_endpoint}")
    
    # Initialize OpenTelemetry for this process
    # Each process gets its own service name but sends to the same collector
    initialize_otel(
        service_name=f"{service_name_prefix}-{category}",
        otlp_endpoint=otlp_endpoint,
        enable_console_export=False,  # Only send to collector, not console
        enable_otlp_export=True,
        enable_log_export=enable_log_export
    )
    
    try:
        if len(log_files) > 1:
            # Multi-file streaming for this category
            streamer = MultiFileLogStreamer(
                log_files=log_files,
                rate=rate,
                mode=mode,
                shuffle=False
            )
            
            line_count = 0
            for source_file, line in streamer.stream():
                line_count += 1
                if line_count % 1000 == 0:
                    process_logger.info(f"Streamed {line_count} lines from {category}")
        else:
            # Single file streaming
            streamer = LogStreamer(
                log_file=log_files[0],
                rate=rate,
                mode=mode,
                loop=False,
                update_timestamps=True
            )
            
            line_count = 0
            for line in streamer.stream():
                line_count += 1
                if line_count % 1000 == 0:
                    process_logger.info(f"Streamed {line_count} lines from {category}")
        
        process_logger.info(f"Completed streaming for category: {category} (total: {line_count} lines)")
        
    except KeyboardInterrupt:
        process_logger.info(f"Streaming interrupted for category: {category}")
    except Exception as e:
        process_logger.error(f"Error in category {category}: {e}", exc_info=True)
    finally:
        # Shutdown OpenTelemetry for this process
        otel = get_instrumentation()
        if otel:
            otel.shutdown()
        process_logger.info(f"Process terminated for category: {category}")


def categorize_log_files(log_files: List[Path]) -> Dict[str, List[Path]]:
    """
    Categorize log files by type.
    
    Args:
        log_files: List of log file paths
        
    Returns:
        Dictionary mapping category names to lists of log files
    """
    categories = {
        'linux': [],
        'apache': [],
        'android': [],
        'hdfs': [],
        'spark': [],
        'zookeeper': [],
        'other': []
    }
    
    for log_file in log_files:
        file_str = str(log_file).lower()
        categorized = False
        
        if 'linux' in file_str:
            categories['linux'].append(log_file)
            categorized = True
        elif 'apache' in file_str:
            categories['apache'].append(log_file)
            categorized = True
        elif 'android' in file_str:
            categories['android'].append(log_file)
            categorized = True
        elif 'hdfs' in file_str:
            categories['hdfs'].append(log_file)
            categorized = True
        elif 'spark' in file_str:
            categories['spark'].append(log_file)
            categorized = True
        elif 'zookeeper' in file_str:
            categories['zookeeper'].append(log_file)
            categorized = True
        
        if not categorized:
            categories['other'].append(log_file)
    
    # Remove empty categories
    return {k: v for k, v in categories.items() if v}


def run_multi_process_streaming(
    log_files: List[Path],
    otlp_endpoint: str,
    rate: float = 10.0,
    mode: str = "fixed-rate",
    max_workers: Optional[int] = None,
    service_name_prefix: str = "log-streamer",
    enable_log_export: bool = False
):
    """
    Run log streaming in separate processes for each category.
    All processes send telemetry to the same OpenTelemetry collector.
    
    Args:
        log_files: List of log files to stream
        otlp_endpoint: OTLP endpoint URL (e.g., "http://localhost:4317")
        rate: Streaming rate per process
        mode: Streaming mode
        max_workers: Maximum number of parallel processes
        service_name_prefix: Prefix for service names in OTEL
    """
    # Categorize log files
    categories = categorize_log_files(log_files)
    
    if not categories:
        logger.error("No log files found to categorize")
        return
    
    logger.info(f"Found {len(categories)} log categories:")
    for category, files in categories.items():
        logger.info(f"  {category}: {len(files)} file(s)")
        for f in files[:3]:  # Show first 3 files
            logger.info(f"    - {f}")
        if len(files) > 3:
            logger.info(f"    ... and {len(files) - 3} more")
    
    # Determine number of workers
    if max_workers is None:
        max_workers = len(categories)
    else:
        max_workers = min(max_workers, len(categories))
    
    logger.info(f"Starting {len(categories)} processes, all sending to: {otlp_endpoint}")
    
    # Create processes
    processes = []
    
    def signal_handler(sig, frame):
        logger.info("Received interrupt signal, shutting down processes...")
        for p in processes:
            if p.is_alive():
                p.terminate()
        for p in processes:
            p.join(timeout=5)
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        for category, files in categories.items():
            p = multiprocessing.Process(
                target=stream_category_process,
                args=(
                    category,
                    [str(f) for f in files],
                    rate,
                    mode,
                    otlp_endpoint,
                    service_name_prefix,
                    enable_log_export
                ),
                name=f"streamer-{category}"
            )
            p.start()
            processes.append((category, p))
            logger.info(f"Started process for {category} (PID: {p.pid})")
        
        # Wait for all processes to complete
        logger.info("All processes started. Waiting for completion...")
        for category, p in processes:
            p.join()
            if p.exitcode == 0:
                logger.info(f"Process {category} completed successfully")
            else:
                logger.warning(f"Process {category} exited with code {p.exitcode}")
        
        logger.info("All streaming processes completed")
        
    except KeyboardInterrupt:
        logger.info("Interrupted, terminating processes...")
        for category, p in processes:
            if p.is_alive():
                logger.info(f"Terminating process: {category}")
                p.terminate()
        for category, p in processes:
            p.join(timeout=5)
            if p.is_alive():
                logger.warning(f"Force killing process: {category}")
                p.kill()
    except Exception as e:
        logger.error(f"Error in multi-process streaming: {e}", exc_info=True)
        for category, p in processes:
            if p.is_alive():
                p.terminate()
        for category, p in processes:
            p.join(timeout=5)

