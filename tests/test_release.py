"""Regression cases for the initial distribution and the Sky 6 integration."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bloodsky import engine, plan, sky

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
        with tempfile.TemporaryDirectory() as home:
            launcher = Path(home) / ".local/bin/sky"
            launcher.parent.mkdir(parents=True)
            launcher.write_text('#!/bin/sh\nprintf "%s\\n" "$@" "$SKY_TELEMETRY"\n')
            launcher.chmod(0o700)
            for verb in ("status", "preview", "local", "diagnose", "on", "off"):
                proc = subprocess.run(
                    [ROOT / "bloody-sky", "telemetry", verb],
                    check=False,
                    env=dict(os.environ, HOME=home, SKY_TELEMETRY="off"),
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                if verb in ("on", "off"):
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertFalse(proc.stdout)
                else:
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(
                        proc.stdout.splitlines(),
                        [
                            "telemetry",
                            verb,
                            "--base",
                            str(Path(home).resolve() / ".codex/sky/current"),
                            "off",
                        ],
                    )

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
