# Spring Coordinator

Coordinate independent local workers through an SQLite task queue with prerequisites, time-limited claims and result handoff.

[![Tests](https://github.com/Cyberstorm007/spring-coordinator/actions/workflows/tests.yml/badge.svg)](https://github.com/Cyberstorm007/spring-coordinator/actions/workflows/tests.yml)

## Install and explore

Spring Coordinator 0.2.0 runs on one computer with Python 3.11+ and SQLite 3.35+. It has no third-party runtime dependencies. Install from the repository with `python -m pip install .` after cloning, or install directly from GitHub.

```sh
python -m pip install "git+https://github.com/Cyberstorm007/spring-coordinator.git@main"
spring-coordinator demo
spring-coordinator dashboard --sample
```

Open the printed loopback URL. The six-job synthetic queue includes ready, running, blocked and completed work. Click a state to filter jobs, search by name, inspect prerequisites or sort by attempts and remaining lease time. Stop the server with Ctrl+C. The sample uses an in-memory database and discards all data on exit.

For live data use `spring-coordinator --db queue.db dashboard` after loading a queue. The dashboard reads state every three seconds. It does not expose worker names, prompts, results or tokens. **Job names and dependencies remain visible.** Use opaque job identifiers. Keep the URL local and do not forward the port. To write a standalone report, append `--export snapshot.html`. The file is static, works offline and will not overwrite an existing file.

## GitHub and Python integrations

Run these commands in a checkout. Use a fresh database path for each import.

```sh
spring-coordinator --db sample.db import-issues examples/issues.json
spring-coordinator --db sample.db summary
python -m examples.worker
```

For an authorized repository, use `gh issue list --state open --json number,title > issues.json` with the optional GitHub CLI. Import that file in place of the fixture. Each issue becomes a job named issue-N. Titles are untrusted prompts, never shell commands. Duplicate job names roll back the batch. The adapter only reads exported files. It does not edit issues or post comments.

In GitHub Actions, write counts to the job summary with `spring-coordinator --db sample.db summary >> "$GITHUB_STEP_SUMMARY"`. This omits job names and content. See the test workflow for a working example.

The async adapter `await run_one(db, worker, handler, seconds=300)` in `spring_coordinator.integrations` runs one coroutine and renews the lease every third of its duration. Return a string. Exceptions release the lease for another attempt. No work returns False. Use cooperative, cancellation-aware handlers, one connection per worker, and idempotent side effects. A blocked event loop can miss renewal. See [the example worker](https://github.com/Cyberstorm007/spring-coordinator/blob/main/examples/worker.py).

### Retry an expired lease

Run the [lease-retry example](examples/retry_expired.py) from a source checkout:

```sh
python -m examples.retry_expired
```

It uses a temporary SQLite queue, one connection per simulated worker, and a controlled clock so no lease wait or external service is needed. Worker B cannot claim the job before worker A's five-second lease expires, then claims it exactly at expiry. A stale result from A is rejected; B finishes the job. The printed JSON shows `final_state: done` and `attempts: 2` without lease tokens. The clock replacement is for this example only; real workers use the actual clock and must discard results from expired leases.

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

Browse [open tasks](https://github.com/Cyberstorm007/spring-coordinator/issues) and propose a change. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Released under the [MIT license](LICENSE).


## Long-running tasks

Run `python3 coordinator.py renew --seconds 600` with a JSON object containing lease on standard input. This requires SQLite 3.35 or newer. Python workers can call `renew(db, token, 600)` periodically before expiry. The returned expires timestamp is at least 600 seconds from now. Renewal never shortens a lease. If renewal fails, stop work and discard the stale result.
