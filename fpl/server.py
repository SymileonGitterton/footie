#!/usr/bin/env python3
"""Tiny local service that lets the footie page ask for a fresh FPL check.

Listens on 127.0.0.1 only; Apache forwards /footie/api/ to it.
  POST /refresh  -> runs update.sh in the background, at most once every
                    MIN_GAP seconds; replies with the current status
  GET  /status   -> {"running": bool, "last_started": iso|null, "last_error": str|null}

Usage: server.py <web directory> [port]
"""
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MIN_GAP = 25          # seconds between FPL checks, however often the page asks
                      # (a little under the page's 30 s, so every page request gets through)
HERE = os.path.dirname(os.path.abspath(__file__))

state = {"running": False, "last_started": None, "last_error": None}
started_mono = 0.0
lock = threading.Lock()


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def run_update(web_dir):
    try:
        p = subprocess.run([os.path.join(HERE, "update.sh"), web_dir], cwd=HERE,
                           capture_output=True, text=True, timeout=300)
        err = None if p.returncode == 0 else (p.stderr or p.stdout).strip()[-500:] or f"exit {p.returncode}"
    except Exception as e:  # timeout or failure to start
        err = str(e)
    with lock:
        state["running"] = False
        state["last_error"] = err


def request_refresh(web_dir):
    global started_mono
    with lock:
        if state["running"]:
            return "running"
        if time.monotonic() - started_mono < MIN_GAP and state["last_started"]:
            return "recent"
        started_mono = time.monotonic()
        state["running"] = True
        state["last_started"] = iso(time.time())
    threading.Thread(target=run_update, args=(web_dir,), daemon=True).start()
    return "started"


class Handler(BaseHTTPRequestHandler):
    web_dir = None

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path.rstrip("/") == "/refresh":
            result = request_refresh(self.web_dir)
            with lock:
                self.reply(200, dict(state, result=result))
        else:
            self.reply(404, {"error": "not found"})

    def do_GET(self):
        if self.path.rstrip("/") == "/status":
            with lock:
                self.reply(200, dict(state))
        else:
            self.reply(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        pass  # keep the journal quiet


def main(web_dir, port="8765"):
    Handler.web_dir = web_dir
    srv = ThreadingHTTPServer(("127.0.0.1", int(port)), Handler)
    print(f"footie refresh service on 127.0.0.1:{port}, publishing to {web_dir}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: server.py <web directory> [port]")
    main(*sys.argv[1:])
