"""Legacy entrypoint kept for compatibility with existing imports."""

from .log_parser import ParsedLog, parse_log_line

__all__ = ["ParsedLog", "parse_log_line"]