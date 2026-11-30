"""The worker-machine scripts' hermetic tests (worker/tests/*-test.sh), run as part of the gates.

They need no root and change nothing on the machine: probe-test.sh makes the current user the
outsider with mode bits in a scratch directory, and setup-test.sh runs worker-setup.sh's dry run,
which only reads. The end-to-end tests (worker/tests/ci-*.sh) create accounts and edit sshd, so
they run only on throwaway CI runners, in their own jobs; here only their runner guard runs, which
refuses before anything else.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
import unittest

from support import ROOT

TESTS = ROOT / "worker" / "tests"


def run(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(TESTS / script)], capture_output=True, text=True, timeout=300
    )


@unittest.skipIf(platform.system() not in ("Linux", "Darwin"), "the worker is Linux or macOS")
@unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "these run as a normal user")
class WorkerScripts(unittest.TestCase):
    def check(self, script: str):
        r = run(script)
        self.assertEqual(r.returncode, 0, f"{script} failed:\n{r.stdout}\n{r.stderr}")
        self.assertIn(" 0 failed", r.stdout)

    def test_the_probe_red_and_green(self):
        self.check("probe-test.sh")

    def test_the_setup_dry_run_and_its_refusals(self):
        if shutil.which("ssh-keygen") is None:
            self.skipTest("no ssh-keygen: the test makes a throwaway key with it")
        if platform.system() == "Linux" and not os.path.isdir("/etc/ssh/sshd_config.d"):
            # The setup refuses, correctly, on a Linux machine without OpenSSH's server; the
            # end-to-end job installs it and runs the dry run there.
            self.skipTest("no /etc/ssh/sshd_config.d: OpenSSH server is not installed")
        self.check("setup-test.sh")


HINT = "pass --preserve-env=GITHUB_ACTIONS,RUNNER_ENVIRONMENT"


@unittest.skipIf(shutil.which("bash") is None, "the end-to-end scripts are bash")
class RunnerGuard(unittest.TestCase):
    """ci-linux.sh and ci-macos.sh refuse off a GitHub-hosted runner, before touching anything.

    Only the guard runs here: without GITHUB_ACTIONS and RUNNER_ENVIRONMENT both scripts exit 2
    on their first lines, whoever runs them, so this is safe as root and on CI (whose own
    GITHUB_ACTIONS is removed from the environment the script sees).
    """

    def refuse(self, script: str, sudo_user: str | None):
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GITHUB_ACTIONS", "RUNNER_ENVIRONMENT", "SUDO_USER")
        }
        if sudo_user is not None:
            env["SUDO_USER"] = sudo_user
        with tempfile.TemporaryDirectory() as scratch:
            env["TMPDIR"] = scratch  # the script's first act past the guard is mktemp -d
            r = subprocess.run(
                ["bash", str(TESTS / script)],
                capture_output=True,
                text=True,
                timeout=60,
                env=env,
                cwd=scratch,
            )
            self.assertEqual(os.listdir(scratch), [], f"{script} touched {scratch}")
        self.assertEqual(r.returncode, 2, f"{script}:\n{r.stdout}\n{r.stderr}")
        self.assertEqual(r.stdout, "", f"{script} went past its guard")
        self.assertTrue(
            r.stderr.startswith(f"{script}: refusing to run outside a GitHub-hosted"), r.stderr
        )
        return r.stderr

    def test_under_sudo_the_refusal_names_the_variables_to_pass(self):
        for script in ("ci-linux.sh", "ci-macos.sh"):
            with self.subTest(script=script):
                self.assertIn(HINT, self.refuse(script, sudo_user="someone"))

    def test_not_under_sudo_the_refusal_is_as_it_was(self):
        for script in ("ci-linux.sh", "ci-macos.sh"):
            with self.subTest(script=script):
                err = self.refuse(script, sudo_user=None)
                self.assertNotIn(HINT, err)
                self.assertEqual(len(err.splitlines()), 2, err)


if __name__ == "__main__":
    unittest.main()
