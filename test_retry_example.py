"""Regression coverage for the synthetic retry example."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from examples.retry_expired import main, retry_expired


EXPECTED = {
    "worker_a_claimed": "example-job",
    "worker_b_before_expiry": None,
    "worker_b_after_expiry": "example-job",
    "stale_result_rejected": True,
    "final_state": "done",
    "attempts": 2,
    "result": "completed by worker B",
}


class RetryExample(unittest.TestCase):
    def test_retry_at_lease_boundary(self):
        self.assertEqual(retry_expired(), EXPECTED)

    def test_output_never_includes_leases(self):
        output = io.StringIO()
        with patch("spring_coordinator.secrets.token_hex",
                   side_effect=["synthetic-first-lease", "synthetic-second-lease"]):
            with redirect_stdout(output):
                main()
        self.assertEqual(json.loads(output.getvalue()), EXPECTED)
        self.assertNotIn("synthetic-first-lease", output.getvalue())
        self.assertNotIn("synthetic-second-lease", output.getvalue())
