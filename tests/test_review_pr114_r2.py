"""Review 2 of PR #114 (carducci#2238): a kept story tree whose uncommitted changes are saved on a
local ref and the tree removed.

A rebase git runs with its `apply` backend (`git rebase --apply`, or `rebase.backend=apply`) stops
with its state under `rebase-apply/`, not `rebase-merge/`: the tree is detached as in review 1's
case, and the story branch's own commits are under no HEAD, yet only `rebase-merge/head-name` is
read, so the branch tip goes on no ref and `worktree add -B` resets the branch over it.

Ignored files now count as uncommitted, and the worker's own prepare steps fill a tree with them
(a virtualenv, node_modules). Build output that holds a repository of its own (a package installed
from git) cannot be saved whole, so a tree whose only "changes" are ignored build output stops
every later run of the story, where the base removed it and started again. And the worker's own
report, under `.gonk/state/` which the worker itself excludes, is told to the next agent as an
earlier run's uncommitted work."""

from __future__ import annotations

import contextlib
import io
import subprocess
import unittest

from test_worker_story import BRANCH, StoryRig
from worker_support import git


def kept(test: unittest.TestCase) -> tuple[StoryRig, int]:
    s = StoryRig(test)
    n = s.story()
    s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
    test.assertTrue(s.tree(n).exists())
    return s, n


def again(s: StoryRig, n: int):
    s.worker.attempts.forget("acme", n)
    with contextlib.redirect_stdout(io.StringIO()):
        return s.run("--no-pr", "--tick", "1")


class AKeptTreeStoppedInAnApplyRebase(unittest.TestCase):
    def test_the_story_branchs_unpushed_commits_stay_on_a_ref(self):
        s, n = kept(self)
        tree = s.tree(n)
        proposal = "openspec/changes/add-widget/proposal.md"
        (tree / proposal).write_text("# Add a widget, the story's way\n")
        git("commit", "-q", "-am", "C1", cwd=tree)
        (tree / "later.txt").write_text("only in C2\n")
        git("add", "later.txt", cwd=tree)
        git("commit", "-q", "-m", "C2", cwd=tree)
        c2 = git("rev-parse", "HEAD", cwd=tree).strip()
        (s.seed / proposal).write_text("# Add a widget, main's way\n")
        git("commit", "-q", "-am", "Main moves", cwd=s.seed)
        git("push", "-q", str(s.rig.origin), "main", cwd=s.seed)
        git("fetch", "-q", "origin", cwd=tree)
        rebase = ["-c", "user.name=a", "-c", "user.email=a@b", "rebase", "--apply", "origin/main"]
        with contextlib.suppress(subprocess.CalledProcessError):
            git(*rebase, cwd=tree)  # conflicts on C1: HEAD detached, state in rebase-apply/
        self.assertTrue(git("status", "--porcelain", cwd=tree).strip())
        self.assertNotIn(c2, git("rev-list", "HEAD", cwd=tree))

        again(s, n)  # detached on no ref: kept, but its changes are saved on a ref holding HEAD
        again(s, n)  # so now the tree goes, and `rebase-apply/` is never read

        source = tree.parent / ".source"
        local = git("for-each-ref", "--contains", c2, cwd=source).strip()
        on_origin = subprocess.run(
            ["git", "branch", "--contains", c2], cwd=s.rig.origin, capture_output=True, text=True
        ).stdout.strip()
        self.assertTrue(
            local or on_origin,
            f"{BRANCH}'s unpushed commit C2 is on no ref of the clone or origin: lost",
        )


class AKeptTreeWithOnlyIgnoredBuildOutput(unittest.TestCase):
    def test_a_repository_inside_ignored_build_output_does_not_stop_the_story(self):
        """A clean tree whose prepare step left a virtualenv holding a package cloned from git:
        the base removed it and started the story again; now the tree stays and the run stops."""
        s, n = kept(self)
        tree = s.tree(n)
        pkg = tree / ".venv" / "src" / "somepkg"
        pkg.mkdir(parents=True)
        git("init", "-q", str(pkg), cwd=tree)
        (pkg / "setup.py").write_text("# from git\n")
        git("add", "setup.py", cwd=pkg)
        git("-c", "user.name=a", "-c", "user.email=a@b", "commit", "-q", "-m", "P", cwd=pkg)
        exclude = tree.parent / ".source" / ".git" / "info" / "exclude"
        exclude.write_text(exclude.read_text() + "/.venv/\n")  # ignored, as a repo's .gitignore
        self.assertEqual(git("status", "--porcelain", cwd=tree).strip(), "")
        outcome = again(s, n)
        self.assertNotIn("could not save", outcome.summary, outcome.summary)
        self.assertNotIn("is kept, nothing pushed or removed", outcome.summary, outcome.summary)

    def test_the_workers_own_report_is_not_told_as_uncommitted_work(self):
        s, n = kept(self)
        tree = s.tree(n)
        report = tree / ".gonk" / "state" / "worker-report"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("https://example.invalid/pr/1\nwhat the last run found\n")
        self.assertEqual(git("status", "--porcelain", cwd=tree).strip(), "")
        again(s, n)
        prompt = (s.rig.record / f"prompt-{n}.md").read_text()
        self.assertNotIn("changes it had not committed", prompt)
        self.assertNotIn("refs/worker/dropped", prompt)


if __name__ == "__main__":
    unittest.main()
