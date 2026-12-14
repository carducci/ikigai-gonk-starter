"""Review of PR #100 (apply-by-skill), round 1: the apply-skill gate refuses a story for good once
its `story/<id>` branch exists without the skill, though the skill is on its base.

design.md D2: "A story branch cut before the skill was merged is refused until its base carries
it." The gate reads the worktree, and a story with a `story/<id>` on origin resumes from that
branch, never from its base: merging the skill into the base does not reach it."""

from __future__ import annotations

import inspect
import unittest

from test_worker_story import CHANGE, StoryRig
from worker_support import git

# Spelled out, not `worker.APPLY_SKILL`, so the tests also run at the base of the change.
SKILL = ".claude/skills/openspec-apply-change/SKILL.md"


def rig_without_skill(test: unittest.TestCase) -> StoryRig:
    """A StoryRig whose main has no skill (at the base, StoryRig never writes one)."""
    if "skill" in inspect.signature(StoryRig.__init__).parameters:
        return StoryRig(test, skill=False)
    return StoryRig(test)


def merge_skill_into_main(s: StoryRig) -> None:
    """What the proposal's "Order of merges" asks for: the skill merged into the base."""
    git("fetch", "-q", str(s.rig.origin), "main", cwd=s.seed)
    git("checkout", "-q", "-B", "main", "FETCH_HEAD", cwd=s.seed)
    path = s.seed / SKILL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\nname: openspec-apply-change\n---\n")
    git("add", ".claude", cwd=s.seed)
    git("commit", "-q", "-m", "openspec init --tools claude", cwd=s.seed)
    git("push", "-q", str(s.rig.origin), "main", cwd=s.seed)


class AStoryAfterTheSkillIsMerged(unittest.TestCase):
    def test_a_story_branch_cut_before_the_skill_runs_once_its_base_carries_it(self):
        s = rig_without_skill(self)
        # A story already in flight: its branch was cut from main before the skill was merged.
        git("push", "-q", str(s.rig.origin), f"HEAD:refs/heads/story/{CHANGE}", cwd=s.seed)
        merge_skill_into_main(s)
        n = s.story()
        outcome = s.run("--no-pr")
        self.assertNotIn("back without starting", outcome.summary)
        self.assertTrue(
            (s.rig.record / f"prompt-{n}.md").exists(),
            "the skill is on the story's base, yet the story never starts",
        )

    def test_a_story_refused_for_want_of_the_skill_runs_after_the_skill_is_merged(self):
        s = rig_without_skill(self)
        n = s.story()
        s.run("--no-pr")  # at 6fc2c8d: handed back without starting; the worktree is kept
        merge_skill_into_main(s)
        s.worker.attempts.forget("acme", n)
        outcome = s.run("--no-pr")
        self.assertNotIn("back without starting", outcome.summary)
        self.assertTrue(
            (s.rig.record / f"prompt-{n}.md").exists(),
            "the refused run's kept worktree was pushed as story/<id> from the old base, and the "
            "next run resumes from it, so the story is refused again though main has the skill",
        )


if __name__ == "__main__":
    unittest.main()
