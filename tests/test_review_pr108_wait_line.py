"""Review of PR #108 (ledger item 2212), round 2: only a wait for the build's turn at the shared
test stack is not counted against its hour. `BUILD_WAITS` matches `waiting for it` anywhere in the
last line, so a line from any tool the build runs that says so (a database coming up, the agent's
own tests) stops the build's clock, and a build that hangs there runs on to the wait limit
instead."""

from __future__ import annotations

import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from support import gonk  # noqa: F401  (puts tools/ on the path)

import worker  # noqa: E402

RESULT = 'AGENT-BUILD-RESULT {"status": "pass"}'
NOT_ITS_TURN = "postgres: server starting, waiting for it to accept connections"


class OnlyAWaitForItsTurnIsNotCounted(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def test_a_line_that_is_no_wait_for_its_turn_does_not_stop_the_clock(self):
        code = f"import time\nprint('''{NOT_ITS_TURN}''')\ntime.sleep(10)\nprint('''{RESULT}''')"
        start = time.monotonic()
        with (
            mock.patch.object(worker, "BUILD_TIMEOUT", 1.0),
            mock.patch.object(worker, "BUILD_WAIT_LIMIT", 30.0),
            mock.patch.object(worker.Lines, "PATIENCE", 1),
        ):
            found = worker.build_check([sys.executable, "-u", "-c", code], self.dir, None)
        self.assertEqual(found.result, "TIMED OUT", found.line)
        self.assertLess(time.monotonic() - start, 8, "its own time ran uncounted")


if __name__ == "__main__":
    unittest.main()
