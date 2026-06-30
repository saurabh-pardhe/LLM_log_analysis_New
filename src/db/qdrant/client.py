"""
Qdrant log writer for non-INFO logs.
"""

from __future__ import annotations

import hashlib
import math
import re
import uuid
import os
from typing import Optional, List

try:
    from qdrant_client import QdrantClient, models
    from qdrant_client.models import VectorParams, Distance
    _QDRANT_AVAILABLE = True
except ImportError:
    _QDRANT_AVAILABLE = False

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"


def _hash_embedding(text: str, dim: int = 64) -> List[float]:
    """
    Simple hash-based embedding (token hashing + L2 normalization).
    """
    vec = [0.0] * dim
    for token in _TOKEN_RE.findall(text.lower()):
        h = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
        idx = h % dim
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class QdrantLogWriter:
    def __init__(
        self,
        host: str,
        port: int,
        collection: str,
    ) -> None:
        if not _QDRANT_AVAILABLE:
            raise RuntimeError("qdrant-client is not installed")
        self._client = QdrantClient(host=host, port=port)
        self._collection = collection
        self._ensure_collection()

    @classmethod
    def from_env(cls) -> "QdrantLogWriter":
        return cls(
            host=os.getenv("QDRANT_HOST", "qdrant"),
            port=int(os.getenv("QDRANT_PORT", "6333")),
            collection=os.getenv("QDRANT_COLLECTION", "log_vectors"),
        )

    def _ensure_collection(self) -> None:
        collections = self._client.get_collections().collections
        vector_size = self._client.get_embedding_size(_EMBEDDING_MODEL_NAME)
        if not any(c.name == self._collection for c in collections):
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    def upsert_log(
        self,
        parsed: dict,
        source_file: str,
        line_number: int,
        trace_id: str,
        span_id: str,
    ) -> None:
        payload = {
            "timestamp": parsed.get("timestamp"),
            "level": parsed.get("level"),
            "message": parsed.get("message"),
            "raw": parsed.get("raw"),
            "source_file": source_file,
            "line_number": line_number,
            "trace_id": trace_id,
            "span_id": span_id,
        }
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source_file}:{line_number}"))
        document = models.Document(text=parsed.get("message", ""), model=_EMBEDDING_MODEL_NAME)
        self._client.upload_collection(
            collection_name=self._collection,
            vectors=[document],
            ids=[point_id],
            payload=[payload],
        )

