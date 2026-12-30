"""Recompile the eight original Sky functions with the current local translator. No model calls."""

import json
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parents[1]))
from bloodsky import engine, plan
from bloodsky.guard import validate
from bloodsky.sky import require


def main():
    jobs = plan.parse(BASE / "fixture")
    hidden = json.loads((BASE / "local/hidden.json").read_bytes())
    path = BASE / "results/worker-inputs"
    remote = {k for k, j in jobs.items() if not j["local"]}
    require(len(jobs) == 48 and set(jobs) == set(hidden), "unexpected fixture")
    require(
        len(remote) == 8 and remote == {p.stem for p in path.glob("*.blood")}, "unexpected workers"
    )
    codes = {}
    for k, j in jobs.items():
        codes[k] = j["local"] or (path / (k + ".blood")).read_text().strip()
        if k in remote:
            validate(codes[k], j["sig"])
        require(len(j["cases"]) == 5 and len(hidden[k]) == 64, "incomplete cases")
        require(len({tuple(a) for a, _ in j["cases"] + hidden[k]}) == 69, "duplicate cases")
    exe, _ = engine.compiler()
    root = Path(tempfile.mkdtemp(dir=BASE / "local", prefix="replay-"))
    print(root)
    for group in ("visible", "hidden"):
        folder = root / group
        folder.mkdir()
        if group == "hidden":
            for k, j in jobs.items():
                j["cases"] = hidden[k]
        report = {}
        engine.check(exe, folder, jobs, codes, report)
        print(group, json.dumps(report))


if __name__ == "__main__":
    main()
