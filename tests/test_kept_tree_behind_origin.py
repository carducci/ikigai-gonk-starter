"""A story's kept worktree that origin has moved past (carducci#2045, mago#1761, 2026-12-18): the
next run of the story removes it and starts from origin's branch, instead of keeping it and then
failing `git worktree add` because the branch is still checked out there."""

from __future__ import annotations

import contextlib
import io
import unittest

from test_worker_story import BRANCH, StoryRig
from worker_support import git, worker


class AKeptTreeBehindOriginIsRemoved(unittest.TestCase):
    @unittest.expectedFailure  # carducci#2045: removed by the fix
    def test_the_next_run_starts_from_origin_when_origin_is_ahead_of_the_kept_tree(self):
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
        tree = s.tree(n)
        self.assertTrue(tree.exists())
        kept = git("rev-parse", "HEAD", cwd=tree).strip()
        # Someone pushes a commit on top of the kept tree's HEAD (an answer's fixture file), so
        # origin is ahead and the kept tree holds nothing origin lacks.
        git("fetch", "-q", str(s.rig.origin), f"refs/heads/{BRANCH}", cwd=s.seed)
        git("checkout", "-q", "FETCH_HEAD", cwd=s.seed)
        self.assertEqual(git("rev-parse", "HEAD", cwd=s.seed).strip(), kept)
        (s.seed / "fixture.txt").write_text("pinned by hand\n")
        git("add", "fixture.txt", cwd=s.seed)
        git("commit", "-q", "-m", "Pin a fixture", cwd=s.seed)
        git("push", "-q", str(s.rig.origin), f"HEAD:refs/heads/{BRANCH}", cwd=s.seed)
        ahead = s.origin_head(BRANCH)
        s.worker.attempts.forget("acme", n)
        with contextlib.redirect_stdout(io.StringIO()):
            outcome = s.run("--no-pr", "--tick", "1")
        self.assertNotIn("git worktree add", outcome.summary, outcome.summary)
        self.assertTrue(s.tree(n).exists(), "the story did not start again")
        head = worker.git("rev-parse", "HEAD", cwd=s.tree(n)).stdout.strip()
        held = worker.git("merge-base", "--is-ancestor", ahead, head, cwd=s.tree(n))
        self.assertEqual(held.returncode, 0, "the new run did not start from origin's branch")


if __name__ == "__main__":
    unittest.main()
