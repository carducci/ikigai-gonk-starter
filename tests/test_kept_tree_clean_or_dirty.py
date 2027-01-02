"""A story's kept worktree on the next run of the story (carducci#2045, mago#1769 and mago#1772,
2026-12-18/19). A clean tree whose HEAD origin's branch already holds is removed by the worker,
as the agent account, and the story starts again. So is a tree with uncommitted changes, once they
are a commit on a local ref of the clone, never pushed (mago#1978, 2027-01-02: kept, it stopped
every later run, and only Michael could remove it). Only a tree whose changes git cannot save whole
is kept, and the hand-back names it and why."""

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

    def saved(self, tree, path: str) -> str:
        """`path` as the clone keeps it for the kept worktree `tree`."""
        ref = f"refs/worker/dropped/{tree.name}"
        return git("show", f"{ref}:{path}", cwd=tree.parent / ".source")

    def test_uncommitted_changes_are_saved_on_a_local_ref_and_the_story_starts_again(self):
        s, n = self.kept()
        tree = s.tree(n)
        before = git("rev-parse", "HEAD", cwd=tree).strip()
        proposal = "openspec/changes/add-widget/proposal.md"
        (tree / proposal).write_text("# Add a widget, half edited\n")
        (tree / "new.txt").write_text("never added\n")
        outcome, said = self.again(s, n)
        self.assertIn(f"removed the kept worktree {tree}", said, outcome.summary)
        self.assertEqual(self.saved(tree, proposal), "# Add a widget, half edited\n")
        self.assertEqual(self.saved(tree, "new.txt"), "never added\n")
        source = tree.parent / ".source"
        parent = git("rev-parse", "refs/worker/dropped/item-1^", cwd=source).strip()
        self.assertEqual(parent, before)
        pushed = git("ls-tree", "-r", "--name-only", BRANCH, cwd=s.rig.origin)
        self.assertNotIn("new.txt", pushed, "an uncommitted file reached origin")
        self.assertNotIn("dropped", git("for-each-ref", cwd=s.rig.origin))

    def test_the_next_agent_is_told_where_the_saved_changes_are(self):
        s, n = self.kept()
        (s.tree(n) / "new.txt").write_text("never added\n")
        self.again(s, n)
        prompt = (s.rig.record / f"prompt-{n}.md").read_text()
        self.assertIn("git show refs/worker/dropped/item-1", prompt)
        self.assertIn("new.txt", prompt)
        self.again(s, n)  # a clean tree this time: nothing to tell
        prompt = (s.rig.record / f"prompt-{n}.md").read_text()
        self.assertNotIn("refs/worker/dropped", prompt)

    def test_a_hand_back_says_no_later_run_works_in_the_tree_it_leaves(self):
        s = StoryRig(self)
        s.story()
        outcome = s.run("--no-pr", "--tick", "1", "--findings-at-root", "draft")
        self.assertNotEqual(outcome.code, 0)
        note = s.ledger.items[1]["comments"][-1]["text"]
        self.assertIn("- uncommitted: 1 file(s)", note)
        self.assertIn("No later run works in this worktree", note)

    def ignoring(self):
        """A kept tree whose branch ignores `bin/`, with build output in it."""
        s, n = self.kept()
        tree = s.tree(n)
        (tree / ".gitignore").write_text("bin/\n")
        git("add", ".gitignore", cwd=tree)
        git("commit", "-q", "-m", "Ignore the build", cwd=tree)
        (tree / "bin").mkdir()
        (tree / "bin" / "app.dll").write_text("built\n")
        return s, n, tree

    def test_build_output_in_a_clean_tree_is_not_saved_and_not_told(self):
        s, n, tree = self.ignoring()
        self.assertEqual(git("status", "--porcelain", cwd=tree), "")
        outcome, said = self.again(s, n)
        self.assertIn(f"removed the kept worktree {tree}", said, outcome.summary)
        refs = git("for-each-ref", "refs/worker/dropped/", cwd=tree.parent / ".source")
        self.assertEqual(refs, "")
        prompt = (s.rig.record / f"prompt-{n}.md").read_text()
        self.assertNotIn("changes it had not committed", prompt)

    def test_a_changed_gitignore_with_ignored_files_keeps_the_tree_and_names_it(self):
        s, n, tree = self.ignoring()
        (tree / ".gitignore").write_text("bin/\nnotes/\n")
        (tree / "notes").mkdir()
        (tree / "notes" / "plan.md").write_text("only here\n")
        outcome, _ = self.again(s, n)
        self.assertIn(str(tree), outcome.summary)
        self.assertIn(".gitignore", outcome.summary)
        self.assertEqual((tree / "notes" / "plan.md").read_text(), "only here\n")
        refs = git("for-each-ref", "refs/worker/dropped/", cwd=tree.parent / ".source")
        self.assertEqual(refs, "")

    def test_a_changed_gitignore_that_hides_nothing_is_saved_with_the_changes(self):
        s, n = self.kept()
        tree = s.tree(n)
        (tree / ".gitignore").write_text("notes/\n")
        self.again(s, n)
        self.assertEqual(self.saved(tree, ".gitignore"), "notes/\n")

    def test_a_difference_in_line_endings_alone_is_nothing_to_save(self):
        s, n = self.kept()
        tree = s.tree(n)
        git("config", "core.autocrlf", "true", cwd=tree)
        proposal = tree / "openspec" / "changes" / "add-widget" / "proposal.md"
        proposal.write_bytes(b"# Add a widget\r\n")
        self.assertNotEqual(git("status", "--porcelain", cwd=tree), "")
        self.again(s, n)
        refs = git("for-each-ref", "refs/worker/dropped/", cwd=tree.parent / ".source")
        self.assertEqual(refs, "")

    def test_changes_git_cannot_save_whole_keep_the_tree_and_the_hand_back_says_why(self):
        s, n = self.kept()
        tree = s.tree(n)
        inner = tree / "inner"  # a repository of its own: a commit would hold only its name
        git("init", "-q", str(inner), cwd=tree)
        (inner / "work.txt").write_text("only here\n")
        git("add", "work.txt", cwd=inner)
        git("commit", "-q", "-m", "Inner", cwd=inner)
        outcome, _ = self.again(s, n)
        self.assertIn(str(tree), outcome.summary)
        self.assertIn("inner", outcome.summary)
        self.assertEqual((inner / "work.txt").read_text(), "only here\n")


if __name__ == "__main__":
    unittest.main()
