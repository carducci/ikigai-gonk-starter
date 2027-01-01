"""A story's build that runs past its limit: read by its own AGENT-BUILD-RESULT when it printed
one, else `TIMED OUT`, never `FAIL`; every process it started ended; time spent waiting for its turn
not counted. (mago#1942, 2026-12-30: a build that passed was reported as "exited 124".)"""

from __future__ import annotations

import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from support import gonk  # noqa: F401  (puts tools/ on the path)

import worker  # noqa: E402

RESULT = 'AGENT-BUILD-RESULT {"status": "%s"}'
WAIT = r"the test stack at C:\\gonk-build\\stack.lock is in use; waiting for it, up to 60 minutes"


def build(code: str) -> list[str]:
    return [sys.executable, "-u", "-c", "import subprocess, sys, time\n" + code]


class TheLimit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def check(self, code: str, limit: float = 1.0, waits: float = 30.0) -> worker.Check:
        with (
            mock.patch.object(worker, "BUILD_TIMEOUT", limit),
            mock.patch.object(worker, "BUILD_WAIT_LIMIT", waits),
        ):
            return worker.build_check(build(code), self.dir, self.dir / "item.log")

    def test_a_build_that_printed_its_pass_and_did_not_end_is_a_pass(self):
        found = self.check(f"print('''{RESULT % 'pass'}''')\ntime.sleep(60)")
        self.assertEqual(found.result, "pass", found.line)
        self.assertIn("was stopped after", found.detail)

    def test_a_build_that_printed_its_failure_and_did_not_end_is_a_failure(self):
        found = self.check(f"print('''{RESULT % 'fail'}''')\ntime.sleep(60)")
        self.assertEqual(found.result, "FAIL", found.line)
        self.assertIn("status 'fail'", found.detail)

    def test_a_build_stopped_with_no_result_timed_out_and_did_not_fail(self):
        for said in ("compiling", 'AGENT-BUILD-RESULT {"stat'):
            with self.subTest(said):
                found = self.check(f"print('''{said}''')\ntime.sleep(60)")
                self.assertEqual((found.result, found.passed), ("TIMED OUT", False), found.line)
                self.assertIn("with no AGENT-BUILD-RESULT", found.detail)

    def test_every_process_the_build_started_is_ended(self):
        beat = self.dir / "beat"
        child = f"import time\nwhile True:\n open({str(beat)!r}, 'a').write('.'); time.sleep(0.05)"
        self.check(f"subprocess.Popen([sys.executable, '-c', {child!r}])\ntime.sleep(60)", 2.0)
        self.assertTrue(beat.exists(), "the child never ran, so this shows nothing")
        size = beat.stat().st_size
        time.sleep(0.5)
        self.assertEqual(beat.stat().st_size, size)

    def test_waiting_for_its_turn_is_not_counted(self):
        code = f"print('''{WAIT}''')\ntime.sleep(3)\nprint('tests')\nprint('''{RESULT % 'pass'}''')"
        self.assertEqual(self.check(code).result, "pass")

    def test_a_wait_for_another_run_of_its_item_is_one_too(self):
        said = r"another run of mago-7 holds C:\gonk-build\mago-7; waiting for it to end"
        self.assertTrue(worker.BUILD_WAITS.search(said))

    def test_its_own_time_is_counted_again_once_it_has_its_turn(self):
        code = f"print('''{WAIT}''')\ntime.sleep(1)\nprint('tests')\ntime.sleep(60)"
        self.assertEqual(self.check(code).result, "TIMED OUT")

    def test_a_wait_that_does_not_end_is_stopped_at_its_own_limit(self):
        found = self.check(f"print('''{WAIT}''')\ntime.sleep(60)", limit=30.0, waits=1.0)
        self.assertEqual(found.result, "TIMED OUT", found.line)

    def test_a_build_that_ends_in_time_is_read_as_before(self):
        cases = {
            f"print('''{RESULT % 'pass'}''')": (
                "pass",
                "exited 0; AGENT-BUILD-RESULT status 'pass'",
            ),
            f"print('''{RESULT % 'pass'}'''); sys.exit(2)": ("FAIL", "exited 2"),
            "print('done')": ("FAIL", "printed no AGENT-BUILD-RESULT line"),
        }
        for code, (result, said) in cases.items():
            with self.subTest(code):
                found = self.check(code, limit=30.0)
                self.assertEqual(found.result, result)
                self.assertIn(said, found.detail)

    def test_a_build_that_leaves_a_process_holding_its_output_still_ends(self):
        with mock.patch.object(worker.Lines, "PATIENCE", 1):
            start = time.monotonic()
            left = "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'])"
            code = f"{left}\nprint('''{RESULT % 'pass'}''')"
            self.assertEqual(self.check(code, limit=30.0).result, "pass")
            self.assertLess(time.monotonic() - start, 10)

    def test_the_items_log_says_how_it_ended(self):
        self.check("print('compiling')\ntime.sleep(60)")
        log = (self.dir / "item.log").read_text()
        self.assertIn("(stopped after", log)
        self.assertIn("compiling", log)

    def test_a_build_command_that_is_nowhere_fails(self):
        found = worker.build_check(["no-such-build-command"], self.dir, None)
        self.assertEqual(found.result, "FAIL")
        self.assertIn("is not on PATH", found.detail)


if __name__ == "__main__":
    unittest.main()
