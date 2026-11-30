# Tasks

Paths are in ikigai-gonk-starter. `scripts/gates.sh` is CI's gate; the worker-boundary jobs are
CI jobs of their own, on throwaway runners only.

Don't edit `.github/workflows/`: a worker's token can't push workflow files (worker/README.md: a
worker must not edit CI). The `ci.yml` half of design.md D1 is Michael's, on this PR's branch
before he merges it (carducci#1938); both worker-boundary jobs pass on the PR after his commit.

## 1. The guard's message

- [x] 1.1 `worker/tests/ci-linux.sh` and `ci-macos.sh`: the extra refusal line of D2 when `SUDO_USER` is set and `GITHUB_ACTIONS` isn't, exit status unchanged; a hermetic test in tests/test_worker.py that runs each script with the variables unset and checks exit 2, the message, and that nothing was touched (The runner guard stays strict and says why it refused)

## 2. Verify

- [ ] 2.1 `scripts/gates.sh` passes (The runner guard stays strict and says why it refused)
- [ ] 2.2 `openspec validate ci-runner-env --strict` passes (The runner guard stays strict and says why it refused)
