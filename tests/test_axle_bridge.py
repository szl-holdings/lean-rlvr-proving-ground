"""Tests for the AXLE bridge and the conditional-dependency ledger auditor.
Offline by design: network access is monkeypatched; no key is required."""
import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

import axle_bridge
import external_ledger


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class AxleBridgeTests(unittest.TestCase):
    def test_fail_closed_without_key(self):
        with self.assertRaises(axle_bridge.VerificationUnavailable):
            axle_bridge.verify_proof("theorem t : True := trivial",
                                    "theorem t : True := trivial",
                                    api_key=None)

    def test_fail_closed_on_unreachable(self):
        def boom(req, timeout=None):
            raise urllib.error.URLError("connection refused")
        with mock.patch.object(axle_bridge.urllib.request, "urlopen", boom):
            with self.assertRaises(axle_bridge.VerificationUnavailable):
                axle_bridge.verify_proof("s", "p", api_key="k")

    def test_fail_closed_on_missing_okay(self):
        with mock.patch.object(axle_bridge.urllib.request, "urlopen",
                                lambda req, timeout=None: FakeResponse({})):
            with self.assertRaises(axle_bridge.VerificationUnavailable):
                axle_bridge.verify_proof("s", "p", api_key="k")

    def test_parse_verified(self):
        payload = {"okay": True, "request_id": "r1", "share_url": "https://x/s/r1",
                   "tool_messages": {"errors": [], "warnings": []},
                   "lean_messages": {"errors": [], "warnings": ["sorry found"]}}
        with mock.patch.object(axle_bridge.urllib.request, "urlopen",
                                lambda req, timeout=None: FakeResponse(payload)):
            res = axle_bridge.verify_proof("s", "p", api_key="k")
        self.assertEqual(res.verdict, "VERIFIED")
        self.assertEqual(res.warnings, ["sorry found"])

    def test_parse_refuted(self):
        payload = {"okay": False, "lean_messages": {"errors": ["unsolved goals"]}}
        with mock.patch.object(axle_bridge.urllib.request, "urlopen",
                                lambda req, timeout=None: FakeResponse(payload)):
            res = axle_bridge.check("bad", api_key="k")
        self.assertEqual(res.verdict, "REFUTED")
        self.assertEqual(res.errors, ["unsolved goals"])

    def test_receipt_chain_is_append_only_and_hashed(self):
        res = axle_bridge.VerifyResult(okay=True, request_id="r2")
        r1 = axle_bridge.receipt(res, formal_statement="s", content="p")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ledger.jsonl")
            h1 = axle_bridge.append_receipt(path, r1)
            r2 = dict(r1)
            h2 = axle_bridge.append_receipt(path, r2)
            with open(path, encoding="utf-8") as fh:
                lines = [json.loads(ln) for ln in fh if ln.strip()]
        self.assertNotEqual(h1, h2)
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[1].get("prev_entry_sha256"), h1)


class ExternalLedgerTests(unittest.TestCase):
    LEDGER = open(os.path.join(os.path.dirname(__file__), "..",
                               "external", "External.lean")).read()

    def test_parses_three_entries_with_citations(self):
        entries = external_ledger.parse_ledger(self.LEDGER)
        names = [e.name for e in entries]
        self.assertIn("averagedColmez", names)
        self.assertIn("dasguptaKakde", names)
        self.assertIn("dkswDyadicUnits", names)
        for e in entries:
            self.assertTrue(e.citation, e.name)
            self.assertRegex(e.citation, r"\d{4}")

    def test_audit_green_on_repository_ledger(self):
        audit = external_ledger.audit_ledger(self.LEDGER)
        self.assertTrue(audit.ok, audit.violations)
        self.assertEqual(audit.receipt["verdict"], "GREEN")

    def test_audit_red_on_uncited_axiom(self):
        bad = "axiom sneaky : True\n" + external_ledger.DISCLOSURE
        audit = external_ledger.audit_ledger(bad)
        self.assertFalse(audit.ok)
        self.assertTrue(any("sneaky" in v for v in audit.violations))

    def test_audit_red_on_missing_disclosure(self):
        bad = "-- ok1 = A. Author, Some Paper, 2020, Theorem 1.1"
        audit = external_ledger.audit_ledger(bad)
        self.assertFalse(audit.ok)
        self.assertTrue(any("disclosure" in v for v in audit.violations))


if __name__ == "__main__":
    unittest.main()

class EnvironmentPinTests(unittest.TestCase):
    """axiom-lean-engine v1.10.0 environment-name pin (keyless, doc-only)."""

    def test_supported_environment_names_documented(self):
        names = axle_bridge.SUPPORTED_ENVIRONMENT_NAMES
        self.assertIn("lean-4.36.0", names)
        for required in ("Mathlib", "ClusterAlgebras", "Stacks",
                         "CSLib", "Physlib", "PrimeGapsLib"):
            self.assertIn(required, names)



class LiveApiDriftTests(unittest.TestCase):
    """2026-12-04 keyed smoke test measured: live endpoint is /api/v1/* and
    user_error responses carry no okay boolean. Both handled fail-closed."""

    def test_verify_proof_uses_api_v1_prefix(self):
        seen = {}
        def fake(req, timeout=None):
            seen["url"] = req.full_url
            return FakeResponse({"okay": True})
        with mock.patch.object(axle_bridge.urllib.request, "urlopen", fake):
            r = axle_bridge.verify_proof("theorem t : True := sorry",
                                        "theorem t : True := trivial",
                                        api_key="k")
        self.assertTrue(r.okay)
        self.assertIn("/api/v1/verify_proof", seen["url"])

    def test_fail_closed_on_user_error(self):
        def fake(req, timeout=None):
            return FakeResponse({"user_error": "failed to compile"})
        with mock.patch.object(axle_bridge.urllib.request, "urlopen", fake):
            with self.assertRaises(axle_bridge.VerificationUnavailable):
                axle_bridge.verify_proof("s", "p", api_key="k")

