"""Independent integer-cost and overlap checks; no gateway or model access."""

import json
from decimal import Decimal
from pathlib import Path

from score import concurrency

p = Path(__file__).parent / "results"


def read(f):
    return json.loads((p / f).read_bytes(), parse_float=Decimal)


def overlap(rows):
    bounds = sorted(set(t for row in rows for t in (row["start"], row["end"])))
    active = [
        (b - a, len({r["job"] for r in rows if r["start"] <= a and r["end"] >= b}))
        for a, b in zip(bounds, bounds[1:])
    ]
    return dict(peak=max(n for _, n in active), all_eight_s=sum(t for t, n in active if n == 8))


def main():
    assert concurrency([{"start": 13 + i / 10, "end": 27 + i} for i in range(8)]) == {
        "peak": 8,
        "all_eight_s": 13.3,
    }
    assert concurrency([{"start": i, "end": i + 1} for i in range(8)]) == {
        "peak": 1,
        "all_eight_s": 0,
    }
    ev = read("evidence.json")
    for scenario in ["paired", "peak", "no-discount"]:
        dataset = read(scenario + ".json")
        pair = dataset["pairs"][0]
        report = read(scenario + ".totals.json")["Dispatch48"]
        totals = {}
        for arm in ["sky", "solo"]:
            costs = Decimal(0)
            for row in pair[arm]["usage"]:
                rate = dataset["rates_per_million"][row["model"]]
                assert 0 <= row["cached_input_tokens"] <= row["input_tokens"]
                assert not row.get("cache_write_tokens")
                costs += (
                    row["input_tokens"] * rate["input"]
                    - row["cached_input_tokens"] * (rate["input"] - rate["cached"])
                    + row["output_tokens"] * rate["output"]
                )
            totals[arm] = costs / 1000000
            assert totals[arm] == Decimal(report[arm]["estimated_usd"])
        assert totals["solo"] - totals["sky"] == Decimal(report["saved_usd"])
        print(scenario, totals, "saved", report["savings_pct"])
    worker = [r for r in pair["sky"]["usage"] if r["role"] == "worker"]
    assert overlap(worker) == ev["sky"]["model_overlap"]
    assert overlap(ev["sky"]["jobs"]) == ev["sky"]["job_overlap"]
    print("verified", overlap(worker))


if __name__ == "__main__":
    main()
