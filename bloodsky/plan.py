"""Read explicit, bounded inputs. Holdouts and dependency bodies stay local."""

import json
import re

from . import sky
from .local import LIMIT, integer, name, translate
from .sky import require


def unique(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def read(root, filename, limit=32768):
    require(
        re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,100}", filename), "expected a flat filename"
    )
    path = root / filename
    require(
        not path.is_symlink() and path.is_file() and path.stat().st_size <= limit,
        f"missing, linked or oversized: {filename}",
    )
    return path.read_bytes().decode("utf-8")


def bounds(pair):
    return (
        isinstance(pair, list) and len(pair) == 2 and all(map(integer, pair)) and pair[0] <= pair[1]
    )


def parse(root):
    data = json.loads(read(root, "bloodsky.json", 131072), object_pairs_hook=unique)
    tests = json.loads(read(root, "cases.json", 2097152), object_pairs_hook=unique)
    jobs = {}
    require(set(data) == {"jobs"} and 1 <= len(data["jobs"]) <= 128, "expected 1..128 jobs")
    for job in data["jobs"]:
        require(set(job) <= {"id", "file", "args", "deps", "returns"}, "unknown job field")
        key = name(job["id"])
        require(key not in jobs, "duplicate job")
        require(
            isinstance(job["args"], dict) and 1 <= len(job["args"]) <= 8, "expected 1..8 arguments"
        )
        for arg, pair in job["args"].items():
            require(name(arg) and bounds(pair), "invalid argument range")
        deps = job.setdefault("deps", [])
        require(
            isinstance(deps, list)
            and len(set(deps)) == len(deps)
            and all(d in jobs and d not in job["args"] for d in deps),
            "dependencies must be distinct, declared earlier and not shadowed",
        )
        require(job["file"].endswith((".py", ".js", ".ts", ".rs", ".c", ".go")), "source extension")
        job["source"] = read(root, job["file"])
        require(job["source"].strip() and "\0" not in job["source"], "invalid source text")
        params = ", ".join(p + ": i64" for p in job["args"])
        job["sig"] = f"pub fn {key}({params}) -> i64"
        explicit = job.get("returns")
        job["local"] = translate(job, jobs)
        if explicit is not None and job["local"] is not None:
            require(bounds(explicit), "invalid return contract")
            job["returns"] = explicit
        if job["local"] is None:
            require(
                not deps and bounds(job.setdefault("returns", [-LIMIT, LIMIT])),
                "remote jobs must be independent with i64 returns",
            )
            require(len(sky.prompt(job)) <= 1000, "Sky task too large")
            for legacy, field in ((False, "fingerprint"), (True, "old_fingerprint")):
                job[field] = sky.digest(
                    json.dumps(
                        [sky.VERSION, sky.MODEL, sky.prompt(job, legacy=legacy), sky.inputs(job)],
                        sort_keys=True,
                    ).encode()
                )
        table = tests[key]
        require(
            isinstance(table, list) and 1 <= len(table) <= 1000, f"need 1..1000 holdouts for {key}"
        )
        seen = set()
        for args, result in table:
            require(
                isinstance(args, list)
                and len(args) == len(job["args"])
                and all(
                    integer(v) and lo <= v <= hi for v, (lo, hi) in zip(args, job["args"].values())
                )
                and integer(result)
                and job["returns"][0] <= result <= job["returns"][1],
                f"{key}: case outside contract",
            )
            require(tuple(args) not in seen, f"{key}: duplicate input")
            seen.add(tuple(args))
        job["cases"] = table
        jobs[key] = job
    require(set(tests) == set(jobs), "missing or unknown holdouts")
    require(sum(len(j["cases"]) for j in jobs.values()) <= 5000, "5000 case limit")
    return jobs


def summary(jobs):
    return {
        key: {
            "route": "local" if j["local"] else "sky",
            "file": j["file"],
            "deps": j["deps"],
            "args": j["args"],
            "returns": j["returns"],
            "checks": len(j["cases"]),
            "obligations": j.get("obligations", []),
            "source_sha256": sky.digest(j["source"].encode()),
        }
        for key, j in jobs.items()
    }
