# ci-runner-env: the worker-boundary jobs pass the runner's identity to sudo by name

## Why

The Linux worker-boundary job fails on every run, on a change that doesn't touch it: GitHub's
Ubuntu runner image (provisioner 20261111.635) now ignores `sudo -E` ("preserving the entire
environment is not supported, '-E' is ignored"). `worker/tests/ci-linux.sh` only runs on a
throwaway GitHub-hosted runner, and knows it is on one from `GITHUB_ACTIONS` and
`RUNNER_ENVIRONMENT`; without them under sudo it refuses, as it should, and exits 2. Main has had
no CI run since 2026-11-09, so it would fail the same way. Found on spec PR 93 (seed-retired),
2026-11-30; Michael: "Yes, spec it".

## What Changes

- Both worker-boundary jobs in `.github/workflows/ci.yml` run their script with
  `sudo --preserve-env=GITHUB_ACTIONS,RUNNER_ENVIRONMENT`, naming the only two variables the
  scripts read, instead of `sudo -E`. macOS changes too, so the two jobs stay alike and don't break
  the day its runner's sudo follows.
- The refusal in `ci-linux.sh` and `ci-macos.sh` stays exactly as strict. When it refuses under
  sudo with the variables missing, its message also says to pass them with `--preserve-env`, so the
  next person reading a red job sees why.

## At the merge

Michael adds the `ci.yml` line to this story's PR before he merges it (carducci#1938): a
worker's token has no Workflows permission, on purpose, so the builder applies the guard's
message and its test, and the worker-boundary jobs go green on Michael's commit.

## Resource map

Not needed: a CI invocation and an error message; no resource is read or added.

## Impact

- Artifacts: none (`.github/workflows/ci.yml` and `worker/tests/` only)
- Every open PR on the kit gets a green Linux worker job back once this merges.
