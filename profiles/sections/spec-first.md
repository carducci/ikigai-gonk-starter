## Spec first

- **A change in behavior starts as a change folder**, `openspec/changes/<id>/`: its proposal,
  its spec deltas and its `tasks.md`, written before the code. A fix that restores what a spec
  already says needs none; anything that changes what a spec says does.
- **A change is one story.** File each change once, as one ledger item:
  `python3 tools/gonk.py file --key story:<ledger>:<change> --labels story,change:<change>,artifact:<name> "<change>: <outcome>"`,
  with one `artifact:<name>` for each artifact its proposal's `Artifacts:` line names.
  The key makes a second filing file nothing. Whoever claims the story applies the whole
  change, in one pull request; its tasks are that holder's checklist, never items of their own.
- **Work the tasks in their written order.** `tasks.md` lists a change's tasks in the order
  they are meant to be done; take them in that order, and check a task's box in `tasks.md`, in
  the commit that does its work.
- **Keep the spec true.** When a change is finished, its deltas become what `specs/` says and
  the change folder moves to `changes/archive/`, in the same pull request as its last task.
