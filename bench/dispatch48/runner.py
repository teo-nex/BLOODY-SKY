"""Isolated Codex CLI. Meter only Responses metadata at the local OmniRoute boundary."""

import http.client
import http.server
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent


def read(p):
    return json.loads(p.read_bytes())


def save(p, v):
    p.write_text(json.dumps(v, indent=2, ensure_ascii=False) + "\n")


def launch(arm, label, probe=False):
    a = BASE / "local" / label
    a.mkdir(mode=0o700)
    envdir = a / "profile"
    envdir.mkdir()
    work = a / "work"
    work.mkdir()
    if not probe:
        shutil.copytree(BASE / "fixture", work / "src")
        (work / "out").mkdir()
    sys.path.insert(0, str(Path(os.environ["MRHOME"]).resolve() / "scripts"))
    from omniroute_text import gateway_key

    auth = gateway_key()
    mode = "persistent" if arm == "solo" else "medium"
    route = "codex/gpt-6.3-astra-" + mode
    key = secrets.token_urlsafe(24)
    started = time.monotonic()

    def elapsed():
        return round(time.monotonic() - started, 3)

    lock = threading.Lock()
    calls = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.path != "/" + key + "/v1/responses":
                self.send_error(404)
                return
            raw = self.rfile.read(int(self.headers["content-length"]))
            req = json.loads(raw)
            if (
                req["model"] != route
                or len(calls) >= 30
                or sum((x.get("usage") or {}).get("output_tokens", 0) for x in calls) > 45000
            ):
                self.send_error(403)
                return
            row = {
                "n": len(calls) + 1,
                "start": elapsed(),
                "route": req["model"],
                "requested": req.get("reasoning", {}).get("effort"),
                "bytes": len(raw),
            }
            with lock:
                calls.append(row)
                save(a / "calls.json", calls)
            con = http.client.HTTPConnection("127.0.0.1", 20128, timeout=420)
            try:
                con.request(
                    "POST",
                    "/v1/responses",
                    raw,
                    {
                        "Authorization": "Bearer " + auth,
                        "Content-Type": "application/json",
                        "Accept": "text/event-stream",
                        "Accept-Encoding": "identity",
                    },
                )
                res = con.getresponse()
                row["http"] = res.status
                self.send_response(res.status)
                self.send_header("Content-Type", res.getheader("Content-Type", "text/event-stream"))
                self.send_header("Connection", "close")
                self.end_headers()
                for line in res:
                    if line.startswith(b"data:"):
                        try:
                            obj = json.loads(line[5:])
                            if obj.get("type") in (
                                "response.completed",
                                "response.failed",
                                "response.incomplete",
                            ):
                                r = obj["response"]
                                row.update(
                                    response=r.get("model"),
                                    effort=(r.get("reasoning") or {}).get("effort"),
                                    usage=r.get("usage"),
                                    status=obj["type"],
                                    id=r.get("id"),
                                )
                            if obj.get("type") == "error":
                                row["error"] = str(obj.get("code"))[:70]
                        except (ValueError, TypeError, KeyError):
                            pass
                    try:
                        self.wfile.write(line)
                    except (BrokenPipeError, ConnectionResetError):
                        if not row.get("status"):
                            row["client_closed"] = True
            except Exception as exc:
                row["error"] = type(exc).__name__
            finally:
                con.close()
                row["end"] = elapsed()
                with lock:
                    save(a / "calls.json", calls)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    py = sys.executable
    server = BASE / "server.py"
    effort = "max" if arm == "solo" else "medium"
    cfg = f'''model_provider = "omnimeter"
model = "{route}"
model_reasoning_effort = "{effort}"
approval_policy = "never"
sandbox_mode = "read-only"
[model_providers.omnimeter]
name = "OmniRoute"
base_url = "http://127.0.0.1:{srv.server_port}/{key}/v1"
wire_api = "responses"
request_max_retries = 1
stream_max_retries = 1
stream_idle_timeout_ms = 480000
[projects."{work}"]
trust_level = "trusted"
[mcp_servers.dispatch]
command = "{py}"
args = ["{server}", "{arm}", "{a}"]
tool_timeout_sec = 800
startup_timeout_sec = 30
'''
    for tool in (
        ["ping"]
        if probe
        else ["submit", "verify", "sources"] + (["blood_plan", "blood_run"] if arm == "sky" else [])
    ):
        cfg += f'[mcp_servers.dispatch.tools.{tool}]\napproval_mode="approve"\n'
    (envdir / "config.toml").write_text(cfg)
    env = {
        k: os.environ[k]
        for k in ("HOME", "PATH", "USER", "TMPDIR", "LANG", "SHELL", "LOGNAME")
        if k in os.environ
    }
    env.update(CODEX_HOME=str(envdir), DO_NOT_TRACK="1", NO_COLOR="1")
    cmd = [
        shutil.which("codex"),
        "exec",
        "--ephemeral",
        "--json",
        "--no-subagents",
        "--no-read-memories",
        "--skip-git-repo-check",
        "--web-search",
        "disabled",
        "--sandbox",
        "read-only",
        "-C",
        str(work),
        "-",
    ]
    prompt = (
        "Call dispatch ping exactly once using MCP, then reply with its text only. No shell."
        if probe
        else (BASE / (arm + ".txt")).read_text()
    )
    start = elapsed()
    save(
        a / "meta.json",
        dict(
            utc=datetime.now(timezone.utc).isoformat(),
            arm=arm,
            route=route,
            start=start,
            probe=probe,
        ),
    )
    with (a / "events.jsonl").open("wb") as out, (a / "stderr.log").open("wb") as err:
        proc = subprocess.Popen(
            cmd,
            cwd=work,
            env=env,
            stdin=subprocess.PIPE,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
        try:
            proc.communicate(prompt.encode(), timeout=120 if probe else 1200)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=12)
        finally:
            meta = read(a / "meta.json")
            meta.update(seconds=round(elapsed() - start, 3), exit=proc.poll())
            save(a / "meta.json", meta)
            srv.shutdown()
            (envdir / "config.toml").write_text("# Ephemeral loopback endpoint expired.\n")
    print(label, meta, len(calls), flush=True)


if __name__ == "__main__":
    launch(sys.argv[1], sys.argv[2], len(sys.argv) > 3)
