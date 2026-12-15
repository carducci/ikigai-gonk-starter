"""Review of PR #100 (apply-by-skill), round 2: a story whose `story/<id>` branch diverged from
its base is refused for want of the apply skill though the base carries it.

design.md D2: "A story branch cut before the skill was merged is refused until its base carries
it." `carry_skill_from_base` reaches the skill by merging the whole base into the story branch,
and undoes the merge when ANY file conflicts, so a story whose work touched a file the base also
changed is refused for good, with a note saying the repository has no skill."""

from __future__ import annotations

import inspect
import unittest

from test_worker_story import CHANGE, StoryRig
from worker_support import git

# Spelled out, not `worker.APPLY_SKILL`, so the tests also run at the base of the change.
SKILL = ".claude/skills/openspec-apply-change/SKILL.md"
PROPOSAL = f"openspec/changes/{CHANGE}/proposal.md"


def rig_without_skill(test: unittest.TestCase) -> StoryRig:
    if "skill" in inspect.signature(StoryRig.__init__).parameters:
        return StoryRig(test, skill=False)
    return StoryRig(test)


class ADivergedStoryAfterTheSkillIsMerged(unittest.TestCase):
    def test_a_story_whose_branch_conflicts_with_its_base_runs_once_the_base_has_the_skill(self):
        s = rig_without_skill(self)
        # A story in flight: its branch has work on the proposal, cut before the skill.
        (s.seed / PROPOSAL).write_text("# Add a widget\n\nThe story's own wording.\n")
        git("commit", "-q", "-am", "Story work", cwd=s.seed)
        git("push", "-q", str(s.rig.origin), f"HEAD:refs/heads/story/{CHANGE}", cwd=s.seed)
        # Meanwhile main gets the skill, and an edit of its own to the same lines.
        git("reset", "-q", "--hard", "HEAD~1", cwd=s.seed)
        (s.seed / PROPOSAL).write_text("# Add a widget\n\nThe base's wording.\n")
        path = s.seed / SKILL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("---\nname: openspec-apply-change\n---\n")
        git("add", ".claude", PROPOSAL, cwd=s.seed)
        git("commit", "-q", "-m", "openspec init --tools claude; reword", cwd=s.seed)
        git("push", "-q", str(s.rig.origin), "main", cwd=s.seed)
        n = s.story()
        outcome = s.run("--no-pr")
        self.assertNotIn(
            "has no `.claude/skills/openspec-apply-change/SKILL.md`",
            outcome.summary,
            "the base carries the skill, yet the hand-back says the repository has none",
        )
        self.assertTrue(
            (s.rig.record / f"prompt-{n}.md").exists(),
            "the skill is on the story's base, yet a conflict elsewhere keeps the story from "
            "ever starting",
        )


if __name__ == "__main__":
    unittest.main()
