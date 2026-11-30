# Design: seed-retired (starter)

## D1. Refuse, don't delete

`seed` stays as a subcommand and refuses, so anyone used to it reads what to do instead of
argparse's "invalid choice". Message, one line:

`seed: a change is one story, never one item per task. File it once: python3 tools/gonk.py file --key story:<ledger>:<change> --labels story,change:<change>,artifact:<name> "<change>: <outcome>"; its tasks stay in tasks.md for the builder's openspec apply.`

`file` takes its title as its one positional argument (it has no `--title`), so the message names
it that way: the command it prints runs as printed.

The story carries one `artifact:<name>` label for each artifact its proposal's `Artifacts:` line
names, as `seed` labelled its items: the sample's `open-items-for-artifact` query and
`next-for-artifact` plan find work by those labels. `tools/new.py`'s next steps print each sample
change's own labels, read from its proposal (review of PR #97).

It is a plain refusal (exit 2, `gonk.py: ` before it), not a harness sensor: every profile's repo
carries `tools/gonk.py`, and only the `spec` profile states the rule, so a sensor would fire into
a graph that does not describe it. The `ctl:seed-orders-tasks` control goes from the `spec-first`
harness fragment with the behaviour it described.

## D2. What goes with it

The helpers only `seed` used, and their tests (`tests/test_seed.py`, `tests/test_seed_model_hint.py`),
go. The task-model hint (`[haiku]`, `[sonnet]`) stays a convention of `tasks.md` for whoever applies
the change; nothing files it any more, so its parser and `repo_name` go. What stays is what
something else reads: `open_changes`, the task citations and `slug`/`requirement_iri` (`init`'s
note, and the sample's `tests/test_specs_and_vectors.py`), and `APPENDED` (the hub profile's
`arc`). The tests of those move from `tests/test_seed.py` to `tests/test_saved_scripts.py`. Tests that run `seed` as a step (`tests/test_new.py`,
`tests/test_integration.py`) file the sample change with `file` instead.
