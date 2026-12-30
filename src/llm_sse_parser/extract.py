"""Helpers for the JSON payloads that chat-completion streams carry."""

from __future__ import annotations

import json
from typing import Any, Iterable, Iterator, Optional

from .parser import SSEEvent

DONE = "[DONE]"
_MISSING = object()


def iter_json(
    events: Iterable[SSEEvent],
    done: Optional[str] = DONE,
    strict: bool = True,
) -> Iterator[Any]:
    """Yield the decoded JSON of each event.

    Stops at the ``done`` sentinel (pass ``None`` to turn that off). With
    ``strict=False`` events whose data is not valid JSON are skipped instead
    of raising ``ValueError``.
    """
    for event in events:
        if done is not None and event.data.strip() == done:
            return
        try:
            yield json.loads(event.data)
        except json.JSONDecodeError as exc:
            if strict:
                raise ValueError(f"event data is not JSON: {event.data[:80]!r}") from exc


def dig(obj: Any, path: str, default: Any = None) -> Any:
    """Look up a dotted path such as ``choices.0.delta.content``.

    Number parts index lists (negative numbers allowed). Returns ``default``
    when any step is missing.
    """
    current = obj
    for part in path.split(".") if path else []:
        if isinstance(current, dict):
            current = current.get(part, _MISSING)
        elif isinstance(current, (list, tuple)):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                current = _MISSING
        else:
            current = _MISSING
        if current is _MISSING:
            return default
    return current


def collect_text(
    events: Iterable[SSEEvent],
    path: str = "choices.0.delta.content",
    done: Optional[str] = DONE,
) -> str:
    """Join the text pieces found at ``path`` in every JSON event."""
    parts = []
    for payload in iter_json(events, done=done, strict=False):
        piece = dig(payload, path)
        if isinstance(piece, str):
            parts.append(piece)
    return "".join(parts)
