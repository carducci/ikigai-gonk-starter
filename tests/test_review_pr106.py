"""Review of PR 106 at 3a21926 (carducci#2075): a kept story tree with uncommitted changes is
kept and named, not force-removed. Each test fails at 3a21926 for the defect its docstring names."""

from __future__ import annotations

import contextlib
import io
import unittest

from test_worker_story import StoryRig
from worker_support import git


class AKeptTreeWithUntrackedWork(unittest.TestCase):
    def test_a_new_file_is_uncommitted_work_whatever_status_showuntrackedfiles_says(self):
        """drop_own_trees asks `git status --porcelain`, which honours the configuration's
        `status.showUntrackedFiles`: with `no` (in the clone, or the worker account's global
        config), a tree whose only change is a new file reads as clean, and `git worktree
        remove --force` deletes the file. The guard has to ask for untracked files itself
        (`--untracked-files=all`)."""
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
        tree = s.tree(n)
        self.assertTrue(tree.exists())
        git("config", "status.showUntrackedFiles", "no", cwd=tree)
        design = tree / "openspec" / "changes" / "add-widget" / "design.md"
        design.write_text("# A design, half written\n")
        s.worker.attempts.forget("acme", n)
        with contextlib.redirect_stdout(io.StringIO()):
            s.run("--no-pr", "--tick", "1")
        # saved on a local ref since mago#1978, where the tree itself used to stay
        ref = "refs/worker/dropped/item-1:openspec/changes/add-widget/design.md"
        kept = git("show", ref, cwd=tree.parent / ".source")
        self.assertEqual(kept, "# A design, half written\n", "the untracked file was lost")


if __name__ == "__main__":
    unittest.main()
