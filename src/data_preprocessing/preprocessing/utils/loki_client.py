"""
Direct Loki client for sending logs without OTEL complexity.
"""

import json
import logging
import requests
import time
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class LokiClient:
    """Simple client for pushing logs directly to Loki."""
    
    def __init__(self, endpoint: str = "http://loki:3100", labels: Optional[Dict[str, str]] = None):
        """
        Initialize Loki client.
        
        Args:
            endpoint: Loki endpoint URL
            labels: Default labels to apply to all log streams
        """
        self.endpoint = endpoint.rstrip("/")
        self.push_url = f"{self.endpoint}/loki/api/v1/push"
        self.default_labels = labels or {}
        self.session = requests.Session()
        logger.info(f"Loki client initialized: {self.push_url}")
    
    def push_log(self, message: str, labels: Optional[Dict[str, str]] = None, timestamp: Optional[int] = None):
        """
        Push a single log line to Loki.
        
        Args:
            message: Log message
            labels: Labels for this log (merged with default labels)
            timestamp: Unix timestamp in nanoseconds (default: now)
        """
        if timestamp is None:
            timestamp = int(time.time() * 1e9)  # Convert to nanoseconds
        
        # Merge labels
        all_labels = {**self.default_labels, **(labels or {})}
        
        # Build label string {key="value",key2="value2"}
        label_str = ",".join([f'{k}="{v}"' for k, v in all_labels.items()])
        label_str = f"{{{label_str}}}"
        
        # Build Loki push payload
        payload = {
            "streams": [
                {
                    "stream": all_labels,
                    "values": [
                        [str(timestamp), message]
                    ]
                }
            ]
        }
        
        try:
            response = self.session.post(
                self.push_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=2
            )
            if response.status_code != 204:
                logger.warning(f"Loki push failed: {response.status_code} - {response.text}")
        except Exception as e:
            logger.debug(f"Failed to push to Loki: {e}")
    
    def push_logs_batch(self, logs: list[tuple[str, Dict[str, str], Optional[int]]]):
        """
        Push multiple logs to Loki in a single request.
        
        Args:
            logs: List of (message, labels, timestamp) tuples
        """
        if not logs:
            return
        
        # Group logs by label set
        streams_by_labels = {}
        for message, labels, timestamp in logs:
            if timestamp is None:
                timestamp = int(time.time() * 1e9)
            
            all_labels = {**self.default_labels, **(labels or {})}
            label_key = json.dumps(all_labels, sort_keys=True)
            
            if label_key not in streams_by_labels:
                streams_by_labels[label_key] = {
                    "stream": all_labels,
                    "values": []
                }
            
            streams_by_labels[label_key]["values"].append([str(timestamp), message])
        
        # Build payload
        payload = {
            "streams": list(streams_by_labels.values())
        }
        
        try:
            response = self.session.post(
                self.push_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            if response.status_code != 204:
                logger.warning(f"Loki batch push failed: {response.status_code} - {response.text}")
            else:
                logger.debug(f"Pushed {len(logs)} logs to Loki in {len(streams_by_labels)} streams")
        except Exception as e:
            logger.warning(f"Failed to push batch to Loki: {e}")
    
    def close(self):
        """Close the session."""
        self.session.close()

