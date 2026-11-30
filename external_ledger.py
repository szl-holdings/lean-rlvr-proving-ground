"""Conditional-dependency ledger auditor.

Pattern absorbed from AxiomMath/erh-totally-real (Apache-2.0, commit c578e9b):
external published-theorem dependencies are declared in exactly ONE place,
each next to its exact source (author, title, venue, theorem number), and
the file discloses: 'The repository does not prove the cited theorems.'

Estate-conformant rendering: the axiom gate forbids axiom/constant
declarations in tracked files, so the ledger lives in citation comments of
the form '-- name = source with year' directly above the hypotheses that
carry them. This auditor enforces the pattern: every ledger entry needs a
citable source with a year, bare axiom/constant/opaque declarations are
violations (they are also forbidden by the CI axiom gate), and the
non-provenance disclosure must be present. Block comments are stripped
before parsing so prose about axioms is never mistaken for declarations.
"""
from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field
from typing import Optional

DISCLOSURE = "The repository does not prove the cited theorems."
DECL_RE = re.compile(r"^(?:axiom|constant|opaque)\s+([A-Za-z_][A-Za-z0-9_']*)")
LEDGER_RE = re.compile(r"^--\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$")


@dataclass
class LedgerEntry:
    name: str
    kind: str
    citation: Optional[str] = None


@dataclass
class LedgerAudit:
    ok: bool
    entries: list = field(default_factory=list)
    violations: list = field(default_factory=list)
    receipt: dict = field(default_factory=dict)


def _strip_block_comments(source: str) -> str:
    """Drop /- ... -/ blocks (including /-- docstrings) line-wise."""
    out = []
    depth = 0
    for line in source.splitlines():
        stripped = line.strip()
        if depth == 0 and stripped.startswith("/-"):
            depth = 1
            if "-/" in stripped:
                depth = 0
            continue
        if depth:
            if "-/" in stripped:
                depth = 0
            continue
        out.append(line)
    return "\n".join(out)


def parse_ledger(source: str) -> list:
    """Parse a Lean ledger file into entries.

    Two capture modes:
    1. ledger comments '-- name = source with year' (the hypothesis form);
    2. bare axiom/constant/opaque declarations, captured WITH citation=None
       so the audit fails on them (also forbidden by the CI axiom gate).
    """
    entries = []
    code = _strip_block_comments(source)
    for line in code.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            m = LEDGER_RE.match(stripped)
            if m:
                entries.append(LedgerEntry(name=m.group(1), kind="ledger",
                                            citation=m.group(2).strip()))
                continue
        m = DECL_RE.match(stripped)
        if m:
            entries.append(LedgerEntry(name=m.group(1), kind="external",
                                        citation=None))
    return entries


def audit_ledger(source: str, *, path: str = "external/External.lean") -> LedgerAudit:
    """Audit a ledger file: entries need cited sources with years; disclosure required."""
    entries = parse_ledger(source)
    violations = []
    for e in entries:
        if e.kind == "external":
            violations.append("forbidden declaration " + e.name +
                              " (axiom/constant/opaque; use hypothesis form)")
        elif not e.citation:
            violations.append("entry " + e.name + " lacks a citation")
        elif not re.search(r"\d{4}", e.citation):
            violations.append("entry " + e.name + " citation lacks a year")
    if DISCLOSURE not in source:
        violations.append("ledger file missing the non-provenance disclosure")
    receipt = {
        "ts": time.time(),
        "path": path,
        "verdict": "GREEN" if not violations else "RED",
        "entries_n": len(entries),
        "entries": [e.name for e in entries],
        "violations": violations,
        "ledger_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "source": "erh-totally-real pattern (Apache-2.0), absorbed ouroboros v7 lap 1",
    }
    return LedgerAudit(ok=not violations, entries=entries,
                        violations=violations, receipt=receipt)