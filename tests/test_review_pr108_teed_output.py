"""Review of PR #108 (ledger item 2212), review 2 of 2: a build that ends in time is read as
before. `run_build` sends SIGKILL to the build's process group as soon as its own process has
exited, before its output is read to the end, so what a process of that group still had to write
is lost. A build that keeps a log of its output (`exec > >(tee -a build.log) 2>&1`) prints its
`AGENT-BUILD-RESULT` and exits 0; `tee` is killed before it passes the line on, and the build that
passed is read as `FAIL ... printed no AGENT-BUILD-RESULT line`. Before the change `run_check` read
the output to its end, and the build passed."""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from worker_support import git, worker

CHANGE = "add-widget"
# A build script that keeps a log of its own output as well as printing it.
BUILD = (
    'exec > >(tee -a "$0") 2>&1\n'
    "echo compiling\n"
    "echo tests\n"
    'echo \'AGENT-BUILD-RESULT {"status": "pass"}\'\n'
)


@unittest.skipIf(os.name == "nt" or not shutil.which("bash"), "a bash build")
class ABuildThatEndsInTimeIsReadToTheEnd(unittest.TestCase):
    def test_a_build_that_logs_through_a_filter_passes(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        tree = Path(folder.name) / "tree"
        tree.mkdir()
        git("init", "-q", cwd=tree)
        (tree / "README").write_text("a tree\n")
        git("add", "README", cwd=tree)
        git("commit", "-q", "-m", "one", cwd=tree)
        log = Path(folder.name) / "build.log"
        table = worker.load_story({"build": ["bash", "-c", BUILD, str(log)]}, "test")
        ws = SimpleNamespace(path=tree, branch="story/add-widget")
        build = {c.name: c for c in worker.story_checks(ws, CHANGE, "main", table)}["build"]
        self.assertEqual(build.result, "pass", build.line)


if __name__ == "__main__":
    unittest.main()
