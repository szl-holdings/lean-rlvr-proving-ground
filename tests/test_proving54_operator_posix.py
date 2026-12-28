#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 Lutar, Stephen P. - SZL Holdings - ORCID 0009-0001-0110-4173
"""Linux operator runner (proving54/operator/tick54.py) against the real CLI and
engine on a simulated clock. No network, GPU, git or systemd calls are made."""

import contextlib
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

from proving54 import cli
from proving54 import engine as pg

ROOT = Path(__file__).resolve().parents[1]
OPERATOR = ROOT / "proving54" / "operator"
RUNNER = OPERATOR / "tick54.py"
_spec = importlib.util.spec_from_file_location("proving54_tick54_posix", RUNNER)
tick54 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tick54)

AT = pg.approved_source.START
HEAD = "a" * 40
# Wall-clock firings at :00, :10, ... fall 4m28s into each hour of a window
# that starts at :05:32, as every window so far has.
FIRST = timedelta(seconds=(600 - (AT.minute * 60 + AT.second) % 600) % 600)


def firing(k: int) -> datetime:
    return AT + FIRST + timedelta(minutes=10 * k)


class FakeHost(tick54.Host):
    """The real CLI and engine in-process, with a settable clock and host."""

    def __init__(self, base: Path, at: datetime):
        super().__init__(ROOT)
        self.run_dir = base / "run"
        self.ledger = base / "tick-ledger.jsonl"
        self.at = at
        self.synced = True
        self.free, self.memory = 900.0, 400.0
        self.head, self.dirty = HEAD, ""
        self.manifest = None
        self.calls = []
        self.before_cli = None
        self.canned = {}

    def now(self):
        return self.at

    def clock(self):
        return {"ntp_synchronized": self.synced, "boot_id": "fake", "wall_minus_boot_s": 0.0}

    def disk_free_gb(self):
        return self.free

    def memory_available_gb(self):
        return self.memory

    def python_version(self):
        return {"rc": 0, "out": "3.12.3", "err": ""}

    def git(self, *argv):
        out = self.head if argv[0] == "rev-parse" else self.dirty
        return {"rc": 0, "out": out, "err": ""}

    def manifest_text(self):
        return self.manifest if self.manifest is not None else super().manifest_text()

    def cli_call(self, action):
        self.calls.append(action)
        if self.before_cli is not None:
            self.before_cli(self, action)
        if action in self.canned:
            return self.canned[action]
        seen = self.at

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return seen

        argv = [action] if action == "doctor" else [action, "--run", str(self.run_dir)]
        out = io.StringIO()
        with mock.patch.object(cli, "datetime", Clock), contextlib.redirect_stdout(out):
            rc = cli.main(argv)
        return {"rc": rc, "out": out.getvalue().strip(), "err": ""}


def fire(host, check=False, head=HEAD):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = tick54.fire(host, head, check)
    printed = json.loads(out.getvalue().splitlines()[-1])
    return code, printed


def hours_on_disk(host) -> int:
    return pg.status(host.run_dir, host.at)["hours_recorded"]


class WindowTests(unittest.TestCase):
    def test_a_full_window_records_every_hour_once_then_ends(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            seen = []
            k = 0
            while firing(k) < AT + timedelta(hours=54, minutes=30):
                host.at = firing(k)
                code, rec = fire(host)
                seen.append((rec["result"], code))
                k += 1
            results = [r for r, _ in seen]
            self.assertEqual(results.count("HOUR_RECORDED"), 54)
            self.assertEqual(results[-1], "WINDOW_ENDED")
            self.assertEqual(set(results), {"HOUR_RECORDED", "HOUR_ALREADY_RECORDED", "WINDOW_ENDED"})
            self.assertEqual({c for _, c in seen}, {0})
            self.assertEqual(results.index("HOUR_RECORDED"), 0)
            lines = host.ledger.read_text(encoding="utf-8").splitlines()
            self.assertEqual([json.loads(x)["result"] for x in lines], results)
            self.assertEqual(hours_on_disk(host), 54)
            self.assertEqual(host.calls.count("init"), 1)

    def test_an_outage_inside_one_hour_loses_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            for k in range(0, 19):  # hours 0-3, then down for most of hour 3
                host.at = firing(k)
                fire(host)
            host.at = firing(29)  # the last firing of hour 4
            code, rec = fire(host)
            self.assertEqual((rec["result"], code, rec["slot"]), ("HOUR_RECORDED", 0, 4))
            self.assertEqual(hours_on_disk(host), 5)

    def test_an_outage_across_a_whole_hour_ends_the_run_honestly(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            for k in range(0, 36):  # hours 0-5
                host.at = firing(k)
                fire(host)
            for k in (48, 49, 60):  # back in hours 8 and 10
                host.at = firing(k)
                code, rec = fire(host)
                self.assertEqual((rec["result"], rec["next"], code), ("RUN_ENDED_MISSED_HOUR", "STOP", 10))
                self.assertEqual(rec["tick_reason"], "SKIPPED_OR_DUPLICATE_HOUR")
            self.assertEqual(hours_on_disk(host), 6)
            self.assertEqual(sorted(p.name for p in (host.run_dir / "hours").iterdir())[-1], "hour-05.json")

    def test_window_three_replayed_ends_incomplete_without_backfill(self):
        # MEASURED field pattern: hours 0-38 recorded, then the operator laptop
        # was off from 2026-11-21 07:20Z until after the window closed.
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            k = 0
            while firing(k) < AT + timedelta(hours=38, minutes=15):
                host.at = firing(k)
                fire(host)
                k += 1
            self.assertEqual(hours_on_disk(host), 39)
            host.at = AT + timedelta(hours=54, minutes=46)
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("WINDOW_ENDED_INCOMPLETE", "STOP", 15))
            self.assertEqual(rec["status"]["json"]["hours_recorded"], 39)
            self.assertEqual(hours_on_disk(host), 39)


class HourEdgeTests(unittest.TestCase):
    """A firing can start in one hour and reach the CLI in the next."""

    def _run_through_hour(self, host, last_hour):
        k = 0
        while firing(k) < AT + timedelta(hours=last_hour + 1):
            host.at = firing(k)
            fire(host)
            k += 1

    def test_the_engine_in_the_next_hour_records_it(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            self._run_through_hour(host, 2)
            host.at = AT + timedelta(hours=3) - timedelta(seconds=1)

            def cross(h, action):
                h.at = AT + timedelta(hours=3, seconds=1)

            host.before_cli = cross
            code, rec = fire(host)
            self.assertEqual((rec["slot"], rec["slot_after"]), (2, 3))
            self.assertEqual((rec["result"], code), ("HOUR_RECORDED", 0))
            self.assertEqual(rec["tick"]["json"]["hour"], 3)

    def test_a_duplicate_read_back_after_the_edge_is_not_a_miss(self):
        # Kimi round 1 F12 said this case misreports a lost hour; it does not.
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            self._run_through_hour(host, 2)
            host.at = AT + timedelta(hours=3) - timedelta(seconds=2)

            def cross_before_status(h, action):
                if action == "status":
                    h.at = AT + timedelta(hours=3, seconds=1)

            host.before_cli = cross_before_status
            code, rec = fire(host)
            self.assertEqual(rec["tick_reason"], "SKIPPED_OR_DUPLICATE_HOUR")
            self.assertEqual((rec["result"], rec["next"], code), ("HOUR_ALREADY_RECORDED", "CONTINUE", 0))
            host.before_cli = None
            host.at = AT + timedelta(hours=3, minutes=4, seconds=28)
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["slot"], code), ("HOUR_RECORDED", 3, 0))


class ClassificationTests(unittest.TestCase):
    def _recorded_through(self, host, hours):
        for k in range(0, 6 * hours, 6):
            host.at = firing(k)
            fire(host)
        self.assertEqual(hours_on_disk(host), hours)

    def test_a_pending_hour_whose_adoption_also_fails_is_retried_not_lost(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            self._recorded_through(host, 2)
            held = mock.patch("proving54.engine.os.replace", side_effect=PermissionError("held"))
            quick = mock.patch("proving54.engine.time.sleep")
            host.at = firing(12)
            with held, quick:
                code, rec = fire(host)
            self.assertEqual(rec["tick_reason"], "HOUR_WRITTEN_STATE_NOT_COMMITTED")
            self.assertEqual((rec["result"], rec["next"], code), ("TICK_HOLD", "RETRY_THIS_HOUR", 11))
            host.at = firing(18)  # next hour, and the adoption's own save fails too
            with held, quick:
                code, rec = fire(host)
            self.assertEqual(rec["tick_reason"], "ADOPTED_HOUR_NOT_COMMITTED")
            self.assertTrue(rec["status"]["json"]["uncommitted_hour_pending"])
            self.assertEqual((rec["result"], rec["next"], code), ("TICK_HOLD", "RETRY_THIS_HOUR", 11))
            host.at = firing(19)
            code, rec = fire(host)
            self.assertEqual((rec["result"], code), ("HOUR_RECORDED", 0))
            self.assertEqual(rec["status"]["json"]["recovered_hours"], [2])
            self.assertEqual(hours_on_disk(host), 4)

    def test_a_counted_hour_with_a_refused_tick_is_flagged(self):
        for reason, nxt in (("PermissionError", "RETRY_THIS_HOUR"), ("RUN_COPY_SOURCE_DRIFT", "NEEDS_OPERATOR")):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as temp:
                host = FakeHost(Path(temp), firing(0))
                self._recorded_through(host, 1)
                host.at = firing(1)
                host.canned["tick"] = {"rc": 2, "out": json.dumps({"reason": reason, "result": "HOLD"}), "err": ""}
                code, rec = fire(host)
                self.assertEqual((rec["result"], rec["next"], code), ("HOUR_COUNTED_TICK_HOLD", nxt, 11))

    def test_a_tick_refused_as_outside_the_window_stops(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            self._recorded_through(host, 3)
            host.at = firing(18)
            host.canned["tick"] = {"rc": 2, "out": '{"reason": "OUTSIDE_54H_WINDOW", "result": "HOLD"}', "err": ""}
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("TICK_HOLD", "STOP", 11))

    def test_a_clock_that_went_back_is_flagged_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            self._recorded_through(host, 6)
            before = sorted(p.name for p in (host.run_dir / "hours").iterdir())
            host.at = firing(18)  # hour 3 again
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("LEDGER_AHEAD_OF_CLOCK", "NEEDS_OPERATOR", 12))
            self.assertEqual(sorted(p.name for p in (host.run_dir / "hours").iterdir()), before)


class StartTests(unittest.TestCase):
    def test_before_the_window_it_waits_and_refuses_an_early_run_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), AT - timedelta(hours=1))
            self.assertEqual(fire(host)[0], 4)
            self.assertEqual(fire(host, check=True)[1]["result"], "CHECK_OK")
            host.run_dir.mkdir()
            code, rec = fire(host)
            self.assertEqual((rec["result"], code), ("RUN_PATH_EXISTS_BEFORE_WINDOW", 16))
            code, rec = fire(host, check=True)
            self.assertEqual((rec["result"], code), ("CHECK_RUN_PATH_EXISTS", 13))
            self.assertNotIn("init", host.calls)
            self.assertNotIn("tick", host.calls)

    def test_no_run_after_hour_zero_never_initializes(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(6))
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("NO_RUN_AFTER_HOUR_ZERO", "STOP", 7))
            self.assertEqual(host.calls, [])
            self.assertFalse(host.run_dir.exists())

    def test_hour_zero_waits_for_a_synchronized_clock(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            host.synced = False
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("SKIP_CLOCK_UNSYNCED", "RETRY_THIS_HOUR", 19))
            host.synced = None
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("SKIP_CLOCK_UNSYNCED", "NEEDS_OPERATOR", 19))
            self.assertFalse(host.run_dir.exists())
            self.assertEqual(host.calls, [])
            host.synced = True
            host.at = firing(5)
            self.assertEqual(fire(host)[1]["result"], "HOUR_RECORDED")

    def test_later_hours_still_tick_on_an_unsynchronized_clock_and_say_so(self):
        # A network outage must not end a run whose clock is still right.
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            fire(host)
            host.synced, host.at = False, firing(6)
            code, rec = fire(host)
            self.assertEqual((rec["result"], code), ("HOUR_RECORDED", 0))
            self.assertIs(rec["clock"]["ntp_synchronized"], False)

    def test_init_hold_follows_the_engine_reason(self):
        for reason, nxt in (("ANOTHER_WORKER_OWNS_THIS_RUN", "RETRY_THIS_HOUR"),
                            ("INITIALIZATION_OUTSIDE_SOURCE_HOUR_ZERO", "STOP"),
                            ("RUN_DIRECTORY_ALREADY_EXISTS", "NEEDS_OPERATOR")):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as temp:
                host = FakeHost(Path(temp), firing(0))
                host.canned["init"] = {"rc": 2, "out": json.dumps({"reason": reason, "result": "HOLD"}), "err": ""}
                code, rec = fire(host)
                self.assertEqual((rec["result"], rec["init_reason"], rec["next"], code), ("INIT_HOLD", reason, nxt, 8))
                self.assertEqual(host.calls, ["init"])


class GuardAndSourceTests(unittest.TestCase):
    def test_guard_skips_before_any_call(self):
        for free, memory in ((14.99, 400.0), (900.0, 1.99), (900.0, None)):
            with self.subTest(free=free, memory=memory), tempfile.TemporaryDirectory() as temp:
                host = FakeHost(Path(temp), firing(0))
                host.free, host.memory = free, memory
                code, rec = fire(host)
                self.assertEqual((rec["result"], rec["next"], code), ("SKIP_GUARD", "RETRY_THIS_HOUR", 3))
                self.assertEqual(host.calls, [])

    def test_a_clock_evidence_fault_never_stops_a_tick(self):
        # Kimi review M2 (2026-12-28): evidence gathering must not be the
        # reason a healthy run stops recording.
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            fire(host)
            host.at = firing(6)
            host.clock = mock.Mock(side_effect=RuntimeError("no clock"))
            code, rec = fire(host)
            self.assertEqual((rec["result"], code), ("HOUR_RECORDED", 0))
            self.assertIsNone(rec["clock"]["ntp_synchronized"])
            self.assertEqual(rec["clock"]["error"], "RuntimeError: no clock")

    def test_a_clock_evidence_fault_at_hour_zero_refuses_init(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            host.clock = mock.Mock(side_effect=RuntimeError("no clock"))
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("SKIP_CLOCK_UNSYNCED", "NEEDS_OPERATOR", 19))
            self.assertNotIn("init", host.calls)

    def test_any_source_doubt_is_drift(self):
        cases = {"wrong_head": dict(head="b" * 40), "dirty": dict(dirty=" M proving54/engine.py"),
                 "bad_pin": dict(pin="abc"), "no_pin": dict(pin=None)}
        for name, case in cases.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as temp:
                host = FakeHost(Path(temp), firing(0))
                host.head = case.get("head", HEAD)
                host.dirty = case.get("dirty", "")
                code, rec = fire(host, head=case.get("pin", HEAD))
                self.assertEqual((rec["result"], code), ("SKIP_SOURCE_DRIFT", 6))
                self.assertEqual(host.calls, [])

    def test_git_that_will_not_start_is_drift_not_a_crash(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            with mock.patch.object(tick54.subprocess, "run", side_effect=FileNotFoundError("git")):
                host.git = lambda *argv: tick54.Host.git(host, *argv)
                code, rec = fire(host)
            self.assertEqual((rec["result"], code), ("SKIP_SOURCE_DRIFT", 6))

    def test_an_unreadable_window_is_refused(self):
        good = json.loads((ROOT / "proving54" / "manifest.json").read_text(encoding="utf-8"))
        # Derived from the pinned window, so moving the clock keeps each case meaning what it says.
        start = tick54._moment(good["window"]["start_utc"])
        short = dict(good, window=dict(good["window"], end_utc=(start + timedelta(hours=53)).strftime("%Y-%m-%dT%H:%M:%SZ")))
        naive = dict(good, window=dict(good["window"], start_utc=start.strftime("%Y-%m-%dT%H:%M:%S")))
        for name, text in (("53h", json.dumps(short)), ("naive", json.dumps(naive)),
                           ("not_json", "{"), ("duplicate", '{"window": {}, "window": {}}')):
            with self.subTest(case=name), tempfile.TemporaryDirectory() as temp:
                host = FakeHost(Path(temp), firing(0))
                host.manifest = text
                code, rec = fire(host)
                self.assertEqual((rec["result"], code), ("SKIP_WINDOW_UNREADABLE", 14))
                self.assertEqual(host.calls, [])

    def test_check_mode_never_initializes_or_ticks(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            code, rec = fire(host, check=True)
            self.assertEqual((rec["result"], rec["next"], code), ("CHECK_OK", "WAIT", 0))
            self.assertEqual(rec["doctor"]["json"]["result"], "SOURCE_POLICY_VALID_NOT_DEPLOYED")
            host.synced = False
            self.assertEqual(fire(host, check=True)[1]["result"], "CHECK_CLOCK_UNSYNCED")
            host.synced = True
            host.canned["doctor"] = {"rc": 2, "out": '{"reason": "X", "result": "HOLD"}', "err": ""}
            code, rec = fire(host, check=True)
            self.assertEqual((rec["result"], code), ("CHECK_FAILED", 13))
            self.assertEqual(host.calls, ["doctor"] * 3)
            self.assertFalse(host.run_dir.exists())


class FaultTests(unittest.TestCase):
    def test_an_unexpected_fault_still_leaves_one_line(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            host.git = mock.Mock(side_effect=RuntimeError("boom"))
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("RUNNER_EXCEPTION", "NEEDS_OPERATOR", 17))
            self.assertEqual(rec["error"], {"type": "RuntimeError", "message": "boom", "result_before": None})
            lines = host.ledger.read_text(encoding="utf-8").splitlines()
            self.assertEqual([json.loads(x)["result"] for x in lines], ["RUNNER_EXCEPTION"])

    def test_a_ledger_that_cannot_be_written_exits_18_and_still_prints(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            host.ledger.mkdir()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code, rec = fire(host)
            self.assertEqual(code, 18)
            self.assertEqual(rec["result"], "HOUR_RECORDED")
            self.assertEqual(json.loads(err.getvalue())["result"], "LEDGER_WRITE_FAILED")
            self.assertEqual(hours_on_disk(host), 1)

    def test_an_unreadable_status_is_reported_with_the_tick_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            host.canned["status"] = {"rc": None, "out": "", "err": "TimeoutExpired: status"}
            code, rec = fire(host)
            self.assertEqual((rec["result"], rec["next"], code), ("STATUS_UNREADABLE", "NEEDS_OPERATOR", 9))
            self.assertEqual(rec["tick"]["json"]["state"], "HOUR_RECORDED_REVIEW_ONLY")

    def test_lines_only_ever_append(self):
        with tempfile.TemporaryDirectory() as temp:
            host = FakeHost(Path(temp), firing(0))
            fire(host)
            first = host.ledger.read_bytes()
            host.at = firing(1)
            fire(host)
            self.assertTrue(host.ledger.read_bytes().startswith(first))
            self.assertEqual(len(host.ledger.read_bytes().splitlines()), 2)

    @unittest.skipUnless(os.path.exists("/proc/self/fd"), "needs /proc to name each flushed fd")
    def test_each_line_is_flushed_with_its_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            host = FakeHost(base, firing(0))
            flushed = []
            real = os.fsync

            def fsync(fd):
                flushed.append(os.readlink(f"/proc/self/fd/{fd}"))
                return real(fd)

            with mock.patch.object(tick54.os, "fsync", side_effect=fsync):
                host.append_ledger('{"probe":1}')
            self.assertEqual(flushed, [str(host.ledger), str(base)])


class DirectoryFlushTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "Windows never flushes a directory")
    def test_a_ledger_on_a_filesystem_that_cannot_flush_directories_is_written(self):
        import errno
        import stat

        with tempfile.TemporaryDirectory() as temp:
            host = tick54.Host(ROOT)
            host.ledger = Path(temp) / "tick-ledger.jsonl"
            real = os.fsync

            def fsync(fd):
                if stat.S_ISDIR(os.fstat(fd).st_mode):
                    raise OSError(errno.EINVAL, "Invalid argument")
                return real(fd)

            with mock.patch.object(tick54.os, "fsync", fsync):
                host.append_ledger('{"a":1}')
            self.assertEqual(host.ledger.read_bytes(), b'{"a":1}\n')


class RealHostTests(unittest.TestCase):
    @unittest.skipUnless(os.path.exists("/proc/meminfo"), "Linux host probes")
    def test_host_probes_read_this_machine(self):
        host = tick54.Host(ROOT)
        self.assertIsInstance(host.disk_free_gb(), float)
        self.assertIsInstance(host.memory_available_gb(), float)
        clock = host.clock()
        self.assertIn(clock["ntp_synchronized"], (True, False, None))
        self.assertEqual(set(clock), {"ntp_synchronized", "boot_id", "wall_minus_boot_s"})

    def test_a_missing_program_is_a_result_not_a_crash(self):
        got = tick54.Host(ROOT).native(["proving54-no-such-program"])
        self.assertIsNone(got["rc"])
        self.assertTrue(got["err"].startswith("FileNotFoundError"))


class ParityAndUnitTests(unittest.TestCase):
    def test_runner_is_ascii_bounded_and_window_free(self):
        raw = RUNNER.read_bytes()
        self.assertTrue(all(b < 128 for b in raw))
        self.assertNotIn(b"\r", raw)
        text = raw.decode("ascii")
        self.assertEqual(text.count('cli_call("init")'), 1)
        self.assertEqual(text.count('cli_call("tick")'), 1)
        self.assertNotRegex(text, r"20\d\d-\d\d-\d\dT\d\d:\d\d")
        for forbidden in ("unlink", "rmtree", "os.remove", "os.rename", "os.replace", "shutil",
                          "socket", "urllib", "http", "shell=True", "os.system", "kill", "signal"):
            self.assertNotIn(forbidden, text)

    def test_runner_matches_the_windows_runner(self):
        ps1 = (OPERATOR / "tick54.ps1").read_text(encoding="ascii")
        block = re.search(r"\$Retryable = @\(([^)]*)\)", ps1).group(1)
        self.assertEqual(set(tick54.RETRYABLE), set(re.findall(r"'([A-Za-z_]+)'", block)))
        windows = set(re.findall(r"\$rec\.result = '([A-Z_]+)'", ps1))
        text = RUNNER.read_text(encoding="ascii")
        posix = set(re.findall(r'_done\(rec, "([A-Z_]+)"', text))
        posix |= set(re.findall(r'(?:rec\["result"\]|result) = "([A-Z_]+)"', text))
        # Only Linux can ask the kernel whether NTP has synchronized the clock.
        self.assertEqual(posix - windows, {"SKIP_CLOCK_UNSYNCED", "CHECK_CLOCK_UNSYNCED"})
        self.assertEqual(windows - posix, set())
        for both in ("RUNNER_EXCEPTION", "LEDGER_WRITE_FAILED"):
            self.assertIn(f"'{both}'", ps1)
            self.assertIn(f'"{both}"', text)
        self.assertIn("exit 17", ps1)
        self.assertIn("exit 18", ps1)
        self.assertIn("FileOptions]::WriteThrough", ps1)
        self.assertIn("$stream.Flush($true)", ps1)
        self.assertNotIn("AppendAllText", ps1)

    def test_units_fire_one_runner_every_ten_minutes_off_the_hour_edges(self):
        service = (OPERATOR / "systemd" / "proving54-tick@.service").read_text(encoding="ascii")
        timer = (OPERATOR / "systemd" / "proving54-tick@.timer").read_text(encoding="ascii")
        for unit in (service, timer):
            self.assertIn("SPDX-License-Identifier: Apache-2.0", unit)
        self.assertIn("Type=oneshot", service)
        self.assertIn("TimeoutStartSec=10min", service)
        # Only the expected pre-window wait counts as success; every other refusal stays visible.
        self.assertIn("\nSuccessExitStatus=4\n", service)
        self.assertRegex(service, r"ExecStart=/usr/bin/python3 -I -B -X utf8 %h/%i/src/proving54/operator/"
                                  r"tick54\.py --expected-head-file %h/%i/expected-head\n")
        for line in ("OnCalendar=*:00/10", "AccuracySec=1s", "Persistent=true", "WantedBy=timers.target"):
            self.assertIn(line + "\n", timer)
        window = json.loads((ROOT / "proving54" / "manifest.json").read_text(encoding="utf-8"))["window"]
        start = tick54._moment(window["start_utc"])
        offset = (start.minute * 60 + start.second) % 600
        self.assertGreaterEqual(min(offset, 600 - offset), 240,
                                "a window START within 4 minutes of a 10-minute mark puts firings on hour edges")


if __name__ == "__main__":
    unittest.main()
