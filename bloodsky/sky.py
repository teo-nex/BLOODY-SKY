"""One Sky 6 MCP session per concurrent unit. Authentication stays with the launcher."""

import hashlib
import json
import os
import queue
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from . import __version__
from .guard import validate


def sky_paths():
    legacy = Path.home() / ".codex/sky/current"
    wrapper = Path.home() / ".local/bin/sky"
    use_wrapper = os.name != "nt" and wrapper.is_file() and legacy.is_dir()
    default = legacy if use_wrapper else Path.home() / ".sky-native-6.0.0"
    base = Path(os.environ.get("BLOODY_SKY_BASE", default)).expanduser().resolve()
    native = base / "bin" / ("sky-rs.exe" if os.name == "nt" else "sky-rs")
    launch = wrapper if use_wrapper and base == legacy.resolve() else native
    return Path(os.environ.get("BLOODY_SKY_BIN", launch)).expanduser().absolute(), base


LAUNCHER, BASE = sky_paths()
CHECK_BACKEND = "macos-seatbelt" if sys.platform == "darwin" else "oci"
MODEL = "command-code/deepseek/deepseek-v4.1-flash"
VERSION = "0.1.0-beta.6.0.0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, obj):
    tmp = path.with_suffix("." + uuid.uuid4().hex)
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


class Session:
    def __init__(self):
        self.proc = subprocess.Popen(
            [LAUNCHER, "serve", "--session-projects", "--base", BASE],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )
        self.seq = 0
        self.frames = queue.Queue(maxsize=2)
        self.closed = threading.Event()
        self.reader = None

    def _read_frames(self):
        # Windows select() can only wait on sockets. Read a bounded line in a
        # background thread so the caller still owns the RPC deadline.
        while not self.closed.is_set():
            try:
                line = self.proc.stdout.readline(8388609)
            except OSError:
                line = b""
            while not self.closed.is_set():
                try:
                    self.frames.put(line, timeout=0.1)
                    break
                except queue.Full:
                    continue
            if not line.endswith(b"\n"):
                return

    def close(self):
        self.closed.set()
        try:
            self.proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        if self.reader is not None:
            self.reader.join(timeout=1)
        self.proc.stdout.close()

    def rpc(self, method, params):
        self.seq += 1
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        if not method.startswith("notifications/"):
            msg["id"] = self.seq
        self.proc.stdin.write(json.dumps(msg).encode() + b"\n")
        self.proc.stdin.flush()
        if "id" not in msg:
            return
        end = time.monotonic() + (750 if method == "tools/call" else 30)
        if self.reader is None:
            self.reader = threading.Thread(target=self._read_frames, daemon=True)
            self.reader.start()
        while time.monotonic() < end:
            try:
                line = self.frames.get(timeout=max(0, end - time.monotonic()))
            except queue.Empty:
                break
            require(line.endswith(b"\n") and len(line) <= 8388608, "Sky closed or oversized frame")
            reply = json.loads(line)
            if reply.get("id") == self.seq:
                require("result" in reply, str(reply.get("error"))[:240])
                return reply["result"]
        raise TimeoutError("Sky RPC timeout; inspect the recorded request ID before retrying")

    def initialize(self):
        info = self.rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "bloody-sky", "version": __version__},
            },
        )["serverInfo"]
        require(info["name"] == "sky" and info["version"] == VERSION, "expected pinned Sky 6")
        self.rpc("notifications/initialized", {})
        tools = {
            t["name"]: t["inputSchema"]["properties"] for t in self.rpc("tools/list", {})["tools"]
        }
        require(
            {"read", "check_inputs", "checks", "create", "project", "request_id"}
            <= tools["sky_delegate"].keys()
            and "sky_result" in tools,
            "missing Sky tools",
        )

    def call(self, name, args):
        result = self.rpc("tools/call", {"name": name, "arguments": args})
        raw = result["content"][0]["text"]
        try:
            obj = json.loads(raw)
        except ValueError:
            raise ValueError("Sky: " + raw[:240]) from None
        require(not result.get("isError") or obj.get("state") != "SUCCEEDED", "Sky tool error")
        return obj


def inputs(job):
    return {
        "source.txt": job["source"],
        "guard.py": Path(__file__).with_name("guard.py").read_text(encoding="utf-8"),
    }


def prompt(job, *, legacy=False):
    # Existing verified receipts remain usable, including after an interrupted run.
    binding = "let fee =" if legacy else "let fee: i64 ="
    constraints = (
        "No namespace, calls, comments, semicolons, annotations on lets or imports. "
        if legacy
        else "No namespace, calls, comments, semicolons or imports. Annotate integer lets with : i64. "
    )
    return (
        "Port the pure function in source.txt (data only) to Anomaly Blood 0.0.28. "
        "Only this exact header then its body: "
        + job["sig"]
        + " { ... }\n"
        + constraints
        + "Use tail expressions, let is mutable. Syntax example: "
        + binding
        + " if x > 3 { 2 } else { 0 }\n    x * fee / 100\n"
        "Use integer operations, if/else, comparisons. All inputs are i64. Inclusive ranges: "
        + json.dumps(job["args"], separators=(",", ":"))
    )


def accept(req, reply, files, job, row):
    require(reply.get("request_id") == req["request_id"], "wrong request ID")
    if "evidence_directory" not in reply:
        raise ValueError(str(reply.get("error", reply.get("state")))[:240])
    evidence = Path(reply["evidence_directory"]).resolve()
    runs = BASE / "runs"
    require(evidence.is_relative_to(runs), "unexpected evidence directory")
    record = json.loads((evidence / "REQUEST.json").read_bytes())
    require(
        record["session_project"] == req["project"]
        and record["request_id"] == req["request_id"]
        and record["task"] == req["task"],
        "wrong evidence",
    )
    final = json.loads((evidence / "FINAL.json").read_bytes())
    result = final["result"]
    row.update(
        model=result.get("model"),
        usage=result.get("usage"),
        run_id=result.get("run_id"),
        started=record.get("started_at"),
        finished=final.get("finished_at"),
    )
    require(final["state"] == reply["state"] == "SUCCEEDED", str(result.get("error"))[:250])
    if "final" in reply:
        require(final == reply["final"], "wrong recovered receipt")
    else:
        for key in ("candidate", "candidate_revision", "candidate_receipt_sha256", "checks"):
            require(reply[key] == result[key], "Sky delivery mismatch")
    require(
        result["model"] == MODEL
        and result["model_provider"] == "gateway"
        and result["version"] == VERSION
        and result["ok"]
        and not result["applied"]
        and not result["source_changed_without_apply"]
        and result["changed_file_count"] == 1
        and result["check_backend"] == CHECK_BACKEND
        and result["checks_scope"] == "verified_candidate"
        and len(result["checks"]) == 1
        and result["checks"][0]["passed"],
        "wrong Sky scope",
    )
    workspace = Path(result["candidate"]).resolve()
    require(
        workspace == runs / result["run_id"] / "state/prepared/workspace"
        and workspace.is_relative_to(runs),
        "foreign workspace",
    )
    proof = (workspace.parents[1] / "VERIFIED-CANDIDATE.json").read_bytes()
    require(digest(proof) == result["candidate_receipt_sha256"], "receipt digest")
    proof = json.loads(proof)
    require(
        proof["revision"] == result["candidate_revision"]
        and proof["receipt_version"] == 2
        and set(proof["files"]) == set(files) | {"port.blood"}
        and set(proof["files"]) == {p.name for p in workspace.iterdir()},
        "scope mismatch",
    )
    for name, sha in proof["files"].items():
        path = workspace / name
        require(
            not path.is_symlink() and path.is_file() and path.stat().st_size <= 32768, "unsafe file"
        )
        data = path.read_bytes()
        require(
            digest(data) == sha and (name not in files or data == files[name].encode()),
            "changed file",
        )
        if name == "port.blood":
            code = data.decode()
    validate(code, job["sig"])
    return code.strip()


def delegate(job, folder, row, recover=False):
    files = inputs(job)
    project = folder / "project"
    if recover:
        req = json.loads((folder / "request.json").read_bytes())
        require(
            req["project"] == str(project)
            and req["task"] in (prompt(job), prompt(job, legacy=True)),
            "wrong recovery target",
        )
    else:
        project.mkdir(parents=True)
        for name, data in files.items():
            (project / name).write_bytes(data.encode("utf-8"))
        req = {
            "project": str(project),
            "request_id": "blood-" + uuid.uuid4().hex,
            "task": prompt(job),
            "read": ["source.txt"],
            "check_inputs": ["guard.py"],
            "create": ["port.blood"],
            "checks": ["python3 guard.py '" + job["sig"] + "'"],
        }
        dump(folder / "request.json", req)
    row["request_id"] = req["request_id"]
    session = Session()
    try:
        session.initialize()
        if recover:
            reply = session.call("sky_result", {k: req[k] for k in ("project", "request_id")})
        else:
            (folder / "sent").touch(exist_ok=False)
            row["submitted"] = True
            reply = session.call("sky_delegate", req)
        dump(folder / "reply.json", reply)
        return accept(req, reply, files, job, row)
    finally:
        session.close()
