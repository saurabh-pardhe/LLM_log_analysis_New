"""
Log Streamer - Simulates real-time log streaming from various sources.

This module provides functionality to stream log files as if they were
coming from a live system, useful for testing preprocessing pipelines
and simulating production scenarios.
"""

import time
import logging
from pathlib import Path
from typing import Iterator, Optional, Callable, Dict, Any
from datetime import datetime
import random
import json
import os

logger = logging.getLogger(__name__)

try:
    from .otel_instrumentation import get_instrumentation
    from opentelemetry.trace import Status, StatusCode, use_span
    from ..parsers import parse_log_line
    OTEL_AVAILABLE = True
except ImportError:
    OTEL_AVAILABLE = False
    def get_instrumentation():
        return None
    class Status:
        def __init__(self, *args, **kwargs):
            pass
    class StatusCode:
        OK = "OK"
        ERROR = "ERROR"

try:
    from db.clickhouse.client import ClickHouseLogWriter
    from db.qdrant.client import QdrantLogWriter
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    ClickHouseLogWriter = None
    QdrantLogWriter = None


_clickhouse_writer = None
_qdrant_writer = None
_db_sink_enabled = os.getenv("ENABLE_DB_SINK", "true").lower() in {"1", "true", "yes"}


def _get_clickhouse_writer():
    global _clickhouse_writer
    if _clickhouse_writer is None and DB_AVAILABLE:
        _clickhouse_writer = ClickHouseLogWriter.from_env()
    return _clickhouse_writer


def _get_qdrant_writer():
    global _qdrant_writer
    if _qdrant_writer is None and DB_AVAILABLE:
        _qdrant_writer = QdrantLogWriter.from_env()
    return _qdrant_writer


class LogStreamer:
    """
    Streams log files line by line, simulating real-time log ingestion.
    
    Supports multiple streaming modes:
    - real-time: Streams at original timestamps (if parseable)
    - fixed-rate: Streams at a fixed rate (lines per second)
    - random: Streams with random delays
    """
    
    def __init__(
        self,
        log_file: str | Path,
        rate: float = 1.0,
        mode: str = "fixed-rate",
        loop: bool = False,
        callback: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        update_timestamps: bool = True
    ):
        """
        Initialize the log streamer.
        
        Args:
            log_file: Path to the log file to stream
            rate: Streaming rate (lines per second for fixed-rate mode)
            mode: Streaming mode - "fixed-rate", "real-time", or "random"
            loop: Whether to loop back to start when file ends
            callback: Optional callback function called for each log line
                     Signature: callback(log_line: str, metadata: dict)
            update_timestamps: Whether to update log timestamps to today's time
        """
        self.log_file = Path(log_file)
        if not self.log_file.exists():
            raise FileNotFoundError(f"Log file not found: {log_file}")
        
        self.rate = rate
        self.mode = mode
        self.loop = loop
        self.callback = callback
        self.update_timestamps = update_timestamps
        
        self.line_count = 0
        self.start_time = None
        self.first_timestamp = None
        self.base_time = datetime.now()
        
    def _parse_timestamp(self, line: str) -> Optional[float]:
        """
        Attempt to parse timestamp from log line.
        Returns Unix timestamp if parseable, None otherwise.
        """
        # Try common log formats
        # Linux syslog: "Jun  9 06:06:20 combo syslogd..."
        # Apache: "[Thu Jun 09 06:07:04 2005]..."
        # Android: "12-17 19:31:36.263..."
        # Zookeeper: "2015-07-29 17:41:41,536..."
        
        try:
            # Try Linux syslog format: "Jun  9 06:06:20 combo syslogd..."
            if len(line) > 15:
                parts = line.split()
                if len(parts) >= 3:
                    month = parts[0]  # "Jun"
                    day = parts[1]    # "9"
                    time_str = parts[2]  # "06:06:20"
                    if ':' in time_str and len(time_str.split(':')) == 3:
                        # Use current year for syslog (no year in format)
                        current_year = datetime.now().year
                        dt_str = f"{current_year} {month} {day} {time_str}"
                        dt = datetime.strptime(dt_str, "%Y %b %d %H:%M:%S")
                        return dt.timestamp()
        except Exception as e:
            logger.debug(f"Linux timestamp parse failed: {e}")
            pass
        
        try:
            # Try Apache format: "[Thu Jun 09 06:07:04 2005]..."
            if line.startswith('[') and ']' in line:
                bracket_content = line[1:line.index(']')]
                dt = datetime.strptime(bracket_content, "%a %b %d %H:%M:%S %Y")
                return dt.timestamp()
        except:
            pass
        
        try:
            # Try Android format: "12-17 19:31:36.263..."
            if len(line) > 15 and line[2] == '-' and line[5] == ' ':
                date_time = line[:18]
                current_year = datetime.now().year
                dt_str = f"{current_year}-{date_time}"
                dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S.%f")
                return dt.timestamp()
        except:
            pass
        
        try:
            # Try Zookeeper format: "2015-07-29 17:41:41,536..."
            if len(line) > 23 and line[4] == '-' and line[7] == '-':
                date_time = line[:23].replace(',', '.')
                dt = datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S.%f")
                return dt.timestamp()
        except:
            pass
        
        return None
    
    def _update_timestamp_in_line(self, line: str, original_timestamp: Optional[float]) -> str:
        """
        Update timestamp in log line to today's time.
        
        Args:
            line: Original log line
            original_timestamp: Parsed timestamp from the line (Unix timestamp)
            
        Returns:
            str: Log line with updated timestamp
        """
        if not self.update_timestamps or original_timestamp is None:
            return line
        
        # Calculate relative time from first log entry
        if self.first_timestamp is None:
            self.first_timestamp = original_timestamp
        
        # Calculate time difference from first log entry
        time_diff = original_timestamp - self.first_timestamp
        
        # New timestamp = base time (now) + relative difference
        new_timestamp = self.base_time.timestamp() + time_diff
        new_dt = datetime.fromtimestamp(new_timestamp)
        
        # Replace timestamp based on log format
        try:
            # Linux syslog format: "Jun  9 06:06:20 combo syslogd..."
            parts = line.split(None, 3)
            if len(parts) >= 3:
                # Check if third part (index 2) looks like time (HH:MM:SS)
                if ':' in parts[2] and len(parts[2].split(':')) == 3:
                    # Format: "Jan 22 09:17:47 hostname message"
                    new_timestamp_str = new_dt.strftime("%b %d %H:%M:%S")
                    if len(parts) > 3:
                        return f"{new_timestamp_str} {parts[3]}"
                    else:
                        return f"{new_timestamp_str}"
        except Exception as e:
            logger.debug(f"Linux format update failed: {e}")
            pass
        
        try:
            # Apache format: "[Thu Jun 09 06:07:04 2005] [notice]..."
            if line.startswith('[') and ']' in line:
                bracket_end = line.index(']')
                new_timestamp_str = new_dt.strftime("[%a %b %d %H:%M:%S %Y]")
                return new_timestamp_str + line[bracket_end + 1:]
        except:
            pass
        
        try:
            # Android format: "12-17 19:31:36.263  1795  1825 I..."
            if len(line) > 18 and line[2] == '-' and line[5] == ' ':
                new_timestamp_str = new_dt.strftime("%m-%d %H:%M:%S.%f")[:-3]  # Keep milliseconds
                return new_timestamp_str + line[18:]
        except:
            pass
        
        try:
            # Zookeeper format: "2015-07-29 17:41:41,536 - INFO..."
            if len(line) > 23 and line[4] == '-' and line[7] == '-':
                new_timestamp_str = new_dt.strftime("%Y-%m-%d %H:%M:%S")
                milliseconds = int((new_timestamp % 1) * 1000)
                new_timestamp_str += f",{milliseconds:03d}"
                return new_timestamp_str + " " + line[23:].lstrip()
        except:
            pass
        
        # If no format matched, return original line
        return line

    def _infer_log_type(self) -> Optional[str]:
        """Infer log type from the file path."""
        file_path = str(self.log_file).lower()
        if 'linux' in file_path:
            return 'linux'
        if 'apache' in file_path:
            return 'apache'
        if 'android' in file_path:
            return 'android'
        if 'hdfs' in file_path:
            return 'hdfs'
        if 'spark' in file_path:
            return 'spark'
        if 'zookeeper' in file_path:
            return 'zookeeper'
        return None
    
    def stream(self) -> Iterator[str]:
        """
        Stream log lines one by one.
        
        Yields:
            str: Individual log lines
        """
        self.start_time = time.time()
        self.line_count = 0
        last_timestamp = None
        
        # Start OpenTelemetry span if available
        span = None
        if OTEL_AVAILABLE:
            otel = get_instrumentation()
            if otel:
                span = otel.start_streaming_span(str(self.log_file), self.mode)
                # Record file size
                try:
                    file_size = self.log_file.stat().st_size
                    otel.record_file_size(file_size, str(self.log_file))
                except:
                    pass
        
        try:
            while True:
                try:
                    with open(self.log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        for line in f:
                            line = line.rstrip('\n\r')
                            if not line.strip():
                                continue
                            
                            self.line_count += 1
                            
                            # Parse original timestamp
                            original_timestamp = self._parse_timestamp(line)
                            
                            # Update timestamp in line if enabled
                            if self.update_timestamps:
                                line = self._update_timestamp_in_line(line, original_timestamp)
                            
                            # Calculate delay based on mode
                            delay = self._calculate_delay(line, original_timestamp)
                            
                            if delay > 0:
                                time.sleep(delay)
                            
                            # Prepare metadata
                            metadata = {
                                'line_number': self.line_count,
                                'timestamp': time.time(),
                                'source_file': str(self.log_file),
                                'mode': self.mode,
                                'original_timestamp': original_timestamp
                            }
                            
                            # Record OpenTelemetry metrics and logs
                            if OTEL_AVAILABLE:
                                otel = get_instrumentation()
                                if otel:
                                    log_type = self._infer_log_type()
                                    otel.record_line_streamed(log_type=log_type, source_file=str(self.log_file))
                                    parsed = parse_log_line(line)
                                    log_attributes = {
                                        "log.source.file": str(self.log_file),
                                        "log.line_number": self.line_count,
                                        "log.streaming.mode": self.mode,
                                        "log.parsed.timestamp": parsed.timestamp,
                                        "log.parsed.level": parsed.level
                                    }
                                    if log_type:
                                        log_attributes["log.type"] = log_type
                                    if span:
                                        span_context = span.get_span_context()
                                        if span_context and span_context.trace_id:
                                            log_attributes["trace_id"] = f"{span_context.trace_id:032x}"
                                        if span_context and span_context.span_id:
                                            log_attributes["span_id"] = f"{span_context.span_id:016x}"
                                    trace_id = log_attributes.get("trace_id", "")
                                    span_id = log_attributes.get("span_id", "")
                                    if DB_AVAILABLE and _db_sink_enabled:
                                        try:
                                            if parsed.level == "INFO":
                                                writer = _get_clickhouse_writer()
                                                if writer:
                                                    writer.insert_log(
                                                        parsed=parsed.to_dict(),
                                                        source_file=str(self.log_file),
                                                        line_number=self.line_count,
                                                        trace_id=trace_id,
                                                        span_id=span_id,
                                                    )
                                            elif parsed.level in {"WARNING", "ERROR"}:
                                                writer = _get_qdrant_writer()
                                                if writer:
                                                    writer.upsert_log(
                                                        parsed=parsed.to_dict(),
                                                        source_file=str(self.log_file),
                                                        line_number=self.line_count,
                                                        trace_id=trace_id,
                                                        span_id=span_id,
                                                    )
                                        except Exception as e:
                                            logger.debug(f"DB write failed: {e}")
                                    if span:
                                        # Attach trace context to log records
                                        with use_span(span, end_on_exit=False):
                                            otel.emit_log_line(
                                                log_line=json.dumps(parsed.to_dict(), ensure_ascii=True),
                                                severity=parsed.level,
                                                attributes=log_attributes
                                            )
                                    else:
                                        otel.emit_log_line(
                                            log_line=json.dumps(parsed.to_dict(), ensure_ascii=True),
                                            severity=parsed.level,
                                            attributes=log_attributes
                                        )
                            
                            # Call callback if provided
                            if self.callback:
                                try:
                                    self.callback(line, metadata)
                                except Exception as e:
                                    logger.warning(f"Callback error: {e}")
                            
                            last_timestamp = original_timestamp
                            yield line
                    
                    # If not looping, break after reading file once
                    if not self.loop:
                        break
                        
                    logger.info(f"Reached end of file. Looping back to start...")
                
                except KeyboardInterrupt:
                    logger.info("Streaming interrupted by user")
                    break
                except Exception as e:
                    logger.error(f"Error streaming logs: {e}")
                    if span:
                        span.set_status(Status(StatusCode.ERROR, str(e)))
                    break
        finally:
            # End OpenTelemetry span and record duration
            if span:
                duration = time.time() - self.start_time
                if OTEL_AVAILABLE:
                    otel = get_instrumentation()
                    if otel:
                        log_type = self._infer_log_type()
                        otel.record_streaming_duration(duration, log_type)
                span.end()
    
    def _calculate_delay(self, line: str, last_timestamp: Optional[float]) -> float:
        """
        Calculate delay before yielding next line based on streaming mode.
        
        Returns:
            float: Delay in seconds
        """
        if self.mode == "fixed-rate":
            # Fixed rate: 1/rate seconds per line
            return 1.0 / self.rate if self.rate > 0 else 0
        
        elif self.mode == "real-time":
            # Real-time: Use actual timestamps from logs
            current_timestamp = self._parse_timestamp(line)
            if current_timestamp and last_timestamp:
                delay = current_timestamp - last_timestamp
                # Cap delay at reasonable maximum (e.g., 1 hour)
                return max(0, min(delay, 3600))
            # Fallback to fixed rate if timestamps not parseable
            return 1.0 / self.rate if self.rate > 0 else 0
        
        elif self.mode == "random":
            # Random: Random delay between 0 and 2/rate
            return random.uniform(0, 2.0 / self.rate) if self.rate > 0 else 0
        
        else:
            # Default: no delay
            return 0
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get streaming statistics.
        
        Returns:
            dict: Statistics including lines streamed, duration, etc.
        """
        if self.start_time is None:
            return {}
        
        duration = time.time() - self.start_time
        avg_rate = self.line_count / duration if duration > 0 else 0
        
        return {
            'lines_streamed': self.line_count,
            'duration_seconds': duration,
            'average_rate': avg_rate,
            'source_file': str(self.log_file),
            'mode': self.mode
        }


class MultiFileLogStreamer:
    """
    Streams multiple log files simultaneously, simulating logs from multiple sources.
    """
    
    def __init__(
        self,
        log_files: list[str | Path],
        rate: float = 1.0,
        mode: str = "fixed-rate",
        shuffle: bool = False
    ):
        """
        Initialize multi-file log streamer.
        
        Args:
            log_files: List of log file paths
            rate: Streaming rate per file
            mode: Streaming mode
            shuffle: Whether to shuffle file order
        """
        self.log_files = [Path(f) for f in log_files]
        self.rate = rate
        self.mode = mode
        self.shuffle = shuffle
        
        # Create streamers for each file
        self.streamers = [
            LogStreamer(f, rate=rate, mode=mode, loop=False, update_timestamps=True)
            for f in self.log_files
        ]
    
    def stream(self) -> Iterator[tuple[str, str]]:
        """
        Stream logs from all files interleaved.
        
        Yields:
            tuple: (source_file, log_line)
        """
        # Use round-robin or shuffle order
        file_indices = list(range(len(self.streamers)))
        if self.shuffle:
            random.shuffle(file_indices)
        
        iterators = [iter(s.stream()) for s in self.streamers]
        active = set(range(len(self.streamers)))
        
        while active:
            for idx in file_indices:
                if idx not in active:
                    continue
                
                try:
                    line = next(iterators[idx])
                    yield (str(self.log_files[idx]), line)
                except StopIteration:
                    active.remove(idx)
                except Exception as e:
                    logger.error(f"Error streaming from {self.log_files[idx]}: {e}")
                    active.remove(idx)

