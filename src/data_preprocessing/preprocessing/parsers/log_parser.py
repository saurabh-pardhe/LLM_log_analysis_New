"""
Unified log parser for multiple dataset formats.

Parses common LogHub datasets into a single normalized format:
- timestamp (ISO-8601 string or None)
- level (normalized severity or "UNKNOWN")
- message (remaining log message)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Tuple


LEVEL_MAP = {
    "TRACE": "TRACE",
    "DEBUG": "DEBUG",
    "INFO": "INFO",
    "NOTICE": "INFO",
    "WARN": "WARNING",
    "WARNING": "WARNING",
    "ERROR": "ERROR",
    "ERR": "ERROR",
    "CRIT": "CRITICAL",
    "CRITICAL": "CRITICAL",
    "ALERT": "ALERT",
    "EMERG": "EMERGENCY",
    "FATAL": "FATAL",
}


@dataclass(frozen=True)
class ParsedLog:
    timestamp: Optional[str]
    level: str
    message: str
    raw: str

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "level": self.level,
            "message": self.message,
            "raw": self.raw,
        }


_RE_APACHE = re.compile(
    r"^\[(?P<ts>[A-Za-z]{3} [A-Za-z]{3}\s+\d{1,2} \d{2}:\d{2}:\d{2} \d{4})\]\s+\[(?P<lvl>[A-Za-z]+)\]\s+(?P<msg>.*)$"
)
_RE_LINUX = re.compile(
    r"^(?P<ts>[A-Za-z]{3}\s+\d{1,2} \d{2}:\d{2}:\d{2})\s+\S+\s+(?P<msg>.*)$"
)
_RE_ZOOKEEPER = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3})\s+-\s+(?P<lvl>[A-Z]+)\s+.*-\s+(?P<msg>.*)$"
)
_RE_ANDROID = re.compile(
    r"^(?P<ts>\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3})\s+\d+\s+\d+\s+(?P<lvl>[VDIWEF])\s+(?P<tag>[^:]+):\s+(?P<msg>.*)$"
)
_RE_HDFS = re.compile(
    r"^(?P<ts>\d{6} \d{6})\s+\d+\s+(?P<lvl>[A-Z]+)\s+[^:]+:\s+(?P<msg>.*)$"
)

_RE_LEVEL_ANY = re.compile(r"\b(INFO|WARN|WARNING|ERROR|DEBUG|TRACE|FATAL|CRIT|NOTICE)\b")


def _normalize_level(level: str) -> str:
    if not level:
        return "UNKNOWN"
    return LEVEL_MAP.get(level.upper(), level.upper())


def _infer_level_from_message(message: str) -> str:
    """Infer log level from message content using keyword analysis."""
    msg_lower = message.lower()
    
    # FATAL/CRITICAL indicators
    if any(word in msg_lower for word in ["fatal", "critical", "panic", "abort", "segfault", "core dumped"]):
        return "FATAL"
    
    # ERROR indicators
    if any(word in msg_lower for word in [
        " error", "exception", " fail", "failure", "cannot", "unable", 
        "denied", "refused", "invalid", "illegal", "forbidden"
    ]):
        return "ERROR"
    
    # WARNING indicators
    if any(word in msg_lower for word in [
        "warning", " warn", "deprecated", "retry", "timeout", "slow",
        "connection lost", "reconnect"
    ]):
        return "WARNING"
    
    # Return UNKNOWN if no keywords found (will try fallback later)
    return "UNKNOWN"


def _format_ts(dt: datetime) -> str:
    return dt.isoformat()


def _parse_apache(line: str) -> Optional[Tuple[str, str, str]]:
    match = _RE_APACHE.match(line)
    if not match:
        return None
    ts = datetime.strptime(match.group("ts"), "%a %b %d %H:%M:%S %Y")
    level = _normalize_level(match.group("lvl"))
    return _format_ts(ts), level, match.group("msg")


def _parse_linux(line: str) -> Optional[Tuple[str, str, str]]:
    match = _RE_LINUX.match(line)
    if not match:
        return None
    ts_str = match.group("ts")
    ts = datetime.strptime(ts_str, "%b %d %H:%M:%S")
    ts = ts.replace(year=datetime.now().year)
    msg = match.group("msg")
    
    # Try to find explicit level keyword first
    level_match = _RE_LEVEL_ANY.search(msg)
    if level_match:
        level = _normalize_level(level_match.group(1))
    else:
        # If no explicit level, infer from message content
        level = _infer_level_from_message(msg)
    
    return _format_ts(ts), level, msg


def _parse_zookeeper(line: str) -> Optional[Tuple[str, str, str]]:
    match = _RE_ZOOKEEPER.match(line)
    if not match:
        return None
    ts = datetime.strptime(match.group("ts"), "%Y-%m-%d %H:%M:%S,%f")
    level = _normalize_level(match.group("lvl"))
    return _format_ts(ts), level, match.group("msg")


def _parse_android(line: str) -> Optional[Tuple[str, str, str]]:
    match = _RE_ANDROID.match(line)
    if not match:
        return None
    ts = datetime.strptime(match.group("ts"), "%m-%d %H:%M:%S.%f")
    ts = ts.replace(year=datetime.now().year)
    lvl_letter = match.group("lvl").upper()
    level = {
        "V": "TRACE",
        "D": "DEBUG",
        "I": "INFO",
        "W": "WARNING",
        "E": "ERROR",
        "F": "FATAL",
    }.get(lvl_letter, "UNKNOWN")
    msg = f"{match.group('tag').strip()}: {match.group('msg')}"
    return _format_ts(ts), level, msg


def _parse_hdfs(line: str) -> Optional[Tuple[str, str, str]]:
    match = _RE_HDFS.match(line)
    if not match:
        return None
    ts = datetime.strptime(match.group("ts"), "%y%m%d %H%M%S")
    level = _normalize_level(match.group("lvl"))
    return _format_ts(ts), level, match.group("msg")


def parse_log_line(line: str) -> ParsedLog:
    """
    Parse a single log line into a normalized format.

    If no known format matches, timestamp is None and level is best-effort.
    """
    parsers = (_parse_zookeeper, _parse_apache, _parse_hdfs, _parse_android, _parse_linux)
    for parser in parsers:
        parsed = parser(line)
        if parsed:
            ts, level, msg = parsed
            return ParsedLog(timestamp=ts, level=level, message=msg, raw=line)

    level_match = _RE_LEVEL_ANY.search(line)
    level = _normalize_level(level_match.group(1)) if level_match else "UNKNOWN"
    return ParsedLog(timestamp=None, level=level, message=line, raw=line)

