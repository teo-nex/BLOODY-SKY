"""CLI and line-delimited stdio MCP. The server is pinned to one source folder."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__, engine, plan, sky
from .sky import require


def public(result):
    if "run" not in result:
        return result
    return {k: v for k, v in result.items() if k != "jobs"} | {
        "routes": {k: v["route"] for k, v in result["jobs"].items()}
    }


def serve(root, opts):
    approved = plan.parse(root)
    allowed = [x for x in opts["allow"]]
    remaining = opts["budget"]
    definitions = {
        "blood_plan": "Inspect routes, checks and required Sky delegations without submitting.",
        "blood_run": "Port the pinned project using the remaining preauthorized budget. Verify via Blood.",
    }
    tools = [
        {
            "name": k,
            "description": v,
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        }
        for k, v in definitions.items()
    ]
    for line in sys.stdin:
        ident = None
        try:
            msg = json.loads(line)
            if "id" not in msg:
                continue
            ident = msg["id"]
            method = msg["method"]
            if method == "initialize":
                protocol = msg["params"].get("protocolVersion")
                if protocol not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
                    protocol = "2025-06-18"
                result = {
                    "protocolVersion": protocol,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "bloody-sky", "version": __version__},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": tools}
            elif method == "tools/call":
                name = msg["params"]["name"]
                require(
                    name in definitions and msg["params"].get("arguments", {}) == {},
                    "unknown tool or arguments",
                )
                try:
                    dry = name == "blood_plan"
                    data = engine.execute(
                        root,
                        **dict(opts, allow=allowed, budget=remaining),
                        dry=dry,
                        approved=approved,
                    )
                    remaining -= data.get("usage", {}).get("new_delegations", 0)
                    payload = dict(public(data), remaining=remaining)
                except (
                    ValueError,
                    OSError,
                    LookupError,
                    TypeError,
                    subprocess.SubprocessError,
                    SyntaxError,
                    AttributeError,
                ) as exc:
                    payload = {"error": str(exc)[:500]}
                result = {
                    "content": [{"type": "text", "text": json.dumps(payload)}],
                    "isError": "error" in payload,
                }
            else:
                print(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": ident,
                            "error": {"code": -32601, "message": "unknown method"},
                        }
                    ),
                    flush=True,
                )
                continue
            out = {"jsonrpc": "2.0", "id": ident, "result": result}
        except (
            ValueError,
            OSError,
            LookupError,
            TypeError,
            subprocess.SubprocessError,
            SyntaxError,
            AttributeError,
        ) as exc:
            out = {
                "jsonrpc": "2.0",
                "id": ident,
                "error": {"code": -32602, "message": str(exc)[:300]},
            }
        print(json.dumps(out), flush=True)


def main():
    parser = argparse.ArgumentParser(prog="bloody-sky")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    commands = parser.add_subparsers(dest="command", required=True)
    stats = commands.add_parser("telemetry", help="read Sky 6 telemetry without uploading")
    stats.add_argument(
        "action", choices=["status", "preview", "local", "diagnose"], nargs="?", default="status"
    )
    project_args = argparse.ArgumentParser(add_help=False)
    project_args.add_argument("project", type=Path)
    project_args.add_argument(
        "--budget", type=int, default=0, help="maximum new Sky jobs, not model attempts"
    )
    project_args.add_argument("--jobs", dest="slots", type=int, default=2)
    project_args.add_argument("--allow-sky", dest="allow", nargs="+", default=[], metavar="ID")
    group = project_args.add_mutually_exclusive_group()
    group.add_argument("--fresh", action="store_true", help="ignore existing results")
    group.add_argument(
        "--resume", metavar="RUN_ID", help="recover from the same Sky requests, no new jobs"
    )
    for name in ("plan", "run", "mcp"):
        commands.add_parser(name, parents=[project_args])
    opts = vars(parser.parse_args())
    command = opts.pop("command")
    try:
        if command == "telemetry":
            return subprocess.run(
                [sky.LAUNCHER, "telemetry", opts["action"], "--base", sky.BASE],
                check=False,
                timeout=60,
            ).returncode
        project = opts.pop("project").resolve()
        if command == "mcp":
            require(not (opts["fresh"] or opts["resume"]), "use the CLI for fresh mode or recovery")
            return serve(project, opts)
        data = engine.execute(project, **opts, dry=command == "plan")
        print(json.dumps(public(data), indent=2))
        return int("error" in data)
    except (
        ValueError,
        OSError,
        LookupError,
        TypeError,
        subprocess.SubprocessError,
        SyntaxError,
        AttributeError,
    ) as exc:
        print(json.dumps({"error": str(exc)[:500]}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
