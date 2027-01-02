"""Review of starter PR 111: a story's checkpoint pushes its branch, never a commit HEAD holds off
it. Hermetic, as test_worker_story: a real git origin, the stub gh."""

from __future__ import annotations

import contextlib
import io
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from test_worker_story import BRANCH, CHANGE, StoryRig
from worker_support import git, worker

ARCHIVE = f"openspec/changes/archive/2026-12-31-{CHANGE}"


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

    def test_a_resumed_branch_without_its_draft_gets_one_while_head_is_off_it(self):
        # An earlier run pushed the branch, and its draft was never opened. This run resumes
        # it, as make_workspace does (from origin's story/<id>), and its agent plants a fault on
        # a detached HEAD and ends there. HEAD moved, and the branch is on origin with none
        # open, so the spec's MUST holds as above: one draft pull request. This run pushed
        # nothing itself, which is not the same as the branch not being on origin.
        earlier = self.s.rig.tmp / "earlier"
        git("clone", "-q", str(self.s.rig.origin), str(earlier))
        git("checkout", "-q", "-b", BRANCH, cwd=earlier)
        git("commit", "-q", "--allow-empty", "-m", "An earlier run's work", cwd=earlier)
        git("push", "-q", "origin", BRANCH, cwd=earlier)
        tree = self.s.rig.tmp / "clone"
        git("clone", "-q", str(self.s.rig.origin), str(tree))
        git("checkout", "-q", "--no-track", "-B", BRANCH, f"origin/{BRANCH}", cwd=tree)
        watch = self.watch(tree)
        git("checkout", "-q", "--detach", cwd=tree)
        git("commit", "-q", "--allow-empty", "-m", "Planted fault, not for merge", cwd=tree)
        with contextlib.redirect_stdout(io.StringIO()):
            watch.last_checkpoint()  # after the agent, however it ended
        self.assertEqual(len(self.open_prs()), 1, "the resumed branch has no draft pull request")

    def ended_off_its_branch(self, archive_on_branch: bool):
        """A whole run whose agent ticks all three tasks, archives the change, and ends on a
        detached HEAD with a commit more. (outcome, what the branch on origin holds, its HEAD)"""
        self.s = StoryRig(self)
        number, push = self.s.story(), worker.StoryWatch.last_checkpoint

        def leave(watch):
            tree = watch.ws.path
            if not archive_on_branch:
                git("checkout", "-q", "--detach", cwd=tree)
            (tree / "openspec" / "changes" / "archive").mkdir()
            git("mv", f"openspec/changes/{CHANGE}", ARCHIVE, cwd=tree)
            git("commit", "-q", "-m", "Archive the change", cwd=tree)
            if archive_on_branch:
                git("checkout", "-q", "--detach", cwd=tree)
            git("commit", "-q", "--allow-empty", "-m", "Planted fault, not for merge", cwd=tree)
            self.head = git("rev-parse", "HEAD", cwd=tree).strip()
            push(watch)

        with mock.patch.object(worker.StoryWatch, "last_checkpoint", leave):
            outcome = self.s.run("--no-pr", "--tick", "3", story=self.s.build("pass"))
        names = git("ls-tree", "-r", "--name-only", BRANCH, cwd=self.s.rig.origin).split()
        said = "\n".join(c["text"] for c in self.s.ledger.human_comments(number))
        return outcome, names, said

    def test_an_archived_change_checked_off_its_branch_is_never_handed_back_as_done(self):
        # The checks read and run on HEAD, the tree they build. When HEAD is not the pull
        # request's commit, what they passed is not what would be merged, archived or not.
        for on_branch in (True, False):
            with self.subTest(archived_on_its_branch=on_branch):
                outcome, names, said = self.ended_off_its_branch(on_branch)
                self.assertEqual(f"{ARCHIVE}/tasks.md" in names, on_branch)
                self.assertNotEqual(self.s.origin_head(BRANCH), self.head)
                self.assertNotEqual(outcome.code, worker.HANDED_BACK, outcome.summary)
                self.assertIn("- tasks: pass all 3 tasks ticked (change archived", said)
                self.assertIn(f"Not ready: the checks ran on {self.head[:12]}", said)
                self.assertNotIn("Evidence:", said)


if __name__ == "__main__":
    unittest.main()
