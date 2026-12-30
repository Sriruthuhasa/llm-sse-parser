"""Incremental Server-Sent Events parser for LLM streaming APIs."""

from .parser import SSEEvent, SSEParser, parse_stream
from .extract import collect_text, dig, iter_json

__all__ = ["SSEEvent", "SSEParser", "parse_stream", "collect_text", "dig", "iter_json"]
__version__ = "0.1.0"
