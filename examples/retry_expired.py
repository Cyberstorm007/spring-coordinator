"""Offline simulation: python -m examples.retry_expired from the checkout."""
import json
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from spring_coordinator import claim, connect, finish, load, status


def retry_expired():
    # Each worker uses its own connection to the same disposable queue.
    with TemporaryDirectory() as directory:
        path = Path(directory) / "queue.db"
        with closing(connect(path)) as worker_a, closing(connect(path)) as worker_b:
            load(worker_a, [{"name": "example-job", "prompt": "synthetic work"}])

            # Replace the queue's clock only for this simulation, not in real
            # workers. Advancing it avoids waiting for the lease to expire.
            with patch("spring_coordinator.time") as clock:
                clock.time.return_value = 100
                first = claim(worker_a, "worker-a", seconds=5)

                clock.time.return_value = 104
                before = claim(worker_b, "worker-b", seconds=5)

                clock.time.return_value = 105
                second = claim(worker_b, "worker-b", seconds=5)
                try:
                    finish(worker_a, first["lease"], "stale result")
                except ValueError:
                    stale_rejected = True
                else:
                    stale_rejected = False

                finish(worker_b, second["lease"], "completed by worker B")
                final = status(worker_b)[0]

            # Select only synthetic, non-secret fields. Never print the claim.
            return {
                "worker_a_claimed": first["job"],
                "worker_b_before_expiry": before["job"],
                "worker_b_after_expiry": second["job"],
                "stale_result_rejected": stale_rejected,
                "final_state": final["state"],
                "attempts": final["attempts"],
                "result": final["result"],
            }


def main():
    print(json.dumps(retry_expired(), indent=2))


if __name__ == "__main__":
    main()
