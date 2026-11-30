"""`seed` is retired: a change is one story, filed once with `file`, never one item per task
(openspec change seed-retired, design D1). It refuses, files nothing and asks gonk nothing."""

from __future__ import annotations

import contextlib
import io
import shutil
import unittest
from pathlib import Path

from support import ROOT, gonk, scratch_repo

SAMPLE = ROOT / "templates" / "library"
STORY = "file --key story:<ledger>:<change>"


class NoGonk:
    """An `ikigai` that fails the test if anything asks it anything."""

    def __init__(self, test: unittest.TestCase):
        self.test = test

    def locate(self):
        return "/fake/bin/ikigai", "ikigai 0.0.0"

    def __call__(self, target):
        self.test.fail(f"seed reached for gonk at {target!r}")

    def run(self, command, stdin=None):
        self.test.fail(f"seed asked gonk {command!r}")


def in_flight(test) -> Path:
    """A scratch repository wired to a ledger, with the sample's changes in flight."""
    repo = scratch_repo(test)
    shutil.copytree(SAMPLE / "openspec", repo / "openspec", dirs_exist_ok=True)
    (repo / ".gonk" / "gonk.toml").write_text('ledger = "library"\n')
    (repo / ".gonk" / "local.toml").write_text(
        f'transport = "socket"\nsocket = "{repo / "g.sock"}"\nholder = "me"\n'
    )
    (repo / "g.sock").touch()
    return repo


def seed(test, *flags: str) -> tuple[int, str, str]:
    repo = in_flight(test)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = gonk.main(["--repo", str(repo), "seed", *flags], make_ikigai=NoGonk(test))
    return code, out.getvalue(), err.getvalue()


class SeedRefuses(unittest.TestCase):
    def test_a_change_in_flight_is_not_seeded(self):
        code, out, err = seed(self)
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertIn(STORY, err)
        self.assertIn("a change is one story, never one item per task", err)

    def test_a_dry_run_refuses_the_same_way(self):
        code, out, err = seed(self, "--dry-run")
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, seed(self)[2])

    def test_the_message_is_one_line_naming_the_story_labels(self):
        _, _, err = seed(self)
        self.assertEqual(err.count("\n"), 1)
        self.assertIn("--labels story,change:<change>", err)


if __name__ == "__main__":
    unittest.main()
