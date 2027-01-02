"""The prediction log in monthly files, so that git can always carry it.

GitHub rejects any file over 100 MB. predictions_log.csv was 39.9 MB on 2027-01-02
and had grown 13 MB in December, so it would get there before the season ends, and
from then on no prediction could be published.

Every program keeps reading the whole file on disk. Only what is published changes:
the daily run also commits one file per month (by `logged_at`) under
data/processed/logs/predictions/, and the whole file only while it is under
WHOLE_LIMIT. At the start of a run the months rebuild the whole.

    python scripts/prediction_log_parts.py split   # months from the whole; prints the paths to commit
    python scripts/prediction_log_parts.py join    # the whole from the months

Splitting works on bytes, never on parsed values, and is checked by joining again.
Standard library only: it runs before anything is installed.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = "data/processed/logs/predictions_log.csv"
PARTS = "data/processed/logs/predictions"
FIRST_MONTH = (2026, 9)
WHOLE_LIMIT = 90_000_000      # bytes; GitHub's own limit is 100 MB
_MONTH = re.compile(rb"\d{4}-\d{2}-")


def split_bytes(body: bytes) -> dict[str, bytes]:
    """{"2026-09": header + that month's rows}. Raises if joining would not give `body` back."""
    lines = body.splitlines(keepends=True)
    if not lines or not lines[0].startswith(b"logged_at,"):
        raise ValueError("not a prediction log: logged_at must be the first column")
    parts: dict[str, list[bytes]] = {}
    for line in lines[1:]:
        if not _MONTH.match(line):
            raise ValueError(f"row without a logged_at date: {line[:60]!r}")
        parts.setdefault(line[:7].decode(), [lines[0]]).append(line)
    out = {m: b"".join(rows) for m, rows in parts.items()}
    if join_bytes(out) != body:
        raise ValueError("the months do not rebuild the log: its rows are not in month order")
    return out


def join_bytes(parts: dict[str, bytes]) -> bytes:
    """The whole log. Every month must carry the same header."""
    header, rows = b"", []
    for month in sorted(parts):
        head, _, tail = parts[month].partition(b"\n")
        if header and head != header:
            raise ValueError(f"{month} has other columns than the months before it")
        header = head
        rows.append(tail)
    return header + b"\n" + b"".join(rows) if header else b""


def longest(whole: bytes, joined: bytes) -> bytes:
    """Whichever holds more rows; the months on a tie.

    The log only grows, so the shorter one is the older one: the months before their
    first publication, the whole file once it is too big to publish.
    """
    return whole if whole.count(b"\n") > joined.count(b"\n") else joined


def _replace(path: Path, body: bytes) -> bool:
    if path.exists() and path.read_bytes() == body:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(body)
    os.replace(tmp, path)
    return True


def split(root: Path = ROOT, limit: int = WHOLE_LIMIT) -> list[str]:
    """Write the months and return the paths to commit."""
    body = (root / LOG).read_bytes()
    parts = split_bytes(body)
    for month, part in parts.items():
        _replace(root / PARTS / f"{month}.csv", part)
        if len(part) >= limit:
            print(f"::error title=Registro::{month}.csv is {len(part) / 1e6:.0f} MB", file=sys.stderr)
    paths = [f"{PARTS}/{m}.csv" for m in sorted(parts)]
    if len(body) < limit:
        return [LOG, *paths]
    print(f"::warning title=Registro::predictions_log.csv is {len(body) / 1e6:.0f} MB, too close to "
          "GitHub's 100 MB: only its months are published. Whoever downloads the whole file must "
          "read data/processed/logs/predictions/ instead.", file=sys.stderr)
    return paths


def join(root: Path = ROOT) -> str:
    files = sorted((root / PARTS).glob("????-??.csv"))
    if not files:
        return "no monthly files yet: the whole log stays as it is"
    if files[0].stem != f"{FIRST_MONTH[0]}-{FIRST_MONTH[1]:02d}":
        raise ValueError(f"the months start at {files[0].stem}: the first ones are missing")
    joined = join_bytes({f.stem: f.read_bytes() for f in files})
    log = root / LOG
    whole = log.read_bytes() if log.exists() else b""
    changed = _replace(log, longest(whole, joined))
    rows = joined.count(b"\n") - 1
    return f"{len(files)} months, {rows:,} rows: the whole log was {'rebuilt' if changed else 'already current'}"


def months_until(year: int, month: int) -> list[str]:
    """Every month a part can exist for, up to the given one."""
    first = FIRST_MONTH[0] * 12 + FIRST_MONTH[1] - 1
    return [f"{i // 12}-{i % 12 + 1:02d}" for i in range(first, year * 12 + month)]


def main() -> int:
    if sys.argv[1:] == ["split"]:
        print(" ".join(split()))      # one line: the shell splits it on spaces
    elif sys.argv[1:] == ["join"]:
        print(join())
    else:
        print("usage: prediction_log_parts.py split|join", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
