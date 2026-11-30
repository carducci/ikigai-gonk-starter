## ADDED Requirements

### Requirement: Seed files no task as a ledger item

`tools/gonk.py seed` SHALL file nothing and SHALL exit non-zero with a message that names the
`file` command which files a change as one story, with or without `--dry-run`.

#### Scenario: A change in flight is seeded
- **WHEN** someone runs `python3 tools/gonk.py seed` in a generated repo with a change in flight
- **THEN** no item is filed, the exit status is non-zero, and the message names
  `file --key story:<ledger>:<change>`

#### Scenario: A dry run
- **WHEN** someone runs `python3 tools/gonk.py seed --dry-run`
- **THEN** it refuses with the same message and asks gonk nothing

### Requirement: A generated repo is told to file a change as one story

A repo generated with the `spec` profile SHALL describe filing each change as one story item, and
SHALL NOT tell anyone to seed.

#### Scenario: A new repo's next steps
- **WHEN** `tools/new.py` generates a repo with the `spec` profile
- **THEN** its printed next steps, its AGENTS.md section and its README name the story `file`
  command, and none of them mentions `seed`
