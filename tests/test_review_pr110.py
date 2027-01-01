"""Review of PR #110 (options 147): a kept story tree that diverged from origin is dropped, its
commits kept on refs/worker/dropped and named on the item, however the run that dropped it ends."""

from __future__ import annotations

import contextlib
import io
import unittest
from unittest import mock

from test_worker_story import BRANCH, StoryRig
from worker_support import git, worker


def diverge(s: StoryRig, n: int) -> str:
    """A commit in the kept tree and another on origin's branch: returns the tree's."""
    tree = s.tree(n)
    git("fetch", "-q", str(s.rig.origin), f"refs/heads/{BRANCH}", cwd=s.seed)
    git("checkout", "-q", "FETCH_HEAD", cwd=s.seed)
    for where, name in ((tree, "mine.txt"), (s.seed, "theirs.txt")):
        (where / name).write_text("work\n")
        git("add", name, cwd=where)
        git("commit", "-q", "-m", f"Add {name}", cwd=where)
    mine = git("rev-parse", "HEAD", cwd=tree).strip()
    git("push", "-q", str(s.rig.origin), f"HEAD:refs/heads/{BRANCH}", cwd=s.seed)
    return mine


class TheDroppedCommitsAreNamedHoweverTheRunEnds(unittest.TestCase):
    def test_an_agent_that_does_not_start_still_names_the_commits_it_dropped(self):
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
        mine = diverge(s, n)
        s.worker.attempts.forget("acme", n)
        with (
            contextlib.redirect_stdout(io.StringIO()),
            mock.patch.object(worker, "agent_argv", return_value=["/nonexistent/agent"]),
        ):
            outcome = s.run("--no-pr", "--tick", "1")
        self.assertIn("did not start", outcome.summary)
        source = s.rig.home / "work" / "lib" / ".source"
        kept = worker.git("for-each-ref", "--contains", mine, "refs/worker/dropped", cwd=source)
        self.assertTrue(kept.stdout.strip(), "the kept tree's commit is on no ref")
        said = "\n".join(c["text"] for c in s.ledger.human_comments(n))
        self.assertIn(mine, said, "the commits were dropped, and the item never names them")


class ADivergedTreeWhoseCommitsOriginHasElsewhereIsNotInTheWay(unittest.TestCase):
    def test_a_tree_pushed_to_another_branch_then_diverged_does_not_stop_the_next_run(self):
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
        mine = diverge(s, n)
        # The tree's commit is on origin, on another branch: nothing of it can be lost.
        git("push", "-q", "origin", "HEAD:refs/heads/elsewhere", cwd=s.tree(n))
        theirs = s.origin_head(BRANCH)
        s.worker.attempts.forget("acme", n)
        with contextlib.redirect_stdout(io.StringIO()):
            outcome = s.run("--no-pr", "--tick", "1")
        self.assertNotIn("git worktree add", outcome.summary)
        held = worker.git("merge-base", "--is-ancestor", theirs, "HEAD", cwd=s.tree(n))
        self.assertEqual(held.returncode, 0, "the new run did not start from origin's branch")
        self.assertNotEqual(git("rev-parse", "HEAD", cwd=s.tree(n)).strip(), mine)


if __name__ == "__main__":
    unittest.main()
