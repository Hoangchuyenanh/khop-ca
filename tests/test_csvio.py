from datetime import timedelta, datetime

import pytest

from khopca.csvio import CsvError, MAX_FILE_BYTES, parse_csv, validate_shift


HEADER = b"order_id,created_at,amount_vnd,note\r\n"


def test_csv_round_trips_bom_reordered_columns_and_quoted_multiline_note():
    text = 'note,amount_vnd,order_id,created_at\r\n"Một, hai\n""giao cổng""",120000,B41,2026-11-30T12:10:00+07:00\r\n'
    order, = parse_csv(text.encode("utf-8-sig"), "orders")
    assert order == {
        "order_id": "B41", "created_at": "2026-11-30T12:10:00", "amount_vnd": 120000,
        "note": 'Một, hai\n"giao cổng"',
    }


def test_row_limit_and_header_only_input():
    assert parse_csv(HEADER, "orders") == []
    rows = [f"A{i},2026-11-30 12:00,120000,sample\r\n".encode() for i in range(101)]
    assert len(parse_csv(HEADER + b"".join(rows[:100]), "orders")) == 100
    with pytest.raises(CsvError, match="100"):
        parse_csv(HEADER + b"".join(rows), "orders")
    with pytest.raises(CsvError, match="128 KB"):
        parse_csv(b"a" * (MAX_FILE_BYTES + 1), "orders")


@pytest.mark.parametrize("blob", [
    HEADER.replace(b"note", b"order_id"), b"not a header\xff",
    HEADER + b"A1,2026-02-30 08:00,1,note",
    HEADER + b"A1,2026-11-30 08:00+00:00,1,note",
    HEADER + b'A1,2026-11-30 08:00,1,"unfinished',
    HEADER + b"A1,2026-11-30 08:00,0,note",
    HEADER + b"A1,2026-11-30 08:00,1," + b"a" * 241,
])
def test_rejects_invalid_input(blob):
    with pytest.raises(CsvError):
        parse_csv(blob, "orders")


def test_shift_includes_midnight_and_enforces_24_hours():
    start = datetime.fromisoformat("2026-11-30T20:00:00")
    orders = [{"created_at": start.isoformat()}]
    validate_shift(orders, [{"booked_at": (start + timedelta(days=1)).isoformat()}])
    with pytest.raises(CsvError, match="24 giờ"):
        validate_shift(orders, [{"booked_at": (start + timedelta(days=1, seconds=1)).isoformat()}])
