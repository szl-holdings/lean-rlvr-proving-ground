"""AXLE bridge for szl-rlvr-proving-ground.

Verification backend pattern absorbed from AxiomMath axiom-lean-engine (MIT,
github.com/AxiomMath/axiom-lean-engine, arXiv 2606.26442) and the hosted AXLE
service (axle.axiommath.ai): statement + candidate proof + pinned environment
-> verified boolean with structured messages and a shareable receipt.

Live endpoint contract measured by the 2026-12-04 keyed smoke test:
hosted paths are /api/v1/<tool> (the Nov-30 /v1/<tool> assumption drifted).
Estate doctrine, unchanged: fail-closed. No API key or unreachable service
means UNAVAILABLE, never a fabricated okay. Receipts are append-only and
sha256-chained before any green verdict is claimed.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Optional

DEFAULT_BASE_URL = os.environ.get("AXLE_API_URL", "https://axle.axiommath.ai")
DEFAULT_ENVIRONMENT = os.environ.get("SZL_AXLE_ENV", "lean-4.36.0")

# AxiomMath axiom-lean-engine v1.10.0 (released 2026-12-02, MIT) documents
# these hosted environment names: the default lean-4.36.0 plus Mathlib,
# ClusterAlgebras and Stacks (both added in v1.10.0), CSLib, Physlib and
# PrimeGapsLib. Names are recorded exactly as documented upstream; exact
# service identifiers are confirmed at the first keyed smoke test. Until
# then this constant is documentation only: verification behavior is
# unchanged and stays fail-closed (no key or unreachable service ->
# VerificationUnavailable, never a fabricated okay).
SUPPORTED_ENVIRONMENT_NAMES: tuple = (
    "lean-4.36.0",  # default environment (SZL_AXLE_ENV)
    "Mathlib",
    "ClusterAlgebras",  # added in v1.10.0
    "Stacks",          # added in v1.10.0
    "CSLib",
    "Physlib",
    "PrimeGapsLib",
)



class VerificationUnavailable(RuntimeError):
    """Raised when verification cannot run: no key, unreachable service, bad response."""


@dataclass
class VerifyResult:
    okay: Optional[bool]
    request_id: Optional[str] = None
    share_url: Optional[str] = None
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    raw: dict = field(default_factory=dict)

    @property
    def verdict(self) -> str:
        if self.okay is None:
            return "UNAVAILABLE"
        return "VERIFIED" if self.okay else "REFUTED"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _post(path: str, payload: dict, *, api_key: Optional[str], base_url: str,
          timeout: float) -> dict:
    if not api_key:
        raise VerificationUnavailable("no AXLE_API_KEY; fail-closed, refusing to fake okay")
    url = base_url.rstrip("/") + path
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": "Bearer " + api_key,
        "X-Request-Source": "szl-rlvr-proving-ground/axle_bridge",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError) as exc:
        raise VerificationUnavailable("AXLE unreachable: " + str(exc)) from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise VerificationUnavailable("AXLE returned unparseable payload: " + str(exc)) from exc


def verify_proof(formal_statement: str, content: str,
                 environment: str = DEFAULT_ENVIRONMENT, *,
                 api_key: Optional[str] = None,
                 base_url: str = DEFAULT_BASE_URL,
                 timeout: float = 120.0) -> VerifyResult:
    """Verify a candidate Lean proof against its formal statement in a pinned environment."""
    payload = {"formal_statement": formal_statement, "content": content,
               "environment": environment}
    data = _post("/api/v1/verify_proof", payload, api_key=api_key, base_url=base_url,
                 timeout=timeout)
    return _parse(data)


def check(content: str, environment: str = DEFAULT_ENVIRONMENT, *,
          api_key: Optional[str] = None, base_url: str = DEFAULT_BASE_URL,
          timeout: float = 120.0) -> VerifyResult:
    """Check Lean code for errors (sorry/axiom findings arrive as warnings)."""
    payload = {"content": content, "environment": environment}
    data = _post("/api/v1/check", payload, api_key=api_key, base_url=base_url,
                 timeout=timeout)
    return _parse(data)


def _parse(data: dict) -> VerifyResult:
    if data.get("user_error"):
        # Live-service contract (measured 2026-12-04 keyed smoke test): a
        # user_error response carries no okay boolean; fail closed, never
        # guess a verdict.
        raise VerificationUnavailable(
            "AXLE user_error (bad request or uncompilable input): "
            + str(data["user_error"])[:300])
    okay = data.get("okay")
    if not isinstance(okay, bool):
        raise VerificationUnavailable("AXLE response missing boolean okay; fail-closed")
    tool_msgs = data.get("tool_messages") or {}
    lean_msgs = data.get("lean_messages") or {}
    errors = list(tool_msgs.get("errors") or []) + list(lean_msgs.get("errors") or [])
    warnings = list(tool_msgs.get("warnings") or []) + list(lean_msgs.get("warnings") or [])
    return VerifyResult(okay=okay, request_id=data.get("request_id"),
                        share_url=data.get("share_url"), errors=errors,
                        warnings=warnings, raw=data)


def receipt(result: VerifyResult, *, formal_statement: str, content: str,
            environment: str = DEFAULT_ENVIRONMENT, model: Optional[str] = None) -> dict:
    """Emit an append-only verification receipt (estate witness format aligned)."""
    return {
        "ts": time.time(),
        "verdict": result.verdict,
        "okay": result.okay,
        "request_id": result.request_id,
        "share_url": result.share_url,
        "environment": environment,
        "model": model,
        "formal_statement_sha256": _sha256(formal_statement),
        "content_sha256": _sha256(content),
        "errors_n": len(result.errors),
        "warnings_n": len(result.warnings),
        "source": "axiom-lean-engine pattern (MIT), absorbed ouroboros v7 lap 1",
    }


def append_receipt(path: str, entry: dict) -> str:
    """Append a receipt to an append-only JSONL ledger, chained by content hash."""
    prev = None
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            lines = [ln for ln in fh.read().splitlines() if ln.strip()]
        if lines:
            prev = json.loads(lines[-1]).get("entry_sha256")
    if prev:
        entry["prev_entry_sha256"] = prev
    entry["entry_sha256"] = hashlib.sha256(
        json.dumps(entry, sort_keys=True).encode("utf-8")).hexdigest()
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry["entry_sha256"]