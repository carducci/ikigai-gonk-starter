"""carducci#2231: a story whose last task archives its change (`openspec archive <id> --yes`)
still passes the worker's story checks: the change lives at
`openspec/changes/archive/<date>-<change>/` and the checks read it there."""

from __future__ import annotations

import os
import unittest
from types import SimpleNamespace
from unittest import mock

from test_worker_story import BRANCH, CHANGE, StoryRig
from worker_support import git, worker

ARCHIVE = f"openspec/changes/archive/2026-12-31-{CHANGE}"


class ArchivedChange(unittest.TestCase):
    def setUp(self):
        self.s = StoryRig(self)
        self.tree = self.s.rig.tmp / "clone"
        git("clone", "-q", str(self.s.rig.origin), str(self.tree))
        git("switch", "-q", "-c", BRANCH, cwd=self.tree)  # the story's commits, not main's
        self.ws = SimpleNamespace(path=self.tree, branch=BRANCH)

    def commit(self, message: str = "Work") -> None:
        git("add", "-A", ".", cwd=self.tree)
        git("commit", "-q", "-m", message, cwd=self.tree)

    def tick(self, folder: str, old: str = "- [ ]", new: str = "- [x]", count: int = 3) -> None:
        tasks = self.tree / folder / "tasks.md"
        tasks.write_text(tasks.read_text().replace(old, new, count))

    def archive(self, with_spec: bool = True, name: str = f"2026-12-31-{CHANGE}") -> str:
        target = self.tree / "openspec" / "changes" / "archive" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        git("mv", f"openspec/changes/{CHANGE}", target.relative_to(self.tree).as_posix(),
            cwd=self.tree)  # fmt: skip
        if with_spec:
            (target / "specs" / "widget").mkdir(parents=True)
            (target / "specs" / "widget" / "spec.md").write_text("## Purpose\nWidgets.\n")
            live = self.tree / "openspec" / "specs" / "widget"
            live.mkdir(parents=True)
            (live / "spec.md").write_text("## Purpose\nWidgets.\n")
        return target.relative_to(self.tree).as_posix()

    def checks(self) -> dict:
        table = worker.load_story({}, "test")
        return {c.name: c for c in worker.story_checks(self.ws, CHANGE, "main", table)}

    def test_unarchived_change_is_checked_as_before(self):
        self.tick(f"openspec/changes/{CHANGE}")
        self.commit()
        checks = self.checks()
        ran = f"`openspec validate {CHANGE} --strict` exited 0"
        self.assertEqual(checks["validate"].line, f"- validate: pass {ran}")
        self.assertEqual(checks["tasks"].line, "- tasks: pass all 3 tasks ticked")

    def test_archived_change_with_every_task_ticked_passes(self):
        folder = self.archive()
        self.tick(folder)
        self.commit()
        checks = self.checks()
        self.assertTrue(checks["validate"].passed, checks["validate"].line)
        self.assertIn("change archived", checks["validate"].line)
        self.assertIn("openspec validate widget --type spec --strict", checks["validate"].line)
        self.assertTrue(checks["tasks"].passed, checks["tasks"].line)
        self.assertIn(f"{folder}/tasks.md", checks["tasks"].line)

    def test_archived_change_that_changed_no_specs_passes_validation(self):
        folder = self.archive(with_spec=False)
        self.tick(folder)
        self.commit()
        checks = self.checks()
        self.assertTrue(checks["validate"].passed, checks["validate"].line)
        self.assertIn("changed no specs", checks["validate"].line)

    def test_archived_change_with_a_failing_spec_fails_validation(self):
        folder = self.archive()
        self.tick(folder)
        self.commit()
        with mock.patch.dict(os.environ, {"FAKE_OPENSPEC": "fail-spec"}):
            checks = self.checks()
        self.assertFalse(checks["validate"].passed)
        self.assertIn("change archived", checks["validate"].line)

    def test_archived_change_with_an_open_box_fails_tasks(self):
        folder = self.archive()
        self.tick(folder, count=2)
        self.commit()
        checks = self.checks()
        self.assertFalse(checks["tasks"].passed)
        self.assertIn(f"1 of 3 tasks unticked in {folder}/tasks.md", checks["tasks"].line)

    def test_an_archived_tick_left_uncommitted_does_not_pass(self):
        folder = self.archive()
        self.commit()
        self.tick(folder)  # not committed
        self.assertFalse(self.checks()["tasks"].passed)

    def test_no_folder_at_all_fails_both_naming_what_was_looked_for(self):
        git("rm", "-rq", f"openspec/changes/{CHANGE}", cwd=self.tree)
        self.commit()
        checks = self.checks()
        for name in ("validate", "tasks"):
            self.assertFalse(checks[name].passed, checks[name].line)
            self.assertIn(f"openspec/changes/{CHANGE}/", checks[name].line)
            self.assertIn(f"openspec/changes/archive/*-{CHANGE}/", checks[name].line)

    def test_two_archived_matches_fail_both(self):
        folder = self.archive()
        self.tick(folder)
        self.commit()
        other = f"openspec/changes/archive/2027-01-01-{CHANGE}"
        (self.tree / other).mkdir(parents=True)
        (self.tree / other / "tasks.md").write_text("- [x] 1. Task\n")
        self.commit()
        checks = self.checks()
        for name in ("validate", "tasks"):
            self.assertFalse(checks[name].passed, checks[name].line)
            self.assertIn("2 archived folders match", checks[name].line)

    def test_a_longer_change_name_ending_in_it_is_not_a_match(self):
        folder = self.archive(name=f"2026-12-31-other-{CHANGE}")
        self.tick(folder)
        self.commit()
        checks = self.checks()
        self.assertFalse(checks["tasks"].passed, checks["tasks"].line)


if __name__ == "__main__":
    unittest.main()
