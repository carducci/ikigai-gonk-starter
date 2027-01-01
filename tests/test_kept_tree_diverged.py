"""A kept story worktree and origin each hold a commit the other lacks (options 147): the next run
keeps the commit on a ref, says so, and starts from origin."""

from __future__ import annotations

import contextlib
import io
import unittest

from test_worker_story import BRANCH, StoryRig
from worker_support import git, worker


class AKeptTreeThatDivergedIsNotInTheWay(unittest.TestCase):
    def test_the_next_run_starts_from_origin_and_names_the_commit_it_kept(self):
        s = StoryRig(self)
        n = s.story()
        s.run("--no-pr", "--tick", "1")  # no build configured: handed back, tree kept
        tree = s.tree(n)
        git("fetch", "-q", str(s.rig.origin), f"refs/heads/{BRANCH}", cwd=s.seed)
        git("checkout", "-q", "FETCH_HEAD", cwd=s.seed)
        for where, name in ((tree, "mine.txt"), (s.seed, "theirs.txt")):
            (where / name).write_text("work\n")
            git("add", name, cwd=where)
            git("commit", "-q", "-m", f"Add {name}", cwd=where)
        mine = git("rev-parse", "HEAD", cwd=tree).strip()
        git("push", "-q", str(s.rig.origin), f"HEAD:refs/heads/{BRANCH}", cwd=s.seed)
        theirs = s.origin_head(BRANCH)
        s.worker.attempts.forget("acme", n)
        with contextlib.redirect_stdout(io.StringIO()):
            outcome = s.run("--no-pr", "--tick", "1")
        self.assertNotIn("git worktree add", outcome.summary)
        held = worker.git("merge-base", "--is-ancestor", theirs, "HEAD", cwd=s.tree(n))
        self.assertEqual(held.returncode, 0, "the new run did not start from origin's branch")
        source = s.rig.home / "work" / "lib" / ".source"
        kept = worker.git("for-each-ref", "--contains", mine, "refs/worker/dropped", cwd=source)
        self.assertTrue(kept.stdout.strip(), "the kept tree's commit is on no ref")
        said = "\n".join(c["text"] for c in s.ledger.human_comments(n))
        self.assertIn(mine, said)


if __name__ == "__main__":
    unittest.main()
