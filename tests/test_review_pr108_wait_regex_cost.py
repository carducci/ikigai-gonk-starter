"""Review of PR #108 (ledger item 2212), review 2 of 2, at 27c836be8991: `follow_build` asks
`Lines.waits` every quarter second whether the build's last line says it waits for its turn, with
`BUILD_WAITS`, whose `holds .+;` backtracks over the rest of the line at every `holds `. A long
last line with many of them costs time quadratic in its length (96 kB: ~2 s; 1 MB: minutes), and
while it runs the loop neither sees the build end nor stops it at its limit."""

from __future__ import annotations

import time
import unittest

from support import gonk  # noqa: F401  (puts tools/ on the path)

import worker  # noqa: E402


class ReadingTheLastLineIsCheap(unittest.TestCase):
    def test_a_long_last_line_is_read_in_well_under_a_poll(self):
        lines = worker.Lines.__new__(worker.Lines)  # no stream: only what it has read
        lines.read = ["compiling\n", "holds " * 40_000 + "\n"]  # 240 kB, one line
        start = time.monotonic()
        self.assertFalse(lines.waits())
        self.assertLess(time.monotonic() - start, 1.0, "one look at the last line took seconds")


if __name__ == "__main__":
    unittest.main()
