"""
ClickHouse log writer for parsed logs.
"""

from __future__ import annotations

import os
from dataclasses import asdict
from typing import Optional

try:
    import clickhouse_connect
    _CLICKHOUSE_AVAILABLE = True
except ImportError:
    _CLICKHOUSE_AVAILABLE = False


class ClickHouseLogWriter:
    def __init__(
        self,
        host: str,
        port: int,
        database: str,
        table: str,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ) -> None:
        if not _CLICKHOUSE_AVAILABLE:
            raise RuntimeError("clickhouse-connect is not installed")
        self._client = clickhouse_connect.get_client(
            host=host,
            port=port,
            username=username,
            password=password,
            database=database,
        )
        self._database = database
        self._table = table
        self._ensure_table()

    @classmethod
    def from_env(cls) -> "ClickHouseLogWriter":
        return cls(
            host=os.getenv("CLICKHOUSE_HOST", "clickhouse"),
            port=int(os.getenv("CLICKHOUSE_PORT", "8123")),
            database=os.getenv("CLICKHOUSE_DATABASE", "default"),
            table=os.getenv("CLICKHOUSE_TABLE", "parsed_logs"),
            username=os.getenv("CLICKHOUSE_USER"),
            password=os.getenv("CLICKHOUSE_PASSWORD"),
        )

    def _ensure_table(self) -> None:
        self._client.command(
            f"""
            CREATE TABLE IF NOT EXISTS {self._database}.{self._table} (
                timestamp Nullable(DateTime64(3)),
                level String,
                message String,
                raw String,
                source_file String,
                line_number UInt64,
                trace_id String,
                span_id String
            )
            ENGINE = MergeTree
            ORDER BY (timestamp, level)
            SETTINGS allow_nullable_key = 1
            """
        )

    def insert_log(
        self,
        parsed: dict,
        source_file: str,
        line_number: int,
        trace_id: str,
        span_id: str,
    ) -> None:
        columns = [
            "timestamp",
            "level",
            "message",
            "raw",
            "source_file",
            "line_number",
            "trace_id",
            "span_id",
        ]
        row = [
            parsed.get("timestamp"),
            parsed.get("level"),
            parsed.get("message"),
            parsed.get("raw"),
            source_file,
            line_number,
            trace_id,
            span_id,
        ]
        self._client.insert(self._table, [row], column_names=columns)

