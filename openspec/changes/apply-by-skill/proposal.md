# apply-by-skill: a story is applied with OpenSpec's own apply skill, or not at all

## Why

Michael, 2026-12-14, planning mago-mcp's first chain of stories: "There's a lot of determinism in the OpenSpec world
... that it just doesn't make sense to try to either reinvent or throw tokens at trying to emulate poorly." And: "the
key thing is we actually use the tools, not just adopt the words."

An audit that day found the builders had never run OpenSpec's apply skill. The story preamble (`story-items`, rule 2)
names it in a sentence, "its `.claude/skills/openspec-apply-change` skill when it has one, else the steps
`openspec instructions apply` prints", and only MagoTech commits that skill. In ikigraph, ROC-slack-door and this
repository every story ran on the fallback wording: a model reading a sentence about a tool.

A headless proof on 2026-12-14 (Claude Code 2.1.347, OpenSpec 1.16.1) showed the real thing works unattended: a
session whose prompt begins `/openspec-apply-change <change>` runs `openspec status --change`, then
`openspec instructions apply --change --json`, reads the files those list, applies and ticks the tasks, and still
follows the worker's rules written after that line.

## What Changes

- **A story's session begins with the skill.** The first line of a story's prompt is
  `/openspec-apply-change <change>`. The worker's rules and the item follow it.
- **No skill, no session.** A story in a repository whose checkout has no
  `.claude/skills/openspec-apply-change/SKILL.md` is handed back without starting, saying what to run
  (`openspec init --tools claude`). The fallback wording is gone.
- **This repository commits the skill.** `.claude/skills/` and `.claude/commands/opsx/`, as OpenSpec 1.16.1 writes
  them.

## Capabilities

### New Capabilities

- `story-apply-skill`: how a story's session is started with OpenSpec's apply skill, and what happens without it.

### Modified Capabilities

None. (`worker-story`, from `story-items`, is not archived into `openspec/specs/` yet; its requirement "A story's
brief names the OpenSpec apply workflow" is superseded by this capability when both are archived.)

## Impact

- Artifacts: `worker`
- `tools/worker.py` (`APPLY_SKILL`, `apply_skill_problem`, `STORY_PREAMBLE`, `work_claimed`),
  `tests/test_worker_story.py` (`TheApplySkill`, `TheBrief`, `StoryRig`), `worker/README.md` ("The brief").
- **Order of merges.** A builder loop that runs this worker refuses stories in a repository without the skill. The
  skill is merged in ikigraph, ROC-slack-door and mago-mcp before this change is installed on the loops. MagoTech
  has it (written by OpenSpec 1.6.0).

## Non-goals

- Checking that a committed skill is current (`openspec update --dry-run`). Each repository's CI can; mago-mcp's
  story `openspec-in-ci` does.
- `openspec archive` when a story merges.
- Agents other than Claude Code: the builder loops run Claude only.

## Variances

None.

## Before it starts

Nothing. Built by Pax in the session at Michael's word (2026-12-14).

## Builds on

None.
