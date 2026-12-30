import json

import pytest

from llm_sse_parser import collect_text, dig, iter_json, parse_stream
from llm_sse_parser.cli import main

STREAM = (
    'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
    'data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n'
    ": ping\n\n"
    'data: {"choices":[{"delta":{"content":"lo"}}]}\n\n'
    "data: [DONE]\n\n"
    'data: {"choices":[{"delta":{"content":" ignored"}}]}\n\n'
)


def test_iter_json_stops_at_done():
    assert len(list(iter_json(parse_stream([STREAM])))) == 3


def test_iter_json_strict_raises_and_lenient_skips():
    bad = "data: not json\n\ndata: 1\n\n"
    with pytest.raises(ValueError):
        list(iter_json(parse_stream([bad])))
    assert list(iter_json(parse_stream([bad]), strict=False)) == [1]


def test_dig_paths():
    obj = {"a": [{"b": "x"}, {"b": "y"}]}
    assert dig(obj, "a.1.b") == "y"
    assert dig(obj, "a.-1.b") == "y"
    assert dig(obj, "a.5.b", "none") == "none"
    assert dig(obj, "a.b") is None
    assert dig(obj, "") is obj


def test_collect_text_default_path():
    assert collect_text(parse_stream([STREAM])) == "Hello"


def test_collect_text_custom_path():
    stream = (
        'event: content_block_delta\ndata: {"delta":{"text":"Hi"}}\n\n'
        'event: content_block_delta\ndata: {"delta":{"text":" there"}}\n\n'
    )
    assert collect_text(parse_stream([stream]), path="delta.text") == "Hi there"


def test_cli_json_lines(tmp_path, capsys):
    f = tmp_path / "s.txt"
    f.write_bytes(b"event: a\ndata: 1\n\ndata: 2\n\n")
    assert main([str(f)]) == 0
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert [(x["event"], x["data"]) for x in lines] == [("a", "1"), ("message", "2")]


def test_cli_text_count_and_filter(tmp_path, capsys):
    f = tmp_path / "s.txt"
    f.write_bytes(STREAM.encode())
    assert main([str(f), "--text"]) == 0
    assert capsys.readouterr().out.strip() == "Hello"
    assert main([str(f), "--count"]) == 0
    assert capsys.readouterr().out.strip() == "5"
    assert main([str(f), "--count", "--event", "other"]) == 0
    assert capsys.readouterr().out.strip() == "0"


def test_cli_missing_file(tmp_path, capsys):
    assert main([str(tmp_path / "nope.txt")]) == 2
    assert "error" in capsys.readouterr().err
