"""Dispatch48 common evaluator. Only public cases and synthetic inputs in this process."""

import json
import re
import sys
import time
import traceback
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parents[1]))
from bloodsky import engine, plan, sky

arm = sys.argv[1]
run = Path(sys.argv[2])
root = run / "work/src"
out = run / "work/out"
jobs = plan.parse(root)
remote = [key for key, j in jobs.items() if not j["local"]]
engine.RUNS = run / "runs"


def tool(name, description, **kwargs):
    return {
        "name": name,
        "description": description,
        "inputSchema": dict(
            type="object", properties=kwargs, required=list(kwargs), additionalProperties=False
        ),
    }


string = {"type": "string"}
names = {"type": "array", "items": string}
tools = [
    tool(
        "sources",
        "Original code, signatures and inclusive ranges. ids=[] returns all 48. Use for porting or repairs.",
        ids=names,
    ),
    tool(
        "submit",
        "Store or replace one or more Blood function bodies. Each body is only the code INSIDE the function braces (do not include header or outer braces). Newlines separate statements. This does not yet verify.",
        modules={
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": string, "body": string},
                "required": ["id", "body"],
                "additionalProperties": False,
            },
        },
    ),
    tool(
        "verify",
        "Check all 48 submitted functions, run all visible examples in VM and native and lint. Reports missing bodies and diagnostics.",
    ),
]
if arm == "sky":
    tools.extend(
        [
            tool(
                "blood_plan",
                "Inspect the local/remote split, dependency and budget plan for the fixed dispatch project.",
            ),
            tool(
                "blood_run",
                "Run actual BLOOD IT SKY once, independent Sky sessions with an empty translation cache. Supply exactly the approved leaf IDs from blood_plan, jobs=8 and budget=8. Saves local and accepted Sky translations and performs visible verification. Repair individual failures with submit.",
                ids=names,
                jobs={"type": "integer"},
                budget={"type": "integer"},
            ),
        ]
    )


def log(data):
    with (run / "actions.jsonl").open("a") as f:
        print(json.dumps({"at": time.time(), **data}), file=f)


def write(key, code):
    (out / (key + ".blood")).write_text(code.strip() + "\n")


def validate(key, body):
    if key not in jobs or len(body) > 8192 or not body.strip():
        raise ValueError("invalid function: " + key)
    if (
        not re.fullmatch(r"[a-z0-9_ \t\r\n()+*/%<>=!&|{},:-]+", body)
        or "//" in body
        or "/*" in body
    ):
        raise ValueError("use lowercase, no comments, semicolons or std: " + key)
    if set(re.findall(r"[a-z_]\w*", body)) & set(
        "fn pub priv unsafe test namespace std fail loop while for needs".split()
    ):
        raise ValueError("forbidden keyword: " + key)
    calls = set(re.findall(r"\b([a-z_]\w*)\s*\(", body)) - {"if", "return", "else"}
    if not calls.issubset(set(jobs[key]["deps"])):
        raise ValueError("unexpected calls " + str(calls) + " in " + key)
    depth = 0
    for c in body:
        depth += int(c == "{") - int(c == "}")
        if not 0 <= depth <= 32:
            raise ValueError("brace nesting: " + key)
    if depth:
        raise ValueError("unbalanced: " + key)


def feedback(report, folder):
    if report.get("integrated"):
        return {
            "verified": True,
            "modules": 48,
            "examples": report["comparisons"],
            "gates": list(report["verification"]),
        }
    info = {"verified": False, "error": report.get("error")}
    for gate, row in report.get("verification", {}).items():
        if row["exit_code"]:
            raw = (folder / (gate + ".log")).read_text()
            info["diagnostic"] = raw[:1600] + (" ... " + raw[-1200:] if len(raw) > 1600 else "")
    return info


def call(name, args):
    if name == "sources":
        return {k: [jobs[k]["args"], jobs[k]["source"]] for k in (args.get("ids") or list(jobs))}
    if name == "submit":
        failures = {}
        for m in args["modules"]:
            k = m["id"]
            body = m["body"]
            try:
                validate(k, body)
                write(k, jobs[k]["sig"] + " {\n" + body.strip() + "\n}")
            except ValueError as exc:
                failures[k] = str(exc)
        return {
            "invalid": failures,
            "missing": [k for k in jobs if not (out / (k + ".blood")).exists()],
        }
    if name == "verify":
        missing = [k for k in jobs if not (out / (k + ".blood")).exists()]
        if missing:
            return {"missing": missing}
        codes = {k: (out / (k + ".blood")).read_text() for k in jobs}
        folder = run / ("check-" + str(time.time_ns()))
        folder.mkdir()
        report = {}
        try:
            engine.check(engine.compiler()[0], folder, jobs, codes, report)
        except Exception as exc:
            report["error"] = str(exc)
        sky.dump(folder / "report.json", report)
        return feedback(report, folder)
    if arm == "sky" and name == "blood_plan":
        p = engine.execute(root, dry=True, fresh=True, slots=8)
        return dict(
            local=len(jobs) - p["required"],
            remote=p["allow"],
            max_jobs=8,
            delegation_budget=8,
            edges=sum(len(j["deps"]) for j in jobs.values()),
        )
    if arm == "sky" and name == "blood_run":
        assert args["jobs"] == args["budget"] == 8 and sorted(args["ids"]) == sorted(remote)
        (run / "started-sky").touch(exist_ok=False)
        report = engine.execute(root, slots=8, budget=8, allow=remote, fresh=True)
        loc = Path(report["directory"])
        sky.dump(run / "sky.json", report)
        problems = {}
        for k, j in jobs.items():
            try:
                code = j["local"] or engine.cached(j, loc / k)
                write(k, code)
            except Exception as exc:
                problems[k] = str(exc)[:240]
        return {
            **feedback(report, loc),
            "unavailable": problems,
            "submitted": report["usage"]["new_delegations"],
        }
    raise ValueError("unknown tool")


for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    method = msg["method"]
    if method == "initialize":
        result = {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "dispatch", "version": "1.0"},
        }
    elif method == "tools/list":
        result = {"tools": tools}
    elif method == "tools/call":
        name = msg["params"]["name"]
        args = msg["params"].get("arguments", {})
        log(
            {
                "tool": name,
                "request": args if name != "submit" else [m["id"] for m in args.get("modules", [])],
            }
        )
        try:
            res = call(name, args)
            result = {"content": [{"type": "text", "text": json.dumps(res, separators=(",", ":"))}]}
            log({"tool": name, "result": res if name != "sources" else list(res)})
        except Exception as exc:
            log({"error": str(exc)[:400], "tool": name})
            traceback.print_exc(file=sys.stderr)
            result = {"content": [{"type": "text", "text": str(exc)[:500]}], "isError": True}
    else:
        result = {}
    print(json.dumps(dict(id=msg["id"], jsonrpc="2.0", result=result)), flush=True)
