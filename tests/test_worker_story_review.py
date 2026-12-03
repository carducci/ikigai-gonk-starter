"""A story's review is a review (carducci#1962).

2026-12-02, carducci#1927: the router dispatched review round 1 of a story's pull request, naming
`review` and the story's `story` and `change:` labels, as the worker's pin check asks. The reviewer
loop took it and ran it as a story BUILD: the story checks, the builder's preamble, and no
`REVIEW:` line. No story could be reviewed. The run's kind is read from the newest dispatch by a
router: one that names `review` is a review of the story's pull request, and applies nothing."""

from __future__ import annotations

import unittest

from test_worker_story import CHANGE, StoryRig, story_labels
from worker_support import DISPATCHER, worker

REVIEWER = '["worker:w1", "review"]'
BRIEF = "Review https://github.com/acme/lib/pull/7 at 80dada7: attack the whole change."
# The size of the router's real review brief: 81 lines, some 7,200 characters
LONG_BRIEF = "\n".join(
    [BRIEF, *(f"{i}. " + "step " * 17 for i in range(1, 80)), "Hand back with a `REVIEW:` line."]
)


class AStorysReview(unittest.TestCase):
    def setUp(self):
        self.s = StoryRig(self)

    def review(self, report: str) -> tuple[int, worker.Outcome]:
        """A story item the router dispatched for its review, run by a reviewer loop."""
        n = self.s.ledger.file(
            "Build the widget", [*story_labels(CHANGE), "review"], body="Apply add-widget."
        )
        self.s.ledger.add_comment(n, BRIEF, author=DISPATCHER)
        self.s.rig.agent_flags = ["--report", report]
        self.s.rig.configure(labels=REVIEWER)
        return n, self.s.rig.worker(self.s.ledger).run_once()

    def test_it_runs_under_the_review_brief_and_hands_back_its_verdict(self):
        n, outcome = self.review("REVIEW: clean\n")
        self.assertEqual(outcome.code, worker.HANDED_BACK, outcome.summary)
        prompt = self.s.rig.prompt(n)
        self.assertIn("You are an unattended worker", prompt)
        self.assertIn(BRIEF, prompt)
        self.assertNotIn("You are an unattended builder", prompt)
        self.assertIn("8. This run is a REVIEW, not a build", prompt)
        self.assertNotIn("Apply the OpenSpec change", prompt)
        newest = self.s.ledger.items[n]["comments"][-1]["text"]
        self.assertTrue(newest.startswith("Evidence:"), newest)
        self.assertIn("REVIEW: clean", newest)
        self.assertNotIn("Story `", newest)  # no story checks: validate, tasks, build

    def test_it_never_touches_the_storys_branch(self):
        self.review("REVIEW: clean\n")
        self.assertNotIn(f"story/{CHANGE}", self.s.rig.branches())

    def test_a_review_without_a_verdict_is_handed_back_as_any_review_is(self):
        n, outcome = self.review("Looks fine to me.\n")
        self.assertEqual(outcome.code, worker.NOT_HANDED_BACK, outcome.summary)
        self.assertIn(
            "has no `REVIEW:` verdict line", self.s.ledger.items[n]["comments"][-1]["text"]
        )


class TheReviewsBrief(unittest.TestCase):
    """2026-12-03, carducci#1927: the fix above ran the review as a review, and its agent found
    the router's brief cut off at step 4 of 9, with no word of the `REVIEW:` line."""

    def setUp(self):
        self.s = StoryRig(self)

    def prompt(self, *after: str, brief: str = LONG_BRIEF) -> str:
        n = self.s.ledger.file("Build the widget", [*story_labels(CHANGE), "review"], body="Apply.")
        self.s.ledger.add_comment(n, brief, author=DISPATCHER)
        for text in after:
            self.s.ledger.add_comment(n, text)
        self.s.rig.agent_flags = ["--report", "REVIEW: clean\n"]
        self.s.rig.configure(labels=REVIEWER)
        self.s.rig.worker(self.s.ledger).run_once()
        return self.s.rig.prompt(n)

    def test_the_routers_brief_reaches_the_reviewer_whole(self):
        self.assertIn(LONG_BRIEF, self.prompt())

    def test_comments_by_others_do_not_crowd_it_out(self):
        self.assertIn(LONG_BRIEF, self.prompt(*["x" * 1900] * 5))

    def test_a_note_past_the_wider_bound_is_still_cut(self):
        flood = "y" * (worker.MAX_NOTE_TEXT + 1)
        self.assertNotIn(flood, self.prompt(brief=flood))


class TheStoryItself(unittest.TestCase):
    def setUp(self):
        self.s = StoryRig(self)

    def builder_prompt(self, n: int) -> str:
        self.s.run()
        return self.s.rig.prompt(n)

    def test_back_with_the_builder_after_a_review_it_is_a_story_again(self):
        # The router's fix move: `review` comes off, and the newest dispatch names no review.
        labels = story_labels(CHANGE)
        n = self.s.ledger.file("Build the widget", [*labels, "review"], body="Apply add-widget.")
        self.s.ledger.items[n]["labels"] = sorted(labels)
        self.s.ledger.dispatch(n, labels=labels)
        self.assertIn("You are an unattended builder", self.builder_prompt(n))

    def test_a_review_label_nobody_dispatched_does_not_stop_the_build(self):
        # A label alone says nothing about who set it: the kind is read from the router's dispatch.
        labels = story_labels(CHANGE)
        n = self.s.ledger.file("Build the widget", labels, body="Apply add-widget.")
        self.s.ledger.items[n]["labels"] = sorted([*labels, "review"])
        self.assertIn("You are an unattended builder", self.builder_prompt(n))

    def test_a_dispatch_by_anyone_but_a_router_makes_no_review(self):
        labels = story_labels(CHANGE)
        n = self.s.ledger.file("Build the widget", labels, body="Apply add-widget.")
        item = self.s.ledger.items[n]
        self.assertFalse(worker.review_dispatched(item, [DISPATCHER]))
        self.s.ledger.dispatch(n, author="urn:someone:else", labels=[*labels, "review"])
        self.assertFalse(worker.review_dispatched(item, [DISPATCHER]))
        self.assertEqual(CHANGE, worker.story_run(item, [DISPATCHER]))
        self.s.ledger.dispatch(n, labels=[*labels, "review"])
        self.assertTrue(worker.review_dispatched(item, [DISPATCHER]))
        self.assertIsNone(worker.story_run(item, [DISPATCHER]))


if __name__ == "__main__":
    unittest.main()
