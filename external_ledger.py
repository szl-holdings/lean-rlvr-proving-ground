"""Conditional-dependency ledger auditor.

Pattern absorbed from AxiomMath/erh-totally-real (Apache-2.0, commit c578e9b):
external published-theorem dependencies are declared in exactly ONE Lean file,
each next to its exact source (author, title, venue, theorem number). Public
theorems depend on those declared inputs and nothing else, and the file
discloses: 'The repository does not prove the cited theorems.'

This auditor enforces the pattern for the estate: every external axiom/constant
must carry a citation docstring, and the ledger must disclose non-provenance.
Bare (uncited) declarations are captured as violations, not silently skipped.
"""
from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field
from typing import Optional

DISCLOSURE = "The repository does not prove the cited theorems."
DECL_RE = re.compile(r"^(?:axiom|constant|opaque)\s+([A-Za-z_][A-Za-z0-9_']*)")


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


def parse_ledger(source: str) -> list:
    """Parse a Lean ledger file into entries.

    Every axiom/constant/opaque declaration is captured. A declaration counts
    as cited only when a docstring block ends within three lines above it.
    Bare declarations enter with citation=None and fail the audit.
    """
    entries = []
    lines = source.splitlines()
    doc_end = None
    doc_text = None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("/--"):
            j = idx
            while j < len(lines) and "-/" not in lines[j]:
                j += 1
            if j < len(lines):
                raw = " ".join(lines[idx:j + 1])
                raw = raw.replace("/--", " ").replace("-/", " ")
                doc_text = " ".join(raw.split()) or None
                doc_end = j
                continue
        m = DECL_RE.match(stripped)
        if m:
            cited = (doc_text is not None and doc_end is not None
                     and 0 < idx - doc_end <= 3)
            entries.append(LedgerEntry(name=m.group(1), kind="external",
                                        citation=doc_text if cited else None))
    return entries


def audit_ledger(source: str, *, path: str = "external/External.lean") -> LedgerAudit:
    """Audit a ledger file: every entry needs a citation; disclosure must be present."""
    entries = parse_ledger(source)
    violations = []
    for e in entries:
        if not e.citation:
            violations.append("entry " + e.name + " lacks a citation docstring")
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