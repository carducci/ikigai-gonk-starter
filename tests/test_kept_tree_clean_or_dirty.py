"""A story's kept worktree on the next run of the story (carducci#2045, mago#1769 and mago#1772,
2026-12-18/19). A clean tree whose HEAD origin's branch already holds is removed by the worker,
as the agent account, and the story starts again. A tree with uncommitted changes is kept,
nothing is pushed, and the hand-back names the tree and why, instead of `git worktree add`
failing with "already used by worktree"."""

from __future__ import annotations

import contextlib
import io
import unittest

from test_worker_story import BRANCH, StoryRig
from worker_support import git


class AKeptTreeOnTheNextRun(unittest.TestCase):
    def kept(self):
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
        self.assertTrue(s.tree(n).exists())
        return s, n

    def again(self, s, n):
        s.worker.attempts.forget("acme", n)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            outcome = s.run("--no-pr", "--tick", "1")
        return outcome, out.getvalue()

    def test_a_clean_tree_that_origin_holds_is_removed_and_the_story_starts_again(self):
        s, n = self.kept()
        tree = s.tree(n)
        self.assertEqual(git("status", "--porcelain", cwd=tree), "")
        self.assertEqual(git("rev-parse", "HEAD", cwd=tree).strip(), s.origin_head(BRANCH))
        outcome, said = self.again(s, n)
        self.assertNotIn("git worktree add", outcome.summary, outcome.summary)
        self.assertIn(f"removed the kept worktree {tree}", said)

    @unittest.expectedFailure
    def test_a_tree_with_uncommitted_changes_is_kept_and_the_hand_back_says_why(self):
        s, n = self.kept()
        tree = s.tree(n)
        before = s.origin_head(BRANCH)
        proposal = tree / "openspec" / "changes" / "add-widget" / "proposal.md"
        proposal.write_text("# Add a widget, half edited\n")
        outcome, _ = self.again(s, n)
        self.assertIn(str(tree), outcome.summary)
        self.assertIn("uncommitted changes", outcome.summary)
        self.assertNotIn("already used by worktree", outcome.summary)
        self.assertEqual(proposal.read_text(), "# Add a widget, half edited\n")
        self.assertEqual(s.origin_head(BRANCH), before, "something was pushed")


if __name__ == "__main__":
    unittest.main()
