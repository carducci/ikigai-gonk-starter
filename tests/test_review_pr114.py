"""Review of PR #114 (carducci#2238): a kept story tree whose uncommitted changes are saved on a
local ref and the tree removed. A run that stopped in the middle of a rebase leaves the tree on a
detached HEAD with conflicted (so uncommitted) files, and the story branch's own commits on the
branch, not under HEAD. Saving the conflicted files makes a ref that holds HEAD, so the detached
tree is removed, and `worktree add -B` then resets the story branch to origin's: the commits the
rebase had not reached are on no ref at all."""

from __future__ import annotations

import contextlib
import io
import subprocess
import unittest

from test_worker_story import BRANCH, StoryRig
from worker_support import git


class AKeptTreeStoppedMidRebase(unittest.TestCase):
    def test_the_story_branchs_unpushed_commits_stay_on_a_ref(self):
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
        tree = s.tree(n)
        self.assertTrue(tree.exists())
        proposal = "openspec/changes/add-widget/proposal.md"
        # Two commits of the story's own, never pushed: one that will conflict, one that won't.
        (tree / proposal).write_text("# Add a widget, the story's way\n")
        git("commit", "-q", "-am", "C1", cwd=tree)
        (tree / "later.txt").write_text("only in C2\n")
        git("add", "later.txt", cwd=tree)
        git("commit", "-q", "-m", "C2", cwd=tree)
        c2 = git("rev-parse", "HEAD", cwd=tree).strip()
        # main moves on under the same file, and the agent rebases onto it and stops there.
        (s.seed / proposal).write_text("# Add a widget, main's way\n")
        git("commit", "-q", "-am", "Main moves", cwd=s.seed)
        git("push", "-q", str(s.rig.origin), "main", cwd=s.seed)
        git("fetch", "-q", "origin", cwd=tree)
        rebase = ["-c", "user.name=a", "-c", "user.email=a@b", "rebase", "origin/main"]
        with contextlib.suppress(subprocess.CalledProcessError):
            git(*rebase, cwd=tree)  # conflicts on C1: HEAD detached, proposal.md unmerged
        self.assertTrue(git("status", "--porcelain", cwd=tree).strip())
        self.assertNotIn(c2, git("rev-list", "HEAD", cwd=tree))

        s.worker.attempts.forget("acme", n)
        with contextlib.redirect_stdout(io.StringIO()):
            s.run("--no-pr", "--tick", "1")

        source = tree.parent / ".source"
        local = git("for-each-ref", "--contains", c2, cwd=source).strip()
        on_origin = subprocess.run(
            ["git", "branch", "--contains", c2], cwd=s.rig.origin, capture_output=True, text=True
        ).stdout.strip()
        self.assertTrue(
            local or on_origin,
            f"{BRANCH}'s unpushed commit C2 is on no ref of the clone or origin: lost",
        )


class AKeptTreeWithIgnoredWork(unittest.TestCase):
    def test_a_file_the_trees_own_gitignore_hides_is_not_lost(self):
        """`git add --all` skips what .gitignore names, and `worktree remove --force` deletes it:
        a tree that stayed whole (the base) now goes, and the file is on no ref either."""
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")
        tree = s.tree(n)
        self.assertTrue(tree.exists())
        (tree / ".gitignore").write_text("notes/\n")  # the agent's own, not yet committed
        (tree / "notes").mkdir()
        (tree / "notes" / "plan.md").write_text("the plan, only here\n")
        s.worker.attempts.forget("acme", n)
        with contextlib.redirect_stdout(io.StringIO()):
            s.run("--no-pr", "--tick", "1")
        source = tree.parent / ".source"
        refs = git("for-each-ref", "--format=%(refname)", "refs/worker/", cwd=source).split()

        def holds(ref: str) -> bool:
            shown = ["git", "cat-file", "-e", f"{ref}:notes/plan.md"]
            return subprocess.run(shown, cwd=source, capture_output=True).returncode == 0

        saved = [ref for ref in refs if holds(ref)]
        on_disk = (tree / "notes" / "plan.md").exists()
        self.assertTrue(on_disk or saved, "notes/plan.md was deleted and saved nowhere")


if __name__ == "__main__":
    unittest.main()
