"""Review of PR 112 (carducci#2231) at 9f590ea: two archived changes, each applied and archived
as `openspec archive <id> --yes` leaves them (checked against the real openspec), that the story
checks still refuse. Each test fails at 9f590ea for the reason its docstring gives."""

from __future__ import annotations

import os
import shlex
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

from test_worker_story import BRANCH, CHANGE, StoryRig
from worker_support import git, worker

ARCHIVE = f"openspec/changes/archive/2026-12-31-{CHANGE}"

# A stand-in for `openspec validate ... --strict` that holds one rule of the real one: under
# --strict a requirement without SHALL or MUST is a warning, and a warning fails. Here that
# requirement is the one marked `It does stuff.`; every other spec on the tree validates.
STRICT_FAKE = r"""
import sys
from pathlib import Path

WEAK = "It does stuff."
argv = sys.argv[1:]
specs = Path("openspec") / "specs"
if argv == ["validate", "--specs", "--strict"]:
    bad = [p.parent.name for p in specs.glob("*/spec.md") if WEAK in p.read_text()]
    print("\n".join(f"spec/{b} has issues" for b in bad) or "all specs valid")
    sys.exit(1 if bad else 0)
if len(argv) == 5 and argv[0] == "validate" and argv[2:] == ["--type", "spec", "--strict"]:
    spec = specs / argv[1] / "spec.md"
    ok = spec.is_file() and WEAK not in spec.read_text()
    print(f"Specification '{argv[1]}' " + ("is valid" if ok else "has issues"))
    sys.exit(0 if ok else 1)
if len(argv) == 3 and argv[0] == "validate" and argv[2] == "--strict":
    ok = (Path("openspec") / "changes" / argv[1] / "proposal.md").is_file()
    sys.exit(0 if ok else 1)
print(f"fake openspec: not a call the worker makes: {argv}", file=sys.stderr)
sys.exit(2)
"""


class ArchivedChangeReview(unittest.TestCase):
    def setUp(self):
        self.s = StoryRig(self)
        self.tree = self.s.rig.tmp / "clone"
        git("clone", "-q", str(self.s.rig.origin), str(self.tree))
        self.ws = SimpleNamespace(path=self.tree, branch=BRANCH)

    def commit(self, message: str) -> None:
        git("add", "-A", ".", cwd=self.tree)
        git("commit", "-q", "-m", message, cwd=self.tree)

    def base_has_widget(self, requirement: str) -> None:
        """main, the story's base, already holds the capability `widget`."""
        live = self.tree / "openspec" / "specs" / "widget"
        live.mkdir(parents=True)
        (live / "spec.md").write_text(
            "# widget Specification\n\n## Purpose\nWidgets, shown to buyers at checkout.\n\n"
            f"## Requirements\n### Requirement: Old\n{requirement}\n\n"
            "#### Scenario: old\n- **WHEN** x\n- **THEN** y\n"
        )
        self.commit("main: the widget capability")
        git("push", "-q", "origin", "main", cwd=self.tree)
        git("switch", "-q", "-c", BRANCH, cwd=self.tree)

    def archive(self, delta: str) -> None:
        """The story's own commits: every task ticked, then `openspec archive` moved the change."""
        tasks = self.tree / "openspec" / "changes" / CHANGE / "tasks.md"
        tasks.write_text(tasks.read_text().replace("- [ ]", "- [x]"))
        (self.tree / ARCHIVE).parent.mkdir(parents=True)
        git("mv", f"openspec/changes/{CHANGE}", ARCHIVE, cwd=self.tree)
        (self.tree / ARCHIVE / "specs" / "widget").mkdir(parents=True)
        (self.tree / ARCHIVE / "specs" / "widget" / "spec.md").write_text(delta)

    def checks(self) -> dict:
        table = worker.load_story({}, "test")
        return {c.name: c for c in worker.story_checks(self.ws, CHANGE, "main", table)}

    def test_an_archived_change_that_retires_a_capability_passes_validate(self):
        """The change REMOVES widget's last requirement and its .openspec.yaml says
        `retire_capabilities: true`, so `openspec archive` deletes openspec/specs/widget/spec.md
        (as the real openspec does: "Retiring openspec/specs/widget/spec.md: all requirements
        removed"). The check still runs `openspec validate widget --type spec --strict` on the
        capability that no longer exists, which exits 1, and a correctly archived story fails
        validate: the mago#1986 dead end again, for every story that retires a capability."""
        self.base_has_widget("The system SHALL keep the old widget.")
        self.archive(
            "## REMOVED Requirements\n### Requirement: Old\n**Reason**: gone\n**Migration**: none\n"
        )
        (self.tree / ARCHIVE / ".openspec.yaml").write_text(
            "schema: spec-driven\nretire_capabilities: true\n"
        )
        git("rm", "-rq", "openspec/specs/widget", cwd=self.tree)
        self.commit("Archive add-widget, retiring widget")
        checks = self.checks()
        self.assertTrue(checks["tasks"].passed, checks["tasks"].line)
        self.assertTrue(checks["validate"].passed, checks["validate"].line)

    def test_a_strict_warning_main_already_has_does_not_fail_an_archived_story(self):
        """main's widget spec already fails `--strict` on requirement `Old` (no SHALL or MUST: a
        warning, which `openspec archive` accepts and `--strict` refuses). The story only ADDS a
        requirement to widget and archives. The task: strict failures on requirements the PR
        did not touch "must not fail the story". Validating the whole touched capability fails
        it on `Old`, which the PR never touched."""
        self.base_has_widget("It does stuff.")
        self.archive(
            "## ADDED Requirements\n### Requirement: Widget\nThe system SHALL show a widget.\n\n"
            "#### Scenario: shown\n- **WHEN** asked\n- **THEN** a widget is shown\n"
        )
        spec = self.tree / "openspec" / "specs" / "widget" / "spec.md"
        spec.write_text(
            spec.read_text() + "\n### Requirement: Widget\nThe system SHALL show a widget.\n\n"
            "#### Scenario: shown\n- **WHEN** asked\n- **THEN** a widget is shown\n"
        )
        self.commit("Archive add-widget")
        strict = self.s.rig.tmp / "strict-bin"
        strict.mkdir()
        (strict / "openspec_strict.py").write_text(STRICT_FAKE)
        wrapper = strict / "openspec"
        wrapper.write_text(
            f"#!/bin/sh\nexec {shlex.quote(sys.executable)} "
            f'{shlex.quote(str(strict / "openspec_strict.py"))} "$@"\n'
        )
        wrapper.chmod(0o755)
        path = f"{strict}{os.pathsep}{os.environ.get('PATH', '')}"
        with mock.patch.dict(os.environ, {"PATH": path}):
            checks = self.checks()
        self.assertTrue(checks["tasks"].passed, checks["tasks"].line)
        self.assertTrue(checks["validate"].passed, checks["validate"].line)


if __name__ == "__main__":
    unittest.main()
