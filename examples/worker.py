# Cyberstorm007 | github.com/Cyberstorm007
"""Run with python -m examples.worker from the source tree."""
import asyncio
from spring_coordinator import connect, status
from spring_coordinator.integrations import import_issues, run_one


async def classify(job):
    return "documentation" if "document" in job["prompt"].lower() else "triage"


async def main():
    db = connect(":memory:")
    import_issues(db, [{"number": 12, "title": "Document the API"}])
    await run_one(db, "example", classify)
    print(status(db))


if __name__ == "__main__":
    asyncio.run(main())
