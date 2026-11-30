## ADDED Requirements

### Requirement: The worker-boundary jobs know they are on a GitHub runner under sudo

The Linux and macOS worker-boundary jobs SHALL run their script under sudo with `GITHUB_ACTIONS`
and `RUNNER_ENVIRONMENT` preserved by name, so the script's runner guard passes on a GitHub-hosted
runner whose sudo ignores `-E`.

#### Scenario: A runner whose sudo ignores -E
- **WHEN** the Linux worker-boundary job runs on a GitHub-hosted Ubuntu runner
- **THEN** `ci-linux.sh` sees `GITHUB_ACTIONS=true` and `RUNNER_ENVIRONMENT=github-hosted` and runs
  its checks

### Requirement: The runner guard stays strict and says why it refused

`ci-linux.sh` and `ci-macos.sh` SHALL still refuse anywhere but a GitHub-hosted runner of their
system, with exit status 2, and under sudo with the variables missing SHALL name the
`--preserve-env` list to pass.

#### Scenario: Run under sudo without the variables
- **WHEN** someone runs `sudo ./worker/tests/ci-linux.sh` with `GITHUB_ACTIONS` unset
- **THEN** it exits 2 having changed nothing, and its message names
  `--preserve-env=GITHUB_ACTIONS,RUNNER_ENVIRONMENT`
