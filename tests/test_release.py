"""Regression cases for the initial distribution and the Sky 6 integration."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bloodsky import engine, plan, sky
from bloodsky.__main__ import main

ROOT = engine.ROOT


class Release(unittest.TestCase):
    def test_inherit_sky_choice(self):
        for env in ({}, {"DO_NOT_TRACK": "1"}, {"SKY_TELEMETRY": "off"}):
            with (
                patch.dict(os.environ, env, clear=True),
                patch.object(sky.subprocess, "Popen") as start,
            ):
                session = sky.Session()
                self.assertEqual(start.call_args.kwargs.get("env", os.environ), env)
                self.assertEqual(
                    start.call_args.args[0],
                    [sky.LAUNCHER, "serve", "--session-projects", "--base", sky.BASE],
                )
                session.close()

    def test_telemetry_is_read_only(self):
        for verb in ("status", "preview", "local", "diagnose", "on", "off"):
            with (
                patch.object(sys, "argv", ["bloody-sky", "telemetry", verb]),
                patch.object(subprocess, "run") as run,
            ):
                if verb in ("on", "off"):
                    with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        main()
                    run.assert_not_called()
                else:
                    run.return_value.returncode = 0
                    self.assertEqual(main(), 0)
                    self.assertEqual(
                        run.call_args.args[0], [sky.LAUNCHER, "telemetry", verb, "--base", sky.BASE]
                    )

    def test_rpc_pipe(self):
        # Exercise an actual OS pipe without a provider, including a notification.
        code = (
            "import sys, json\nfor line in sys.stdin:\n"
            " msg=json.loads(line)\n"
            " if 'id' in msg:\n"
            "  print('{}')\n"
            "  print(json.dumps(dict(id=msg['id'],result=msg['params'])),flush=True)"
        )
        launch = subprocess.Popen
        with patch.object(
            sky.subprocess,
            "Popen",
            side_effect=lambda args, **kw: launch([sys.executable, "-c", code], **kw),
        ):
            session = sky.Session()
            try:
                session.rpc("notifications/initialized", {})
                for size in (1, 96000, 4):
                    params = {"data": "x" * size}
                    self.assertEqual(session.rpc("ping", params), params)
            finally:
                session.close()
            self.assertFalse(session.reader.is_alive())

    def test_paths_and_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp).resolve()
            with patch.dict(
                os.environ, {"BLOODY_SKY_BASE": str(path), "BLOODY_SKY_BIN": str(path / "test-sky")}
            ):
                self.assertEqual(sky.sky_paths(), (path / "test-sky", path))
            job = plan.parse(ROOT / "examples/cart")["discount"]
            with (
                patch.object(sky.Session, "initialize", side_effect=ValueError("test")),
                patch.object(sky.subprocess, "Popen"),
                self.assertRaisesRegex(ValueError, "test"),
            ):
                sky.delegate(job, path, {})
            for name, data in sky.inputs(job).items():
                self.assertEqual((path / "project" / name).read_bytes(), data.encode("utf-8"))

    def test_worker_i64_only(self):
        src = """let points = 0
    let grace = if tier == 2 { 5 } else { if tier == 1 { 3 } else { 1 } }
    let taxed = 1 < tier
    let active = if tier > 1 { true } else { false }
    let extra: i64 = 20"""
        fixed = engine.type_literals(src)
        self.assertEqual(
            fixed, src.replace("points =", "points: i64 =").replace("grace =", "grace: i64 =")
        )
        self.assertEqual(engine.type_literals(fixed), fixed)

    def test_integer_branches_in_both_engines(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "bloodsky.json").write_text(
                json.dumps(
                    {
                        "jobs": [
                            {"id": "band", "file": "band.py", "args": {"x": [0, 10]}},
                            {"id": "fee", "file": "fee.js", "args": {"x": [0, 10]}},
                        ]
                    }
                )
            )
            (path / "band.py").write_text(
                "def band(x):\n    a = 1 if x < 5 else 2\n    return 3 if x == 0 else a\n"
            )
            (path / "fee.js").write_text("function fee(x) { return x < 5 ? 2 : 3; }")
            (path / "cases.json").write_text(
                '{"band":[[[0],3],[[3],1],[[5],2]],"fee":[[[2],2],[[8],3]]}'
            )
            jobs = plan.parse(path)
            body = """pub fn fee(x: i64) -> i64 {
    let count = 0
    let slot = if x < 5 { 2 } else { 3 }
    count = count + slot
    count
}"""
            sky.validate(body, jobs["fee"]["sig"])
            self.assertIn("let a: i64", jobs["band"]["local"])
            self.assertIn("let fee: i64", sky.prompt(jobs["fee"]))
            report = {}
            engine.check(
                engine.compiler()[0],
                path,
                jobs,
                {"fee": body, "band": jobs["band"]["local"]},
                report,
            )
            self.assertTrue(report["integrated"])
            self.assertEqual(report["comparisons"], 5)

    def test_legacy_cache_is_preferred_to_new_spend(self):
        job = plan.parse(ROOT / "examples/cart")["discount"]
        with tempfile.TemporaryDirectory() as temp, patch.object(engine, "RUNS", Path(temp)):
            (engine.RUNS / "run-old").mkdir()
            (engine.RUNS / "index").mkdir()
            sky.dump(engine.RUNS / "index" / job["old_fingerprint"], {"run": "run-old"})
            self.assertEqual(engine.cache_path(job), engine.RUNS / "run-old" / "discount")
