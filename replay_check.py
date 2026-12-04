#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 Lutar, Stephen P. - SZL Holdings - ORCID 0009-0001-0110-4173
"""Independent lean4checker environment replay for referee observation receipts.

The assurance boundary names independent checking (for example lean4checker)
as a separate required control that the printed-report referee does not
provide. This module is that control, additive and propose-only:

- It re-derives the spliced source from the trusted statement and attempt the
  controller supplies, and requires the result to hash-match the observation
  receipt's spliced_source_sha256 (source identity, fail-closed).
- It requires a PROOF_ACCEPTED lake-lane observation with target-bound axiom
  evidence; no other observation is replayable.
- It invokes a controller-supplied run_checker callable to replay the built
  module's environment, and parses per-declaration axiom lines in the same
  format Lean prints for #print axioms (the format referee.py parses).
- Confirmation requires the target's replayed axiom set to equal the
  receipt-bound axioms AND the union of all axioms reported anywhere in the
  environment (sorryAx included, which would expose a hidden sorry) to stay
  within the trusted axiom base referee.ALLOWED_AXIOMS.

Boundary: replay re-derives the environment of the exact bound source. It does
not re-admit an attempt, change referee verdicts or rewards, prove statement
correctness or semantic alignment with the intended theorem, validate the
trusted-statement registry, splicing or admission process, or establish
soundness of Lean, lean4checker, the toolchain or the worker. Real Lean and
lean4checker execution requires the pinned worker image and is NOT validated
by CI: unit tests inject synthetic fixtures. Any missing, malformed,
mismatched or failed check is REPLAY_REJECTED, never a pass.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import referee

SCHEMA = "szl-replay/v1"
REPLAY_CONFIRMED = "REPLAY_CONFIRMED"
REPLAY_REJECTED = "REPLAY_REJECTED"
MAX_OBSERVATION_BYTES = 256 * 1024
MAX_CHECKER_OUTPUT_BYTES = 4 * 1024 * 1024

# lean4checker reports each environment declaration's axiom dependencies in
# the same shape Lean prints for #print axioms. Fixtures in tests/ are
# SYNTHETIC: the grammar must be validated against real lean4checker output on
# the pinned worker image before replay receipts count as integration
# evidence (see the README section).
_AXIOM_LINE_RE = re.compile(
    "'(" + referee.LEAN_NAME + r")'\s+depends on axioms:\s*\[([^\]]*)\]")
_NO_AXIOM_LINE_RE = re.compile(
    "'(" + referee.LEAN_NAME + r")'\s+does not depend on any axioms")


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _toolchain():
    return (Path(__file__).resolve().parent / "lean-toolchain").read_text(
        encoding="utf-8").strip()


def parse_axiom_report(text, target):
    """Parse per-declaration axiom lines; fail closed on grammar drift.

    Returns (target_axioms, environment_axioms, declaration_lines). Raises
    ValueError on empty output, oversized output, no parseable axiom line at
    all, or a missing axiom line for the target declaration.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("checker output is empty")
    if len(text.encode("utf-8")) > MAX_CHECKER_OUTPUT_BYTES:
        raise ValueError("checker output exceeds bounded size")
    target_axioms = None
    environment_axioms = set()
    declaration_lines = 0
    for match in _AXIOM_LINE_RE.finditer(text):
        declaration_lines += 1
        name, listed = match.group(1), match.group(2)
        axioms = {a.strip() for a in listed.split(",") if a.strip()}
        environment_axioms |= axioms
        if name == target:
            target_axioms = set(axioms)
    for match in _NO_AXIOM_LINE_RE.finditer(text):
        declaration_lines += 1
        if match.group(1) == target and target_axioms is None:
            target_axioms = set()
    if declaration_lines == 0:
        raise ValueError("no axiom lines parsed (grammar mismatch)")
    if target_axioms is None:
        raise ValueError("target axiom line missing for '" + target + "'")
    return target_axioms, environment_axioms, declaration_lines


def _receipt(observation, verdict, reasons, *, statement, attempt,
             target_axioms, environment_axioms, checker):
    body = {
        "schema": SCHEMA,
        "verdict": verdict,
        "reasons": reasons,
        "probe_id": observation.get("probe_id"),
        "target": observation.get("statement_declaration"),
        "source_binding": {
            "statement_sha256": _sha256(statement),
            "attempt_sha256": _sha256(attempt),
            "spliced_source_sha256": observation.get("spliced_source_sha256"),
        },
        "toolchain": {
            "observation": observation.get("toolchain"),
            "replay": _toolchain(),
            "match": observation.get("toolchain") == _toolchain(),
        },
        "checker": checker,
        "target_axioms_replayed": (None if target_axioms is None
                                   else sorted(target_axioms)),
        "environment_axioms": (None if environment_axioms is None
                               else sorted(environment_axioms)),
        "receipt_bound_axioms": observation.get("axioms"),
        "trusted_axiom_base": sorted(referee.ALLOWED_AXIOMS),
        "independent_checker": "LEAN4CHECKER_REPLAY" if checker else "NOT_RUN",
        "training_authority": "NONE",
    }
    body["replay_sha256"] = hashlib.sha256(
        json.dumps(body, sort_keys=True, allow_nan=False).encode("utf-8")
    ).hexdigest()
    return body


def replay(observation, statement, attempt, run_checker,
           *, checker_kind="unlabeled"):
    """Replay one observation receipt. Fail closed on every missing binding.

    run_checker is a callable(module_name) returning (exit_code, output),
    supplied by the controller. The production adapter runs lean4checker
    against the pinned pre-built workspace on the worker image; CI injects
    synthetic fixtures. Controller contract violations raise ValueError;
    replay findings are REPLAY_REJECTED receipts, never passes.
    """
    if not isinstance(observation, dict):
        raise ValueError("observation receipt must be an object")
    blob = json.dumps(observation, sort_keys=True, allow_nan=False)
    if len(blob.encode("utf-8")) > MAX_OBSERVATION_BYTES:
        raise ValueError("observation receipt exceeds bounded size")
    if not callable(run_checker):
        raise ValueError("a controller-supplied run_checker callable"
                         " is required")
    for value in (statement, attempt):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("trusted statement and attempt are required")

    def reject(reason, target_axioms=None, environment_axioms=None,
               checker=None):
        return _receipt(observation, REPLAY_REJECTED, [reason],
                        statement=statement, attempt=attempt,
                        target_axioms=target_axioms,
                        environment_axioms=environment_axioms,
                        checker=checker)

    # 1. Replayable class: lake-lane PROOF_ACCEPTED with target-bound
    #    evidence.
    if observation.get("verdict") != referee.V.PROOF_ACCEPTED:
        return reject("observation-not-proof-accepted")
    if observation.get("mode") != "lake":
        return reject("observation-not-lake-lane")
    if observation.get("axiom_evidence") != "TARGET_BOUND_REPORT":
        return reject("observation-lacks-target-bound-axiom-evidence")
    if observation.get("validation_level") != referee.VALIDATION_LEVEL:
        return reject("observation-validation-level-mismatch")
    target = observation.get("statement_declaration")
    if not isinstance(target, str) or not target:
        return reject("observation-target-unavailable")
    probe_id = observation.get("probe_id")
    if not isinstance(probe_id, str) or not probe_id.strip():
        return reject("probe-id-unavailable")

    # 2. Source identity: re-derive the splice and hash-match every binding.
    if _sha256(statement) != observation.get("statement_sha256"):
        return reject("trusted-statement-hash-mismatch")
    if _sha256(attempt) != observation.get("attempt_sha256"):
        return reject("attempt-hash-mismatch")
    source = referee.splice(probe_id, statement, attempt)
    if _sha256(source) != observation.get("spliced_source_sha256"):
        return reject("spliced-source-hash-mismatch")

    # 3. Toolchain pin: the observation and this checkout must agree.
    if observation.get("toolchain") != _toolchain():
        return reject("toolchain-drift")

    # 4. Independent environment replay through the injected checker.
    module_name = "probe_" + re.sub(r"[^A-Za-z0-9_]", "_", probe_id)
    exit_code, output = run_checker(module_name)
    if not isinstance(exit_code, int) or not isinstance(output, str):
        return reject("checker-adapter-contract-violation")
    checker = {
        "kind": checker_kind,
        "returncode": exit_code,
        "output_sha256": _sha256(output),
        "module_name": module_name,
    }
    if exit_code != 0:
        return reject("checker-exit-nonzero", checker=checker)
    try:
        parsed = parse_axiom_report(output, target)
        target_axioms, environment_axioms, declaration_lines = parsed
    except ValueError as exc:
        return reject("checker-report-unparseable:" + str(exc),
                      checker=checker)
    checker["declaration_lines"] = declaration_lines
    reasons = []
    if sorted(target_axioms) != sorted(observation.get("axioms") or []):
        reasons.append("axioms-diverge-from-receipt")
    unexpected = environment_axioms - set(referee.ALLOWED_AXIOMS)
    if unexpected:
        reasons.append("environment-axioms-outside-trusted-base:"
                       + ",".join(sorted(unexpected)))
    if reasons:
        return _receipt(observation, REPLAY_REJECTED, reasons,
                        statement=statement, attempt=attempt,
                        target_axioms=target_axioms,
                        environment_axioms=environment_axioms,
                        checker=checker)
    return _receipt(observation, REPLAY_CONFIRMED, [],
                    statement=statement, attempt=attempt,
                    target_axioms=target_axioms,
                    environment_axioms=environment_axioms,
                    checker=checker)
