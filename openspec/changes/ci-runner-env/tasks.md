# Tasks

Paths are in ikigai-gonk-starter. `scripts/gates.sh` is CI's gate; the worker-boundary jobs are
CI jobs of their own, on throwaway runners only.

## 1. The jobs

- [ ] 1.1 `.github/workflows/ci.yml`: both worker-boundary jobs run `sudo --preserve-env=GITHUB_ACTIONS,RUNNER_ENVIRONMENT ./worker/tests/ci-<os>.sh`, per design.md D1 (The worker-boundary jobs know they are on a GitHub runner under sudo)

## 2. The guard's message

- [ ] 2.1 `worker/tests/ci-linux.sh` and `ci-macos.sh`: the extra refusal line of D2 when `SUDO_USER` is set and `GITHUB_ACTIONS` isn't, exit status unchanged; a hermetic test in tests/test_worker.py that runs each script with the variables unset and checks exit 2, the message, and that nothing was touched (The runner guard stays strict and says why it refused)

## 3. Verify

- [ ] 3.1 `scripts/gates.sh` passes (The runner guard stays strict and says why it refused)
- [ ] 3.2 Both worker-boundary jobs pass on the PR (The worker-boundary jobs know they are on a GitHub runner under sudo)
- [ ] 3.3 `openspec validate ci-runner-env --strict` passes (The worker-boundary jobs know they are on a GitHub runner under sudo)
