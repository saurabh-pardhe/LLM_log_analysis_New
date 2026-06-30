from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
import os
from typing import Any, Dict, List, Optional

import httpx
from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models


@dataclass
class QdrantToolConfig:
    host: str
    port: int
    collection: str
    top_k: int
    embedding_model: str


class QdrantTool:
    def __init__(self, config: QdrantToolConfig, verbose: bool = False, logger: Optional[logging.Logger] = None) -> None:
        self.config = config
        self.verbose = verbose
        self._logger = logger or logging.getLogger(__name__)
        self._client: Optional[QdrantClient] = None
        self._embedder: Optional[TextEmbedding] = None

    def search(self, query: str, filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not query:
            return []
        client = self._get_client()
        if not client:
            return []
        embedder = self._get_embedder()
        if not embedder:
            return []
        filter_obj = build_qdrant_filter(filters)
        if self.verbose:
            self._logger.info("Qdrant filter: %s", filter_obj)
        try:
            vector = list(embedder.embed([query]))[0].tolist()
            results = client.query_points(
                collection_name=self.config.collection,
                query_vector=vector,
                limit=self.config.top_k,
                query_filter=filter_obj,
            ).points
            hits = [{"payload": p.payload, "score": p.score} for p in results]
            if self.verbose:
                self._logger.info("Qdrant hits: %d", len(hits))
            return hits
        except Exception:
            if self.verbose:
                self._logger.exception("Qdrant query failed")
            return []

    def _get_client(self) -> Optional[QdrantClient]:
        if self._client is not None:
            return self._client
        try:
            if not hasattr(QdrantClient, "search") and hasattr(QdrantClient, "search_points"):
                QdrantClient.search = QdrantClient.search_points  # type: ignore[assignment]
            # Initialize client with prefer_grpc=False to use HTTP (more stable for embeddings)
            self._client = QdrantClient(
                host=self.config.host, 
                port=self.config.port,
                prefer_grpc=False
            )
            return self._client
        except Exception:
            return None

    def _get_embedder(self) -> Optional[TextEmbedding]:
        if self._embedder is not None:
            return self._embedder
        try:
            cache_dir = os.getenv("FASTEMBED_CACHE", "/app/.fastembed")
            self._embedder = TextEmbedding(
                model_name=self.config.embedding_model,
                cache_dir=cache_dir,
            )
            if self.verbose:
                self._logger.info("FastEmbed model ready: %s", self.config.embedding_model)
            return self._embedder
        except Exception:
            if self.verbose:
                self._logger.exception("FastEmbed init failed")
            return None


@dataclass
class ClickHouseToolConfig:
    host: str
    port: int
    database: str
    user: str
    password: str


class ClickHouseTool:
    def __init__(self, config: ClickHouseToolConfig, verbose: bool = False, logger: Optional[logging.Logger] = None) -> None:
        self.config = config
        self.verbose = verbose
        self._logger = logger or logging.getLogger(__name__)

    async def query(self, sql: str) -> List[Dict[str, Any]]:
        url = f"http://{self.config.host}:{self.config.port}/"
        params = {"database": self.config.database}
        auth = (self.config.user, self.config.password) if self.config.user else None
        sql = sql.strip() + " FORMAT JSONEachRow"

        out: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(url, params=params, content=sql.encode("utf-8"), auth=auth)
                if r.status_code != 200:
                    if self.verbose:
                        self._logger.warning("ClickHouse HTTP %s: %s", r.status_code, r.text[:200])
                    return []
                for line in r.text.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        out.append(httpx.Response(200, content=line).json())
                    except Exception:
                        pass
        except Exception:
            if self.verbose:
                self._logger.exception("ClickHouse query failed")
            return []
        return out


def build_qdrant_filter(filters: Dict[str, Any]) -> Optional[models.Filter]:
    must: List[models.FieldCondition] = []
    severity = filters.get("severity")
    if isinstance(severity, list) and severity:
        must.append(models.FieldCondition(key="level", match=models.MatchAny(any=severity)))
    elif isinstance(severity, str) and severity:
        must.append(models.FieldCondition(key="level", match=models.MatchValue(value=severity)))

    for key in ["trace_id", "span_id", "source_file", "service_name"]:
        value = filters.get(key)
        if isinstance(value, list) and value:
            must.append(models.FieldCondition(key=key, match=models.MatchAny(any=value)))
        elif value:
            must.append(models.FieldCondition(key=key, match=models.MatchValue(value=value)))

    time_range = filters.get("time_range") or {}
    start = time_range.get("start")
    end = time_range.get("end")
    if isinstance(start, str):
        start = _parse_iso_timestamp(start)
    if isinstance(end, str):
        end = _parse_iso_timestamp(end)
    if start or end:
        must.append(models.FieldCondition(
            key="timestamp",
            range=models.Range(gte=start or None, lte=end or None),
        ))

    if not must:
        return None
    return models.Filter(must=must)


def extract_trace_ids(q_hits: List[Dict[str, Any]], limit: int = 3) -> List[str]:
    trace_ids: List[str] = []
    for h in q_hits:
        payload = h.get("payload") or {}
        tid = payload.get("trace_id") or ""
        if tid:
            trace_ids.append(tid)
    return list(dict.fromkeys(trace_ids))[:limit]


def _parse_iso_timestamp(value: str) -> Optional[float]:
    try:
        ts_str = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return None


def first_hit_timestamp(q_hits: List[Dict[str, Any]]) -> Optional[datetime]:
    for h in q_hits:
        payload = h.get("payload") or {}
        ts = payload.get("timestamp")
        if not ts:
            continue
        try:
            ts_str = str(ts).replace("Z", "+00:00")
            dt = datetime.fromisoformat(ts_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            continue
    return None


def resolve_time_range(
    filters: Dict[str, Any],
    q_hits: List[Dict[str, Any]],
    time_window_minutes: int,
) -> Optional[Dict[str, str]]:
    time_range = filters.get("time_range") or {}
    start = time_range.get("start")
    end = time_range.get("end")
    if not start or not end:
        ts = first_hit_timestamp(q_hits)
        if ts:
            start = (ts - timedelta(minutes=time_window_minutes)).isoformat()
            end = (ts + timedelta(minutes=time_window_minutes)).isoformat()
    if not start or not end:
        now = datetime.now(timezone.utc)
        start = (now - timedelta(minutes=time_window_minutes)).isoformat()
        end = now.isoformat()
    if start and end:
        return {"start": start, "end": end}
    return None


def build_clickhouse_where(filters: Dict[str, Any], trace_ids: Optional[List[str]] = None) -> str:
    clauses: List[str] = []
    clauses.extend(_trace_clause(filters, trace_ids))
    clauses.extend(_severity_clause(filters))
    clauses.extend(_simple_field_clause(filters, "span_id"))
    clauses.extend(_simple_field_clause(filters, "source_file"))
    clauses.extend(_time_clause(filters))
    if not clauses:
        return "1=1"
    return " AND ".join(clauses)


def _trace_clause(filters: Dict[str, Any], trace_ids: Optional[List[str]]) -> List[str]:
    if trace_ids:
        in_list = ",".join([f"'{tid}'" for tid in trace_ids])
        return [f"trace_id IN ({in_list})"]
    trace_id = filters.get("trace_id")
    if not trace_id:
        return []
    if isinstance(trace_id, list):
        in_list = ",".join([f"'{tid}'" for tid in trace_id])
        return [f"trace_id IN ({in_list})"]
    return [f"trace_id = '{trace_id}'"]


def _severity_clause(filters: Dict[str, Any]) -> List[str]:
    severity = filters.get("severity")
    if isinstance(severity, list) and severity:
        in_levels = ",".join([f"'{s}'" for s in severity])
        return [f"level IN ({in_levels})"]
    if isinstance(severity, str) and severity:
        return [f"level = '{severity}'"]
    return []


def _simple_field_clause(filters: Dict[str, Any], key: str) -> List[str]:
    value = filters.get(key)
    if not value:
        return []
    return [f"{key} = '{value}'"]


def _time_clause(filters: Dict[str, Any]) -> List[str]:
    time_range = filters.get("time_range") or {}
    start = time_range.get("start")
    end = time_range.get("end")
    if not (start and end):
        return []
    return [
        "timestamp >= parseDateTimeBestEffort('{start}') "
        "AND timestamp <= parseDateTimeBestEffort('{end}')".format(
            start=start, end=end
        )
    ]


__all__ = [
    "ClickHouseTool",
    "ClickHouseToolConfig",
    "QdrantTool",
    "QdrantToolConfig",
    "build_clickhouse_where",
    "build_qdrant_filter",
    "extract_trace_ids",
    "resolve_time_range",
]

