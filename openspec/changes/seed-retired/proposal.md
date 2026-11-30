# seed-retired: a change is one story, so `gonk.py seed` stops filing one item per task

## Why

The team that runs on this kit moved on 2026-11-22 from one ledger item per task to one item per
change: a story is one OpenSpec change, applied whole by one builder with `openspec apply`, in one
pull request, and its tasks are that builder's checklist in `tasks.md`. Every repo generated from
this kit got a copy of `tools/gonk.py` whose `seed` still files one item per task, and nothing
keeps those copies in sync. On 2026-11-29 one of them seeded twelve task items on a live ledger.
The team's own fix is in ikigraph (change `seed-retired`: its `seed` refuses, and its router
dispatches no task item filed since 2026-11-23). This change is the kit's half, so repos generated
from now on are born on the story workflow. Michael, 2026-11-30: "Router guard + starter".

## What Changes

- `python3 tools/gonk.py seed` files nothing and exits non-zero, saying a change is one story and
  naming the command that files it (below). `--dry-run` refuses the same way.
- A change is filed as one item with the existing `file` command, keyed `story:<ledger>:<change>`
  and labelled `story`, `change:<id>` and `artifact:<name>` for each artifact its proposal names
  (as `seed` labelled its items, so the sample's artifact queries still find the story), so filing
  it twice files nothing.
- The `spec` profile (`profiles/spec/profile.toml`, `profiles/sections/spec-first.md`), the kit's
  `.gonk/process.toml`, `tools/new.py`'s next steps and the README files (the kit's and each
  template's) say the same, and stop telling anyone to seed.
- The sample changes `tools/new.py` generates stay; they are filed as stories, not seeded.

## Resource map

Not needed: the change takes a behaviour away from an existing command; the story is filed with
the `file` command that already exists.

## Impact

- Artifacts: none (`tools/`, `profiles/`, the templates and the docs only)
- Repos already generated keep their own copy; ikigraph's router guard stops what those copies
  seed.

## Explore

The conversation behind this lives with the ikigraph change: `openspec/changes/seed-retired/explore.md`
in carducci/ikigraph.
