"""Spec-following, chunk-safe Server-Sent Events parser.

The parser accepts text or bytes in arbitrary pieces. Network reads rarely
line up with event boundaries, so a line, a CRLF pair or even a multi-byte
UTF-8 character may be split across two chunks. All of those cases are
handled here.
"""

from __future__ import annotations

import codecs
from dataclasses import dataclass
from typing import Iterable, Iterator, List, Optional, Union

Chunk = Union[str, bytes, bytearray]


@dataclass(frozen=True)
class SSEEvent:
    """One dispatched event."""

    data: str
    event: str = "message"
    id: Optional[str] = None
    retry: Optional[int] = None

    def to_dict(self) -> dict:
        return {"event": self.event, "data": self.data, "id": self.id, "retry": self.retry}


class SSEParser:
    """Feed chunks in, get complete events out.

    >>> p = SSEParser()
    >>> p.feed("data: hel")
    []
    >>> p.feed("lo\\n\\n")
    [SSEEvent(data='hello', event='message', id=None, retry=None)]
    """

    def __init__(self) -> None:
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._buffer = ""
        self._started = False
        self._data: List[str] = []
        self._event = ""
        self._retry: Optional[int] = None
        self.last_event_id: Optional[str] = None
        self.comments: List[str] = []

    def feed(self, chunk: Chunk) -> List[SSEEvent]:
        """Add a chunk and return every event completed by it."""
        if isinstance(chunk, (bytes, bytearray)):
            text = self._decoder.decode(bytes(chunk))
        else:
            text = chunk
        if not self._started and text:
            self._started = True
            if text.startswith("\ufeff"):
                text = text[1:]
        self._buffer += text
        return self._drain(final=False)

    def close(self) -> List[SSEEvent]:
        """Flush the stream end.

        Following the spec, an event that was not ended by a blank line is
        dropped. A last line without a newline is still processed first.
        """
        self._buffer += self._decoder.decode(b"", final=True)
        events = self._drain(final=True)
        self._reset_event()
        return events

    def _drain(self, final: bool) -> List[SSEEvent]:
        events: List[SSEEvent] = []
        buf = self._buffer
        pos = 0
        size = len(buf)
        while pos < size:
            end = pos
            while end < size and buf[end] not in "\r\n":
                end += 1
            if end == size:
                if final:
                    self._line(buf[pos:end], events)
                    pos = size
                break
            if buf[end] == "\r":
                if end + 1 == size and not final:
                    break  # the matching "\n" may come in the next chunk
                step = 2 if end + 1 < size and buf[end + 1] == "\n" else 1
            else:
                step = 1
            self._line(buf[pos:end], events)
            pos = end + step
        self._buffer = buf[pos:]
        return events

    def _line(self, line: str, events: List[SSEEvent]) -> None:
        if line == "":
            self._dispatch(events)
            return
        if line.startswith(":"):
            self.comments.append(line[1:].lstrip(" "))
            return
        name, sep, value = line.partition(":")
        if sep and value.startswith(" "):
            value = value[1:]
        if name == "data":
            self._data.append(value)
        elif name == "event":
            self._event = value
        elif name == "id":
            if "\x00" not in value:
                self.last_event_id = value
        elif name == "retry":
            if value.isascii() and value.isdigit():
                self._retry = int(value)
        # any other field name is ignored, as the spec says

    def _dispatch(self, events: List[SSEEvent]) -> None:
        if self._data:
            events.append(
                SSEEvent(
                    data="\n".join(self._data),
                    event=self._event or "message",
                    id=self.last_event_id,
                    retry=self._retry,
                )
            )
        self._reset_event()

    def _reset_event(self) -> None:
        self._data = []
        self._event = ""
        self._retry = None


def parse_stream(chunks: Iterable[Chunk]) -> Iterator[SSEEvent]:
    """Parse an iterable of chunks lazily, one event at a time."""
    parser = SSEParser()
    for chunk in chunks:
        yield from parser.feed(chunk)
    yield from parser.close()
