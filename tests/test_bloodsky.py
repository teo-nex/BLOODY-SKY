import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bloodsky import engine, plan, sky
from bloodsky.guard import validate

ROOT = engine.ROOT
OFFLINE = ROOT / "examples/offline"
CART = ROOT / "examples/cart"


def fingerprint(path):
    return {f.name: sky.digest(f.read_bytes()) for f in path.iterdir() if f.is_file()}


class Ports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root = shutil.copytree(OFFLINE, base / "input")
        p = patch.object(engine, "RUNS", base / "runs")
        p.start()
        self.addCleanup(p.stop)

    def test_pure(self):
        before = fingerprint(self.root)
        with patch.object(sky, "Session", side_effect=AssertionError):
            data = engine.execute(self.root)
        self.assertTrue(data["integrated"], data)
        self.assertEqual(data["usage"]["new_delegations"], 0)
        self.assertEqual(data["comparisons"], 15)
        self.assertEqual(fingerprint(self.root), before)
        for engine_name in ["native", "vm"]:
            self.assertEqual(data["verification"][engine_name]["executed"], 3)

    def test_bad_holdout_blocked(self):
        path = self.root / "cases.json"
        path.write_text(path.read_text().replace("[35],98", "[35],97"))
        data = engine.execute(self.root)
        self.assertFalse(data["integrated"])
        self.assertIn("vm failed", data["error"])
        self.assertFalse((Path(data["directory"]) / "candidate").exists())

    def test_bad_dependency(self):
        p = self.root / "bloodsky.json"
        p.write_text(p.read_text().replace('"deps":["shift"', '"deps":["score"'))
        with self.assertRaisesRegex(ValueError, "dependencies"):
            plan.parse(self.root)

    def test_hidden_input(self):
        p = self.root / "shift.py"
        p.rename(self.root / "original")
        try:
            p.symlink_to(self.root / "original")
        except OSError as exc:
            if getattr(exc, "winerror", None) != 1314:
                raise
            self.skipTest("Windows user cannot create symbolic links")
        with self.assertRaisesRegex(ValueError, "linked"):
            plan.parse(self.root)

    def test_unsafe_arithmetic(self):
        p = self.root / "shift.py"
        p.write_text("def shift(x): return x * 1000000000000000000")
        with self.assertRaisesRegex(ValueError, "overflow"):
            plan.parse(self.root)

    def test_no_negative_floor_division_translation(self):
        (self.root / "shift.py").write_text("def shift(x): return x // 3")
        self.assertIsNone(plan.parse(self.root)["shift"]["local"])

    def test_no_implicit_authorization(self):
        with patch.object(sky, "delegate") as send:
            with self.assertRaisesRegex(ValueError, "budget"):
                engine.execute(CART, budget=1, allow=["discount", "shipping"])
            with self.assertRaisesRegex(ValueError, "shipping"):
                engine.execute(CART, budget=2, allow=["discount"])
            send.assert_not_called()

    def test_pause(self):
        with patch.object(sky, "delegate", side_effect=ValueError("provider failed")) as send:
            r = engine.execute(CART, budget=2, slots=1, allow=["discount", "shipping"])
            self.assertFalse(r["integrated"])
            self.assertEqual(send.call_count, 1)

    def test_reject_injection(self):
        sig = "pub fn f(x: i64) -> i64"
        validate(sig + " { if x > 0 { x } else { 0 } }", sig)
        for body in [
            "{ 7 } test { 1 }",
            "{ std.sys.read() }",
            "{ x } //",
            "{ f(x) }",
            "{ loop {} }",
        ]:
            with self.assertRaises(ValueError):
                validate(sig + " " + body, sig)

    def test_mcp_pinned(self):
        before = plan.parse(self.root)
        p = self.root / "shift.py"
        p.write_text(p.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "changed"):
            engine.execute(self.root, approved=before)

    def test_counts(self):
        self.assertFalse(engine.usage({"a": {"submitted": True}})["complete"])
        m = engine.usage(
            {
                "a": {
                    "submitted": True,
                    "model": sky.MODEL,
                    "usage": {
                        "input_tokens": 100,
                        "cached_input_tokens": 80,
                        "output_tokens": 5,
                        "observed_attempts": 2,
                        "state": "complete",
                    },
                }
            }
        )
        self.assertEqual(m["worker_api_equivalent_usd"]["off_peak"], 0.00000624)

    def test_mcp(self):
        requests = [
            ("initialize", {"protocolVersion": "2025-06-18"}),
            ("tools/list", {}),
            ("tools/call", {"name": "blood_plan"}),
            ("tools/call", {"name": "blood_run"}),
            ("tools/call", {"name": "blood_run", "arguments": {"budget": 4}}),
        ]
        payload = "".join(
            json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": p}) + "\n"
            for i, (method, p) in enumerate(requests)
        )
        out = subprocess.check_output(
            [sys.executable, ROOT / "blood-it-sky", "mcp", self.root], input=payload, text=True
        )
        replies = [json.loads(line) for line in out.splitlines()]
        self.assertEqual(len(replies[1]["result"]["tools"]), 2)
        self.assertTrue(json.loads(replies[3]["result"]["content"][0]["text"])["integrated"])
        self.assertIn("error", replies[4])

    def test_receipt_identity(self):
        with self.assertRaisesRegex(ValueError, "request ID"):
            sky.accept({"request_id": "a"}, {"request_id": "b"}, {}, {}, {})

    def test_cache_identity(self):
        clone = shutil.copytree(CART, self.root / "cart")
        before = plan.parse(clone)
        p = clone / "shipping.js"
        p.write_text(p.read_text().replace("350 +", "320 +"))
        after = plan.parse(clone)
        self.assertNotEqual(before["shipping"]["fingerprint"], after["shipping"]["fingerprint"])
        self.assertEqual(before["discount"]["fingerprint"], after["discount"]["fingerprint"])
        p = clone / "cases.json"
        p.write_text(p.read_text() + "\n")
        self.assertEqual(
            after["shipping"]["fingerprint"], plan.parse(clone)["shipping"]["fingerprint"]
        )

    def test_staged_inputs(self):
        job = plan.parse(CART)["shipping"]
        self.assertEqual(set(sky.inputs(job)), {"source.txt", "guard.py"})
        self.assertNotIn("checkout", sky.prompt(job))
        self.assertNotIn("cases.json", sky.prompt(job))
