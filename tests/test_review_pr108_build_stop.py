"""Review of PR #108 (ledger item 2212): a build stopped at its limit ends every process it
started, as tests/test_worker_build_limit.py and worker/README.md say, also a child that handles
SIGTERM. `stop_process` returns as soon as the build's own process has exited, so the SIGKILL to
its process group is never sent and such a child runs on."""

from __future__ import annotations

import os
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from support import gonk  # noqa: F401  (puts tools/ on the path)

import worker  # noqa: E402


@unittest.skipIf(os.name == "nt", "process groups and SIGTERM are POSIX")
class AStoppedBuildEndsAllOfIt(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def test_a_child_that_ignores_sigterm_is_ended_too(self):
        beat, pid = self.dir / "beat", self.dir / "pid"
        child = (
            "import os, signal, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            f"open({str(pid)!r}, 'w').write(str(os.getpid()))\n"
            f"while True:\n open({str(beat)!r}, 'a').write('.'); time.sleep(0.05)"
        )
        code = (
            "import subprocess, sys, time\n"
            f"subprocess.Popen([sys.executable, '-c', {child!r}])\n"
            "time.sleep(60)"
        )
        with (
            mock.patch.object(worker, "BUILD_TIMEOUT", 2.0),
            mock.patch.object(worker.Lines, "PATIENCE", 1),
        ):
            found = worker.build_check([sys.executable, "-c", code], self.dir, None)
        self.assertEqual(found.result, "TIMED OUT", found.line)
        self.assertTrue(beat.exists(), "the child never ran, so this shows nothing")
        try:
            size = beat.stat().st_size
            time.sleep(0.5)
            self.assertEqual(beat.stat().st_size, size, "the build's child still runs")
        finally:
            if pid.exists():
                try:
                    os.kill(int(pid.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass


if __name__ == "__main__":
    unittest.main()
