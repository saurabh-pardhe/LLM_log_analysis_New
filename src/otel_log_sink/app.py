from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict

import gzip

from fastapi import FastAPI, Request, Response

from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest
from google.protobuf.json_format import Parse

from db.clickhouse.client import ClickHouseLogWriter
from db.qdrant.client import QdrantLogWriter


app = FastAPI(title="OTEL Log Sink")


def _any_value_to_python(value: Any) -> Any:
    kind = value.WhichOneof("value")
    if kind == "string_value":
        return value.string_value
    if kind == "bool_value":
        return value.bool_value
    if kind == "int_value":
        return value.int_value
    if kind == "double_value":
        return value.double_value
    if kind == "bytes_value":
        return value.bytes_value.decode("utf-8", errors="replace")
    if kind == "array_value":
        return [_any_value_to_python(v) for v in value.array_value.values]
    if kind == "kvlist_value":
        return {kv.key: _any_value_to_python(kv.value) for kv in value.kvlist_value.values}
    return None


def _severity_from_number(number: int) -> str:
    if number >= 21:
        return "FATAL"
    if number >= 17:
        return "ERROR"
    if number >= 13:
        return "WARNING"
    if number >= 9:
        return "INFO"
    if number >= 5:
        return "DEBUG"
    if number >= 1:
        return "TRACE"
    return "UNKNOWN"


def _infer_log_level(message: str) -> str:
    """Infer log level from message content using keyword analysis."""
    msg_lower = message.lower()
    
    # FATAL/CRITICAL indicators
    if any(word in msg_lower for word in ["fatal", "critical", "panic", "abort", "segfault", "core dumped"]):
        return "FATAL"
    
    # ERROR indicators
    if any(word in msg_lower for word in [
        "error", "exception", "failed", "failure", "cannot", "unable", 
        "denied", "refused", "invalid", "illegal", "forbidden"
    ]):
        return "ERROR"
    
    # WARNING indicators
    if any(word in msg_lower for word in [
        "warning", "warn", "deprecated", "retry", "timeout", "slow",
        "authentication failure", "connection lost", "reconnect"
    ]):
        return "WARNING"
    
    # INFO indicators (default for most structured logs)
    if any(word in msg_lower for word in [
        "info", "start", "stop", "connect", "disconnect", "complete",
        "success", "initialized", "ready", "listening"
    ]):
        return "INFO"
    
    # DEBUG indicators
    if any(word in msg_lower for word in ["debug", "trace", "verbose"]):
        return "DEBUG"
    
    # Default to INFO for unclassified logs
    return "INFO"


def _extract_parsed(body: str) -> Dict[str, Any]:
    try:
        parsed = json.loads(body)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    return {"timestamp": None, "level": "UNKNOWN", "message": body, "raw": body}


def _format_ts_nanos(nanos: int) -> str | None:
    if not nanos:
        return None
    return datetime.fromtimestamp(nanos / 1_000_000_000, tz=timezone.utc).isoformat()


@app.post("/v1/logs")
async def ingest_logs(request: Request) -> Response:
    body = await request.body()
    if request.headers.get("content-encoding", "").lower() == "gzip":
        try:
            body = gzip.decompress(body)
        except OSError as exc:
            return Response(status_code=400, content=f"Failed to decompress gzip payload: {exc}")
    export_request = ExportLogsServiceRequest()
    try:
        export_request = ExportLogsServiceRequest.FromString(body)
    except Exception:
        try:
            Parse(body.decode("utf-8"), export_request)
        except Exception as exc:
            return Response(status_code=400, content=f"Failed to parse OTLP logs payload: {exc}")

    ch_writer = ClickHouseLogWriter.from_env()
    qd_writer = QdrantLogWriter.from_env()

    for resource_logs in export_request.resource_logs:
        for scope_logs in resource_logs.scope_logs:
            for record in scope_logs.log_records:
                msg = _any_value_to_python(record.body) or ""
                msg_str = str(msg)
                parsed = _extract_parsed(msg_str)

                if not parsed.get("timestamp"):
                    parsed["timestamp"] = _format_ts_nanos(record.time_unix_nano)

                # Get initial level from various sources
                level = record.severity_text or parsed.get("level") or _severity_from_number(record.severity_number)
                level = str(level).upper()
                
                # If level is UNKNOWN, try to infer from message content
                if level == "UNKNOWN":
                    # Try to get message from parsed data or raw body
                    message = parsed.get("message") or msg_str
                    if message:
                        inferred_level = _infer_log_level(message)
                        if inferred_level != "INFO":  # Only override if we have a strong signal
                            level = inferred_level
                
                parsed["level"] = level

                trace_id = record.trace_id.hex() if record.trace_id else ""
                span_id = record.span_id.hex() if record.span_id else ""

                attrs = {kv.key: _any_value_to_python(kv.value) for kv in record.attributes}
                source_file = attrs.get("log.source.file", "")
                line_number = int(attrs.get("log.line_number", 0) or 0)

                # Store ALL logs in ClickHouse (no filtering)
                ch_writer.insert_log(
                    parsed=parsed,
                    source_file=source_file,
                    line_number=line_number,
                    trace_id=trace_id,
                    span_id=span_id,
                )
                
                # Also store WARNING/ERROR in Qdrant for anomaly detection
                if level in {"WARNING", "ERROR", "FATAL"}:
                    qd_writer.upsert_log(
                        parsed=parsed,
                        source_file=source_file,
                        line_number=line_number,
                        trace_id=trace_id,
                        span_id=span_id,
                    )

    return Response(status_code=200)

