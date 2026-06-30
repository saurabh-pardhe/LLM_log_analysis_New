# Log Streaming Dashboard Guide

## Overview

The **Log Streaming Dashboard** provides real-time visualization and analytics for all log data being ingested into your MLOps system. It displays data from Loki (raw logs) and ClickHouse (structured logs).

## Dashboard URL

```
http://localhost:3000/d/log-streaming-main
```

Or use the Makefile command:
```bash
make dashboard-logs
```

## Dashboard Panels

### 1. **Key Metrics (Top Row)**

#### Total Logs Ingested
- Shows the total number of logs ingested in the selected time range
- Color-coded thresholds:
  - Green: 0-1,000 logs
  - Yellow: 1,000-10,000 logs
  - Red: 10,000+ logs

#### Logs/Second
- Real-time ingestion rate
- Helps identify spikes or drops in log volume
- Thresholds:
  - Green: 0-50 logs/s
  - Yellow: 50-100 logs/s
  - Red: 100+ logs/s

#### Error Count
- Total errors detected in the time range
- Searches for keywords: "error", "exception", "fail"
- Thresholds:
  - Green: 0-10 errors
  - Yellow: 10-50 errors
  - Red: 50+ errors

#### Active Streamers
- Number of log streamers currently sending data
- Red if 0 (no streamers active)
- Green if 1+ (streamers active)

### 2. **Log Ingestion Rate by Source**
- Time series graph showing logs/second for each streamer
- Legend displays:
  - Mean rate
  - Last value
  - Maximum rate
- Useful for identifying which log sources are most active

### 3. **Log Distribution by Source**
- Donut chart showing percentage breakdown of logs by source
- Helps understand which systems generate the most logs
- Displays both count and percentage

### 4. **Error Rate Over Time**
- Time series showing errors, warnings, and exceptions over time
- Color-coded:
  - Red: Errors
  - Yellow: Warnings
  - Blue: Exceptions
- Helps identify error patterns and spikes

### 5. **Recent Error Logs**
- Live log viewer showing only error messages
- Features:
  - Timestamp display
  - Log message wrapping
  - Pretty formatting
  - Log details on click
- Sorted by most recent first

### 6. **Live Log Stream (All)**
- Real-time view of all incoming logs
- Shows logs from all sources
- Auto-refreshes every 10 seconds
- Useful for debugging and monitoring

### 7. **Top Error Messages**
- Table showing the 10 most common error messages
- Sorted by frequency
- Helps identify recurring issues

## Data Sources

### Loki
- **Purpose**: Raw log storage and querying
- **URL**: http://loki:3100
- **Used for**: Real-time log streaming, error detection, log aggregation

### ClickHouse (Optional)
- **Purpose**: Structured log analytics
- **URL**: http://clickhouse:8123
- **Used for**: Complex queries, aggregations, historical analysis
- **Plugin**: grafana-clickhouse-datasource (auto-installed)

## Available Log Streamers

The dashboard shows data from these log sources:
1. **HDFS** - Hadoop Distributed File System logs
2. **Spark** - Apache Spark application logs
3. **Linux** - Linux system logs
4. **Apache** - Apache web server logs
5. **Android** - Android application logs
6. **Zookeeper** - Apache Zookeeper logs

## Quick Start

### 1. Start Services and Streamers
```bash
# Start core services
make services

# Start a specific streamer (e.g., Android)
make streamer-android

# Or start all streamers
make streamers-all
```

### 2. Open the Dashboard
```bash
make dashboard-logs
```

Or manually navigate to: `http://localhost:3000/d/log-streaming-main`

### 3. Explore the Data
- Use the time picker (top right) to adjust the time range
- Click on log lines to see full details
- Use the refresh dropdown to set auto-refresh interval (5s, 10s, 30s, etc.)

## Dashboard Features

### Time Range Selection
- Default: Last 30 minutes
- Quick ranges: 5m, 15m, 30m, 1h, 6h, 12h, 24h, 7d, 30d
- Custom range: Click and drag on any graph

### Auto-Refresh
- Default: 10 seconds
- Options: 5s, 10s, 30s, 1m, 5m
- Toggle on/off in top right corner

### Filtering
- Click on any legend item to filter by that source
- Use Loki query syntax for advanced filtering:
  ```
  {job="streamer-android"} |~ "error"
  {job=~"streamer-.*"} |= "exception"
  ```

### Exporting Data
- Click panel title → Inspect → Data
- Export as CSV or JSON
- View raw queries

## Common Use Cases

### 1. Monitor Error Rates
- Watch the "Error Rate Over Time" panel
- Set up alerts if error rate exceeds threshold
- Investigate spikes using "Recent Error Logs"

### 2. Debug Specific Issues
- Use "Live Log Stream" to watch logs in real-time
- Filter by source using the legend
- Search for specific error messages

### 3. Analyze Log Patterns
- Use "Log Distribution by Source" to understand log volume
- Check "Top Error Messages" for recurring issues
- Compare ingestion rates across sources

### 4. Performance Monitoring
- Monitor "Logs/Second" for ingestion performance
- Check if streamers are active
- Identify bottlenecks or failures

## Troubleshooting

### No Data Showing
1. Check if streamers are running:
   ```bash
   make status
   ```
2. Verify Loki is accessible:
   ```bash
   curl http://localhost:3100/ready
   ```
3. Check streamer logs:
   ```bash
   make logs-streamers
   ```

### Dashboard Not Loading
1. Restart Grafana:
   ```bash
   docker compose -f docker-compose.services.yml restart grafana
   ```
2. Check Grafana logs:
   ```bash
   docker logs mlops-for-small-language-models-team-1-grafana-1
   ```

### ClickHouse Plugin Not Working
The ClickHouse plugin is automatically installed. If issues persist:
1. Check if plugin is installed:
   ```bash
   docker exec mlops-for-small-language-models-team-1-grafana-1 grafana-cli plugins ls
   ```
2. Manually install if needed:
   ```bash
   docker exec mlops-for-small-language-models-team-1-grafana-1 grafana-cli plugins install grafana-clickhouse-datasource
   ```

## Advanced Queries

### Loki Query Examples

**All logs from Android streamer:**
```
{job="streamer-android"}
```

**Errors from any streamer:**
```
{job=~"streamer-.*"} |~ "(?i)error"
```

**Logs containing specific text:**
```
{job=~".+"} |= "connection refused"
```

**Logs NOT containing text:**
```
{job=~".+"} != "debug"
```

**Regex pattern matching:**
```
{job=~".+"} |~ "HTTP [45][0-9]{2}"
```

### ClickHouse Query Examples (Future)

Once ClickHouse datasource is fully configured, you can run SQL queries:

```sql
-- Count logs by level
SELECT log_level, COUNT(*) as count
FROM parsed_logs
WHERE timestamp > now() - INTERVAL 1 HOUR
GROUP BY log_level
ORDER BY count DESC
```

```sql
-- Top error messages
SELECT content, COUNT(*) as occurrences
FROM parsed_logs
WHERE log_level = 'ERROR'
GROUP BY content
ORDER BY occurrences DESC
LIMIT 10
```

## Related Commands

```bash
# View all available commands
make help

# Start services
make services

# Start specific streamer
make streamer-android
make streamer-hdfs
make streamer-spark

# View logs
make logs-streamers
make logs

# Check status
make status

# Open other dashboards
make dashboard          # Grafana home
make dashboard-ragas    # RAGAS evaluation dashboard
```

## Next Steps

1. **Customize the Dashboard**: Edit panels, add new queries, adjust thresholds
2. **Set Up Alerts**: Configure Grafana alerts for error thresholds
3. **Create Custom Views**: Build dashboards for specific use cases
4. **Integrate ClickHouse**: Add ClickHouse queries for advanced analytics

## Support

For issues or questions:
- Check the main [README.md](../README.md)
- Review [ARCHITECTURE.md](./ARCHITECTURE.md)
- See [QUICKSTART.md](./QUICKSTART.md)

