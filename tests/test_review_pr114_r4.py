"""Review 2 of PR #114 at 8b4491c38b51: a kept tree's uncommitted changes are saved on a local ref
before the tree is removed. `keep_uncommitted` reads git's output as UTF-8 text, strictly: the
committed `.gitignore` it puts back (`git show HEAD:<name>`) and the names `diff -z` gives, which -z
leaves unquoted. A `.gitignore` Windows PowerShell 5.1 wrote (`"bin/" > .gitignore`, UTF-16), or
one under a directory whose name is not UTF-8, raises UnicodeDecodeError, not StepFailed. So the
sweep's "another item's tree: it stays, and this item goes on" never runs: one stale tree of
another item hands back every item of its repository, at every run, where the base removed it."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from worker_support import git  # noqa: E402

import worker  # noqa: E402


def committed(root: Path, files: dict[str, bytes]) -> tuple[Path, Path]:
    """A clone at `root/work/lib/.source` whose main holds `files`."""
    home = root / "work" / "lib"
    source = home / ".source"
    source.mkdir(parents=True)
    git("init", "-q", "-b", "main", cwd=source)
    for name, data in files.items():
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_bytes(data)
    git("add", ".", cwd=source)
    git("commit", "-q", "-m", "c", cwd=source)
    return home, source


class AStaleTreeWithAGitignoreNotInUtf8(unittest.TestCase):
    def test_the_sweep_goes_on_with_this_item(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        home, source = committed(
            Path(d.name), {"README": b"x\n", ".gitignore": "bin/\r\n".encode("utf-16")}
        )
        old = home / "item-5"
        git("worktree", "add", "-q", "--detach", str(old), cwd=source)
        (old / ".gitignore").write_bytes("bin/\r\nobj/\r\n".encode("utf-16"))
        os.utime(old, (time.time() - 48 * 3600,) * 2)
        try:
            worker.sweep_stale_trees(home, 9, held=set())
        except UnicodeDecodeError as err:
            self.fail(f"another item's stale tree stopped item 9's run: {err}")


@unittest.skipIf(sys.platform == "darwin", "APFS refuses a file name that is not UTF-8")
class AKeptTreesGitignoreUnderANonUtf8Directory(unittest.TestCase):
    def test_it_is_saved_and_the_tree_removed(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        home, source = committed(Path(d.name), {"README": b"x\n", ".gitignore": b"bin/\n"})
        tree = home / "item-1"
        git("worktree", "add", "-q", "--detach", str(tree), cwd=source)
        latin = tree / os.fsdecode(b"caf\xe9")
        latin.mkdir()
        (latin / ".gitignore").write_text("*.o\n")
        try:
            worker.drop_own_trees(home, 1, push=False)
        except worker.StepFailed as err:
            self.fail(f"kept, where git can save it whole: {err}")
        except UnicodeDecodeError as err:
            self.fail(f"git's output read as UTF-8: {err}")
        self.assertFalse(tree.exists(), "the kept tree stayed")
        names = subprocess.run(
            ["git", "ls-tree", "-r", "-z", "--name-only", "refs/worker/dropped/item-1"],
            cwd=source,
            capture_output=True,
            check=True,
        ).stdout.split(b"\0")
        self.assertIn(b"caf\xe9/.gitignore", names)


if __name__ == "__main__":
    unittest.main()
