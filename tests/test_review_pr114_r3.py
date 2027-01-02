"""Review 1 of PR #114 at 06e853a25c8e: a kept tree's uncommitted changes are saved on a local ref
before the tree is removed, and each changed .gitignore is put back as committed while the tree is
added once more. That step reads and writes the path git names, which is the agent's to shape."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from worker_support import git  # noqa: E402

import worker  # noqa: E402

REF = "refs/worker/dropped/item-1"


class AKeptTreesGitignore(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.source = self.home / ".source"
        self.source.mkdir()
        git("init", "--quiet", "-b", "main", cwd=self.source)
        (self.source / "README").write_text("x\n")
        (self.source / ".gitignore").write_text("build/\n")
        (self.source / "café").mkdir()
        (self.source / "café" / ".gitignore").write_text("*.o\n")
        git("add", ".", cwd=self.source)
        git("commit", "--quiet", "-m", "c", cwd=self.source)
        self.tree = self.home / "item-1"
        git("worktree", "add", "--quiet", "--detach", str(self.tree), cwd=self.source)

    def test_a_gitignore_that_links_out_of_the_tree_does_not_save_what_it_links_to(self):
        secret = self.home / "outside" / "hosts.yml"
        secret.parent.mkdir()
        secret.write_text("oauth_token: gho_not_in_the_tree\n")
        (self.tree / "sub").mkdir()
        os.symlink(secret, self.tree / "sub" / ".gitignore")
        try:
            worker.drop_own_trees(self.home, 1, push=False)
        except worker.StepFailed:
            return  # kept, nothing read: safe
        saved = git("show", f"{REF}:sub/.gitignore", cwd=self.source)
        self.assertNotIn("gho_not_in_the_tree", saved, "a file outside the worktree was saved")

    def test_a_gitignore_under_a_non_ascii_directory_is_saved_and_the_tree_removed(self):
        (self.tree / "café" / ".gitignore").write_text("*.o\nout/\n")
        worker.drop_own_trees(self.home, 1, push=False)
        self.assertFalse(self.tree.exists(), "the kept tree stayed")
        self.assertEqual(git("show", f"{REF}:café/.gitignore", cwd=self.source), "*.o\nout/\n")


if __name__ == "__main__":
    unittest.main()
