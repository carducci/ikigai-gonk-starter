## ADDED Requirements

### Requirement: A story's session begins with the apply skill

The worker SHALL start a story's agent with a prompt whose first line is `/openspec-apply-change <change>`, the
repository's own OpenSpec apply skill, followed by the story's rules and the item.

#### Scenario: The first line

- **WHEN** the worker starts the story for the change `add-widget`
- **THEN** the prompt begins `/openspec-apply-change add-widget`, then an empty line, then the worker's rules

#### Scenario: The rules say what the first line is

- **WHEN** the agent reads rule 2
- **THEN** it says the session began with that skill, to run the `openspec` commands it names, and that a step
  that asks the user is a `Question for Dax:`

### Requirement: A story does not start without the apply skill

The worker MUST NOT start an agent for a story when the story's checkout has no
`.claude/skills/openspec-apply-change/SKILL.md`. It SHALL hand the item back without starting, naming the file and
the command that writes it.

#### Scenario: A repository without the skill

- **WHEN** a story is claimed in a repository that never ran `openspec init --tools claude`
- **THEN** no agent starts and no prompt is written
- **AND** the item is let go with a comment that names `.claude/skills/openspec-apply-change/SKILL.md` and
  `openspec init --tools claude`

#### Scenario: A small item

- **WHEN** an item that is not a story is claimed in that repository
- **THEN** it runs as before
