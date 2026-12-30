"""Reconcile per-attempt SSE and Sky receipts, no inferred cache hits."""

import copy
import csv
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from runner import BASE, read, save

root = BASE / "local"
output = BASE / "results"
output.mkdir(exist_ok=True)
P = "gpt-6.3-astra"
W = "command-code/deepseek/deepseek-v4.1-flash"
rates = {P: dict(input=8, cached=0.4, output=40), W: dict(input=0.15, cached=0.003, output=0.60)}
scorefile = root / "sky_costs.py"
assert (
    hashlib.sha256(scorefile.read_bytes()).hexdigest()
    == "819416ca31276c0fe00f0bd8de857baa81ac7e3da8d95e5056a479520c647371"
)
fields = ["input_tokens", "cached_input_tokens", "output_tokens"]


def lines(file):
    return [json.loads(l) for l in file.read_text().splitlines() if l.strip()]


def tally(rows):
    return {
        f: sum(r[f] for r in rows) if all(type(r.get(f)) == int for r in rows) else None
        for f in fields
    }


def parent(a):
    rows = []
    for c in read(a / "calls.json"):
        u = c.get("usage") or {}
        d = u.get("input_tokens_details") or {}
        r = dict(
            role="parent",
            model=P,
            route=c["route"],
            effort=c.get("effort"),
            start=c["start"],
            end=c.get("end"),
            n=c["n"],
            status=c.get("status"),
            http=c.get("http"),
            input_tokens=u.get("input_tokens"),
            cached_input_tokens=d.get("cached_tokens"),
            cache_write_tokens=d.get("cache_write_tokens"),
            output_tokens=u.get("output_tokens"),
            reasoning_tokens=(u.get("output_tokens_details") or {}).get("reasoning_tokens"),
        )
        if c.get("response") != P or (u.get("input_tokens") or 0) > 272000:
            r["state"] = "unknown"
        rows.append(r)
    return rows


def concurrency(rows):
    ev = []
    for r in rows:
        if r.get("end") is not None:
            ev.extend([(r["start"], 1), (r["end"], -1)])
    current = peak = 0
    last = 0
    overlap = 0
    for t, delta in sorted(ev):
        if current == 8:
            overlap += t - last
        last = t
        current += delta
        peak = max(peak, current)
    return dict(peak=peak, all_eight_s=round(overlap, 3))


def workers(a, zero):
    report = read(a / "sky.json")
    rows = []
    jobs = []
    for key, j in report["jobs"].items():
        if j["route"] != "sky":
            continue
        folder = a / "runs" / report["run"] / key
        receipt = read(folder / "reply.json")
        status = receipt["state"]
        row = {
            "job": key,
            "status": status,
            "start": round(j["started"] - zero, 3),
            "end": round(j["finished"] - zero, 3),
            "checks": receipt.get("checks"),
            "revision": receipt.get("candidate_revision"),
        }
        events = Path.home() / ".codex/sky/current/runs" / j["run_id"] / "events.jsonl"
        attempts = []
        for ev in lines(events):
            if ev["event"] == "model_request":
                assert ev["model"] == W
                attempts.append(
                    dict(
                        role="worker",
                        model=W,
                        job=key,
                        n=len(attempts) + 1,
                        start=round(ev["ts_ms"] / 1000 - zero, 3),
                        effort=ev["effort"],
                    )
                )
            if ev["event"] == "model_response":
                u = ev.get("usage") or {}
                assert "end" not in attempts[-1]
                attempts[-1].update(u, end=round(ev["ts_ms"] / 1000 - zero, 3), status=ev["status"])
        summed = tally(attempts)
        agg = j.get("usage") or {}
        row.update(
            summed,
            attempts=len(attempts),
            receipt_state=agg.get("state"),
            receipt_attempts=agg.get("observed_attempts"),
        )
        row["consistent"] = (
            all(v == agg.get(k) for k, v in summed.items())
            and len(attempts) == agg["observed_attempts"]
        )
        if not row["consistent"] or agg.get("state") != "complete":
            for r in attempts:
                r["state"] = "unknown"
        jobs.append(row)
        rows += attempts
    assert len(jobs) == 8 and report["slots"] == 8 and report["usage"]["new_delegations"] == 8
    return rows, dict(
        jobs=jobs,
        job_overlap=concurrency(jobs),
        model_overlap=concurrency(rows),
        engine_s=report["seconds"],
        engine_integrated=report["integrated"],
    )


def arm(label, side):
    a = root / label
    meta = read(a / "meta.json")
    assert meta["arm"] == side
    grade = read(a / "grade/report.json")
    rows = parent(a)
    summary = dict(
        label=label, agent_s=meta["seconds"], utc=meta["utc"], hidden=grade, cli_exit=meta["exit"]
    )
    parent_effort = "max" if side == "solo" else "medium"
    summary["efforts"] = [r["effort"] for r in rows]
    assert all(
        r["effort"] == parent_effort for r in rows if r.get("status") == "response.completed"
    )
    events = lines(a / "events.jsonl")
    tools = [
        ev["item"]
        for ev in events
        if ev.get("type") == "item.completed" and ev["item"]["type"] == "mcp_tool_call"
    ]
    summary["tools"] = [m["tool"] for m in tools]
    summary["verified"] = any(
        json.loads(m["result"]["content"][0]["text"]).get("verified")
        for m in tools
        if m.get("result")
        and m["tool"] in ("verify", "blood_run")
        and not m["result"].get("isError")
    )
    if side == "solo":
        assert "blood_run" not in summary["tools"]
    else:
        assert summary["tools"].count("blood_run") == 1
    complete = [ev["usage"] for ev in events if ev["type"] == "turn.completed"]
    summary["cli_usage"] = complete
    summary["sse_usage"] = tally(rows)
    summary["reconciled"] = bool(complete) and summary["sse_usage"] == tally(complete)
    summary["parent_requests"] = len(rows)
    if side == "sky":
        more, aux = workers(a, datetime.fromisoformat(meta["utc"]).timestamp())
        summary.update(aux, worker_requests=len(more), worker_totals=tally(more))
        rows += more
    summary["all_usage"] = tally(rows)
    summary["total_s"] = round(meta["seconds"] + grade["seconds"], 3)
    ok = bool(meta["exit"] == 0 and grade.get("integrated") and summary["verified"])
    return dict(
        accepted=ok,
        seconds=summary["total_s"],
        usage=rows,
        unmetered_calls=not summary["reconciled"],
    ), summary


def calculate(data, suffix):
    p = output / (suffix + ".json")
    save(p, data)
    for opts, ext in [(["--markdown"], "md"), ([], "totals.json")]:
        res = subprocess.run(
            [sys.executable, str(scorefile), str(p), *opts], capture_output=True, text=True
        )
        assert res.returncode in (0, 2), res.stderr
        (output / (suffix + "." + ext)).write_text(res.stdout)


def main():
    pair = dict(id="dispatch48", suite="Dispatch48")
    summaries = {}
    for side, label in [("solo", "a2"), ("sky", "b1")]:
        pair[side], summaries[side] = arm(label, side)
    assert all(
        summaries["sky"]["hidden"][k] == summaries["solo"]["hidden"][k]
        for k in ("hash", "hidden_sha256")
    )
    save(output / "evidence.json", summaries)
    probes = {
        k: parent(root / k)
        for k in ["routecheck1", "routecheck2", "a1"]
        if (root / k / "calls.json").exists()
    }
    save(output / "setup-only.json", probes)
    data = {"pairs": [pair], "rates_per_million": rates}
    calculate(data, "paired")
    other = copy.deepcopy(data)
    other["rates_per_million"][W] = {k: 2 * v for k, v in rates[W].items()}
    calculate(other, "peak")
    full = copy.deepcopy(data)
    for m in full["rates_per_million"].values():
        m["cached"] = m["input"]
    calculate(full, "no-discount")
    keys = [
        "arm",
        "role",
        "model",
        "job",
        "n",
        "effort",
        "start",
        "end",
        "status",
        *fields,
        "reasoning_tokens",
        "cache_write_tokens",
    ]
    with (output / "calls.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for side in ["solo", "sky"]:
            for row in pair[side]["usage"]:
                writer.writerow(dict(row, arm=side))
    print((output / "paired.md").read_text())


if __name__ == "__main__":
    main()
