#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 Lutar, Stephen P. - SZL Holdings - ORCID 0009-0001-0110-4173
"""proving54 operator runner for an always-on Linux host, stdlib only.

The twin of tick54.ps1. It lives in the reviewed checkout at
<Base>/src/proving54/operator/tick54.py and writes only <Base>/run (through
cli.py) and <Base>/tick-ledger.jsonl. One call does at most one `init` (hour
zero only) and at most one `tick`, then a `status` readback, and appends one
JSON line to the ledger, flushed to disk. No loops, deletes, network, GPU work
or settings changes. The window comes from the pinned manifest, not from here.

Results and exit codes match tick54.ps1, RUNNER_EXCEPTION (17) and
LEDGER_WRITE_FAILED (18) included. Only this runner adds SKIP_CLOCK_UNSYNCED
(19) and CHECK_CLOCK_UNSYNCED (13): Linux can say whether NTP has synchronized
the clock, and hour zero fixes the bootstrap time every later hour is judged by.
"""

import argparse
import errno
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

SCHEMA = "szl.proving54-operator-tick-posix/v1"
# Engine reasons worth one more try in the same hour; anything else needs a person.
RETRYABLE = ("ANOTHER_WORKER_OWNS_THIS_RUN", "HOUR_WRITTEN_STATE_NOT_COMMITTED",
             "ADOPTED_HOUR_NOT_COMMITTED", "PermissionError", "OSError", "FileExistsError",
             "BlockingIOError", "TimeoutError", "InterruptedError")
DISK_FLOOR_GB = 15.0
MEMORY_FLOOR_GB = 2.0
NATIVE_TIMEOUT_S = 120


def _fsync_dir(path: Path) -> None:
    # Same rule as engine._fsync_dir: EINVAL or EBADF on a directory means the
    # filesystem cannot flush one, not that the write failed.
    if os.name == "nt":
        return
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    except OSError as exc:
        if exc.errno not in (errno.EINVAL, errno.EBADF):
            raise
    finally:
        os.close(fd)


class Host:
    """Every outside read or write the runner makes; tests swap in a fake."""

    def __init__(self, src: Path):
        self.src = src
        self.run_dir = src.parent / "run"
        self.ledger = src.parent / "tick-ledger.jsonl"
        self.cli = src / "proving54" / "cli.py"

    def now(self) -> datetime:
        return datetime.now(timezone.utc)

    def disk_free_gb(self) -> float:
        st = os.statvfs(self.src.parent)
        return round(st.f_bavail * st.f_frsize / 2**30, 2)

    def memory_available_gb(self):
        try:
            with open("/proc/meminfo", encoding="ascii") as stream:
                for line in stream:
                    if line.startswith("MemAvailable:"):
                        return round(int(line.split()[1]) / 2**20, 2)
        except (OSError, ValueError, IndexError):
            pass
        return None

    def clock(self) -> dict:
        got = self.native(["timedatectl", "show", "--property=NTPSynchronized", "--value"])
        synced = {"yes": True, "no": False}.get(got["out"]) if got["rc"] == 0 else None
        try:
            boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
        except OSError:
            boot_id = None
        # Constant within one boot unless the wall clock is stepped, so two
        # ledger lines with one boot_id show any step between them.
        since_boot = time.clock_gettime(time.CLOCK_BOOTTIME) if hasattr(time, "CLOCK_BOOTTIME") else time.monotonic()
        return {"ntp_synchronized": synced, "boot_id": boot_id,
                "wall_minus_boot_s": round(time.time() - since_boot, 3)}

    def native(self, argv: list) -> dict:
        try:
            done = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", stdin=subprocess.DEVNULL,
                                  timeout=NATIVE_TIMEOUT_S)
        except (OSError, subprocess.SubprocessError) as exc:
            return {"rc": None, "out": "", "err": f"{type(exc).__name__}: {exc}"[:500]}
        return {"rc": done.returncode, "out": done.stdout.strip(), "err": done.stderr.strip()}

    def python_version(self) -> dict:
        return self.native([sys.executable, "-I", "-B", "-X", "utf8", "-c",
                            "import sys; print(sys.version.split()[0])"])

    def git(self, *argv: str) -> dict:
        return self.native(["git", "-C", str(self.src), *argv])

    def cli_call(self, action: str) -> dict:
        argv = [sys.executable, "-I", "-B", "-X", "utf8", str(self.cli), action]
        if action != "doctor":
            argv += ["--run", str(self.run_dir)]
        return self.native(argv)

    def manifest_text(self) -> str:
        return (self.src / "proving54" / "manifest.json").read_text(encoding="utf-8")

    def append_ledger(self, line: str) -> None:
        data = (line + "\n").encode("utf-8")
        fd = os.open(self.ledger, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
            os.fsync(fd)
        finally:
            os.close(fd)
        # The first line also creates the ledger's directory entry.
        _fsync_dir(self.ledger.parent)


def _json(text):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate key")
            out[key] = value
        return out

    try:
        return json.loads(text, object_pairs_hook=pairs)
    except (TypeError, ValueError):
        return None


def _field(obj, name):
    return obj.get(name) if isinstance(obj, dict) else None


def _reason(result: dict) -> str:
    value = _field(_json(result["out"]), "reason")
    return "" if value is None else str(value)


def _evidence(result: dict) -> dict:
    parsed = _json(result["out"])
    ev = {"rc": result["rc"], "json": parsed} if parsed is not None else {"rc": result["rc"], "text": result["out"]}
    if result["err"]:
        ev["err"] = result["err"]
    return ev


def _moment(value):
    if not isinstance(value, str):
        return None
    try:
        out = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return out.astimezone(timezone.utc) if out.tzinfo is not None else None


def _iso(at: datetime) -> str:
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slot(at: datetime, start: datetime) -> int:
    return int((at - start).total_seconds() // 3600)


def new_record(now: datetime, expected_head) -> dict:
    return {
        "schema": SCHEMA, "utc": _iso(now), "window_start": None, "window_end": None,
        "slot": None, "slot_after": None, "guard": None, "clock": None,
        "expected_head": expected_head, "python": None, "head": None, "doctor": None,
        "init": None, "init_reason": None, "tick": None, "tick_reason": None,
        "status": None, "result": None, "next": None, "error": None, "signed": False,
    }


def _done(rec: dict, result: str, nxt: str, code: int) -> int:
    rec["result"], rec["next"] = result, nxt
    return code


def _clock_evidence(host) -> dict:
    # Evidence only: a fault here must not stop a healthy run from ticking,
    # and an unknown sync state still refuses init (synced is not True).
    try:
        return host.clock()
    except Exception as exc:
        return {"ntp_synchronized": None, "boot_id": None, "wall_minus_boot_s": None,
                "error": f"{type(exc).__name__}: {exc}"[:500]}


def tick_once(host, rec: dict, check: bool) -> int:
    now = host.now()
    rec["clock"] = _clock_evidence(host)
    free, memory = host.disk_free_gb(), host.memory_available_gb()
    rec["guard"] = {"disk_free_gb": free, "memory_available_gb": memory}
    if free < DISK_FLOOR_GB or memory is None or memory < MEMORY_FLOOR_GB:
        return _done(rec, "SKIP_GUARD", "RETRY_THIS_HOUR", 3)
    if not host.cli.is_file():
        return _done(rec, "SKIP_SOURCE_OR_PYTHON_MISSING", "NEEDS_OPERATOR", 5)
    pyv = host.python_version()
    rec["python"] = {"path": sys.executable, "rc": pyv["rc"], "version": pyv["out"]}
    if pyv["rc"] != 0:
        return _done(rec, "SKIP_SOURCE_OR_PYTHON_MISSING", "NEEDS_OPERATOR", 5)

    head = host.git("rev-parse", "HEAD")
    dirty = host.git("status", "--porcelain", "--untracked-files=all")
    rec["head"] = head["out"]
    if (rec["expected_head"] is None or head["rc"] != 0 or head["out"] != rec["expected_head"]
            or head["err"] or dirty["rc"] != 0 or dirty["out"] or dirty["err"]):
        return _done(rec, "SKIP_SOURCE_DRIFT", "NEEDS_OPERATOR", 6)

    # The pinned, clean manifest owns the window.
    window = _field(_json(host.manifest_text()), "window")
    start, end = _moment(_field(window, "start_utc")), _moment(_field(window, "end_utc"))
    if start is None or end is None or end - start != timedelta(hours=54):
        return _done(rec, "SKIP_WINDOW_UNREADABLE", "NEEDS_OPERATOR", 14)
    rec["window_start"], rec["window_end"] = _iso(start), _iso(end)
    slot = _slot(now, start)
    rec["slot"] = slot

    # A run folder that exists before the window would make every hour-zero
    # firing skip init, so the dry run and the early firings both refuse it.
    stale_run = now < start and host.run_dir.exists()
    synced = rec["clock"]["ntp_synchronized"]
    if check:
        doctor = host.cli_call("doctor")
        rec["doctor"] = _evidence(doctor)
        if stale_run:
            return _done(rec, "CHECK_RUN_PATH_EXISTS", "NEEDS_OPERATOR", 13)
        if doctor["rc"] != 0:
            return _done(rec, "CHECK_FAILED", "NEEDS_OPERATOR", 13)
        if synced is not True:
            return _done(rec, "CHECK_CLOCK_UNSYNCED", "NEEDS_OPERATOR", 13)
        return _done(rec, "CHECK_OK", "WAIT", 0)
    if stale_run:
        return _done(rec, "RUN_PATH_EXISTS_BEFORE_WINDOW", "NEEDS_OPERATOR", 16)
    if now < start:
        return _done(rec, "SKIP_BEFORE_WINDOW", "WAIT", 4)
    if now >= end:
        # The engine changes nothing after the window, so this only reads the outcome.
        result = "WINDOW_ENDED_INCOMPLETE"
        if host.run_dir.exists():
            final = host.cli_call("status")
            rec["status"] = _evidence(final)
            done = _field(_json(final["out"]), "hours_recorded")
            if type(done) is int and done >= 54:
                result = "WINDOW_ENDED"
        return _done(rec, result, "STOP", 0 if result == "WINDOW_ENDED" else 15)

    if not host.run_dir.exists():
        if slot != 0:
            return _done(rec, "NO_RUN_AFTER_HOUR_ZERO", "STOP", 7)
        if synced is not True:
            # The bootstrap stamp is what every later hour is judged against.
            return _done(rec, "SKIP_CLOCK_UNSYNCED",
                         "RETRY_THIS_HOUR" if synced is False else "NEEDS_OPERATOR", 19)
        init = host.cli_call("init")
        rec["init"] = _evidence(init)
        if init["rc"] != 0:
            reason = rec["init_reason"] = _reason(init)
            if reason == "INITIALIZATION_OUTSIDE_SOURCE_HOUR_ZERO":
                nxt = "STOP"
            elif reason in RETRYABLE:
                nxt = "RETRY_THIS_HOUR"
            else:
                nxt = "NEEDS_OPERATOR"
            return _done(rec, "INIT_HOLD", nxt, 8)

    tick = host.cli_call("tick")
    status = host.cli_call("status")
    rec["tick"], rec["status"] = _evidence(tick), _evidence(status)
    if tick["rc"] != 0:
        rec["tick_reason"] = _reason(tick)
    st = _json(status["out"])
    hours = _field(st, "hours_recorded")
    # An hour written inside its own slot but not committed is adopted by the
    # next tick (engine._adopt_uncommitted_hour), so it is not a miss yet.
    pending = _field(st, "uncommitted_hour_pending") is True
    # The engine reads its own clock after Python starts; judge against both reads.
    slot_after = _slot(host.now(), start)
    rec["slot_after"] = slot_after

    if type(hours) is not int:
        return _done(rec, "STATUS_UNREADABLE", "NEEDS_OPERATOR", 9)
    if hours in (slot + 1, slot_after + 1):
        if tick["rc"] == 0:
            rec["result"] = "HOUR_RECORDED"
        elif rec["tick_reason"] in ("SKIPPED_OR_DUPLICATE_HOUR", "ANOTHER_WORKER_OWNS_THIS_RUN"):
            rec["result"] = "HOUR_ALREADY_RECORDED"
        else:
            # This hour counts, but the refusal can block the next one; flag it now.
            nxt = "RETRY_THIS_HOUR" if rec["tick_reason"] in RETRYABLE else "NEEDS_OPERATOR"
            return _done(rec, "HOUR_COUNTED_TICK_HOLD", nxt, 11)
        rec["next"] = "COMPLETE" if hours >= 54 else "CONTINUE"
        return 0
    if hours + int(pending) < slot_after:
        return _done(rec, "RUN_ENDED_MISSED_HOUR", "STOP", 10)
    if hours <= slot_after:
        if rec["tick_reason"] == "OUTSIDE_54H_WINDOW":
            nxt = "STOP"
        elif pending or rec["tick_reason"] in RETRYABLE:
            nxt = "RETRY_THIS_HOUR"
        else:
            nxt = "NEEDS_OPERATOR"
        return _done(rec, "TICK_HOLD", nxt, 11)
    return _done(rec, "LEDGER_AHEAD_OF_CLOCK", "NEEDS_OPERATOR", 12)


def fire(host, expected_head, check: bool = False) -> int:
    """One firing: build the record, print it, then append it to the ledger."""
    pinned = expected_head if isinstance(expected_head, str) and re.fullmatch(r"[0-9a-f]{40}", expected_head) else None
    rec = new_record(host.now(), pinned)
    try:
        code = tick_once(host, rec, check)
    except Exception as exc:
        # A fault here must still leave one line and a code a person will see.
        rec["error"] = {"type": type(exc).__name__, "message": str(exc)[:500],
                        "result_before": rec["result"]}
        code = _done(rec, "RUNNER_EXCEPTION", "NEEDS_OPERATOR", 17)
    line = json.dumps(rec, separators=(",", ":"), default=str)
    print(line, flush=True)
    try:
        host.append_ledger(line)
    except OSError as exc:
        print(json.dumps({"result": "LEDGER_WRITE_FAILED", "error": f"{type(exc).__name__}: {exc}"[:500]}),
              file=sys.stderr, flush=True)
        return 18
    return code


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="One proving54 firing on a Linux host.")
    pin = parser.add_mutually_exclusive_group(required=True)
    pin.add_argument("--expected-head", help="40-hex commit of the reviewed checkout")
    pin.add_argument("--expected-head-file", type=Path, help="file holding that commit")
    parser.add_argument("--check", action="store_true",
                        help="setup dry run: guard, source, clock and doctor only; never init or tick")
    args = parser.parse_args(argv)
    expected = args.expected_head
    if args.expected_head_file is not None:
        try:
            expected = args.expected_head_file.read_text(encoding="ascii").strip()
        except (OSError, UnicodeDecodeError):
            expected = None
    return fire(Host(Path(__file__).resolve().parents[2]), expected, args.check)


if __name__ == "__main__":
    raise SystemExit(main())
