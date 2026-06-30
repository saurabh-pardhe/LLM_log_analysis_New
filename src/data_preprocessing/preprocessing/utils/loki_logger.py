"""
Python logging handler that sends logs to Loki.
"""

import logging
import time
from typing import Optional
from .loki_client import LokiClient


class LokiHandler(logging.Handler):
    """
    Logging handler that sends logs to Loki.
    
    Usage:
        handler = LokiHandler(loki_url="http://loki:3100", labels={"job": "my-service"})
        logger.addHandler(handler)
    """
    
    def __init__(self, loki_url: str = "http://loki:3100", labels: Optional[dict] = None, batch_size: int = 100):
        """
        Initialize Loki logging handler.
        
        Args:
            loki_url: Loki endpoint URL
            labels: Default labels to apply to all logs
            batch_size: Number of logs to batch before sending
        """
        super().__init__()
        self.client = LokiClient(endpoint=loki_url, labels=labels or {})
        self.batch_size = batch_size
        self.batch = []
    
    def emit(self, record: logging.LogRecord):
        """
        Emit a log record to Loki.
        
        Args:
            record: Log record to emit
        """
        try:
            # Format the message
            message = self.format(record)
            
            # Extract labels from the log record
            labels = {
                "level": record.levelname.lower(),
                "logger": record.name,
            }
            
            # Add custom fields if present
            if hasattr(record, "source_file"):
                labels["source_file"] = record.source_file
            if hasattr(record, "log_type"):
                labels["log_type"] = record.log_type
            
            # Convert timestamp to nanoseconds
            timestamp = int(record.created * 1e9)
            
            # Add to batch
            self.batch.append((message, labels, timestamp))
            
            # Send batch if it's full
            if len(self.batch) >= self.batch_size:
                self.flush()
        
        except Exception as e:
            self.handleError(record)
    
    def flush(self):
        """Flush any pending logs."""
        if self.batch:
            self.client.push_logs_batch(self.batch)
            self.batch = []
    
    def close(self):
        """Close the handler and flush any pending logs."""
        self.flush()
        self.client.close()
        super().close()

