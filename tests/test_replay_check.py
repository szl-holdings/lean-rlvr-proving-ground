#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 Lutar, Stephen P. - SZL Holdings - ORCID 0009-0001-0110-4173
"""Replay gate: fail-closed contract on synthetic checker fixtures.

CI never runs real Lean or lean4checker here. Every fixture is synthetic and
the emitted receipt labels the checker kind; absence of evidence must never
become a pass.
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

STMT = "theorem two_eq : 1 + 1 = 2"
ATTEMPT = "rfl"
PROBE = "two"


def _observation(**over):
    obs = {
        "probe_id": PROBE,
        "verdict": referee.V.PROOF_ACCEPTED,
        "mode": "lake",
        "axioms": [],
        "flags": [],
        "statement_declaration": "two_eq",
        "statement_sha256": hashlib.sha256(STMT.encode("utf-8")).hexdigest(),
        "attempt_sha256": hashlib.sha256(ATTEMPT.encode("utf-8")).hexdigest(),
        "spliced_source_sha256": hashlib.sha256(
            referee.splice(PROBE, STMT, ATTEMPT).encode("utf-8")).hexdigest(),
        "axiom_evidence": "TARGET_BOUND_REPORT",
        "validation_level": referee.VALIDATION_LEVEL,
        "toolchain": rc._toolchain(),
        "training_authority": "NONE",
    }
    obs.update(over)
    return obs


def _checker(output="'two_eq' does not depend on any axioms\n", code=0):
    def run(module_name):
        return code, output
    return run


class ReplayGateTests(unittest.TestCase):
    def test_clean_replay_confirmed(self):
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(),
                      checker_kind="synthetic-fixture")
        self.assertEqual(r["verdict"], rc.REPLAY_CONFIRMED)
        self.assertEqual(r["reasons"], [])
        self.assertEqual(r["target_axioms_replayed"], [])
        self.assertEqual(r["receipt_bound_axioms"], [])
        self.assertEqual(r["independent_checker"], "LEAN4CHECKER_REPLAY")
        self.assertEqual(r["training_authority"], "NONE")
        body = {k: v for k, v in r.items() if k != "replay_sha256"}
        self.assertEqual(r["replay_sha256"], hashlib.sha256(
            json.dumps(body, sort_keys=True, allow_nan=False)
            .encode("utf-8")).hexdigest())

    def test_tampered_statement_rejected(self):
        r = rc.replay(_observation(), STMT + " ", ATTEMPT, _checker())
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"], ["trusted-statement-hash-mismatch"])

    def test_tampered_attempt_rejected(self):
        r = rc.replay(_observation(), STMT, "rfl ", _checker())
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"], ["attempt-hash-mismatch"])

    def test_spliced_source_mismatch_rejected(self):
        obs = _observation(spliced_source_sha256=hashlib.sha256(
            b"not the spliced source").hexdigest())
        r = rc.replay(obs, STMT, ATTEMPT, _checker())
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"], ["spliced-source-hash-mismatch"])

    def test_non_accepted_verdict_rejected(self):
        obs = _observation(verdict=referee.V.SORRY_PRESENT)
        r = rc.replay(obs, STMT, ATTEMPT, _checker())
        self.assertEqual(r["reasons"], ["observation-not-proof-accepted"])

    def test_fast_lane_observation_rejected(self):
        obs = _observation(mode="fast")
        r = rc.replay(obs, STMT, ATTEMPT, _checker())
        self.assertEqual(r["reasons"], ["observation-not-lake-lane"])

    def test_missing_axiom_evidence_rejected(self):
        obs = _observation(axiom_evidence="NOT_OBSERVED")
        r = rc.replay(obs, STMT, ATTEMPT, _checker())
        self.assertEqual(
            r["reasons"], ["observation-lacks-target-bound-axiom-evidence"])

    def test_validation_level_mismatch_rejected(self):
        obs = _observation(validation_level="SOMETHING_ELSE")
        r = rc.replay(obs, STMT, ATTEMPT, _checker())
        self.assertEqual(r["reasons"], ["observation-validation-level-mismatch"])

    def test_toolchain_drift_rejected(self):
        obs = _observation(toolchain="leanprover/lean4:v0.0.0")
        r = rc.replay(obs, STMT, ATTEMPT, _checker())
        self.assertEqual(r["reasons"], ["toolchain-drift"])

    def test_checker_nonzero_exit_rejected(self):
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(code=1))
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"], ["checker-exit-nonzero"])
        self.assertEqual(r["checker"]["returncode"], 1)

    def test_malformed_output_rejected(self):
        r = rc.replay(_observation(), STMT, ATTEMPT,
                      _checker(output="hello world\n"))
        self.assertTrue(r["reasons"][0].startswith("checker-report-unparseable:"))

    def test_empty_output_rejected(self):
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(output=""))
        self.assertTrue(r["reasons"][0].startswith("checker-report-unparseable:"))

    def test_missing_target_line_rejected(self):
        r = rc.replay(_observation(), STMT, ATTEMPT,
                      _checker(output="'other' does not depend on any axioms\n"))
        self.assertTrue(r["reasons"][0].startswith("checker-report-unparseable:"))

    def test_environment_sorry_ax_rejected(self):
        out = ("'two_eq' does not depend on any axioms\n"
               "'sneaky' depends on axioms: [sorryAx]\n")
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(output=out))
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(
            r["reasons"],
            ["environment-axioms-outside-trusted-base:sorryAx"])

    def test_axioms_diverge_from_receipt_rejected(self):
        obs = _observation(axioms=["propext"])
        r = rc.replay(obs, STMT, ATTEMPT, _checker())
        self.assertEqual(r["reasons"], ["axioms-diverge-from-receipt"])

    def test_target_with_allowed_axiom_confirmed(self):
        out = "'two_eq' depends on axioms: [propext]\n"
        obs = _observation(axioms=["propext"])
        r = rc.replay(obs, STMT, ATTEMPT, _checker(output=out))
        self.assertEqual(r["verdict"], rc.REPLAY_CONFIRMED)
        self.assertEqual(r["target_axioms_replayed"], ["propext"])
        self.assertEqual(r["environment_axioms"], ["propext"])

    def test_contract_violations_raise(self):
        with self.assertRaises(ValueError):
            rc.replay([], STMT, ATTEMPT, _checker())
        with self.assertRaises(ValueError):
            rc.replay(_observation(), STMT, ATTEMPT, "not-callable")
        with self.assertRaises(ValueError):
            rc.replay(_observation(), "", ATTEMPT, _checker())


if __name__ == "__main__":
    unittest.main()
