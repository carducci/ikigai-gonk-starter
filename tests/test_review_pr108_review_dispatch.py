"""Review of PR #108 (ledger item 2212), review 2 of 2, at 27c836be8991: the item's task says "A
loop that does not select `review` refuses a dispatch that names it." fc08528 took that out of
the pull request ("Leave the refused review dispatch to a pull request of its own"), so a coder
loop whose labels are all on a review item still takes it, and runs a clean review again."""

from __future__ import annotations

import contextlib
import io
import unittest

from worker_support import DISPATCHER, FakeLedger, Rig, worker


class ALoopThatTakesNoReviews(unittest.TestCase):
    def setUp(self):
        self.ledger = FakeLedger()
        self.rig = Rig(self)
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__, None, None, None)

    def test_refuses_a_dispatch_that_names_review(self):
        n = self.ledger.file("Reviewed clean", ["worker:w1", "repo:lib"])
        self.ledger.dispatch(n, labels=["worker:w1", "repo:lib", "review"])
        self.rig.configure()  # selects worker:w1 only, no `review`
        take, skip, err = self.rig.worker(self.ledger).candidates()
        self.assertIsNone(err)
        self.assertIsNotNone(dict(skip).get(f"acme#{n}"), "a coder loop took a review")
        reviewer = ["worker:w1", "review"]
        self.assertIsNone(worker.dispatch_problem(self.ledger.items[n], [DISPATCHER], reviewer))


if __name__ == "__main__":
    unittest.main()
