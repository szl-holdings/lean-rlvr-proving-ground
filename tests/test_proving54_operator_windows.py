#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# (c) 2026 Lutar, Stephen P. - SZL Holdings - ORCID 0009-0001-0110-4173
"""Windows PowerShell 5.1 runner (proving54/operator/tick54.ps1), run for real in
throwaway folders. Every case stops before the engine, so no run is created."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "proving54" / "operator" / "tick54.ps1"
POWERSHELL = shutil.which("powershell.exe") if os.name == "nt" else None


@unittest.skipUnless(POWERSHELL, "needs Windows PowerShell 5.1")
class WindowsRunnerTests(unittest.TestCase):
    def fire(self, ledger_is_a_folder=False, path=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        script = base / "src" / "proving54" / "operator" / "tick54.ps1"
        script.parent.mkdir(parents=True)
        shutil.copyfile(RUNNER, script)
        (base / "src" / "proving54" / "cli.py").write_bytes(b"")
        ledger = base / "tick-ledger.jsonl"
        if ledger_is_a_folder:
            ledger.mkdir()
        env = dict(os.environ, PATH=path if path is not None else os.environ.get("PATH", ""))
        done = subprocess.run(
            [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
             str(script), "-ExpectedHead", "a" * 40, "-Python", sys.executable],
            capture_output=True, text=True, env=env, timeout=300)
        lines = [x for x in done.stdout.splitlines() if x.strip()]
        rec = json.loads(lines[-1]) if lines else None
        if rec and rec["result"] == "SKIP_GUARD":
            self.skipTest(f"host below the runner's own guard: {rec['guard']}")
        return done, rec, ledger

    def test_a_normal_refusal_leaves_one_flushed_line(self):
        done, rec, ledger = self.fire()
        self.assertEqual((done.returncode, rec["result"]), (6, "SKIP_SOURCE_DRIFT"))
        self.assertEqual(rec["schema"], "szl.proving54-operator-tick/v3")
        raw = ledger.read_bytes()
        self.assertTrue(raw.endswith(b"\n"))
        self.assertNotIn(b"\r", raw)
        self.assertEqual([json.loads(x) for x in raw.decode("utf-8").splitlines()], [rec])

    def test_a_missing_program_is_a_runner_exception_not_silence(self):
        kept = [p for p in os.environ.get("PATH", "").split(os.pathsep)
                if p and not (Path(p) / "git.exe").exists()]
        path = os.pathsep.join(kept)
        if shutil.which("git", path=path):
            self.skipTest("git is still reachable without its folders")
        done, rec, ledger = self.fire(path=path)
        self.assertEqual((done.returncode, rec["result"], rec["next"]), (17, "RUNNER_EXCEPTION", "NEEDS_OPERATOR"))
        self.assertEqual(rec["error"]["type"], "CommandNotFoundException")
        self.assertIsNone(rec["error"]["result_before"])
        self.assertEqual([json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()], [rec])

    def test_an_unwritable_ledger_exits_18_and_still_prints(self):
        done, rec, _ = self.fire(ledger_is_a_folder=True)
        self.assertEqual((done.returncode, rec["result"]), (18, "SKIP_SOURCE_DRIFT"))
        self.assertEqual(json.loads(done.stderr.strip().splitlines()[-1])["result"], "LEDGER_WRITE_FAILED")


if __name__ == "__main__":
    unittest.main()
