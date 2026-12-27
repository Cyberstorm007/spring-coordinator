# Cyberstorm007 | github.com/Cyberstorm007
"""Loopback dashboard. Read-only projections omit prompts, tokens and results."""
import json
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from . import connect, claim, finish, load


def sample():
    db = connect(":memory:")
    graph = {"fetch": [], "schema": ["fetch"], "counts": ["fetch"],
             "quality": ["schema"], "publish": ["quality", "counts"], "archive": ["publish"]}
    load(db, [dict(name=k, prompt="example", needs=v) for k, v in graph.items()])
    finish(db, claim(db, "reader")["lease"], "ok")
    claim(db, "counter", 3600)
    return db


def snapshot(db):
    now = time.time()
    with db:
        db.execute("BEGIN")
        rows = db.execute("SELECT name, attempts, expiry, result IS NOT NULL AS done FROM jobs ORDER BY name").fetchall()
        links = db.execute("SELECT job, prerequisite FROM deps ORDER BY prerequisite").fetchall()
    done = {r["name"] for r in rows if r["done"]}
    parents = {r["name"]: [] for r in rows}
    for job, parent in links:
        parents[job].append(parent)
    output = []
    for row in rows:
        name = row["name"]
        waiting = [p for p in parents[name] if p not in done]
        remaining = max(0, (row["expiry"] or 0) - now)
        state = "done" if name in done else "running" if remaining else "blocked" if waiting else "ready"
        output.append(dict(name=name, state=state, needs=parents[name], waiting=waiting,
                           attempts=row["attempts"], seconds=round(remaining, 1)))
    return output


def render(rows, live=False):
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    data = json.dumps(rows).replace("<", r"\u003c")
    return template.replace("__LIVE__", json.dumps(live)).replace("__ROWS__", data)


def server(db, port=0):
    path = "/" + secrets.token_urlsafe(24) + "/"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                self.send_error(403)
                return
            if self.path not in (path, path+"jobs"):
                self.send_error(404)
                return
            rows = snapshot(db)
            page = self.path == path
            payload = (render(rows, True) if page else json.dumps(rows)).encode()
            self.send_response(200)
            self.send_header("Content-Type", ("text/html" if page else "application/json")+"; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    http = HTTPServer(("127.0.0.1", port), Handler)
    return http, f"http://127.0.0.1:{http.server_port}{path}"


def serve(db, port):
    with_server, url = server(db, port)
    with with_server:
        print(url, flush=True)
        try:
            with_server.serve_forever()
        except KeyboardInterrupt:
            pass
