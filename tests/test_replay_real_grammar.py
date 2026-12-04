#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 Lutar, Stephen P. - SZL Holdings - ORCID 0009-0001-0110-4173
"""Replay gate: real pinned-toolchain grammar fixtures (recorded bytes).

Unlike the synthetic fixtures in test_replay_check.py, every fixture here is
REAL captured output, byte-pinned in provenance.json:

- print_axioms_*.txt: Lean #print axioms output produced by the pinned
  worker toolchain leanprover/lean4:v4.35.0 (native elan install; the
  ubuntu worker image pins the identical version but was not built in this
  capture, see provenance.json).
- lean4checker_v429rc8_out.txt: real lean4checker output at its newest tag,
  built under its own supported pin. It contains NO per-declaration axiom
  lines, so parse_axiom_report must fail closed on it.

These tests validate the replay gate's grammar against real toolchain
output and encode the two material gaps as regression guards. They do NOT
establish integration evidence on the pinned worker image: lean4checker at
the newest tag does not compile under v4.35.0, and its kernel-replay
output is not an axiom-line report. No fixture certifies readiness,
soundness or training authority.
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

FIXTURES = ROOT / "tests" / "fixtures" / "replay_real_grammar"
PROVENANCE = FIXTURES / "provenance.json"

STMT = "theorem cl_em (p : Prop) : p ∨ ¬ p"
ATTEMPT = "Classical.em p"
PROBE = "cl"

CLASSICAL_AXIOMS = ["Classical.choice", "Quot.sound", "propext"]


def _bytes(name):
    path = FIXTURES / name
    if not path.is_file():
        raise FileNotFoundError("real-grammar fixture missing: " + name)
    return path.read_text(encoding="utf-8")


def _observation(**over):
    obs = {
        "probe_id": PROBE,
        "verdict": referee.V.PROOF_ACCEPTED,
        "mode": "lake",
        "axioms": list(CLASSICAL_AXIOMS),
        "flags": [],
        "statement_declaration": "cl_em",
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


def _checker(output, code=0):
    def run(module_name):
        return code, output
    return run

class RealGrammarFixtureTests(unittest.TestCase):
    def test_fixtures_present_and_byte_pinned(self):
        prov = json.loads(PROVENANCE.read_text(encoding="utf-8"))
        for name, meta in prov["fixtures"].items():
            raw = (FIXTURES / name).read_bytes()
            self.assertTrue(raw, name + " is empty")
            self.assertEqual(len(raw), meta["bytes"], name + " size drift")
            self.assertEqual(
                hashlib.sha256(raw).hexdigest(), meta["sha256"],
                name + " sha256 drift: real fixtures must never be edited")

    def test_provenance_discloses_limits(self):
        prov = json.loads(PROVENANCE.read_text(encoding="utf-8"))
        self.assertTrue(prov["capture_environment"]["worker_image_equivalence"]
                        .startswith("NOT_VALIDATED"))
        self.assertTrue(prov["lean4checker"]["build_under_worker_pin_v4350"]
                        .startswith("FAILED"))
        self.assertEqual(prov["training_authority"], "NONE")

    def test_real_print_grammar_parses(self):
        target, env, lines = rc.parse_axiom_report(
            _bytes("print_axioms_v4350.txt"), "cl_em")
        self.assertEqual(target, set(CLASSICAL_AXIOMS))
        self.assertEqual(env, set(CLASSICAL_AXIOMS) | {"sorryAx"})
        self.assertEqual(lines, 3)

    def test_real_clean_print_confirms_replay(self):
        out = _bytes("print_axioms_clean_v4350.txt")
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(out),
                      checker_kind="real-print-v4.35.0")
        self.assertEqual(r["verdict"], rc.REPLAY_CONFIRMED)
        self.assertEqual(r["reasons"], [])
        self.assertEqual(r["target_axioms_replayed"], CLASSICAL_AXIOMS)
        self.assertEqual(r["environment_axioms"], CLASSICAL_AXIOMS)

    def test_two_eq_no_axioms_confirmed(self):
        out = _bytes("print_axioms_clean_v4350.txt")
        r = rc.replay(_observation(statement_declaration="two_eq", axioms=[]),
                      STMT, ATTEMPT, _checker(out),
                      checker_kind="real-print-v4.35.0")
        self.assertEqual(r["verdict"], rc.REPLAY_CONFIRMED)
        self.assertEqual(r["target_axioms_replayed"], [])

    def test_real_hidden_sorry_rejects_replay(self):
        out = _bytes("print_axioms_v4350.txt")
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(out),
                      checker_kind="real-print-v4.35.0")
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertEqual(r["reasons"],
                        ["environment-axioms-outside-trusted-base:sorryAx"])

    def test_real_lean4checker_output_fails_closed(self):
        out = _bytes("lean4checker_v429rc8_out.txt")
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(out),
                      checker_kind="real-lean4checker-v4.29.0-rc8")
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertTrue(r["reasons"][0].startswith(
            "checker-report-unparseable:no axiom lines parsed"),
            r["reasons"])

    def test_tampered_real_bytes_rejected(self):
        out = _bytes("print_axioms_clean_v4350.txt")
        tampered = "\n".join(
            line for line in out.splitlines()
            if not line.startswith("'cl_em'"))
        r = rc.replay(_observation(), STMT, ATTEMPT, _checker(tampered),
                      checker_kind="real-print-v4.35.0")
        self.assertEqual(r["verdict"], rc.REPLAY_REJECTED)
        self.assertTrue(any("unparseable" in reason for reason in r["reasons"]),
                        r["reasons"])


if __name__ == "__main__":
    unittest.main()
