# Cyberstorm007 | github.com/Cyberstorm007
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import coordinator as c


class Queue(unittest.TestCase):
    def setUp(self):
        self.db = c.connect(":memory:")
        self.tasks = [{"name": "a", "prompt": "count"}]

    def test_dependencies(self):
        self.assertEqual(c.demo()[-1]["result"], "10 rows, 4 columns")

    def test_expiry(self):
        c.load(self.db, self.tasks)
        with patch("time.time", return_value=1):
            first = c.claim(self.db, "first", 1)
        second = c.claim(self.db, "second")
        with self.assertRaises(ValueError):
            c.finish(self.db, first["lease"], "stale")
        c.finish(self.db, second["lease"], "ok")
        self.assertIsNone(c.claim(self.db, "third")["job"])

    def test_release(self):
        c.load(self.db, self.tasks)
        c.finish(self.db, c.claim(self.db, "one")["lease"])
        self.assertEqual(c.claim(self.db, "two")["job"], "a")

    def test_graph(self):
        for needs in [["a"], ["missing"]]:
            with self.assertRaises(ValueError):
                c.load(self.db, [dict(self.tasks[0], needs=needs)])

    def test_concurrent(self):
        with tempfile.TemporaryDirectory() as d:
            path = d + "/queue.db"
            db = c.connect(path)
            c.load(db, self.tasks)
            db.close()
            def worker(name):
                conn = c.connect(path)
                try:
                    return c.claim(conn, name)["job"]
                finally:
                    conn.close()
            with ThreadPoolExecutor(4) as pool:
                self.assertEqual(list(pool.map(worker, "abcd")).count("a"), 1)


class AdditionalCoverage(unittest.TestCase):
    def test_heartbeat(self):
        db = c.connect(":memory:")
        c.load(db, [{"name":"x","prompt":"x"}])
        with patch("time.time", return_value=100):
            job = c.claim(db, "first", 30)
            self.assertEqual(c.renew(db, job["lease"], 60)["expires"], 160)
            self.assertEqual(c.renew(db, job["lease"], 10)["expires"], 160)
        with patch("time.time", return_value=160):
            with self.assertRaises(ValueError):
                c.renew(db, job["lease"])
            self.assertEqual(c.claim(db, "second")["job"], "x")

    def test_completed(self):
        db = c.connect(":memory:")
        c.load(db, [{"name":"x","prompt":"x"}])
        token = c.claim(db, "worker")["lease"]
        c.finish(db, token, "done")
        with self.assertRaises(ValueError):
            c.renew(db, token)
