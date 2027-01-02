"""The prediction log survives being published by months, byte for byte."""
from __future__ import annotations

import pytest

from scripts import prediction_log_parts as P

HEAD = b"logged_at,partido,prob\n"
SEP, OCT = b"2026-09-02T10:00:00,a vs b,0.50\n", b"2026-10-01T10:00:00,c vs d,0.25\n"
NOV = b"2026-11-01T10:00:00,e vs f,\n"


def _root(tmp_path, body):
    log = tmp_path / P.LOG
    log.parent.mkdir(parents=True)
    log.write_bytes(body)
    return log


def test_split_then_join_gives_the_same_bytes():
    parts = P.split_bytes(HEAD + SEP + SEP + OCT)
    assert parts == {"2026-09": HEAD + SEP + SEP, "2026-10": HEAD + OCT}
    assert P.join_bytes(parts) == HEAD + SEP + SEP + OCT


def test_the_published_log_survives_the_round_trip():
    body = (P.ROOT / P.LOG).read_bytes().replace(b"\r\n", b"\n")
    parts = P.split_bytes(body)
    assert P.join_bytes(parts) == body and max(map(len, parts.values())) < P.WHOLE_LIMIT


@pytest.mark.parametrize("body", [HEAD + OCT + SEP, b"", b"partido\na\n", HEAD + b"no date,x,1\n"])
def test_what_cannot_be_rebuilt_is_refused(body):
    with pytest.raises(ValueError):
        P.split_bytes(body)


def test_months_with_other_columns_are_refused():
    with pytest.raises(ValueError):
        P.join_bytes({"2026-09": HEAD + SEP, "2026-10": b"logged_at,partido\n"})


def test_the_whole_file_is_published_only_while_it_fits(tmp_path, capsys):
    _root(tmp_path, HEAD + SEP + OCT)
    months = [f"{P.PARTS}/2026-09.csv", f"{P.PARTS}/2026-10.csv"]
    assert P.split(tmp_path) == [P.LOG, *months]
    assert P.split(tmp_path, limit=80) == months
    assert "::warning" in capsys.readouterr().err


def test_join_keeps_whichever_log_is_longer(tmp_path):
    log = _root(tmp_path, HEAD + SEP + OCT)
    P.split(tmp_path)
    log.write_bytes(HEAD + SEP + OCT + NOV)        # months older than the whole: keep the rows
    P.join(tmp_path)
    assert log.read_bytes() == HEAD + SEP + OCT + NOV
    log.write_bytes(HEAD + SEP)                    # the whole stopped being published
    P.join(tmp_path)
    assert log.read_bytes() == HEAD + SEP + OCT


def test_join_without_months_leaves_the_log_alone(tmp_path):
    log = _root(tmp_path, HEAD + SEP)
    P.join(tmp_path)
    assert log.read_bytes() == HEAD + SEP


def test_join_refuses_when_the_first_months_are_missing(tmp_path):
    _root(tmp_path, HEAD + SEP + OCT)
    P.split(tmp_path)
    (tmp_path / P.PARTS / "2026-09.csv").unlink()
    with pytest.raises(ValueError):
        P.join(tmp_path)


def test_months_until_crosses_the_year():
    assert P.months_until(2027, 1) == ["2026-09", "2026-10", "2026-11", "2026-12", "2027-01"]
