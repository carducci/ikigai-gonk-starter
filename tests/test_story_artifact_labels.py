"""Review of PR #97 (seed-retired): a story filed as `tools/new.py` tells you to file it carries
an `artifact:<name>` label for each artifact its change's proposal names, as `seed` did.

The sample's saved query `open-items-for-artifact` and plan `next-for-artifact` find work by
those labels, and the sample README says a change's story "shows up under either artifact".
A story filed by the printed command, with only `story,change:<id>`, shows up under none:
against a real gonk, `open-items-for-artifact` answers no rows for `cli` or `service`."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT

STEP = re.compile(r"python3 tools/gonk.py file --key story:\S+:(\S+) --labels (\S+) ")


class TheNextStepsLabelEachStorysArtifacts(unittest.TestCase):
    def test_each_story_command_names_its_changes_artifacts(self):
        tmp = Path(tempfile.mkdtemp(prefix="gonk-review-97-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        repo = tmp / "library"
        done = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "new.py"), str(repo), "--target", "python"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        steps = dict(STEP.findall(done.stdout))
        changes = repo / "openspec" / "changes"
        expected = {}
        for proposal in sorted(changes.glob("*/proposal.md")):
            for line in proposal.read_text(encoding="utf-8").splitlines():
                text = line.strip().lstrip("-* ").strip()
                if text.startswith("Artifacts:"):
                    expected[proposal.parent.name] = re.findall(r"`([^`]+)`", text)
        self.assertEqual(sorted(steps), sorted(expected), done.stdout)
        for change, artifacts in expected.items():
            labels = steps[change].split(",")
            for artifact in artifacts:
                self.assertIn(f"artifact:{artifact}", labels, f"{change}: {steps[change]}")


if __name__ == "__main__":
    unittest.main()
