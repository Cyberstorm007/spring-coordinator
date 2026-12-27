# Cyberstorm007 | github.com/Cyberstorm007
"""Local SQLite task queue for cooperating workers."""
from pathlib import Path
import argparse
import json
import secrets
import sqlite3
import time
from graphlib import TopologicalSorter


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS jobs(
      name TEXT PRIMARY KEY, prompt TEXT NOT NULL, owner TEXT,
      token TEXT, expiry INTEGER, result TEXT, attempts INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS deps(job TEXT, prerequisite TEXT,
      PRIMARY KEY(job, prerequisite));
    """)
    return db


def load(db, jobs):
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("supply a nonempty list")
    graph = {}
    for job in jobs:
        name, needs = job["name"], job.get("needs", [])
        if not isinstance(name, str) or not name.strip() or name in graph:
            raise ValueError("invalid or duplicate name")
        if not isinstance(needs, list) or not isinstance(job["prompt"], str):
            raise ValueError("expected a prompt and dependency list")
        graph[name] = needs
    if any(dep not in graph for deps in graph.values() for dep in deps):
        raise ValueError("unknown prerequisite")
    TopologicalSorter(graph).prepare()
    with db:
        db.executemany("INSERT INTO jobs(name,prompt) VALUES(?,?)",
                       [(j["name"], j["prompt"]) for j in jobs])
        db.executemany("INSERT INTO deps VALUES(?,?)",
                       [(j, d) for j in graph for d in graph[j]])
    return {"added": len(jobs)}


def claim(db, worker, seconds=300):
    if not worker.strip() or type(seconds) is not int or seconds < 1:
        raise ValueError("provide a worker and positive lease duration")
    with db:
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        row = db.execute("""
          SELECT name,prompt FROM jobs j WHERE result IS NULL
          AND (expiry IS NULL OR expiry<=?)
          AND NOT EXISTS (SELECT 1 FROM deps d JOIN jobs p ON d.prerequisite=p.name
                          WHERE d.job=j.name AND p.result IS NULL)
          ORDER BY attempts,name LIMIT 1""", (now,)).fetchone()
        if not row:
            return {"job": None}
        token = secrets.token_hex(16)
        db.execute("""UPDATE jobs SET owner=?,token=?,expiry=?,attempts=attempts+1
                      WHERE name=?""", (worker, token, now+seconds, row["name"]))
        inputs = dict(db.execute("""SELECT name,result FROM jobs JOIN deps
                                   ON name=prerequisite WHERE job=?""", (row["name"],)))
        return {"job": row["name"], "prompt": row["prompt"], "inputs": inputs,
                "lease": token, "expires": now+seconds}


def renew(db, token, seconds=300):
    """Ensure a live lease has at least seconds remaining."""
    if type(seconds) is not int or not 1 <= seconds <= 86400:
        raise ValueError("renew for 1 to 86400 seconds")
    with db:
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        row = db.execute("""UPDATE jobs SET expiry=max(expiry,?)
                            WHERE token=? AND expiry>? AND result IS NULL
                            RETURNING expiry""", (now+seconds, token, now)).fetchone()
        if row is None:
            raise ValueError("invalid or expired lease")
        return {"expires": row[0]}


def finish(db, token, result=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        change = db.execute("""UPDATE jobs SET result=?,token=NULL,expiry=NULL,owner=NULL
                            WHERE token=? AND expiry>? AND result IS NULL""",
                            (result, token, time.time()))
        if change.rowcount != 1:
            raise ValueError("invalid or expired lease")
    return {"status": "released" if result is None else "done"}


def status(db):
    return [dict(row) for row in db.execute("""
        SELECT name,attempts,result,
        CASE WHEN result IS NOT NULL THEN 'done' WHEN expiry>? THEN 'running'
        WHEN EXISTS(SELECT 1 FROM deps JOIN jobs p ON prerequisite=p.name
                    WHERE job=j.name AND p.result IS NULL) THEN 'blocked'
        ELSE 'ready' END AS state FROM jobs j ORDER BY name""", (time.time(),))]


def demo():
    db = connect(":memory:")
    with Path(__file__).with_name("example.json").open() as f:
        load(db, json.load(f))
    a, b = claim(db, "reader"), claim(db, "checker")
    finish(db, a["lease"], "4 columns")
    finish(db, b["lease"], "10 rows")
    c = claim(db, "editor")
    finish(db, c["lease"], ", ".join(sorted(c["inputs"].values())))
    return status(db)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", default="queue.db")
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("load").add_argument("file")
    worker = sub.add_parser("claim")
    worker.add_argument("worker")
    worker.add_argument("--seconds", type=int, default=300)
    sub.add_parser("status")
    sub.add_parser("renew").add_argument("--seconds", type=int, default=300)
    sub.add_parser("demo")
    for cmd in ["done", "release"]:
        sub.add_parser(cmd, help="read lease and optional result as JSON from stdin")
    panel = sub.add_parser("dashboard")
    panel.add_argument("--port", type=int, default=0)
    panel.add_argument("--export", type=Path)
    panel.add_argument("--sample", action="store_true")
    sub.add_parser("summary")
    issues = sub.add_parser("import-issues")
    issues.add_argument("file", type=Path)
    a = cli.parse_args()
    try:
        if a.command == "demo":
            output = demo()
        else:
            from .integrations import import_issues, summary
            if a.command == "dashboard":
                from .dashboard import render, serve, snapshot, sample
                if not a.sample and not Path(a.db).is_file():
                    cli.error("queue not found, use --sample or load a queue")
                panel_db = sample() if a.sample else connect(a.db)
                if a.export:
                    with a.export.open("x", encoding="utf-8") as f:
                        f.write(render(snapshot(panel_db)))
                else:
                    serve(panel_db, a.port)
                return
            db = connect(a.db)
            if a.command == "summary":
                print(summary(db))
                return
            if a.command == "import-issues":
                print(json.dumps(import_issues(db, json.loads(a.file.read_text(encoding="utf8")))))
                return
            if a.command == "load":
                with open(a.file) as stream:
                    output = load(db, json.load(stream))
            elif a.command == "claim":
                output = claim(db, a.worker, a.seconds)
            elif a.command == "renew":
                import sys
                output = renew(db, json.load(sys.stdin)["lease"], a.seconds)
            elif a.command == "status":
                output = status(db)
            else:
                import sys
                data = json.load(sys.stdin)
                result = data["result"] if a.command == "done" else None
                if a.command == "done" and not isinstance(result, str):
                    raise ValueError("result must be a string")
                output = finish(db, data["lease"], result)
        print(json.dumps(output, indent=2))
    except (ValueError, TypeError, KeyError, sqlite3.Error, OSError) as error:
        cli.error(str(error))
