# Design: apply-by-skill

## Context

`story-items` gave a story its own preamble, whose rule 2 named the apply workflow in prose with a fallback. The
worker starts the agent with one argv word, `{prompt}`, in a command each loop's config sets
(`claude -p --permission-mode bypassPermissions {prompt}`).

## Decisions

### D1. The skill's own slash name, on the prompt's first line

Claude Code lists a committed skill as a slash command of the same name, and expands a prompt that begins with
one. So the worker needs no new flag and no loop's config changes: only the prompt's first line.

Proved headless on Tamariz, 2026-12-14, in a scratch repository with one change and one task: the session ran
`openspec list --json`, `openspec status --change hello --json`, `openspec instructions apply --change hello
--json`, read the proposal, spec, design and tasks, did the task and ticked it, and followed a rule written after
the first line. Twice: with `/opsx:apply`, and with `/openspec-apply-change` after deleting `.claude/commands/`.

- Alternative rejected: `/opsx:apply`. It needs `.claude/commands/opsx/`, which MagoTech does not commit; the skill
  alone is what every repository with OpenSpec's Claude files has.
- Alternative rejected: the rules in `--append-system-prompt` and the prompt only the slash command. Every loop's
  config would change, by hand, under sudo.

### D2. The gate is a file check in the story's checkout

`apply_skill_problem` looks for the skill's file in the worktree, on the branch the story runs on, after the
workspace is made and before the repository's prepare step. A story branch cut before the skill was merged is
refused until its base carries it. The hand-back is the one a bad `Base:` line gets ("hands it back without
starting"), so the router and Dax treat it the same way.

- Alternative rejected: the worker runs `openspec init` itself when the skill is missing. It would put generated
  files into a story's pull request that nobody asked for, in every repository, one story at a time.

### D3. No check that the skill is current

MagoTech's skill is from OpenSpec 1.6.0 and still drives the same CLI steps. Staleness is each repository's CI's
to catch.

## Sensors

| Requirement | Test |
|---|---|
| A story's session begins with the apply skill | `tests/test_worker_story.py` `TheBrief.test_a_storys_session_begins_with_the_apply_skill`, `test_a_story_runs_under_the_story_preamble` |
| A story does not start without the apply skill | `TheApplySkill.test_a_repository_without_the_skill_gets_no_session`, `test_a_plain_item_needs_no_skill` |

## Open

- The hermetic tests use a fake agent, so they prove the prompt, not Claude's expansion of it. That proof is the
  headless run in D1, and the first live story.
