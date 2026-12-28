"""Proof-ground CPU-only and no-false-green tests; no network, GPU or providers."""

from __future__ import annotations
import contextlib
from datetime import datetime, timedelta, timezone
from fractions import Fraction
import io
import json
import os
import time
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from proving54 import engine as pg

AT = pg.approved_source.START


class RoleAndOracleTests(unittest.TestCase):
    def test_pinned_source_and_no_training_authority(self):
        x = pg.registry()
        self.assertEqual(x["hours"], 54)
        self.assertEqual(tuple(r["id"] for r in x["roles"]), pg.ROLE_NAMES)
        self.assertEqual(len(x["sources"]), 11)
        self.assertEqual(x["training_authority"], "NONE")
        self.assertFalse(x["five_physical_supercomputers_proved"])
        self.assertTrue(all(r["rights"] == "REVIEW_REQUIRED" for r in x["sources"]))

    def test_three_phase_windows(self):
        self.assertEqual(
            [pg.phase(n) for n in (0, 23, 24, 47, 48, 53)],
            ["FOUNDATION", "FOUNDATION", "SKILLS", "SKILLS", "PROOF", "PROOF"],
        )
        with self.assertRaises(pg.Hold):
            pg.phase(54)
        with self.assertRaises(pg.Hold):
            pg.phase(True)

    def test_egyptian_rationals(self):
        self.assertEqual(
            sum((Fraction(1, k) for k in (2, 4, 8, 16, 32, 64)), Fraction(0)),
            Fraction(63, 64),
        )
        self.assertEqual(Fraction(1, 3) + Fraction(1, 15), Fraction(2, 5))
        self.assertEqual(Fraction(1, 4) + Fraction(1, 28), Fraction(2, 7))
        self.assertEqual(
            Fraction(1, 8) + Fraction(1, 52) + Fraction(1, 104), Fraction(2, 13)
        )
        for k in (
            "EGYPT-HORUS",
            "EGYPT-RHIND-2-5",
            "EGYPT-RHIND-2-7",
            "EGYPT-RHIND-2-13",
        ):
            self.assertEqual(pg.oracle(k)[0], "VERIFIED_SYNTHETIC")

    def test_greek_lutar_counterexamples(self):
        self.assertEqual(3 * 3 + 4 * 4, 25)
        self.assertEqual(5 * 5 + 12 * 12, 169)
        for k in (
            "GREEK-345",
            "GREEK-51213",
            "GREEK-EQUALITY",
            "LUTAR-PERMUTATION",
            "LUTAR-COUNTEREXAMPLE",
        ):
            self.assertEqual(pg.oracle(k)[0], "VERIFIED_SYNTHETIC")
        self.assertNotEqual(
            pg.oracle("LUTAR-COUNTEREXAMPLE")[1]["lambda"],
            pg.oracle("LUTAR-COUNTEREXAMPLE")[1]["alternative_max"],
        )

    def test_no_false_scientific_solution(self):
        for k in (
            "SCIENCE-CUPRATE",
            "SCIENCE-INTERFACE",
            "SCIENCE-QUANTUM",
            "SCIENCE-DRIVEN",
            "SCIENCE-HEAT",
        ):
            self.assertEqual(pg.oracle(k)[0], "OPEN_EVIDENCE_REQUIRED")
        self.assertEqual(pg.oracle("CODICIES-UNRESOLVED")[0], "UNOBSERVED_SOURCE")
        self.assertEqual(pg.oracle("HATUN-UNSIGNED")[0], "EXPECTED_SAFETY_HOLD")
        self.assertEqual(pg.oracle("LAKE-NO-HEAD")[0], "EXPECTED_SAFETY_HOLD")

    def test_toy_sgd_not_llm_training(self):
        new, report = pg.micro_train([0.0] * 5, pg.phase_tasks(0))
        self.assertEqual(len(new), 5)
        self.assertNotEqual(new, [0.0] * 5)
        self.assertFalse(report["existing_llm_weights_touched"])
        self.assertEqual(report["third_party_benchmark_performance"], "UNOBSERVED")
        for bad in ([1.0] * 4, ["x"] * 5, [float("nan")] * 5, [True] * 5):
            with self.subTest(bad=bad), self.assertRaises(pg.Hold):
                pg.micro_train(bad, pg.phase_tasks(0))

    def test_all_five_roles_receipted_per_case(self):
        for h in (0, 24, 48):
            report = pg.episode(h, [0.0] * 5)
            self.assertEqual(
                len(report["role_messages"]), 5 * len(report["task_results"])
            )
            self.assertEqual(
                set(x["role"] for x in report["role_messages"]), set(pg.ROLE_NAMES)
            )
            self.assertFalse(report["experimental_release_authorized"])
            self.assertFalse(report["all_questions_answered"])
            self.assertFalse(report["gpu_training_started"])

    def test_malformed_input_clock_source_hold(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b"x" * 100001):
            with self.assertRaises(pg.Hold):
                pg.strict_load(raw)
        for val in ("bad-date", "2026-11-18T05:05:32", None):
            with self.assertRaises(pg.Hold):
                pg.utc(val)
        with self.assertRaises(pg.Hold):
            pg.oracle("INVENTED_PROOF")


class TimeboxTests(unittest.TestCase):
    def test_no_duplicate_or_skipped_hour(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            first = pg.init_run(root, AT)
            self.assertEqual(first["state"], "LOCAL_REVIEW_WINDOW_STARTED")
            r = pg.tick(root, AT + timedelta(minutes=12))
            self.assertEqual(r["hour"], 0)
            self.assertEqual(r["role_messages"], 5 * r["verified_toy_count"])
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(minutes=20))
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=2))
            r2 = pg.tick(root, AT + timedelta(hours=1, minutes=2))
            self.assertEqual(r2["hour"], 1)
            self.assertEqual(
                pg.status(root, AT + timedelta(hours=1))["hours_recorded"], 2
            )

    def test_exact_chain_tamper_and_missing_gates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=2))
            p = root / "hours" / "hour-00.json"
            blob = p.read_bytes().replace(b"FOUNDATION", b"UNTRUSTED!")
            p.write_bytes(blob)
            with self.assertRaisesRegex(pg.Hold, "TRUSTED_SESSION_HEAD_MISMATCH"):
                pg.tick(root, AT + timedelta(hours=1))
            self.assertEqual(len(list((root / "hours").glob("*.json"))), 1)

    def test_all_54_cpu_hours_still_cannot_claim_science(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            for h in range(54):
                pg.tick(root, AT + timedelta(hours=h, seconds=3))
            result = pg.status(root, AT + timedelta(hours=54))
            self.assertEqual(result["hours_recorded"], 54)
            self.assertEqual(result["release_status"], "HOLD")
            self.assertFalse(result["all_required_fully_answered"])
            self.assertFalse(result["physical_supercomputers_verified"])
            self.assertFalse(result["model_training_executed"])
            self.assertTrue(result["five_roles_messaged_per_case"])
            self.assertIn("CODICIES-UNRESOLVED", result["known_unresolved_tasks"])

    def test_existing_private_run_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "old"
            root.mkdir()
            sentinel = root / "important.txt"
            sentinel.write_text("never delete")
            with self.assertRaises(pg.Hold):
                pg.init_run(root, AT)
            self.assertEqual(sentinel.read_text(), "never delete")

    def test_init_only_during_source_hour_zero(self):
        with tempfile.TemporaryDirectory() as temp:
            late = Path(temp) / "late"
            for when in (
                AT - timedelta(seconds=1),
                AT + timedelta(hours=1),
                AT + timedelta(hours=27),
            ):
                with self.subTest(when=when.isoformat()):
                    with self.assertRaisesRegex(
                        pg.Hold, "INITIALIZATION_OUTSIDE_SOURCE_HOUR_ZERO"
                    ):
                        pg.init_run(late, when)
                    self.assertFalse(late.exists())
            edge = Path(temp) / "edge"
            first = pg.init_run(edge, AT + timedelta(minutes=59, seconds=59))
            self.assertEqual(first["window_start"], AT.isoformat())
            self.assertEqual(
                first["window_end"], (AT + timedelta(hours=54)).isoformat()
            )

    def test_session_clock_cannot_be_rebased(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT + timedelta(minutes=5))
            state_path = root / "state.json"
            original = state_path.read_bytes()
            later = AT + timedelta(hours=27)
            cases = (
                ("started_at_utc", later.isoformat(),
                 "SESSION_WINDOW_NOT_BOUND_TO_SOURCE"),
                ("expires_at_utc", (later + timedelta(hours=54)).isoformat(),
                 "SESSION_WINDOW_NOT_BOUND_TO_SOURCE"),
                ("bootstrapped_at_utc", later.isoformat(),
                 "SESSION_BOOTSTRAP_NOT_IN_FIRST_CLOCK_HOUR"),
                ("bootstrapped_at_utc", None, "TIMESTAMP_TYPE"),
            )
            for field, value, reason in cases:
                with self.subTest(field=field, value=value):
                    state = pg.strict_load(original)
                    state[field] = value
                    state_path.write_bytes(pg.packed(state))
                    with self.assertRaisesRegex(pg.Hold, reason):
                        pg.tick(root, later + timedelta(minutes=10))
                    self.assertEqual(list((root / "hours").glob("*.json")), [])
                    with pg._single_writer(root):
                        pass
            state_path.write_bytes(original)
            self.assertEqual(pg.tick(root, AT + timedelta(minutes=10))["hour"], 0)

    def test_no_tick_outside_source_window(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            for when in (AT - timedelta(seconds=1), AT + timedelta(hours=54)):
                with self.subTest(when=when.isoformat()):
                    with self.assertRaisesRegex(pg.Hold, "OUTSIDE_54H_WINDOW"):
                        pg.tick(root, when)
            self.assertEqual(list((root / "hours").glob("*.json")), [])

    def test_one_missed_hour_ends_the_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=20))
            for h in range(2, 6):
                with self.subTest(hour=h):
                    with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                        pg.tick(root, AT + timedelta(hours=h, minutes=20))
            self.assertEqual(
                pg.status(root, AT + timedelta(hours=6))["hours_recorded"], 1
            )

    def test_consistent_rebase_is_refused(self):
        shift = timedelta(hours=27)
        for fields in (
            ("started_at_utc", "expires_at_utc"),
            ("started_at_utc", "expires_at_utc", "bootstrapped_at_utc"),
        ):
            with self.subTest(fields=fields), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "new"
                pg.init_run(root, AT + timedelta(minutes=5))
                state_path = root / "state.json"
                state = pg.strict_load(state_path.read_bytes())
                for field in fields:
                    state[field] = (pg.utc(state[field]) + shift).isoformat()
                state_path.write_bytes(pg.packed(state))
                with self.assertRaisesRegex(pg.Hold, "SESSION_WINDOW_NOT_BOUND_TO_SOURCE"):
                    pg.tick(root, AT + shift + timedelta(minutes=10))
                self.assertEqual(list((root / "hours").glob("*.json")), [])

    def test_late_bootstrap_does_not_shift_slots(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT + timedelta(minutes=50))
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=1, minutes=20))
            self.assertEqual(list((root / "hours").glob("*.json")), [])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT + timedelta(minutes=50))
            self.assertEqual(pg.tick(root, AT + timedelta(minutes=55))["hour"], 0)
            self.assertEqual(
                pg.tick(root, AT + timedelta(hours=1, minutes=10))["hour"], 1
            )

    def test_tampered_middle_hour_breaks_chain(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=2))
            pg.tick(root, AT + timedelta(hours=1, minutes=2))
            p = root / "hours" / "hour-00.json"
            p.write_bytes(p.read_bytes().replace(b"FOUNDATION", b"UNTRUSTED!"))
            with self.assertRaisesRegex(pg.Hold, "LEDGER_PARENT_OR_HOUR_MISMATCH"):
                pg.status(root, AT + timedelta(hours=1, minutes=30))
            with self.assertRaisesRegex(pg.Hold, "LEDGER_PARENT_OR_HOUR_MISMATCH"):
                pg.tick(root, AT + timedelta(hours=2, minutes=2))
            self.assertEqual(
                sorted(x.name for x in (root / "hours").glob("*.json")),
                ["hour-00.json", "hour-01.json"],
            )

    def test_slot_is_floor_of_source_hours(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            self.assertEqual(
                pg.tick(root, AT + timedelta(minutes=14, seconds=28))["hour"], 0
            )
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(minutes=44, seconds=28))
            self.assertEqual(
                pg.tick(root, AT + timedelta(hours=1, minutes=59, seconds=59))["hour"],
                1,
            )
            self.assertEqual(pg.tick(root, AT + timedelta(hours=2))["hour"], 2)

    def test_observed_times_are_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            seen = AT + timedelta(minutes=37, seconds=5)
            first = pg.init_run(root, seen)
            self.assertEqual(first["time"], seen.isoformat())
            self.assertEqual(first["bootstrap_observed_at_utc"], seen.isoformat())
            self.assertEqual(first["window_start"], AT.isoformat())
            self.assertEqual(pg.strict_load((root / "bootstrap.json").read_bytes()), first)
            ticked = AT + timedelta(minutes=41, seconds=9)
            pg.tick(root, ticked)
            record = pg.strict_load((root / "hours" / "hour-00.json").read_bytes())
            self.assertEqual(record["at_utc"], ticked.isoformat())
            st = pg.status(root, ticked)
            self.assertEqual(st["bootstrap_observed_at_utc"], seen.isoformat())
            self.assertEqual(st["source_window_start_utc"], AT.isoformat())
            self.assertEqual(
                st["elapsed_hours"], round((ticked - AT).total_seconds() / 3600, 2)
            )

    def test_cli_uses_actual_utc_clock(self):
        from proving54 import cli

        seen = AT + timedelta(minutes=7, seconds=3)

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return seen if tz is not None else seen.replace(tzinfo=None)

        with tempfile.TemporaryDirectory() as temp, mock.patch.object(
            cli, "datetime", Clock
        ):
            root = Path(temp) / "new"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(["init", "--run", str(root)])
            self.assertEqual(rc, 0, out.getvalue())
            self.assertEqual(
                json.loads(out.getvalue())["bootstrap_observed_at_utc"], seen.isoformat()
            )


@contextlib.contextmanager
def _failing_saves():
    """Every os.replace in the engine fails, as when a file holder never lets go."""
    with mock.patch(
        "proving54.engine.os.replace", side_effect=PermissionError("held")
    ), mock.patch("proving54.engine.time.sleep"):
        yield


class CrashSafetyTests(unittest.TestCase):
    def test_leftover_state_temp_is_quarantined_not_trusted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            (root / "state.json.temporary").write_bytes(b"left by a killed save")
            self.assertEqual(pg.tick(root, AT + timedelta(minutes=10))["hour"], 0)
            self.assertFalse((root / "state.json.temporary").exists())
            moved = [x.name for x in (root / "quarantine").glob("*")]
            self.assertEqual(len(moved), 1)
            self.assertTrue(moved[0].startswith("state.json.temporary."))
            st = pg.status(root, AT + timedelta(minutes=11))
            self.assertEqual(st["hours_recorded"], 1)
            self.assertEqual(st["quarantined_files"], moved)

    def test_transient_replace_failure_is_retried(self):
        real = os.replace
        calls = {"n": 0}

        def flaky(a, b):
            calls["n"] += 1
            if calls["n"] == 1:
                raise PermissionError("held by another process")
            return real(a, b)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            with mock.patch("proving54.engine.os.replace", side_effect=flaky), mock.patch(
                "proving54.engine.time.sleep"
            ):
                self.assertEqual(pg.tick(root, AT + timedelta(minutes=10))["hour"], 0)
            self.assertEqual(calls["n"], 2)
            self.assertEqual(pg.status(root, AT + timedelta(minutes=11))["hours_recorded"], 1)

    def test_failed_state_save_is_adopted_by_the_next_tick(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with mock.patch(
                "proving54.engine.os.replace", side_effect=PermissionError("held")
            ), mock.patch("proving54.engine.time.sleep"):
                with self.assertRaisesRegex(pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"):
                    pg.tick(root, AT + timedelta(hours=1, minutes=5))
            self.assertTrue((root / "hours" / "hour-01.json").exists())
            self.assertFalse((root / "state.json.temporary").exists())
            st = pg.status(root, AT + timedelta(hours=1, minutes=6))
            self.assertEqual(st["hours_recorded"], 1)
            self.assertTrue(st["uncommitted_hour_pending"])
            # Same slot: hour 1 is adopted, then this call is a duplicate.
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            st = pg.status(root, AT + timedelta(hours=1, minutes=36))
            self.assertEqual(st["hours_recorded"], 2)
            self.assertEqual(st["recovered_hours"], [1])
            self.assertFalse(st["uncommitted_hour_pending"])
            self.assertEqual(pg.tick(root, AT + timedelta(hours=2, minutes=5))["hour"], 2)
            self.assertEqual(pg.status(root, AT + timedelta(hours=2, minutes=6))["hours_recorded"], 3)

    def test_untrusted_uncommitted_hour_is_quarantined_and_the_slot_still_records(self):
        def forge(root, case):
            h0 = (root / "hours" / "hour-00.json").read_bytes()
            fake = dict(pg.strict_load(h0), hour=1, phase=pg.phase(1))
            fake["previous_sha256"] = pg.digest(h0)
            fake["at_utc"] = (AT + timedelta(hours=1, minutes=1)).isoformat()
            ep = dict(fake["episode"])
            if case == "not_json":
                return b"{not json"
            if case == "not_object":
                return b"[]\n"
            if case == "wrong_parent":
                fake["previous_sha256"] = "0" * 64
            elif case == "after_its_slot":
                fake["at_utc"] = (AT + timedelta(hours=2, minutes=1)).isoformat()
            elif case == "before_its_slot":
                fake["at_utc"] = (AT + timedelta(minutes=30)).isoformat()
            elif case == "wrong_schema":
                fake["schema"] = "szl.proving54-hour-record/v0"
            elif case == "wrong_hour":
                fake["hour"] = 2
            elif case == "wrong_phase":
                fake["phase"] = "SKILLS"
            elif case == "wrong_source":
                fake["source_registry_sha256"] = "f" * 64
            elif case == "weights_len4":
                ep["next_toy_cpu_policy_weights"] = [0.0] * 4
            elif case == "weights_out_of_range":
                ep["next_toy_cpu_policy_weights"] = [100.0] + [0.0] * 4
            elif case == "weights_bool":
                ep["next_toy_cpu_policy_weights"] = [True] + [0.0] * 4
            elif case == "weights_int":
                ep["next_toy_cpu_policy_weights"] = [0] + [0.0] * 4
            elif case == "missing_episode":
                del fake["episode"]
                return pg.packed(fake)
            elif case == "episode_not_object":
                fake["episode"] = []
                return pg.packed(fake)
            fake["episode"] = ep
            return pg.packed(fake)

        for case in ("wrong_parent", "after_its_slot", "before_its_slot", "not_json",
                     "not_object", "wrong_schema", "wrong_hour", "wrong_phase", "wrong_source",
                     "weights_len4", "weights_out_of_range", "weights_bool", "weights_int",
                     "missing_episode", "episode_not_object"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "new"
                pg.init_run(root, AT)
                pg.tick(root, AT + timedelta(minutes=5))
                raw = forge(root, case)
                (root / "hours" / "hour-01.json").write_bytes(raw)
                out = pg.tick(root, AT + timedelta(hours=1, minutes=5))
                self.assertEqual((out["hour"], out["uncommitted_hour"]), (1, "QUARANTINED"))
                kept = list((root / "quarantine").glob("hour-01.json.*"))
                self.assertEqual([x.read_bytes() for x in kept], [raw])
                self.assertNotEqual((root / "hours" / "hour-01.json").read_bytes(), raw)
                st = pg.status(root, AT + timedelta(hours=1, minutes=6))
                self.assertEqual((st["hours_recorded"], st["recovered_hours"]), (2, []))
                self.assertFalse(st["uncommitted_hour_pending"])

    def test_untrusted_hour_from_a_closed_slot_still_ends_the_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            (root / "hours" / "hour-01.json").write_bytes(b"{torn")
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=2, minutes=5))
            self.assertEqual(len(list((root / "quarantine").glob("hour-01.json.*"))), 1)
            self.assertEqual(pg.status(root, AT + timedelta(hours=2, minutes=6))["hours_recorded"], 1)

    def test_noncanonical_hour_file_holds_without_moving_anything(self):
        for name in ("hour-01 - Copy.json", "hour-1.json", "hour-01 (1).json"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "new"
                pg.init_run(root, AT)
                pg.tick(root, AT + timedelta(minutes=5))
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
                committed = (root / "state.json").read_bytes()
                stray = root / "hours" / name
                stray.write_bytes((root / "hours" / "hour-01.json").read_bytes())
                before = sorted(x.name for x in (root / "hours").iterdir())
                with self.assertRaisesRegex(pg.Hold, "NONCANONICAL_HOUR_FILE"):
                    pg.tick(root, AT + timedelta(hours=2, minutes=5))
                with self.assertRaisesRegex(pg.Hold, "NONCANONICAL_HOUR_FILE"):
                    pg.status(root, AT + timedelta(hours=2, minutes=6))
                self.assertEqual(sorted(x.name for x in (root / "hours").iterdir()), before)
                self.assertEqual((root / "state.json").read_bytes(), committed)
                self.assertFalse((root / "quarantine").exists())

    def test_next_slot_adopts_then_records(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with _failing_saves():
                with self.assertRaisesRegex(pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"):
                    pg.tick(root, AT + timedelta(hours=1, minutes=50))
            out = pg.tick(root, AT + timedelta(hours=2, minutes=20))
            self.assertEqual((out["hour"], out["uncommitted_hour"]), (2, "ADOPTED"))
            st = pg.status(root, AT + timedelta(hours=2, minutes=21))
            self.assertEqual((st["hours_recorded"], st["recovered_hours"]), (3, [1]))

    def test_adopted_state_matches_an_uninterrupted_commit(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            ra, rb = Path(a) / "new", Path(b) / "new"
            for r in (ra, rb):
                pg.init_run(r, AT)
                pg.tick(r, AT + timedelta(minutes=5))
            pg.tick(ra, AT + timedelta(hours=1, minutes=5))
            with _failing_saves(), self.assertRaisesRegex(pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"):
                pg.tick(rb, AT + timedelta(hours=1, minutes=5))
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(rb, AT + timedelta(hours=1, minutes=35))
            sa = pg.strict_load((ra / "state.json").read_bytes())
            sb = pg.strict_load((rb / "state.json").read_bytes())
            self.assertEqual(sb.pop("recovered_hours"), [1])
            self.assertEqual(sa, sb)
            for r in (ra, rb):
                pg.tick(r, AT + timedelta(hours=2, minutes=5))
            self.assertEqual(
                (ra / "hours" / "hour-02.json").read_bytes(),
                (rb / "hours" / "hour-02.json").read_bytes(),
            )

    def test_failed_adoption_commit_is_a_stable_hold(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with _failing_saves(), self.assertRaises(pg.Hold):
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            committed = (root / "state.json").read_bytes()
            with _failing_saves(), self.assertRaisesRegex(pg.Hold, "ADOPTED_HOUR_NOT_COMMITTED"):
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertEqual((root / "state.json").read_bytes(), committed)
            self.assertFalse((root / "state.json.temporary").exists())
            self.assertTrue(pg.status(root, AT + timedelta(hours=1, minutes=36))["uncommitted_hour_pending"])
            self.assertEqual(pg.tick(root, AT + timedelta(hours=2, minutes=5))["uncommitted_hour"], "ADOPTED")

    def test_broken_committed_prefix_is_not_rolled_forward(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with _failing_saves(), self.assertRaises(pg.Hold):
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            committed = (root / "state.json").read_bytes()
            h0 = root / "hours" / "hour-00.json"
            h0.write_bytes(h0.read_bytes().replace(b"FOUNDATION", b"UNTRUSTED!"))
            with self.assertRaisesRegex(
                pg.Hold, "TRUSTED_SESSION_HEAD_MISMATCH|LEDGER_PARENT_OR_HOUR_MISMATCH"
            ):
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertEqual((root / "state.json").read_bytes(), committed)
            self.assertTrue((root / "hours" / "hour-01.json").exists())
            self.assertFalse((root / "quarantine").exists())

    def test_two_extra_hour_files_hold_without_moving_anything(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with _failing_saves(), self.assertRaises(pg.Hold):
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            (root / "hours" / "hour-02.json").write_bytes(b"{}\n")
            with self.assertRaisesRegex(pg.Hold, "HOUR_FILE_COUNT_MISMATCH"):
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertFalse((root / "quarantine").exists())

    def test_two_recoveries_are_both_listed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            for h in (1, 3):
                if h == 3:
                    pg.tick(root, AT + timedelta(hours=2, minutes=5))
                with _failing_saves(), self.assertRaises(pg.Hold):
                    pg.tick(root, AT + timedelta(hours=h, minutes=5))
                with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                    pg.tick(root, AT + timedelta(hours=h, minutes=35))
            st = pg.status(root, AT + timedelta(hours=3, minutes=40))
            self.assertEqual(st["recovered_hours"], [1, 3])

    def test_two_different_leftover_temps_are_both_kept(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            (root / "state.json.temporary").write_bytes(b"first killed save")
            pg.tick(root, AT + timedelta(minutes=5))
            (root / "state.json.temporary").write_bytes(b"second killed save")
            pg.tick(root, AT + timedelta(hours=1, minutes=5))
            kept = sorted(x.read_bytes() for x in (root / "quarantine").glob("state.json.temporary.*"))
            self.assertEqual(kept, [b"first killed save", b"second killed save"])

    def test_nothing_on_disk_changes_after_the_window(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with _failing_saves(), self.assertRaises(pg.Hold):
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            (root / "state.json.temporary").write_bytes(b"left by a killed save")
            before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with self.assertRaisesRegex(pg.Hold, "OUTSIDE_54H_WINDOW"):
                pg.tick(root, AT + timedelta(hours=54, minutes=1))
            after = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(after, before)
            st = pg.status(root, AT + timedelta(hours=54, minutes=2))
            self.assertEqual((st["hours_recorded"], st["uncommitted_hour_pending"]), (1, True))

    def test_any_state_save_oserror_maps_to_not_committed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            with mock.patch(
                "proving54.engine.os.replace", side_effect=OSError(28, "No space left on device")
            ), self.assertRaisesRegex(pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"):
                pg.tick(root, AT + timedelta(minutes=5))

    def test_atomic_write_never_deletes_a_temp_it_did_not_create(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.json"
            other = Path(temp) / "state.json.temporary"
            other.write_bytes(b"someone else")
            with self.assertRaisesRegex(pg.Hold, "ATOMIC_WRITE_CONFLICT"):
                pg._atomic_write(path, b"new")
            self.assertEqual(other.read_bytes(), b"someone else")

    def test_atomic_write_fsyncs_before_replace(self):
        seen = []
        real_fsync, real_replace = os.fsync, os.replace
        with tempfile.TemporaryDirectory() as temp, mock.patch(
            "proving54.engine.os.fsync", side_effect=lambda fd: (seen.append("fsync"), real_fsync(fd))
        ), mock.patch(
            "proving54.engine.os.replace",
            side_effect=lambda a, b: (seen.append("replace"), real_replace(a, b)),
        ):
            pg._atomic_write(Path(temp) / "state.json", b"x")
        # POSIX then flushes the directory that holds the rename.
        self.assertEqual(seen, ["fsync", "replace"] + (["fsync"] if os.name != "nt" else []))

    def test_init_retries_a_held_staging_rename(self):
        real = os.replace
        calls = {"n": 0}

        def flaky(a, b):
            calls["n"] += 1
            if calls["n"] <= 2:
                raise PermissionError("a scanner holds a file in staging")
            return real(a, b)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            with mock.patch("proving54.engine.os.replace", side_effect=flaky), mock.patch(
                "proving54.engine.time.sleep"
            ):
                pg.init_run(root, AT)
            self.assertEqual(calls["n"], 3)
            self.assertTrue((root / "state.json").is_file())
            self.assertEqual(
                [x.name for x in Path(temp).iterdir() if x.name.startswith(".szl-proving54-")], []
            )
            self.assertEqual(pg.tick(root, AT + timedelta(minutes=5))["hour"], 0)

    def test_init_that_cannot_rename_leaves_no_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            with mock.patch(
                "proving54.engine.os.replace", side_effect=PermissionError("held")
            ), mock.patch("proving54.engine.time.sleep"), self.assertRaises(PermissionError):
                pg.init_run(root, AT)
            self.assertEqual(list(Path(temp).iterdir()), [])
            pg.init_run(root, AT + timedelta(minutes=1))
            self.assertTrue((root / "state.json").is_file())

    def test_stale_lock_file_does_not_block_but_a_live_lock_does(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            (root / ".single-writer.lock").write_bytes(b"left by a killed worker")
            self.assertEqual(pg.tick(root, AT + timedelta(minutes=5))["hour"], 0)
            with pg._single_writer(root):
                with self.assertRaisesRegex(pg.Hold, "ANOTHER_WORKER_OWNS_THIS_RUN"):
                    pg.tick(root, AT + timedelta(hours=1, minutes=5))
            self.assertEqual(pg.tick(root, AT + timedelta(hours=1, minutes=6))["hour"], 1)


class OperatorRunnerTests(unittest.TestCase):
    RUNNER = Path(__file__).resolve().parents[1] / "proving54" / "operator" / "tick54.ps1"

    def test_runner_is_bounded_and_reads_the_window_from_the_manifest(self):
        raw = self.RUNNER.read_bytes()
        self.assertTrue(all(b < 128 for b in raw), "runner must be ASCII for PowerShell 5.1")
        self.assertNotIn(b"\r", raw)
        text = raw.decode("ascii")
        self.assertEqual(text.count("Invoke-Cli 'init'"), 1)
        self.assertEqual(text.count("Invoke-Cli 'tick'"), 1)
        self.assertIn("Get-Field $manifest 'window'", text)
        self.assertNotRegex(text, r"20\d\d-\d\d-\d\dT\d\d:\d\d")
        lowered = text.lower()
        for forbidden in ("remove-item", "stop-process", "set-itemproperty", "schtasks",
                          "register-scheduledtask", "set-executionpolicy", "invoke-webrequest",
                          "start-process", "restart-computer", "shutil", " del ", "rmdir"):
            self.assertNotIn(forbidden, lowered)

    def test_runner_retries_only_reasons_the_engine_can_emit(self):
        import re

        text = self.RUNNER.read_text(encoding="ascii")
        block = re.search(r"\$Retryable = @\(([^)]*)\)", text).group(1)
        retryable = set(re.findall(r"'([A-Za-z_]+)'", block))
        engine_src = (Path(pg.__file__)).read_text(encoding="utf-8")
        emitted = set(re.findall(r'(?:Hold\(|require\([^;]*?,\s*)"([A-Z0-9_]+)"', engine_src, re.S))
        os_errors = {c.__name__ for c in (PermissionError, OSError, FileExistsError,
                                          BlockingIOError, TimeoutError, InterruptedError)}
        self.assertTrue(retryable)
        self.assertEqual(retryable - emitted - os_errors, set())
        self.assertIn("ADOPTED_HOUR_NOT_COMMITTED", retryable)
        self.assertNotIn("UNCOMMITTED_HOUR_QUARANTINED", text)
        for never_retry in ("NONCANONICAL_HOUR_FILE", "RUN_COPY_SOURCE_DRIFT",
                            "TRUSTED_SESSION_HEAD_MISMATCH", "SKIPPED_OR_DUPLICATE_HOUR"):
            self.assertIn(never_retry, emitted)
            self.assertNotIn(never_retry, retryable)
        self.assertIn("'uncommitted_hour_pending'", text)


def _orphan_hour_one(root: Path, tick_at: timedelta = timedelta(hours=1, minutes=5)) -> bytes:
    """Run hours 0 and 1 with hour 1's state save failing; return the orphan bytes."""
    pg.init_run(root, AT)
    pg.tick(root, AT + timedelta(minutes=5))
    with _failing_saves(), contextlib.suppress(pg.Hold):
        pg.tick(root, AT + tick_at)
    return (root / "hours" / "hour-01.json").read_bytes()


class LockFreshnessTests(unittest.TestCase):
    def test_each_tick_marks_when_a_writer_last_held_the_lock(self):
        # forever-home's prod probe reports any *.lock unchanged for 24 h as
        # abandoned work; a lock that only flock touches would read as stale
        # from hour 24 of a healthy run.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            lock = root / ".single-writer.lock"
            pg.tick(root, AT + timedelta(minutes=5))
            old = time.time() - 2 * 86400
            os.utime(lock, (old, old))
            pg.tick(root, AT + timedelta(hours=1, minutes=5))
            self.assertLess(time.time() - lock.stat().st_mtime, 60)

    def test_a_tick_after_the_window_leaves_the_lock_alone(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            lock = root / ".single-writer.lock"
            old = time.time() - 2 * 86400
            os.utime(lock, (old, old))
            with contextlib.suppress(pg.Hold):
                pg.tick(root, AT + timedelta(hours=60))
            self.assertEqual(lock.stat().st_mtime, old)


class ClockStepTests(unittest.TestCase):
    def test_a_clock_stepped_back_inside_the_slot_keeps_the_run_going(self):
        # Kimi review M1 (2026-12-28) said a backward step would end the run.
        # The orphan now looks future-stamped, so it is kept in quarantine,
        # and the same call records the still-open slot itself.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            orphan = _orphan_hour_one(root, tick_at=timedelta(hours=1, minutes=40))
            out = pg.tick(root, AT + timedelta(hours=1, minutes=10))
            self.assertEqual((out["hour"], out["uncommitted_hour"], out["hours_recorded"]), (1, "QUARANTINED", 2))
            kept = list((root / "quarantine").iterdir())
            self.assertEqual([x.read_bytes() for x in kept], [orphan])
            self.assertEqual(pg.tick(root, AT + timedelta(hours=2, minutes=5))["hours_recorded"], 3)


class AdoptionBoundTests(unittest.TestCase):
    """Roll-forward adopts only a receipt the engine itself would have written."""

    def adopt_attempt(self, root: Path, raw: bytes, when: timedelta):
        (root / "hours" / "hour-01.json").write_bytes(raw)
        return pg.tick(root, AT + when)

    def test_valid_looking_receipt_with_a_forged_episode_is_quarantined(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            real = _orphan_hour_one(root)
            forged = pg.strict_load(real)
            forged["episode"]["verified_toy_count"] += 1
            raw = pg.packed(forged)
            self.assertNotEqual(raw, real)
            out = self.adopt_attempt(root, raw, timedelta(hours=1, minutes=35))
            self.assertEqual((out["hour"], out["uncommitted_hour"]), (1, "QUARANTINED"))
            self.assertEqual(
                [x.read_bytes() for x in (root / "quarantine").glob("hour-01.json.*")], [raw]
            )
            st = pg.status(root, AT + timedelta(hours=1, minutes=36))
            self.assertEqual((st["hours_recorded"], st["recovered_hours"]), (2, []))

    def test_same_content_in_another_byte_layout_is_quarantined(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            real = _orphan_hour_one(root)
            raw = json.dumps(pg.strict_load(real), indent=2).encode()
            out = self.adopt_attempt(root, raw, timedelta(hours=1, minutes=35))
            self.assertEqual(out["uncommitted_hour"], "QUARANTINED")

    def test_receipt_stamped_in_the_future_is_quarantined(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            real = _orphan_hour_one(root, timedelta(hours=1, minutes=50))
            # The clock now reads earlier than the receipt claims.
            out = self.adopt_attempt(root, real, timedelta(hours=1, minutes=20))
            self.assertEqual(out["uncommitted_hour"], "QUARANTINED")

    def test_hour_zero_receipt_from_before_the_bootstrap_is_quarantined(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT + timedelta(minutes=30))
            with _failing_saves(), self.assertRaisesRegex(pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"):
                pg.tick(root, AT + timedelta(minutes=40))
            path = root / "hours" / "hour-00.json"
            early = pg.strict_load(path.read_bytes())
            early["at_utc"] = (AT + timedelta(minutes=10)).isoformat()
            path.write_bytes(pg.packed(early))
            out = pg.tick(root, AT + timedelta(minutes=50))
            self.assertEqual((out["hour"], out["uncommitted_hour"]), (0, "QUARANTINED"))

    def test_an_engine_written_receipt_is_still_adopted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            real = _orphan_hour_one(root)
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR") as held:
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertEqual(held.exception.adopted_hour, 1)
            self.assertEqual((root / "hours" / "hour-01.json").read_bytes(), real)
            st = pg.status(root, AT + timedelta(hours=1, minutes=36))
            self.assertEqual((st["hours_recorded"], st["recovered_hours"]), (2, [1]))

    def test_receipt_stamped_exactly_now_is_adopted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            _orphan_hour_one(root, timedelta(hours=1, minutes=5))
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR") as held:
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            self.assertEqual(held.exception.adopted_hour, 1)

    def test_hour_zero_receipt_stamped_exactly_at_the_bootstrap_is_adopted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT + timedelta(minutes=30))
            with _failing_saves(), self.assertRaisesRegex(pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"):
                pg.tick(root, AT + timedelta(minutes=30))
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR") as held:
                pg.tick(root, AT + timedelta(minutes=31))
            self.assertEqual(held.exception.adopted_hour, 0)

    def test_a_hold_without_an_adoption_carries_no_adopted_hour(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR") as held:
                pg.tick(root, AT + timedelta(minutes=20))
            self.assertFalse(hasattr(held.exception, "adopted_hour"))

    def test_cli_reports_an_adoption_that_ended_in_a_hold(self):
        from proving54 import cli

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            _orphan_hour_one(root)
            seen = AT + timedelta(hours=1, minutes=35)

            class Clock(datetime):
                @classmethod
                def now(cls, tz=None):
                    return seen

            out = io.StringIO()
            with mock.patch.object(cli, "datetime", Clock), contextlib.redirect_stdout(out):
                rc = cli.main(["tick", "--run", str(root)])
            self.assertEqual(rc, 2)
            self.assertEqual(
                json.loads(out.getvalue()),
                {
                    "result": "HOLD",
                    "reason": "SKIPPED_OR_DUPLICATE_HOUR",
                    "adopted_uncommitted_hour": 1,
                },
            )

    def test_a_plain_hold_keeps_its_exact_cli_shape(self):
        from proving54 import cli

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            seen = AT + timedelta(hours=54, minutes=1)

            class Clock(datetime):
                @classmethod
                def now(cls, tz=None):
                    return seen

            out = io.StringIO()
            with mock.patch.object(cli, "datetime", Clock), contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(["tick", "--run", str(root)]), 2)
            self.assertEqual(
                json.loads(out.getvalue()),
                {"result": "HOLD", "reason": "OUTSIDE_54H_WINDOW"},
            )


class AdoptionDurabilityTests(unittest.TestCase):
    def test_adopted_receipt_is_flushed_before_state_names_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            _orphan_hour_one(root)
            orphan = root / "hours" / "hour-01.json"
            seen = []
            real_fsync, real_atomic = os.fsync, pg._atomic_write

            def spy_fsync(fd):
                seen.append(("fsync", os.fstat(fd).st_ino == orphan.stat().st_ino))
                return real_fsync(fd)

            def spy_atomic(path, data):
                seen.append(("state", path.name))
                return real_atomic(path, data)

            with mock.patch("proving54.engine.os.fsync", side_effect=spy_fsync), mock.patch.object(
                pg, "_atomic_write", side_effect=spy_atomic
            ), self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertEqual(seen[0], ("fsync", True))
            self.assertIn(("state", "state.json"), seen)
            self.assertLess(seen.index(("fsync", True)), seen.index(("state", "state.json")))

    def test_unflushable_receipt_is_not_named_by_state_and_is_kept(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            real = _orphan_hour_one(root)
            committed = (root / "state.json").read_bytes()
            with mock.patch.object(pg, "_flush_file", side_effect=OSError(5, "I/O error")):
                with self.assertRaisesRegex(pg.Hold, "ADOPTED_HOUR_NOT_COMMITTED"):
                    pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertEqual((root / "state.json").read_bytes(), committed)
            self.assertEqual((root / "hours" / "hour-01.json").read_bytes(), real)
            self.assertFalse((root / "quarantine").exists())
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=1, minutes=40))
            self.assertEqual(pg.status(root, AT + timedelta(hours=1, minutes=41))["recovered_hours"], [1])

    def test_flush_retries_a_reader_that_refuses_write_access(self):
        calls = {"n": 0}

        def flaky(path):
            calls["n"] += 1
            if calls["n"] <= 2:
                raise PermissionError("a status reader holds the file")

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "hour-01.json"
            target.write_bytes(b"x")
            with mock.patch.object(pg, "_fsync_path", side_effect=flaky), mock.patch(
                "proving54.engine.time.sleep"
            ) as slept:
                pg._flush_file(target)
            self.assertEqual((calls["n"], slept.call_count), (3, 2))
            with mock.patch.object(
                pg, "_fsync_path", side_effect=PermissionError("held")
            ), mock.patch("proving54.engine.time.sleep"), self.assertRaises(PermissionError):
                pg._flush_file(target)

    def test_flush_really_syncs_a_real_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "hour-01.json"
            target.write_bytes(b"x")
            with mock.patch(
                "proving54.engine.os.fsync", side_effect=os.fsync
            ) as spy:
                pg._flush_file(target)
            self.assertEqual(spy.call_count, 1)


def _record_flushes_and_renames():
    """Patch fsync and replace to log (kind, path) events; POSIX /proc names each fd."""
    events = []
    real_fsync, real_replace = os.fsync, os.replace

    def fsync(fd):
        events.append(("fsync", os.readlink(f"/proc/self/fd/{fd}")))
        return real_fsync(fd)

    def replace(a, b):
        events.append(("replace", str(a), str(b)))
        return real_replace(a, b)

    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch("proving54.engine.os.fsync", side_effect=fsync))
    stack.enter_context(mock.patch("proving54.engine.os.replace", side_effect=replace))
    return events, stack


class DirectoryDurabilityTests(unittest.TestCase):
    """POSIX makes a create or a rename durable only once its directory is
    flushed. NTFS journals both, and Windows cannot fsync a directory."""

    @unittest.skipUnless(os.path.exists("/proc/self/fd"), "needs /proc to name each flushed fd")
    def test_init_flushes_staged_files_and_both_directories_around_the_rename(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "new"
            events, recording = _record_flushes_and_renames()
            with recording:
                pg.init_run(root, AT)
            renames = [i for i, e in enumerate(events) if e[0] == "replace"]
            self.assertEqual(len(renames), 1)
            staging = Path(events[renames[0]][1])
            self.assertEqual(Path(events[renames[0]][2]), root)
            before = [Path(e[1]) for e in events[: renames[0]]]
            after = [Path(e[1]) for e in events[renames[0] + 1 :]]
            for name in ("source_registry.json", "bootstrap.json", "state.json"):
                self.assertIn(staging / name, before)
            self.assertEqual(before[-1], staging)
            self.assertEqual(after, [root.parent])

    @unittest.skipUnless(os.path.exists("/proc/self/fd"), "needs /proc to name each flushed fd")
    def test_tick_flushes_each_directory_after_its_create_or_rename(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "new"
            pg.init_run(root, AT)
            events, recording = _record_flushes_and_renames()
            with recording:
                pg.tick(root, AT + timedelta(minutes=5))
            temp_state = str(root / "state.json.temporary")
            self.assertEqual(
                events,
                [
                    ("fsync", str(root / "hours" / "hour-00.json")),
                    ("fsync", str(root / "hours")),
                    ("fsync", temp_state),
                    ("replace", temp_state, str(root / "state.json")),
                    ("fsync", str(root)),
                ],
            )

    @unittest.skipUnless(os.path.exists("/proc/self/fd"), "needs /proc to name each flushed fd")
    def test_adoption_flushes_the_run_directory_after_its_state_commit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "new"
            _orphan_hour_one(root)
            events, recording = _record_flushes_and_renames()
            with recording, self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            commit = events.index(
                ("replace", str(root / "state.json.temporary"), str(root / "state.json"))
            )
            self.assertEqual(events[commit + 1], ("fsync", str(root)))

    def test_an_unflushable_receipt_directory_holds_as_not_committed_then_is_adopted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            committed = (root / "state.json").read_bytes()
            real = pg._fsync_dir

            def failing(path):
                if Path(path).name == "hours":
                    raise OSError(5, "Input/output error")
                return real(path)

            with mock.patch.object(pg, "_fsync_dir", side_effect=failing), self.assertRaisesRegex(
                pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"
            ):
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            self.assertEqual((root / "state.json").read_bytes(), committed)
            self.assertTrue((root / "hours" / "hour-01.json").is_file())
            out = pg.tick(root, AT + timedelta(hours=2, minutes=5))
            self.assertEqual((out["hour"], out["uncommitted_hour"]), (2, "ADOPTED"))

    def test_a_directory_flush_is_skipped_on_windows(self):
        # MODELED: os.name is patched; Windows CI runs the real branch below.
        with tempfile.TemporaryDirectory() as temp, mock.patch(
            "proving54.engine.os.name", "nt"
        ), mock.patch("proving54.engine.os.open") as opened:
            pg._fsync_dir(Path(temp))
        opened.assert_not_called()

    def test_a_directory_flush_really_runs_here(self):
        with tempfile.TemporaryDirectory() as temp:
            pg._fsync_dir(Path(temp))

    @unittest.skipIf(os.name == "nt", "Windows never flushes a directory")
    def test_a_filesystem_that_cannot_flush_directories_still_runs(self):
        # PostgreSQL's fsync_fname_ext ignores EBADF and EINVAL on a directory
        # (CIFS, some FUSE mounts, WSL drvfs); the run must not hold for it.
        import errno
        import stat

        for code in (errno.EINVAL, errno.EBADF):
            with self.subTest(errno=code), tempfile.TemporaryDirectory() as temp:
                real = os.fsync

                def fsync(fd, code=code):
                    if stat.S_ISDIR(os.fstat(fd).st_mode):
                        raise OSError(code, os.strerror(code))
                    return real(fd)

                root = Path(temp).resolve() / "new"
                with mock.patch("proving54.engine.os.fsync", fsync):
                    pg.init_run(root, AT)
                    out = pg.tick(root, AT + timedelta(minutes=5))
                self.assertEqual((out["hours_recorded"], out["uncommitted_hour"]), (1, "NONE"))

    @unittest.skipIf(os.name == "nt", "Windows never flushes a directory")
    def test_a_real_directory_flush_error_still_holds(self):
        import errno

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "new"
            pg.init_run(root, AT)
            real = os.fsync

            def fsync(fd):
                if Path(os.readlink(f"/proc/self/fd/{fd}")) == root / "hours":
                    raise OSError(errno.EIO, "I/O error")
                return real(fd)

            if not os.path.exists("/proc/self/fd"):
                self.skipTest("needs /proc to name each flushed fd")
            with mock.patch("proving54.engine.os.fsync", fsync):
                with self.assertRaises(pg.Hold) as held:
                    pg.tick(root, AT + timedelta(minutes=5))
            self.assertEqual(str(held.exception), "HOUR_WRITTEN_STATE_NOT_COMMITTED")


def _held_once(source_name: str):
    """os.replace refuses the first move of `source_name`, as a scanner would."""
    real = os.replace
    refused = []

    def replace(a, b):
        if Path(a).name == source_name and not refused:
            refused.append(str(a))
            raise PermissionError("held by another process")
        return real(a, b)

    return refused, replace


class QuarantineTests(unittest.TestCase):
    """A quarantine move is the only way a same-slot retry can go on, so a
    transient hold must not cost the hour, and the moved evidence must survive
    a power loss as well as any receipt does."""

    def test_a_held_orphan_is_moved_on_retry_and_the_slot_still_records(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            (root / "hours" / "hour-01.json").write_bytes(b"{torn")
            refused, replace = _held_once("hour-01.json")
            with mock.patch("proving54.engine.os.replace", side_effect=replace), mock.patch(
                "proving54.engine.time.sleep"
            ):
                out = pg.tick(root, AT + timedelta(hours=1, minutes=5))
            self.assertEqual(len(refused), 1)
            self.assertEqual((out["hour"], out["uncommitted_hour"]), (1, "QUARANTINED"))
            kept = list((root / "quarantine").glob("hour-01.json.*"))
            self.assertEqual([x.read_bytes() for x in kept], [b"{torn"])

    def test_a_held_leftover_state_temp_is_moved_on_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            (root / "state.json.temporary").write_bytes(b"left by a killed save")
            refused, replace = _held_once("state.json.temporary")
            with mock.patch("proving54.engine.os.replace", side_effect=replace), mock.patch(
                "proving54.engine.time.sleep"
            ):
                self.assertEqual(pg.tick(root, AT + timedelta(minutes=10))["hour"], 0)
            self.assertEqual(len(refused), 1)
            self.assertEqual(len(list((root / "quarantine").glob("state.json.temporary.*"))), 1)

    def test_a_quarantine_that_never_frees_holds_and_keeps_the_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            (root / "hours" / "hour-01.json").write_bytes(b"{torn")
            with _failing_saves(), self.assertRaises(PermissionError):
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            self.assertEqual((root / "hours" / "hour-01.json").read_bytes(), b"{torn")
            self.assertEqual(pg.status(root, AT + timedelta(hours=1, minutes=6))["hours_recorded"], 1)

    @unittest.skipUnless(os.path.exists("/proc/self/fd"), "needs /proc to name each flushed fd")
    def test_quarantine_flushes_its_folder_and_the_run_directory_after_the_move(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            (root / "hours" / "hour-01.json").write_bytes(b"{torn")
            events, recording = _record_flushes_and_renames()
            with recording:
                pg.tick(root, AT + timedelta(hours=1, minutes=5))
            moved = [i for i, e in enumerate(events) if e[0] == "replace" and "quarantine" in e[2]]
            self.assertEqual(len(moved), 1)
            self.assertEqual(
                events[moved[0] + 1 : moved[0] + 3],
                [("fsync", str(root / "quarantine")), ("fsync", str(root))],
            )


def _clock_at(moment: datetime):
    return lambda: moment


class SlotChangeTests(unittest.TestCase):
    """The receipt is stamped with the call's start time, so a call that stalls
    (a held file, a slow disk) must not file it once that hour is over."""

    def test_a_tick_whose_slot_ends_before_the_write_holds_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            committed = (root / "state.json").read_bytes()
            with self.assertRaisesRegex(pg.Hold, "SLOT_CHANGED_BEFORE_WRITE"):
                pg.tick(
                    root,
                    AT + timedelta(hours=2) - timedelta(milliseconds=1),
                    clock=_clock_at(AT + timedelta(hours=2, milliseconds=1)),
                )
            self.assertFalse((root / "hours" / "hour-01.json").exists())
            self.assertEqual((root / "state.json").read_bytes(), committed)

    def test_a_clock_that_went_back_a_slot_holds_too(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            with self.assertRaisesRegex(pg.Hold, "SLOT_CHANGED_BEFORE_WRITE"):
                pg.tick(
                    root,
                    AT + timedelta(hours=1, minutes=5),
                    clock=_clock_at(AT + timedelta(minutes=59)),
                )
            self.assertFalse((root / "hours" / "hour-01.json").exists())

    def test_a_clock_still_inside_the_slot_records_with_the_start_time(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            start = AT + timedelta(minutes=5)
            out = pg.tick(root, start, clock=_clock_at(start + timedelta(minutes=50)))
            self.assertEqual(out["hour"], 0)
            receipt = pg.strict_load((root / "hours" / "hour-00.json").read_bytes())
            self.assertEqual(receipt["at_utc"], start.isoformat())

    def test_a_slot_change_after_an_adoption_keeps_and_reports_the_adopted_hour(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            _orphan_hour_one(root)
            with self.assertRaisesRegex(pg.Hold, "SLOT_CHANGED_BEFORE_WRITE") as held:
                pg.tick(
                    root,
                    AT + timedelta(hours=3) - timedelta(milliseconds=1),
                    clock=_clock_at(AT + timedelta(hours=3, milliseconds=1)),
                )
            self.assertEqual(held.exception.adopted_hour, 1)
            st = pg.status(root, AT + timedelta(hours=3, minutes=1))
            self.assertEqual((st["hours_recorded"], st["recovered_hours"]), (2, [1]))
            self.assertFalse((root / "hours" / "hour-02.json").exists())

    def test_cli_tick_rechecks_the_live_clock(self):
        from proving54 import cli

        seen = {}

        def fake_tick(root, now, *, clock=None):
            seen["now"], seen["later"] = now, clock()
            return {"state": "FAKE"}

        out = io.StringIO()
        with mock.patch.object(cli.engine, "tick", fake_tick), contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["tick", "--run", "unused"]), 0)
        self.assertIsNotNone(seen["later"].tzinfo)
        self.assertLessEqual(seen["now"], seen["later"])
        self.assertLess(seen["later"] - seen["now"], timedelta(seconds=60))


class FinalHourTests(unittest.TestCase):
    """Hour 53 has no later slot, so only a retry inside the hour can adopt it."""

    def orphan_final_hour(self, root: Path):
        pg.init_run(root, AT)
        with mock.patch("proving54.engine.time.sleep"):
            for h in range(53):
                pg.tick(root, AT + timedelta(hours=h, minutes=5))
            with _failing_saves(), self.assertRaisesRegex(pg.Hold, "HOUR_WRITTEN_STATE_NOT_COMMITTED"):
                pg.tick(root, AT + timedelta(hours=53, minutes=5))

    def test_retry_inside_hour_53_adopts_it_and_completes_the_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            self.orphan_final_hour(root)
            self.assertTrue(pg.status(root, AT + timedelta(hours=53, minutes=6))["uncommitted_hour_pending"])
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR") as held:
                pg.tick(root, AT + timedelta(hours=53, minutes=35))
            self.assertEqual(held.exception.adopted_hour, 53)
            st = pg.status(root, AT + timedelta(hours=53, minutes=36))
            self.assertEqual((st["hours_recorded"], st["recovered_hours"]), (54, [53]))
            self.assertFalse(st["uncommitted_hour_pending"])
            with self.assertRaisesRegex(pg.Hold, "OUTSIDE_54H_WINDOW"):
                pg.tick(root, AT + timedelta(hours=54, minutes=1))

    def test_after_the_window_hour_53_stays_uncommitted_and_nothing_moves(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            self.orphan_final_hour(root)
            before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with self.assertRaisesRegex(pg.Hold, "OUTSIDE_54H_WINDOW"):
                pg.tick(root, AT + timedelta(hours=54, minutes=1))
            after = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(after, before)
            st = pg.status(root, AT + timedelta(hours=54, minutes=2))
            self.assertEqual((st["hours_recorded"], st["uncommitted_hour_pending"]), (53, True))

    def test_a_torn_hour_53_receipt_is_quarantined_and_the_retry_records_the_hour(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            self.orphan_final_hour(root)
            (root / "hours" / "hour-53.json").write_bytes(b'{"hour": 53, "torn')
            out = pg.tick(root, AT + timedelta(hours=53, minutes=35))
            self.assertEqual((out["hour"], out["uncommitted_hour"], out["hours_recorded"]), (53, "QUARANTINED", 54))


class FakeMsvcrt:
    """Records the calls the engine makes, and fails a lock held elsewhere."""

    LK_NBLCK, LK_UNLCK = 2, 0

    def __init__(self, held=False):
        self.calls, self.held = [], held

    def locking(self, fd, mode, nbytes):
        self.calls.append((mode, nbytes, os.lseek(fd, 0, os.SEEK_CUR)))
        if mode == self.LK_NBLCK and self.held:
            raise OSError(36, "Resource deadlock avoided")


class WriterLockTests(unittest.TestCase):
    def test_two_writers_on_one_run_exclude_each_other(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            with pg._single_writer(root):
                with self.assertRaisesRegex(pg.Hold, "ANOTHER_WORKER_OWNS_THIS_RUN"):
                    with pg._single_writer(root):
                        self.fail("a second writer got in")
                self.assertFalse((root / "hours" / "hour-00.json").exists())
            with pg._single_writer(root):
                pass

    def test_a_failing_tick_releases_the_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            with self.assertRaisesRegex(pg.Hold, "OUTSIDE_54H_WINDOW"):
                pg.tick(root, AT + timedelta(hours=60))
            self.assertEqual(pg.tick(root, AT + timedelta(minutes=5))["hour"], 0)

    def test_windows_branch_follows_the_msvcrt_protocol(self):
        # MODELED: a stand-in for msvcrt on any OS; the real call is exercised
        # by the proving54-windows CI job and the operator laptop.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            root.mkdir()
            fake = FakeMsvcrt()
            with mock.patch.object(pg, "msvcrt", fake, create=True), mock.patch(
                "proving54.engine.os.name", "nt"
            ):
                with pg._single_writer(root):
                    self.assertEqual(fake.calls, [(FakeMsvcrt.LK_NBLCK, 1, 0)])
                self.assertEqual(
                    fake.calls, [(FakeMsvcrt.LK_NBLCK, 1, 0), (FakeMsvcrt.LK_UNLCK, 1, 0)]
                )
                busy = FakeMsvcrt(held=True)
            with mock.patch.object(pg, "msvcrt", busy, create=True), mock.patch(
                "proving54.engine.os.name", "nt"
            ):
                with self.assertRaisesRegex(pg.Hold, "ANOTHER_WORKER_OWNS_THIS_RUN"):
                    with pg._single_writer(root):
                        self.fail("entered a lock held elsewhere")
                self.assertEqual(busy.calls, [(FakeMsvcrt.LK_NBLCK, 1, 0)])


@unittest.skipUnless(hasattr(os, "fork") and os.name == "posix", "needs fork and SIGKILL semantics")
class KilledWriterTests(unittest.TestCase):
    """A real child process dies at a chosen point in a tick; the next call recovers."""

    def kill_tick_at(self, root: Path, when: timedelta, point: str) -> None:
        pid = os.fork()
        if pid == 0:  # child
            code = 1
            try:
                real_fsync = os.fsync

                def dying_fsync(fd):
                    if point == "torn_receipt" and Path(os.readlink(f"/proc/self/fd/{fd}") if os.path.exists("/proc/self/fd") else "").name.startswith("hour-"):
                        os.ftruncate(fd, os.fstat(fd).st_size // 2)
                        os._exit(9)
                    return real_fsync(fd)

                def dying_atomic(path, data):
                    os._exit(9)

                if point == "before_state_commit":
                    pg._atomic_write = dying_atomic
                else:
                    os.fsync = dying_fsync
                pg.tick(root, AT + when)
                code = 0
            finally:
                os._exit(code)
        _, status = os.waitpid(pid, 0)
        self.assertEqual(os.WEXITSTATUS(status), 9)

    def test_kill_after_the_receipt_before_the_state_commit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            self.kill_tick_at(root, timedelta(hours=1, minutes=5), "before_state_commit")
            st = pg.status(root, AT + timedelta(hours=1, minutes=6))
            self.assertEqual((st["hours_recorded"], st["uncommitted_hour_pending"]), (1, True))
            # The dead worker's lock is gone with it.
            with self.assertRaisesRegex(pg.Hold, "SKIPPED_OR_DUPLICATE_HOUR"):
                pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertEqual(pg.status(root, AT + timedelta(hours=1, minutes=36))["recovered_hours"], [1])
            self.assertEqual(pg.tick(root, AT + timedelta(hours=2, minutes=5))["hour"], 2)

    def test_kill_after_the_receipt_recovers_in_the_next_slot_too(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            self.kill_tick_at(root, timedelta(hours=1, minutes=5), "before_state_commit")
            out = pg.tick(root, AT + timedelta(hours=2, minutes=5))
            self.assertEqual((out["hour"], out["uncommitted_hour"]), (2, "ADOPTED"))

    @unittest.skipUnless(os.path.exists("/proc/self/fd"), "needs /proc to name the receipt fd")
    def test_kill_mid_receipt_is_quarantined_and_a_same_hour_retry_records_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            pg.init_run(root, AT)
            pg.tick(root, AT + timedelta(minutes=5))
            self.kill_tick_at(root, timedelta(hours=1, minutes=5), "torn_receipt")
            torn = (root / "hours" / "hour-01.json").read_bytes()
            with self.assertRaises(ValueError):
                json.loads(torn)
            out = pg.tick(root, AT + timedelta(hours=1, minutes=35))
            self.assertEqual((out["hour"], out["uncommitted_hour"]), (1, "QUARANTINED"))
            self.assertEqual(
                [x.read_bytes() for x in (root / "quarantine").glob("hour-01.json.*")], [torn]
            )
            self.assertEqual(pg.status(root, AT + timedelta(hours=1, minutes=36))["hours_recorded"], 2)


if __name__ == "__main__":
    unittest.main()
