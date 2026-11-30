# Verify: what was run, and what was not

Run by the builder on 2026-11-30, in its working tree of `story/seed-retired`.

- `openspec validate seed-retired --strict`: `Change 'seed-retired' is valid` (task 3.2).
- `python3 -m unittest discover -s tests` (the unittest step of `scripts/gates.sh`): 341 tests,
  4 skipped, 4 failed. The four failures are tests that run only when a real gonk is on PATH
  (CI has none, so it skips them), and they fail the same way on main's files (`35c9f1a`) with
  this machine's gonk (ikigai 0.1.68): they hold that gonk's wording, not this change's.
  - `test_integration.AgainstARealGonk.test_the_harness_loaded_and_asked`
  - `test_integration.AgainstARealGonk.test_the_whole_loop_over_the_socket`
  - `test_worker_agents.TheHolderOverrideAgainstARealGonk.test_a_loops_holder_from_the_machines_certificate`
  - `test_worker_gonk.TheWorkerAgainstARealGonk.test_an_overrun_leaves_one_comment_naming_the_budget`
- `test_integration.AgainstARealGonk.test_the_library_sample_end_to_end`, rewritten here to file
  the sample's changes as stories, passes against that real gonk, and runs the generated
  repository's own `scripts/test.py`, which passes.

Not run here: `ruff check`, `ruff format --check`, and `scripts/gates.sh` as a whole (with its
generated-target step). This sandbox refused each of them without a person's approval. Lines
were held to ruff's 100 columns by hand. The worker's build on exit and the pull request's CI
run the gates in full; task 3.1 rests on those.
