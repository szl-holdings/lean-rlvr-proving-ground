#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 Lutar, Stephen P. - SZL Holdings - ORCID 0009-0001-0110-4173
"""Replay gate against REAL pinned-toolchain checker grammar (additive).

Every fixture blob loaded by this file comes from
fixtures/replay_real_grammar/v4_35_0_core/: the verbatim capture of real runs
on the pinned toolchain leanprover/lean4:v4.35.0 (built-in leanchecker; the
separate lean4checker repository is deprecated upstream since Lean v4.28.0)
on host betterwithage, 2026-12-04, recorded with command lines and sha256
provenance in evidence.json. These are NOT synthetic fixtures. They validate
the parser grammar against reality; they are still not an end-to-end
worker-image integration run (no bwrap, no Mathlib lane, no live referee
receipt). Absence of evidence must never become a pass.
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import referee  # noqa: E402
import replay_check as rc  # noqa: E402

FIXTURES = ROOT / "fixtures" / "replay_real_grammar" / "v4_35_0_core"
CONFIRMED = (FIXTURES / "lake_build_confirmed.txt").read_text(encoding="utf-8")
CLEAN = (FIXTURES / "lake_build_clean.txt").read_text(encoding="utf-8")
FAILED = (FIXTURES / "lake_build_failed.txt").read_text(encoding="utf-8")
EVIDENCE = json.loads((FIXTURES / "evidence.json").read_text(encoding="utf-8"))

ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
SORRY_ENV = ALLOWED | {"sorryAx"}


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _observation(target, statement, attempt, probe, axioms, **over):
    obs = {
        "probe_id": probe,
        "verdict": referee.V.PROOF_ACCEPTED,
        "mode": "lake",
        "axioms": axioms,
        "flags": [],
        "statement_declaration": target,
        "statement_sha256": _sha(statement),
        "attempt_sha256": _sha(attempt),
        "spliced_source_sha256": _sha(referee.splice(probe, statement, attempt)),
        "axiom_evidence": "TARGET_BOUND_REPORT",
        "validation_level": referee.VALIDATION_LEVEL,
        "toolchain": rc._toolchain(),
        "training_authority": "NONE",
    }
    obs.update(over)
    return obs


def _checker(output, code=0):
    def run(module_name):
        return code, output
    return run


STMT = "theorem no_axiom : 1 + 1 = 2"
ATTEMPT = "rfl"
PROBE = "g347real"


class ProvenanceTests(unittest.TestCase):
    def test_fixtures_pinned_and_toolchain_matches_repo(self):
        self.assertEqual(EVIDENCE["toolchain"], rc._toolchain())
        for name, pin in EVIDENCE["fixture_sha256"].items():
            self.assertEqual(
                _sha((FIXTURES / name).read_text(encoding="utf-8")), pin)
        for run in EVIDENCE["runs"].values():
            self.assertEqual(_sha(run["probe_source"]), run["probe_sha256"])
        self.assertEqual(
            EVIDENCE["runs"]["confirm_channel"]["checker_returncode"], 0)
        self.assertEqual(
            EVIDENCE["runs"]["failed_build"]["build_returncode"], 1)


class RealGrammarParseTests(unittest.TestCase):
    def test_real_no_axiom_line_parses(self):
        target, env, lines = rc.parse_axiom_report(CONFIRMED, "no_axiom")
        self.assertEqual(target, set())
        self.assertEqual(env, ALLOWED)
        self.assertEqual(lines, 4)

    def test_real_single_and_multi_axiom_lines_parse(self):
        target, env, _ = rc.parse_axiom_report(CONFIRMED, "quot_use")
        self.assertEqual(target, {"Quot.sound"})
        self.assertEqual(env, ALLOWED)
        target, env, _ = rc.parse_axiom_report(CONFIRMED, "all_three")
        self.assertEqual(target, ALLOWED)

    def test_real_unicode_name_skipped_disclosed_drift(self):
        # The unicode identifier is outside referee.LEAN_NAME: the parser
        # skips its axiom line, so the target cannot be found. Disclosed in
        # evidence.json; verdict soundness is preserved by the target-bound
        # report, but a fail-closed tightening is proposed as a follow-up.
        with self.assertRaises(ValueError):
            rc.parse_axiom_report(CONFIRMED, "é_probe")

    def test_real_sorry_axiom_line_parses(self):
        target, env, lines = rc.parse_axiom_report(CLEAN, "sorry_use")
        self.assertEqual(target, {"sorryAx"})
        self.assertEqual(env, SORRY_ENV)
        self.assertEqual(lines, 5)

    def test_real_failed_build_reports_sorry_ax(self):
        target, env, _ = rc.parse_axiom_report(FAILED, "choice_use")
        self.assertEqual(target, {"sorryAx"})
        self.assertIn("sorryAx", env)


class RealReplayTests(unittest.TestCase):
    def test_real_confirm_channel_replay_confirmed(self):
        r = rc.replay(_observation("no_axiom", STMT, ATTEMPT, PROBE, []),
                      STMT, ATTEMPT, _checker(CONFIRMED),
                      checker_kind="real-v4.35.0-grammar-fixture")
        self.assertEqual(r["verdict"], rc.REPLAY_CONFIRMED)
        self.assertEqual(r["reasons"], [])
        self.assertEqual(r["target_axioms_replayed"], [])
        self.assertEqual(r["environment_axioms"], sorted(ALLOWED))
        self.assertEqual(r["checker"]["returncode"], 0)

    def test_real_sorry_in_environment_rejected(self):
        r = rc.replay(_observation("no_axiom", STMT, ATTEMPT, PROBE, []),
                      STMT, ATTEMPT, _checker(CLEAN),
                      checker_kind="real-v4.35.0-grammar-fixture")
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"],
                         ["environment-axioms-outside-trusted-base:sorryAx"])

    def test_real_failed_build_rejected_on_sorry_ax(self):
        stmt = "theorem sorry_use : 3 = 3"
        att = "sorry"
        r = rc.replay(
            _observation("sorry_use", stmt, att, "g347realf", ["sorryAx"]),
            stmt, att, _checker(FAILED),
            checker_kind="real-v4.35.0-grammar-fixture")
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"],
                         ["environment-axioms-outside-trusted-base:sorryAx"])

    def test_real_checker_refusal_exit_nonzero_rejected(self):
        refusal = ("uncaught exception: Could not find any oleans for: "
                   "ReplayProbe\n")
        r = rc.replay(_observation("no_axiom", STMT, ATTEMPT, PROBE, []),
                      STMT, ATTEMPT, _checker(refusal, code=1),
                      checker_kind="real-v4.35.0-grammar-fixture")
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"], ["checker-exit-nonzero"])
        self.assertEqual(r["checker"]["returncode"], 1)


if __name__ == "__main__":
    unittest.main()
