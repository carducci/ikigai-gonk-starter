"""Review of PR #109 (carducci#2219): a loop that takes no reviews refuses a review's dispatch.

`dispatch_problem` now says a dispatch naming `review` is not addressed to a coder, but
`edited_dispatch`, whose docstring says it reads "addressed to this worker" the way
`dispatch_problem` does, still takes that dispatch as the coder's own: when the brief of an item
dispatched for review is edited, the coder loop hands it back as if the dispatch were its own.

Hermetic: the in-memory ledger, the stub gh and the fake agent (tests/worker_support.py).
"""

from __future__ import annotations

import contextlib
import io
import unittest

from worker_support import DISPATCHER, FakeLedger, Rig, worker

SAID = "the brief changed after dispatch; dispatch it again"


class ACoderAndAnEditedReview(unittest.TestCase):
    def setUp(self):
        self.ledger = FakeLedger()
        self.rig = Rig(self)
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__, None, None, None)
        self.rig.configure()  # a coder: it selects worker:w1, not review

    def reviewed_then_edited(self) -> int:
        n = self.ledger.file("Reviewed clean", ["worker:w1", "repo:lib"], body="Review it.")
        self.ledger.dispatch(n, labels=["worker:w1", "repo:lib", "review"])
        self.ledger.items[n]["body"] = "Review it again."
        return n

    def test_a_coder_loop_does_not_hand_back_an_edited_review(self):
        n = self.reviewed_then_edited()
        self.assertIsNotNone(
            worker.dispatch_problem(self.ledger.items[n], [DISPATCHER], ["worker:w1"])
        )
        self.rig.worker(self.ledger).run_once()
        said = [c for c in self.ledger.items[n]["comments"] if SAID in c["text"]]
        self.assertEqual(said, [], "a coder answered a dispatch meant for a reviewer")
        self.assertNotEqual(self.ledger.items[n].get("awaiting"), "dispatcher")


if __name__ == "__main__":
    unittest.main()
