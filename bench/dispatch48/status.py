import json
import sys
from pathlib import Path

for label in sys.argv[1:] or ["a1", "b1"]:
    d = Path("local") / label
    if not d.exists():
        continue

    def load(k):
        return json.loads((d / k).read_text())

    meta = load("meta.json")
    c = load("calls.json") if (d / "calls.json").exists() else []
    events = [
        json.loads(line)
        for line in (d / "events.jsonl").read_text().splitlines()
        if line.startswith("{")
    ]
    tools = [
        (x["item"]["tool"], x["item"]["status"])
        for x in events
        if x.get("item", {}).get("type") == "mcp_tool_call"
    ]
    print(
        label,
        meta.get("seconds", "running"),
        len(c),
        "calls",
        [(x.get("effort"), x.get("usage", {}).get("output_tokens"), x.get("end")) for x in c[-3:]],
        tools[-4:],
        len(list((d / "work/out").glob("*.blood"))),
        "modules",
        len(list(d.glob("runs/*/*/reply.json"))),
        "sky replies",
    )
    if (d / "actions.jsonl").exists():
        print((d / "actions.jsonl").read_text().splitlines()[-1][:240])
    for ev in events[-3:]:
        if "error" in ev["type"] or ev.get("item", {}).get("type") == "agent_message":
            print(str(ev)[:220])
