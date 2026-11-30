# Tasks

Paths are in ikigai-gonk-starter. Standard-library Python, tests under `tests/`; `scripts/gates.sh`
is CI's gate.

## 1. The refusal

- [x] 1.1 `tools/gonk.py`: `seed` refuses with design.md D1's message and files nothing, with or without `--dry-run`; TDD in tests/test_seed_retired.py with a gonk that fails the test if asked (Seed files no task as a ledger item)
- [x] 1.2 Remove the helpers only `seed` used and `tests/test_seed.py`, `tests/test_seed_model_hint.py`, per D2 (Seed files no task as a ledger item)

## 2. What a generated repo says

- [x] 2.1 `profiles/spec/profile.toml`, `profiles/sections/spec-first.md` and `.gonk/process.toml`: a change is one story, filed with the D1 command (A generated repo is told to file a change as one story)
- [x] 2.2 `tools/new.py`'s next steps and docstring, `README.md`, `AGENTS.md`, `openspec/README.md` and each `templates/*/README.md`: the same, and no mention of seed (A generated repo is told to file a change as one story)
- [x] 2.3 `tests/test_new.py` and `tests/test_integration.py` file the sample change with `file` instead of seeding, and a test that a generated repo's text never says seed (A generated repo is told to file a change as one story)

## 3. Verify

- [ ] 3.1 `scripts/gates.sh` passes (Seed files no task as a ledger item)
- [ ] 3.2 `openspec validate seed-retired --strict` passes (Seed files no task as a ledger item)
