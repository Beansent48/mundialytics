"""One shift of the cloud lineup pass: wait for the lineups instead of guessing when.

    python scripts/lineup_shift.py [--no-publish]

Sleeps until 70 minutes before the next Big Five kick-off without a pass, runs
scripts/log_lineup_pass.py every 5 minutes until its lineups are out, pushes the
logs after each pass (so they are public before kick-off) and moves on to the
next match. Ends when no match is left within the shift. Writes `more=true` to
$GITHUB_OUTPUT when the time ran out with matches ahead: the workflow then
starts another shift.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lineup_window as W  # noqa: E402

WAKE_BEFORE = timedelta(minutes=70)     # as log_lineup_pass.WAKE_BEFORE_MIN
POLL = timedelta(minutes=5)
NAP = timedelta(minutes=30)             # longest sleep: a kick-off can be moved
LOGS = [f"data/processed/logs/lineup_pass_{n}.csv" for n in ("log", "players_log", "team_log")]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True)


def run_pass() -> None:
    subprocess.run([sys.executable, "scripts/log_lineup_pass.py"], cwd=ROOT, timeout=1500)


def publish() -> bool:
    """Commit new rows and push whatever is not on master yet. False if it could not."""
    git("add", *[f for f in LOGS if (ROOT / f).exists()])
    if git("diff", "--cached", "--quiet").returncode:
        git("commit", "-q", "-m", f"Lineup pass: {utcnow():%Y-%m-%dT%H:%MZ}")
    for wait in (0, 15, 15):    # the daily run pushes too: on a race, rebase and try again
        time.sleep(wait)
        if git("rev-list", "--count", "origin/master..HEAD").stdout.strip() == "0":
            return True
        if git("pull", "--rebase", "--autostash", "--quiet", "origin", "master").returncode == 0 \
                and git("push", "--quiet", "origin", "HEAD:master").returncode == 0:
            print("  publicado", flush=True)
            return True
        git("rebase", "--abort")    # nothing to abort unless the pull stopped half-way
    print("::warning::repaso sin publicar; se reintenta en la siguiente vuelta", flush=True)
    return False


def shift(pending, work, now=utcnow, sleep=time.sleep, length=timedelta(minutes=W.SHIFT_MIN)) -> bool:
    """Work until no match is left or the time is up. True when matches remain."""
    end = now() + length
    while now() < end:
        try:
            left = [ko for ko, _ in pending(now(), W.SHIFT_MIN)]
        except Exception as exc:    # ESPN down: the matches are still there
            print(f"{now():%H:%M} UTC: sin calendario ({type(exc).__name__}); se reintenta", flush=True)
            sleep(POLL.total_seconds())
            continue
        if not left:
            print(f"{now():%H:%M} UTC: ningun partido pendiente en esta guardia", flush=True)
            return False
        wake = min(left) - WAKE_BEFORE
        if wake >= end:
            break
        if now() < wake:
            print(f"{now():%H:%M} UTC: en espera hasta las {wake:%H:%M}", flush=True)
            sleep(min(wake - now(), NAP).total_seconds())
            continue
        try:
            work()
        except Exception as exc:
            print(f"{now():%H:%M} UTC: repaso fallido ({type(exc).__name__}: {exc}); se reintenta", flush=True)
        sleep(POLL.total_seconds())
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-publish", action="store_true", help="run the passes, push nothing")
    args = ap.parse_args()

    def work() -> None:
        run_pass()
        if not args.no_publish:
            publish()

    more = shift(W.pending, work)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"more={'true' if more else 'false'}\n")
    return 0 if args.no_publish or publish() else 1


if __name__ == "__main__":
    sys.exit(main())
