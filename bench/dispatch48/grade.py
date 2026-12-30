"""Private reference pass: both CLI processes finish before any hidden result is returned."""

import hashlib
import sys
import time

from runner import BASE, read, save

sys.path.insert(0, str(BASE.parents[1]))
from bloodsky import engine, plan


def hash_tree(folder):
    h = hashlib.sha256()
    for p in sorted(folder.iterdir()):
        if p.is_file():
            h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def grade(label):
    a = BASE / "local" / label
    assert "exit" in read(a / "meta.json")
    assert hash_tree(a / "work/src") == hash_tree(BASE / "fixture")
    jobs = plan.parse(BASE / "fixture")
    hidden = read(BASE / "local/hidden.json")
    assert len(jobs) == 48 and set(jobs) == set(hidden)
    folder = a / "grade"
    folder.mkdir()
    result = {
        "label": label,
        "hash": hash_tree(a / "work/src"),
        "port_sha256": hash_tree(a / "work/out"),
        "hidden_sha256": hashlib.sha256((BASE / "local/hidden.json").read_bytes()).hexdigest(),
        "integrated": False,
        "modules": len(list((a / "work/out").glob("*.blood"))),
    }
    start = time.monotonic()
    try:
        codes = {}
        for k, j in jobs.items():
            seen = set()
            for args, value in j["cases"] + hidden[k]:
                assert len(args) == len(j["args"]) and tuple(args) not in seen
                assert all(lo <= x <= hi for x, (lo, hi) in zip(args, j["args"].values()))
                assert j["returns"][0] <= value <= j["returns"][1]
                seen.add(tuple(args))
            assert len(hidden[k]) == 64 and len(seen) == 69
            j["cases"] = hidden[k]
            codes[k] = (a / "work/out" / (k + ".blood")).read_text()
            assert codes[k].startswith(j["sig"] + " {")
        engine.check(engine.compiler()[0], folder, jobs, codes, result)
    except Exception as exc:
        result["error"] = str(exc)
    finally:
        result["seconds"] = round(time.monotonic() - start, 3)
        save(folder / "report.json", result)
        print(label, result, flush=True)


if __name__ == "__main__":
    for label in sys.argv[1:]:
        grade(label)
