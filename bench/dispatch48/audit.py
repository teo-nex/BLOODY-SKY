"""Reconcile both ports with the checked source and intercepted costs."""

import shutil
import sys
from pathlib import Path

from runner import BASE, read, save
from score import output, root


def main():
    rows = read(output / "evidence.json")
    for side, item in rows.items():
        label = item["label"]
        run = root / label
        out = run / "work/out"
        destination = output / side
        destination.mkdir(exist_ok=True)
        artifact = run / "grade/candidate"
        assert len(list(out.glob("*.blood"))) == 48
        assert artifact.is_dir()
        assert item["hidden"]["comparisons"] == 3072 and item["hidden"]["integrated"]
        assert item["verified"] and item["reconciled"]
        assert all(v == ("max" if side == "solo" else "medium") for v in item["efforts"])
        for file in artifact.glob("*.blood"):
            assert not file.is_symlink()
            shutil.copyfile(file, destination / file.name)
        for k in ["vm", "native"]:
            doc = read(run / f"grade/{k}.log")
            assert len(doc["choices"]) == 144 and all(
                c["observation"]["ran"] == 1 for c in doc["choices"]
            )
        print(
            side,
            "accepted",
            len(list(out.iterdir())),
            "bodies",
            sum(len(p.read_text().splitlines()) for p in out.iterdir()),
            "lines before packaging",
        )
        if side == "sky":
            report = read(run / "sky.json")
            previous = Path(report["directory"])
            changes = {}
            for key, j in report["jobs"].items():
                f = out / (key + ".blood")
                if j["route"] == "sky":
                    reply = read(previous / key / "reply.json")
                    if reply.get("state") != "SUCCEEDED":
                        changes[key] = "no worker result"
                        continue
                    prev = (Path(reply["candidate"]) / "port.blood").read_text()
                else:
                    sys.path.insert(0, str(BASE.parents[1]))
                    from bloodsky import plan

                    prev = plan.parse(BASE / "fixture")[key]["local"]
                if prev.strip() != f.read_text().strip():
                    changes[key] = "edited by Astra"
            print("parent edits", changes)
            save(output / "repairs.json", changes)
    assert rows["sky"]["hidden"]["hash"] == rows["solo"]["hidden"]["hash"]
    assert all(x["consistent"] for x in rows["sky"]["jobs"])


if __name__ == "__main__":
    main()
