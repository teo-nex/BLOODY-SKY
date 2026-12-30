"""Regression test for the common submit adapter. Does not call a model."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

base = Path(__file__).parent.resolve()
with tempfile.TemporaryDirectory() as td:
    dest = Path(td)
    (dest / "work/out").mkdir(parents=True)
    shutil.copytree(base / "fixture", dest / "work/src")
    calls = []
    for key, body in [
        (
            "billing_kg",
            "let volume = volume_kg(length, width, height)\nif volume > kg { volume } else { kg }",
        ),
        ("billing_kg", "other(length, width, height)"),
        ("billing_kg", "0 } pub fn x() { 1"),
    ]:
        calls.append(
            dict(
                jsonrpc="2.0",
                id=len(calls) + 1,
                method="tools/call",
                params=dict(name="submit", arguments={"modules": [{"id": key, "body": body}]}),
            )
        )
    raw = subprocess.check_output(
        [sys.executable, str(base / "server.py"), "solo", td],
        input="".join(json.dumps(c) + "\n" for c in calls),
        text=True,
    )
    responses = [
        json.loads(json.loads(l)["result"]["content"][0]["text"]) for l in raw.splitlines()
    ]
    assert [bool(x["invalid"]) for x in responses] == [False, True, True]
    assert "volume_kg(length, width, height)" in (dest / "work/out/billing_kg.blood").read_text()
    print("call validation OK")
