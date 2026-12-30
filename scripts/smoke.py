"""Exercise the unpacked executable without a provider, global compiler or Sky."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def verify(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def environment(home):
    if os.name == "nt":
        system_root = os.environ.get("SYSTEMROOT") or r"C:\Windows"
        temp = os.environ.get("TEMP") or home
        return {
            "PATH": os.pathsep.join([str(Path(system_root) / "System32"), system_root]),
            "SYSTEMROOT": system_root,
            "TEMP": temp,
            "TMP": temp,
            "USERPROFILE": home,
            "HOME": home,
            # Clang uses these system directories to locate Visual Studio and the SDK.
            **{
                k: os.environ[k]
                for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramData", "COMSPEC", "WINDIR")
                if k in os.environ
            },
            "LOCALAPPDATA": home,
        }
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": home, "LANG": "en_US.UTF-8"}
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]
    return env


def smoke(root):
    root = root.resolve(strict=True)
    exe = root / ("bloody-sky.exe" if os.name == "nt" else "bloody-sky")
    with tempfile.TemporaryDirectory() as home:
        env = environment(home)
        for key in ("BLOOD_CC", "BLOODY_SKY_QEMU"):
            if key in os.environ:
                env[key] = os.environ[key]

        def call(*args, payload=None):
            result = subprocess.run(
                [exe, *args],
                text=True,
                input=payload,
                cwd=home,
                env=env,
                stdout=subprocess.PIPE,
                timeout=240,
                check=False,
            )
            verify(result.returncode == 0, f"{args[0]} failed: {result.stdout[:1200]}")
            return result.stdout

        verify(call("--version").strip() == "bloody-sky 0.1.1", "release version")
        offline = root / "examples/offline"
        verify(json.loads(call("plan", offline))["required"] == 0, "offline example requires Sky")
        verify(
            json.loads(call("plan", root / "examples/cart"))["required"] == 2,
            "missing guard or fixtures",
        )
        report = json.loads(call("run", offline))
        verify(report["integrated"] and report["comparisons"] == 15, "incomplete candidate")
        verify(report["usage"]["new_delegations"] == 0, "unexpected Sky job")
        for stage in ("check", "vm", "native", "lint"):
            row = report["verification"][stage]
            verify(row["exit_code"] == 0, stage)
            if stage in ("vm", "native"):
                verify(row["executed"] == row["passed"] == 3, stage)
        directory = Path(report["directory"])
        verify(
            directory.parent == root / ".runs"
            and (directory / "candidate/holdout.blood").is_file(),
            "candidate path",
        )
        requests = [("initialize", {}), ("tools/list", {}), ("tools/call", {"name": "blood_plan"})]
        messages = "".join(
            json.dumps({"jsonrpc": "2.0", "id": i, "method": m, "params": p}) + "\n"
            for i, (m, p) in enumerate(requests)
        )
        replies = list(map(json.loads, call("mcp", offline, payload=messages).splitlines()))
        verify(replies[0]["result"]["serverInfo"]["name"] == "bloody-sky", "MCP server")
        verify(
            {t["name"] for t in replies[1]["result"]["tools"]} == {"blood_plan", "blood_run"},
            "MCP tools",
        )
        verify(json.loads(replies[2]["result"]["content"][0]["text"])["required"] == 0, "MCP plan")
    print("OK: 15 comparisons, VM + native, lint, MCP, zero delegations")


if __name__ == "__main__":
    smoke(Path(sys.argv[1]))
