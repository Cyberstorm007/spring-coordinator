# Cyberstorm007 | github.com/Cyberstorm007
import asyncio
import unittest
from unittest.mock import patch
from spring_coordinator import claim, connect, load, status
from spring_coordinator.dashboard import render, sample, snapshot
from spring_coordinator.integrations import import_issues, run_one, summary


class Views(unittest.TestCase):
    def test_states(self):
        rows = snapshot(sample())
        self.assertEqual({r["state"] for r in rows}, {"running","done","ready","blocked"})

    def test_privacy(self):
        db = connect(":memory:")
        load(db, [{"name":"</script><script>bad()", "prompt":"private prompt"}])
        job = claim(db, "private worker")
        html = render(snapshot(db))
        for secret in [job["lease"], "private prompt", "private worker", "</script><script>bad()"]:
            self.assertNotIn(secret, html)

    def test_import(self):
        db = connect(":memory:")
        import_issues(db, [{"number":2,"title":"Secret"}])
        self.assertNotIn("Secret", summary(db))
        self.assertIn("| ready | 1 |", summary(db))
        self.assertEqual(claim(db,"w")["job"], "issue-2")

    def test_rollback(self):
        db = connect(":memory:")
        with self.assertRaises(ValueError):
            import_issues(db, [{"number":1,"title":"ok"}, {}])
        self.assertFalse(status(db))


class Worker(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = connect(":memory:")
        load(self.db, [{"name":"one","prompt":"test"}])

    async def test_success(self):
        async def handle(job):
            self.assertNotIn("lease", job)
            return "ok"
        self.assertTrue(await run_one(self.db,"w",handle))
        self.assertFalse(await run_one(self.db,"w",handle))
        self.assertEqual(status(self.db)[0]["result"],"ok")

    async def test_failure(self):
        async def fail(job):
            raise RuntimeError()
        with self.assertRaises(RuntimeError):
            await run_one(self.db,"w",fail)
        self.assertEqual(status(self.db)[0]["state"],"ready")

    async def test_heartbeat(self):
        async def slow(job):
            await asyncio.sleep(0.6)
            return "done"
        with patch("spring_coordinator.integrations.renew") as renew:
            await run_one(self.db,"w",slow,1)
            renew.assert_called()
