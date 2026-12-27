# Spring Coordinator

Coordinate independent local workers through an SQLite task queue with prerequisites, time-limited claims and result handoff.

[![Tests](https://github.com/Cyberstorm007/spring-coordinator/actions/workflows/tests.yml/badge.svg)](https://github.com/Cyberstorm007/spring-coordinator/actions/workflows/tests.yml)

## Run the offline example

Use Python 3.11 or newer. All dependencies are in the standard library. Download and extract the source or use Git.

```sh
git clone https://github.com/Cyberstorm007/spring-coordinator.git
cd spring-coordinator
python3 coordinator.py demo
python3 -m unittest -v
```

Compare the output with [report.json](report.json). Run `python3 coordinator.py --help` for all commands.

## Local worker protocol

The demo uses three simulated workers with canned results and an in-memory database. Workers supply their own computation. There is no model provider, remote account access or quota sharing.

```sh
python3 coordinator.py load example.json
python3 coordinator.py status
python3 coordinator.py claim reader --seconds 300
```

Read the prompt and inputs from the claim. To finish, run `python3 coordinator.py done` and supply one JSON object on stdin, then EOF. Substitute the lease from the claim locally.

```json
{"lease":"REPLACE_LOCALLY","result":"4 columns"}
```

Claim the second job and return its row count. The summary job becomes ready once both results exist. A null job means nothing is currently ready. Use `release` with just the lease field on stdin to give work back. Use a new file with `--db other.db` before the command to start another queue.

## Worker API

```python
import coordinator as queue
db = queue.connect("queue.db")
job = queue.claim(db, "counter", 60)
if job["job"]:
    print(job["job"], job["inputs"])
    queue.finish(db, job["lease"])  # release without completing
```

One connection per worker on the same trusted host. Claims serialize in SQLite. Expired tasks can run again, so make handlers idempotent. Prompts are data. Do not execute arbitrary commands from them. Keep queue.db and lease values private. There is no network authentication or automatic worker launch.

## Development

Add a heartbeat to renew active leases and a regression test for stale renewals. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Released under the [MIT license](LICENSE).


## Long-running tasks

Run `python3 coordinator.py renew --seconds 600` with a JSON object containing lease on standard input. This requires SQLite 3.35 or newer. Python workers can call `renew(db, token, 600)` periodically before expiry. The returned expires timestamp is at least 600 seconds from now. Renewal never shortens a lease. If renewal fails, stop work and discard the stale result.
