# llm-sse-parser

A small, chunk-safe parser for Server-Sent Events (SSE), the wire format that
most LLM chat APIs use for streaming. Standard library only.

Network reads do not line up with event boundaries. A line, a `\r\n` pair or a
multi-byte UTF-8 character can be cut in half between two reads. This parser
keeps the leftover piece and finishes it on the next chunk, so you get the same
events no matter how the stream was split.

## What it handles

- `data`, `event`, `id` and `retry` fields, following the SSE spec
- multi-line `data` (joined with `\n`)
- `\n`, `\r` and `\r\n` line endings, also when split across chunks
- `str` or `bytes` input, UTF-8 characters split across chunks, leading BOM
- comment lines (`: keep-alive`), kept in `parser.comments`
- `[DONE]` sentinel and text extraction from JSON payloads by dotted path

## Install

```bash
git clone https://github.com/Sriruthuhasa/llm-sse-parser.git
cd llm-sse-parser
pip install -e ".[dev]"
```

Python 3.9 or newer.

## Usage

```python
from llm_sse_parser import SSEParser, parse_stream, collect_text

parser = SSEParser()
parser.feed(b'data: {"choices":[{"delta":{"con')   # -> []
parser.feed(b'tent":"Hi"}}]}\n\n')                  # -> [SSEEvent(data='{"choices":...}')]

# Any iterable of chunks works, for example an HTTP response body
chunks = [
    'data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n',
    'data: {"choices":[{"delta":{"content":"lo"}}]}\n\ndata: [DONE]\n\n',
]
for event in parse_stream(chunks):
    print(event.event, event.data)

print(collect_text(parse_stream(chunks)))            # Hello
# other payload shapes: collect_text(events, path="delta.text")
```

Other helpers: `iter_json(events)` yields decoded payloads and stops at
`[DONE]`; `dig(obj, "choices.0.delta.content")` reads a dotted path safely.

### Command line

```bash
# one JSON object per event
llm-sse-parser recorded_stream.txt

# joined text (default path: choices.0.delta.content)
curl -sN https://example.com/stream | llm-sse-parser --text
llm-sse-parser recorded_stream.txt --text delta.text

# count events with a given name
llm-sse-parser recorded_stream.txt --event content_block_delta --count
```

`python -m llm_sse_parser` works the same way.

## Run the tests

```bash
python -m pytest -q
```

## License

MIT
