"""Command line: turn a recorded SSE stream into JSON lines or plain text."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Iterator, List, Optional

from .extract import collect_text
from .parser import parse_stream


def _read(path: str, size: int = 4096) -> Iterator[bytes]:
    stream = sys.stdin.buffer if path == "-" else open(path, "rb")
    try:
        while True:
            block = stream.read(size)
            if not block:
                return
            yield block
    finally:
        if path != "-":
            stream.close()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="llm-sse-parser",
        description="Parse a Server-Sent Events stream from a file or stdin.",
    )
    ap.add_argument("file", nargs="?", default="-", help="input file, or - for stdin")
    ap.add_argument(
        "--text",
        nargs="?",
        const="choices.0.delta.content",
        metavar="PATH",
        help="print the joined text found at this dotted JSON path",
    )
    ap.add_argument("--event", help="keep only events with this event name")
    ap.add_argument("--count", action="store_true", help="print only the number of events")
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        events = list(parse_stream(_read(args.file)))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.event:
        events = [e for e in events if e.event == args.event]
    if args.count:
        print(len(events))
    elif args.text:
        print(collect_text(events, path=args.text))
    else:
        for event in events:
            print(json.dumps(event.to_dict(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
