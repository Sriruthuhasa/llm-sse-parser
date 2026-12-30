import pytest

from llm_sse_parser import SSEEvent, SSEParser, parse_stream


def events(*chunks):
    return list(parse_stream(chunks))


def test_single_event():
    assert events("data: hello\n\n") == [SSEEvent(data="hello")]


def test_multiline_data_joined_with_newline():
    assert events("data: a\ndata: b\n\n")[0].data == "a\nb"


def test_event_name_and_id():
    (e,) = events("event: delta\nid: 7\ndata: x\n\n")
    assert (e.event, e.id, e.data) == ("delta", "7", "x")


def test_id_persists_to_later_events():
    out = events("id: 1\ndata: a\n\ndata: b\n\n")
    assert [e.id for e in out] == ["1", "1"]


def test_only_one_leading_space_removed():
    assert events("data:  two\n\ndata:none\n\n") == [
        SSEEvent(data=" two"),
        SSEEvent(data="none"),
    ]


def test_comments_are_kept_aside_not_dispatched():
    p = SSEParser()
    assert p.feed(": keep-alive\n\n") == []
    assert p.comments == ["keep-alive"]


def test_retry_only_accepts_digits():
    out = events("retry: 1500\ndata: a\n\nretry: soon\ndata: b\n\n")
    assert [e.retry for e in out] == [1500, None]


@pytest.mark.parametrize("newline", ["\n", "\r", "\r\n"])
def test_all_line_endings(newline):
    text = newline.join(["data: a", "", "data: b", "", ""])
    assert [e.data for e in events(text)] == ["a", "b"]


def test_chunk_split_in_every_position():
    text = "event: delta\r\ndata: one\r\ndata: two\r\n\r\ndata: three\n\n"
    expected = events(text)
    assert len(expected) == 2
    for i in range(1, len(text)):
        assert events(text[:i], text[i:]) == expected, i


def test_one_character_at_a_time():
    text = "data: a\r\n\r\ndata: b\r\rdata: c\n\n"
    assert [e.data for e in events(*text)] == ["a", "b", "c"]


def test_multibyte_character_split_across_byte_chunks():
    raw = "data: caf\u00e9 \u2603\n\n".encode("utf-8")
    for i in range(1, len(raw)):
        assert events(raw[:i], raw[i:]) == [SSEEvent(data="caf\u00e9 \u2603")]


def test_bom_is_stripped():
    assert events(b"\xef\xbb\xbfdata: x\n\n") == [SSEEvent(data="x")]


def test_unfinished_event_is_dropped_at_close():
    assert events("data: done\n\ndata: half") == [SSEEvent(data="done")]


def test_event_without_data_is_not_dispatched():
    assert events("event: ping\n\n") == []


def test_unknown_field_and_line_without_colon():
    assert events("foo: bar\ndata\n\n") == [SSEEvent(data="")]


def test_id_with_null_is_ignored():
    assert events("id: a\x00b\ndata: x\n\n")[0].id is None
