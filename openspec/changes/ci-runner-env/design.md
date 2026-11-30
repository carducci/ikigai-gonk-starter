# Design: ci-runner-env

## D1. Name the variables, keep the guard

`--preserve-env=<list>` works with both the classic sudo and the sudo-rs the runner image now
ships, where a bare `-E` is ignored. The list is exactly what `ci-linux.sh` and `ci-macos.sh`
read before acting (`GITHUB_ACTIONS`, `RUNNER_ENVIRONMENT`); `SUDO_USER`, which
`worker-setup.sh` uses for the admin, is set by sudo itself. Loosening the guard (dropping the
check, or trusting `uname` alone) is out: the scripts create accounts and edit `/etc/fstab` and
sshd, and the guard is what keeps them off a real machine.

Who applies it: the `ci.yml` line is Michael's, at the merge (carducci#1938). A worker's token
can't push workflow files, and giving the builder that permission would let a worker weaken the
gates that check it.

## D2. A refusal that says why

The refusal adds one line when `SUDO_USER` is set but `GITHUB_ACTIONS` isn't: `under sudo? pass
--preserve-env=GITHUB_ACTIONS,RUNNER_ENVIRONMENT (sudo -E is ignored on some runners)`. The exit
status and the first line stay as they are.
