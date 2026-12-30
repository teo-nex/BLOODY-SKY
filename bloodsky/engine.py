"""Plan before spending. Publish a candidate only after all checks pass."""

import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

from . import plan, sky
from .sky import dump, require

ROOT = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1]
)
RUNS = ROOT / ".runs"
VERSION = "0.0.28"


def blood_command(exe):
    # The upstream Linux compiler requires x86-64-v3. Emulation is opt-in.
    emulator = os.getenv("BLOODY_SKY_QEMU")
    if emulator and sys.platform == "linux":
        require(
            Path(emulator).is_absolute() and Path(emulator).is_file(),
            "BLOODY_SKY_QEMU must be the absolute path to qemu-x86_64",
        )
        return [emulator, "-cpu", "max", exe]
    return [exe]


def compiler():
    exe = ROOT / ".tools" / ("bin/blood.exe" if os.name == "nt" else "blood")
    if not exe.is_file():
        exe = shutil.which("blood")
    require(exe, "install Anomaly Blood 0.0.28 (see README)")
    probe = subprocess.run(
        [*blood_command(exe), "--version"], capture_output=True, timeout=15, check=False
    )
    if b"CPU ISA level" in probe.stderr:
        raise ValueError("Blood requires x86-64-v3. See BLOODY_SKY_QEMU in the README")
    require(
        probe.returncode == 0,
        "could not launch Blood: " + probe.stderr.decode(errors="replace")[:200],
    )
    version = probe.stdout.decode()
    require(version.startswith("blood " + VERSION + " "), "unexpected Blood version")
    return exe, version.strip()


def type_literals(source):
    """Give integer literals an i64 slot in the local copy of a verified leaf.

    Blood 0.0.28 cannot infer a mutable binding from a bare literal or a
    literal-only branch. Leave typed bindings, comparisons and flags alone.
    """
    return re.sub(
        r"(?m)^(?P<binding>[ \t]*let[ \t]+[a-z_][a-z_0-9]*)"
        r"(?=[ \t]*=[ \t]*(?:-?[0-9]+[ \t]*$|if\b[^{}]*\{\s*-?[0-9]+\s*\}\s*else\b))",
        r"\g<binding>: i64",
        source,
    )


def module(job, source):
    # Check contracts at every boundary, including dependent calls whose
    # arguments are correlated and cannot be proven safe from intervals.
    key = job["id"]
    if not job["local"]:
        source = type_literals(source)
    inner = source.replace("pub fn " + key + "(", "priv fn bsky_" + key + "(", 1)
    lines = ["namespace ported", "", inner, "", job["sig"] + " {"]
    for arg, (lo, hi) in job["args"].items():
        lines.extend([f"    assert {arg} >= {lo}", f"    assert {arg} <= {hi}"])
    lines.append(f"    let bsky_result = bsky_{key}({', '.join(job['args'])})")
    lo, hi = job["returns"]
    lines.extend(
        [
            f"    assert bsky_result >= {lo}",
            f"    assert bsky_result <= {hi}",
            "    bsky_result",
            "}",
            "",
        ]
    )
    return "\n".join(lines)


def check(exe, folder, jobs, codes, report):
    stage = folder / "staging"
    stage.mkdir()
    (stage / "package.blood").write_text('Package {\n    name: "ported"\n    version: "0.1.0"\n}\n')
    tests = ["namespace ported", ""]
    count = 0
    for key, job in jobs.items():
        (stage / (key + ".blood")).write_text(module(job, codes[key]))
        for i, (args, value) in enumerate(job["cases"]):
            if i % 25 == 0:
                tests.append(f'test "{key} cases {i + 1} to {min(i + 25, len(job["cases"]))}" {{')
                count += 1
            tests.append(f"    assert {key}({', '.join(map(str, args))}) == {value}")
            if i % 25 == 24 or i == len(job["cases"]) - 1:
                tests.extend(["}", ""])
    (stage / "holdout.blood").write_text("\n".join(tests))
    keep = ["PATH", "HOME", "TMPDIR", "LANG", "BLOOD_CC"]
    if os.name == "nt":
        keep.extend(
            [
                "SYSTEMROOT",
                "WINDIR",
                "TEMP",
                "TMP",
                "USERPROFILE",
                "LOCALAPPDATA",
                "ProgramFiles",
                "ProgramFiles(x86)",
                "ProgramData",
                "COMSPEC",
                "INCLUDE",
                "LIB",
                "LIBPATH",
                "VCToolsInstallDir",
                "WindowsSdkDir",
                "WindowsSDKVersion",
                "VCINSTALLDIR",
                "VSINSTALLDIR",
            ]
        )
    env = {k: os.environ[k] for k in keep if k in os.environ}
    if "BLOOD_CC" in env:
        cc = Path(env["BLOOD_CC"])
        require(cc.is_absolute() and cc.is_file(), "BLOOD_CC must be an absolute Clang path")
        env["PATH"] = str(cc.parent) + os.pathsep + env.get("PATH", "")
    env.update(BLOOD_NO_VERDICT_CACHE="1", BLOOD_JOBS="2")
    commands = {
        "check": ["check", "--offline"],
        "vm": ["test", "--engine", "vm", "--offline", "--json"],
        "native": ["test", "--engine", "native", "--offline", "--json"],
        "lint": ["lint"],
    }
    report["verification"] = {}
    for step, args in commands.items():
        start = time.monotonic()
        result = subprocess.run(
            [*blood_command(exe), *args],
            cwd=stage,
            env=env,
            capture_output=True,
            timeout=180 if os.getenv("BLOODY_SKY_QEMU") else 90,
            check=False,
        )
        (folder / (step + ".log")).write_bytes(result.stdout + b"\n" + result.stderr)
        row = {"exit_code": result.returncode, "seconds": round(time.monotonic() - start, 3)}
        report["verification"][step] = row
        if step == "native" and result.returncode:
            hint = "Clang 16+ and Windows SDK / MSVC" if os.name == "nt" else "Clang 16+"
            raise ValueError(f"blood native failed, see native.log and check for {hint}")
        require(result.returncode == 0, f"blood {step} failed, see {step}.log")
        if step in ("vm", "native"):
            data = json.loads(result.stdout)
            row.update(passed=data["passed"], executed=data["executed"])
            require(
                data["ok"]
                and data["passed"] == data["executed"] == data["picked"] == count
                and not any(data[k] for k in ("skipped", "refused", "failed", "cached", "omitted"))
                and all(c["engine"] == step for c in data["choices"]),
                "incomplete " + step + " tests",
            )
    stage.rename(folder / "candidate")
    report.update(integrated=True, comparisons=sum(len(j["cases"]) for j in jobs.values()))


def run_path(run_id):
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,80}", run_id), "invalid run ID")
    path = RUNS / run_id
    require(path.is_dir() and not path.is_symlink(), "unknown run")
    return path


def cached(job, path):
    req = json.loads((path / "request.json").read_bytes())
    require(
        req["task"] in (sky.prompt(job), sky.prompt(job, legacy=True))
        and req["project"] == str(path / "project"),
        "cache mismatch",
    )
    reply = json.loads((path / "reply.json").read_bytes())
    return sky.accept(req, reply, sky.inputs(job), job, {})


def cache_path(job):
    index = RUNS / "index" / job["fingerprint"]
    if not index.is_file():
        index = RUNS / "index" / job["old_fingerprint"]
        if not index.is_file():
            return None
    return run_path(json.loads(index.read_bytes())["run"]) / job["id"]


def prepare(jobs, resume=None, fresh=False):
    codes, workers, rows = {}, [], plan.summary(jobs)
    older = run_path(resume) if resume else None
    for key, job in jobs.items():
        if job["local"]:
            codes[key] = job["local"]
            continue
        path = older / key if older else (None if fresh else cache_path(job))
        if older and not path.exists() and (older / "report.json").is_file():
            previous = json.loads((older / "report.json").read_bytes())["jobs"].get(key, {})
            if previous.get("route") == "cache":
                path = run_path(previous["origin"]) / key
        if path and (path / "reply.json").is_file():
            codes[key] = cached(job, path)
            rows[key].update(route="cache", origin=path.parent.name)
        elif older:
            require((path / "sent").is_file(), "no previous submission for " + key)
            rows[key]["route"] = "recover"
            workers.append(key)
        else:
            workers.append(key)
    return codes, workers, rows


def usage(rows):
    sent = [r for r in rows.values() if r.get("submitted")]
    records = [r.get("usage") or {} for r in sent]
    keys = ("input_tokens", "cached_input_tokens", "output_tokens", "observed_attempts")
    complete = all(
        u.get("state") == "complete" and all(type(u.get(k)) is int for k in keys) for u in records
    )
    values = {k: sum(u[k] for u in records) if complete else None for k in keys}
    # DeepSeek V4.1 Flash public API, 2026-12-30. Not a Command Code bill.
    estimate = None
    if complete and all(r.get("model") == sky.MODEL for r in sent):
        hits = values["cached_input_tokens"]
        miss = values["input_tokens"] - hits
        if miss >= 0:
            low = (150 * miss + 3 * hits + 600 * values["output_tokens"]) / 1e9
            estimate = {"off_peak": low, "peak": 2 * low}
    return dict(
        new_delegations=len(sent), complete=complete, **values, worker_api_equivalent_usd=estimate
    )


def execute(
    root, *, budget=0, slots=2, allow=(), resume=None, fresh=False, dry=False, approved=None
):
    start = time.monotonic()
    require(
        type(slots) is int and 1 <= slots <= 16 and type(budget) is int and 0 <= budget <= 128,
        "slots 1..16 and delegation budget 0..128",
    )
    require(not (resume and fresh), "cannot combine resume and fresh")
    jobs = plan.parse(root)
    if approved is not None:
        require(jobs == approved, "project changed; restart MCP after review")
    codes, workers, rows = prepare(jobs, resume, fresh)
    new = [] if resume else workers
    if dry:
        return {"jobs": rows, "required": len(new), "allow": new}
    require(len(new) <= budget, f"need {len(new)} delegations; budget {budget}, nothing submitted")
    require(
        set(new) <= set(allow),
        "missing explicit --allow-sky for " + ", ".join(sorted(set(new) - set(allow))),
    )
    exe, version = compiler()
    run_id = "run-" + uuid.uuid4().hex[:16]
    folder = RUNS / run_id
    folder.mkdir(mode=0o700, parents=True)
    report = {
        "run": run_id,
        "directory": str(folder),
        "integrated": False,
        "compiler": version,
        "jobs": rows,
        "budget": budget,
        "slots": slots,
        "model": sky.MODEL if workers else None,
    }
    dump(folder / "report.json", report)

    def port(key):
        row = rows[key]
        path = (run_path(resume) if resume else folder) / key
        try:
            return sky.delegate(jobs[key], path, row, recover=bool(resume))
        except (ValueError, OSError, LookupError, TypeError, subprocess.SubprocessError) as exc:
            row["error"] = str(exc)[:400]
            return None

    try:
        # Never queue further waves after a provider or validation failure.
        with concurrent.futures.ThreadPoolExecutor(max_workers=slots) as pool:
            for i in range(0, len(workers), slots):
                batch = workers[i : i + slots]
                codes.update(zip(batch, pool.map(port, batch)))
                dump(folder / "report.json", report)
                require(
                    all(codes[k] for k in batch), "Sky failure, see job rows; further waves stopped"
                )
        check(exe, folder, jobs, codes, report)
        for key in jobs:
            if key not in workers and not (resume and rows[key]["route"] == "cache"):
                continue
            index = RUNS / "index" / jobs[key]["fingerprint"]
            index.parent.mkdir(exist_ok=True)
            dump(index, {"run": rows[key].get("origin", resume or run_id)})
    except (ValueError, OSError, LookupError, TypeError, subprocess.SubprocessError) as exc:
        report["error"] = str(exc)[:500]
    finally:
        report["usage"] = usage(rows)
        report["seconds"] = round(time.monotonic() - start, 3)
        dump(folder / "report.json", report)
    return report
