#!/usr/bin/env python3
"""
Populate Grafana Log Dashboard with test data.
Pushes logs directly to Loki so dashboard shows data immediately.
"""

import requests
import time
import json
from datetime import datetime, timedelta

LOKI_URL = "http://localhost:3100/loki/api/v1/push"

def push_logs_to_loki():
    """Push test logs with various levels and sources to Loki."""
    
    print("🚀 Populating Loki with test logs...")
    
    sources = ["android", "linux", "hdfs", "apache"]
    levels = ["info", "warn", "error", "debug"]
    
    log_messages = [
        "Application started successfully",
        "Processing batch of 1000 records",
        "Database connection established",
        "Cache hit rate: 85%",
        "Warning: High memory usage detected",
        "Error: Connection timeout after 30s",
        "User authentication successful",
        "API request completed in 45ms",
        "Background job scheduled",
        "Configuration reloaded",
    ]
    
    total_logs = 0
    now = time.time()
    
    # Push logs spread over last 5 minutes
    for i in range(100):
        timestamp = int((now - (i * 3)) * 1e9)  # Every 3 seconds
        source = sources[i % len(sources)]
        level = levels[i % len(levels)]
        message = log_messages[i % len(log_messages)]
        
        full_message = f"[{source.upper()}] {message} (entry #{i})"
        
        payload = {
            "streams": [{
                "stream": {
                    "job": "log-streamer",
                    "source": source,
                    "level": level,
                },
                "values": [[str(timestamp), full_message]]
            }]
        }
        
        try:
            response = requests.post(
                LOKI_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=2
            )
            if response.status_code == 204:
                total_logs += 1
            elif i == 0:
                print(f"❌ First push failed: {response.status_code} - {response.text}")
        except Exception as e:
            if i == 0:
                print(f"❌ Failed to connect to Loki: {e}")
                return False
    
    print(f"✅ Successfully pushed {total_logs} logs to Loki")
    print(f"\n📊 View dashboards:")
    print(f"   • Log Streaming: http://localhost:3000/d/log-streaming-main")
    print(f"   • RAGAS Metrics:  http://localhost:3000/d/rag-evaluation")
    print(f"\n💡 Tip: Run 'make dashboard-logs' to open the log dashboard")
    
    return True

if __name__ == "__main__":
    success = push_logs_to_loki()
    exit(0 if success else 1)

