"""The saved scripts and the changes in flight: what tools/gonk.py reads from .gonk/ and
openspec/, and what `init` sends gonk and says. No gonk, no `ikigai`: a fake runner, over the
generated sample's own files."""

from __future__ import annotations

import contextlib
import io
import shutil
import unittest
from pathlib import Path

from support import ROOT, FakeIkigai, gonk, ok, scratch_repo

SAMPLE = ROOT / "templates" / "library"


def run(repo: Path, argv: list[str], fake=None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = gonk.main(["--repo", str(repo), *argv], make_ikigai=fake or FakeIkigai())
    return code, out.getvalue(), err.getvalue()


def with_sample(test) -> Path:
    """A scratch repository holding the sample's openspec/ and .gonk/ trees."""
    repo = scratch_repo(test)
    for rel in ["openspec", ".gonk/queries", ".gonk/scripts"]:
        shutil.copytree(SAMPLE / rel, repo / rel, dirs_exist_ok=True)
    for name in ["service", "cli"]:
        (repo / "artifacts" / name).mkdir()
    return repo


def wire(repo: Path) -> None:
    (repo / ".gonk" / "gonk.toml").write_text('ledger = "library"\n')
    (repo / ".gonk" / "local.toml").write_text(
        f'transport = "socket"\nsocket = "{repo / "g.sock"}"\nholder = "me"\n'
    )
    (repo / "g.sock").touch()


class InFlight(unittest.TestCase):
    def test_the_slug_is_the_mappings(self):
        self.assertEqual(gonk.slug("A member's loans are listed"), "a-member-s-loans-are-listed")
        self.assertEqual(
            gonk.slug("  Returning late owes 25 cents a day! "),
            "returning-late-owes-25-cents-a-day",
        )

    def test_the_samples_changes_tasks_and_requirements(self):
        repo = with_sample(self)
        layout = gonk.read_toml(repo / ".gonk" / "layout.toml")
        changes = {c.id: c for c in gonk.open_changes(repo, layout)}
        self.assertEqual(sorted(changes), ["add-holds", "cap-late-fees"])
        holds = changes["add-holds"]
        self.assertEqual(
            [t.number for t in holds.tasks], ["1.1", "1.2", "1.3", "1.4", "2.1", "2.2"]
        )
        self.assertEqual(
            holds.tasks[0].requirement,
            "urn:openspec:spec:holds:requirement:a-member-may-hold-a-title-with-no-copy-on-the-shelf",
        )
        self.assertIsNone(holds.tasks[3].cites)  # 1.4 names no requirement
        self.assertEqual(
            holds.tasks[2].requirement,
            "urn:openspec:spec:renewals:requirement:a-loan-of-a-held-title-is-not-renewed",
        )
        self.assertEqual(
            changes["cap-late-fees"].tasks[0].requirement,
            "urn:openspec:spec:overdue:requirement:a-late-return-owes-a-fee",
        )

    def test_a_typo_in_a_citation_cites_nothing(self):
        repo = with_sample(self)
        tasks = repo / "openspec" / "changes" / "cap-late-fees" / "tasks.md"
        tasks.write_text("- [ ] 1.1 Cap it (A late return owes a fe)\n- [x] 1.2 Done already\n")
        layout = gonk.read_toml(repo / ".gonk" / "layout.toml")
        fees = {c.id: c for c in gonk.open_changes(repo, layout)}["cap-late-fees"]
        self.assertEqual(
            (fees.tasks[0].cites, fees.tasks[0].requirement), ("A late return owes a fe", None)
        )
        self.assertTrue(fees.tasks[1].done)

    def test_an_archived_change_is_not_in_flight(self):
        repo = with_sample(self)
        archive = repo / "openspec" / "changes" / "archive"
        archive.mkdir()
        (repo / "openspec" / "changes" / "cap-late-fees").rename(
            archive / "2026-10-09-cap-late-fees"
        )
        layout = gonk.read_toml(repo / ".gonk" / "layout.toml")
        self.assertEqual([c.id for c in gonk.open_changes(repo, layout)], ["add-holds"])


class SavedScripts(unittest.TestCase):
    def test_the_samples_queries_and_script_are_found_with_their_languages(self):
        repo = with_sample(self)
        saved, bad = gonk.saved_scripts(repo, gonk.read_toml(repo / ".gonk" / "layout.toml"))
        self.assertEqual(bad, [])
        self.assertEqual(
            [(s.stem, s.language) for s in saved],
            [
                ("open-items-for-artifact", "sparql"),
                ("open-work-by-change", "sparql"),
                ("requirements-with-open-work", "sparql"),
                ("next-for-artifact", "plan"),
            ],
        )
        self.assertEqual(saved[0].published_name("library"), "library-open-items-for-artifact")
        text = saved[0].text_for("library")
        self.assertIn("<urn:iki:ledger:graph:library>", text)
        self.assertNotIn("LEDGER", text)
        self.assertIn("<urn:iki:ledger:library:next>", saved[3].text_for("library"))

    def test_an_unknown_file_is_named(self):
        repo = with_sample(self)
        (repo / ".gonk" / "queries" / "notes.txt").write_text("x")
        _, bad = gonk.saved_scripts(repo, gonk.read_toml(repo / ".gonk" / "layout.toml"))
        self.assertEqual(len(bad), 1)
        self.assertIn(".gonk/queries/notes.txt: not a script this tool knows", bad[0])

    def init_with(self, scripts_answer):
        repo = with_sample(self)
        wire(repo)
        fake = FakeIkigai(
            [
                ("ledgers", ok("library  8 open  8 total  urn:iki:ledger:graph:library\n")),
                ("describe urn:gk:script:catalog", scripts_answer),
                ("describe urn:gk:nl:sparql", ok('ik:title "contract unavailable"')),
                ("sink urn:gk:script:", ok("published\n")),
            ]
        )
        return run(repo, ["init"], fake), fake

    def test_without_urn_script_they_are_ready_but_unpublished(self):
        (code, out, _), fake = self.init_with(ok('ik:title "contract unavailable"'))
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"absent\s+scripts\s+gonk does not offer `urn:script:catalog`")
        self.assertIn("4 saved here are ready but unpublished", out)
        self.assertFalse([c for c, _ in fake.calls if c.startswith("sink urn:gk:script:")])

    def test_init_names_each_change_in_flight_as_one_story(self):
        (code, out, _), _ = self.init_with(ok('ik:title "contract unavailable"'))
        self.assertEqual(code, 0, out)
        self.assertIn("2 change(s) in flight (add-holds, cap-late-fees), 8 open task(s)", out)
        self.assertIn("file --key story:library:<change>", out)
        self.assertNotIn("seed", out)

    def test_with_urn_script_init_publishes_each_for_this_ledger(self):
        (code, out, _), fake = self.init_with(ok("<urn:ikigai:endpoint:script> a ik:Endpoint ."))
        self.assertEqual(code, 0, out)
        sinks = [(c, s) for c, s in fake.calls if c.startswith("sink urn:gk:script:")]
        self.assertEqual(
            [c for c, _ in sinks],
            [
                "sink urn:gk:script:library-open-items-for-artifact language=sparql",
                "sink urn:gk:script:library-open-work-by-change language=sparql",
                "sink urn:gk:script:library-requirements-with-open-work language=sparql",
                "sink urn:gk:script:library-next-for-artifact language=plan",
            ],
        )
        self.assertTrue(all("LEDGER" not in s for _, s in sinks))
        self.assertIn("published 4: urn:script:library-open-items-for-artifact", out)


if __name__ == "__main__":
    unittest.main()
