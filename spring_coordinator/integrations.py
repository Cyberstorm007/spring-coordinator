# Cyberstorm007 | github.com/Cyberstorm007
"""Local adapters for GitHub CLI exports, Actions summaries and Python workers."""
import asyncio
from collections import Counter
from . import claim, finish, load, renew, status


def import_issues(db, issues):
    if not isinstance(issues, list) or not issues:
        raise ValueError("expected a nonempty issue list")
    jobs = []
    for row in issues:
        if (not isinstance(row, dict) or type(row.get("number")) is not int
                or row["number"] < 1 or not isinstance(row.get("title"), str)
                or not row["title"].strip() or "pull_request" in row):
            raise ValueError("expected GitHub issues with a positive number and title")
        jobs.append({"name": "issue-" + str(row["number"]), "prompt": row["title"]})
    return load(db, jobs)


def summary(db):
    counts = Counter(row["state"] for row in status(db))
    lines = ["### Spring Coordinator", "", "| State | Jobs |", "| --- | ---: |"]
    for state in ("ready", "running", "blocked", "done"):
        lines.append(f"| {state} | {counts[state]} |")
    return "\n".join(lines)


async def run_one(db, worker, handler, seconds=300):
    """Run one cooperative coroutine. No prompts are interpreted as commands."""
    if type(seconds) is not int or not 1 <= seconds <= 86400:
        raise ValueError("lease length must be 1..86400 seconds")
    job = claim(db, worker, seconds)
    if job["job"] is None:
        return False
    token = job.pop("lease")

    async def heartbeat():
        while True:
            await asyncio.sleep(seconds / 3)
            renew(db, token, seconds)

    async def execute():
        return await handler(job)

    task = asyncio.create_task(execute())
    pulse = asyncio.create_task(heartbeat())
    try:
        await asyncio.wait([task, pulse], return_when=asyncio.FIRST_COMPLETED)
        if pulse.done():
            pulse.result()
        result = task.result()
        if not isinstance(result, str):
            raise TypeError("handler must return a string")
        finish(db, token, result)
        return True
    except BaseException:
        try:
            finish(db, token)
        except ValueError:
            pass  # Already expired or reassigned.
        raise
    finally:
        task.cancel()
        pulse.cancel()
        await asyncio.gather(task, pulse, return_exceptions=True)
