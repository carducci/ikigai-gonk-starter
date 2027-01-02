"""Review of starter PR 111, round 2: a story's checkpoint pushes its branch, never a commit HEAD
holds off it. Hermetic, as test_worker_story: a real git origin, the stub gh."""

from __future__ import annotations

import unittest
from unittest import mock

from test_worker_story import CHANGE, StoryRig
from worker_support import git, worker

BRANCH = f"story/{CHANGE}"
# Spelled out, not `worker.APPLY_SKILL`, so the test also runs at the base of the change.
SKILL = ".claude/skills/openspec-apply-change/SKILL.md"


class TheBranchTheWorkerMoved(unittest.TestCase):
    def test_a_resumed_branch_the_worker_merged_its_base_into_is_pushed_while_head_is_off_it(self):
        # A story in flight whose branch was cut before its base had the apply skill. The run
        # resumes it, and make_workspace (carry_skill_from_base) merges the base into it: a
        # commit on the story's own branch that origin lacks, made before the watch starts.
        # The agent then plants a fault on a detached HEAD and ends there. HEAD moved, so the
        # spec's MUST holds: the branch itself is pushed, merge and all. The watch took the
        # branch's tip at its start for "last pushed", and pushes nothing.
        s = StoryRig(self, skill=False)
        git("commit", "-q", "--allow-empty", "-m", "Story work", cwd=s.seed)
        git("push", "-q", str(s.rig.origin), f"HEAD:refs/heads/{BRANCH}", cwd=s.seed)
        git("reset", "-q", "--hard", "HEAD~1", cwd=s.seed)
        path = s.seed / SKILL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("---\nname: openspec-apply-change\n---\n")
        git("add", ".claude", cwd=s.seed)
        git("commit", "-q", "-m", "openspec init --tools claude", cwd=s.seed)
        git("push", "-q", str(s.rig.origin), "main", cwd=s.seed)
        s.story()
        push, seen = worker.StoryWatch.last_checkpoint, {}

        def leave(watch):
            tree = watch.ws.path
            seen["merged"] = git("rev-parse", BRANCH, cwd=tree).strip()
            git("checkout", "-q", "--detach", cwd=tree)
            git("commit", "-q", "--allow-empty", "-m", "Planted fault, not for merge", cwd=tree)
            seen["fault"] = git("rev-parse", "HEAD", cwd=tree).strip()
            push(watch)

        with mock.patch.object(worker.StoryWatch, "last_checkpoint", leave):
            s.run("--no-pr", story=s.build("pass"))
        names = git("ls-tree", "-r", "--name-only", BRANCH, cwd=s.rig.origin).split()
        self.assertIn(
            SKILL,
            names,
            f"origin's {BRANCH} never got the branch's own merge {seen['merged'][:12]}, "
            "though HEAD moved and the branch holds a commit origin lacks",
        )


if __name__ == "__main__":
    unittest.main()
