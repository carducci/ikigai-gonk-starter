"""Review of starter PR 111: a story's checkpoint pushes its branch, never a commit HEAD holds off
it. Hermetic, as test_worker_story: a real git origin, the stub gh."""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_worker_story import BRANCH, CHANGE, StoryRig
from worker_support import git, worker


class OffTheBranch(unittest.TestCase):
    def setUp(self):
        self.s = StoryRig(self)

    def clone(self) -> Path:
        tree = self.s.rig.tmp / "clone"
        git("clone", "-q", str(self.s.rig.origin), str(tree))
        git("checkout", "-q", "-b", BRANCH, cwd=tree)
        return tree

    def watch(self, tree: Path):
        gh = worker.GitHub(self.s.rig.gh_argv, "acme/lib")
        ws = SimpleNamespace(path=tree, branch=BRANCH)
        return worker.StoryWatch(ws, CHANGE, gh, "main", 60, 1, "t", "b")

    def open_prs(self) -> list[dict]:
        return [
            pr
            for pr in self.s.rig.gh().get("prs", [])
            if pr["headRefName"] == BRANCH and pr["state"].upper() == "OPEN"
        ]

    def test_a_branch_pushed_without_its_draft_gets_one_while_head_is_off_it(self):
        # The first checkpoint pushes the branch, but its draft is not opened (gh failed once).
        # The agent then plants a fault on a detached HEAD and ends there. The branch is on
        # origin, so the spec's MUST holds: one draft pull request, since the branch has none.
        tree = self.clone()
        watch = self.watch(tree)
        git("commit", "-q", "--allow-empty", "-m", "Work", cwd=tree)
        listed = watch.gh.pull_requests
        watch.gh.pull_requests = lambda branch: ([], "gh: a transient failure")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(watch.checkpoint())
        watch.gh.pull_requests = listed
        self.assertIsNone(watch.pr)
        git("checkout", "-q", "--detach", cwd=tree)
        git("commit", "-q", "--allow-empty", "-m", "Planted fault, not for merge", cwd=tree)
        with contextlib.redirect_stdout(io.StringIO()):
            watch.last_checkpoint()  # after the agent, however it ended
        self.assertIn(BRANCH, self.s.rig.branches())
        self.assertEqual(len(self.open_prs()), 1, "the pushed branch has no draft pull request")


if __name__ == "__main__":
    unittest.main()
