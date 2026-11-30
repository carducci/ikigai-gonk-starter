# openspec/

What this system is supposed to do, written where the code is, in
[OpenSpec](https://github.com/Fission-AI/OpenSpec)'s layout (1.x). It is the default spec
format here; `.gonk/layout.toml` declares it as a `[[spec]]` entry, so another format can
sit beside it later with its own mapping.

```text
openspec/
├── config.yaml     OpenSpec's project file
├── specs/          what the system does NOW, one folder per capability: specs/<capability>/spec.md
└── changes/        what someone PROPOSES, one folder per change: proposal.md, specs/…, tasks.md
    └── archive/    finished changes, moved here intact by `openspec archive`
```

Both halves are empty in the starter; the library-lending sample fills them. Nothing here
needs OpenSpec's own CLI: the format is Markdown with fixed heading prefixes
(`### Requirement:`, `#### Scenario:`), and the
[gonk Book's spec part](https://ikigai-rs.github.io/ikigai-tutorial/gonk/spec/openspec.html)
teaches it and lifts it to a graph.

**A change is one story on the ledger**, never one item per task. File each change once:

```sh
python3 tools/gonk.py file --key story:<ledger>:<change> --labels story,change:<change>,artifact:<name> "<change>: <outcome>"
```

It carries one `artifact:<name>` label for each artifact the proposal's `Artifacts:` line names
(none when it names none). The key makes a second filing file nothing. Whoever claims the story applies the whole change
in one pull request, and `tasks.md` is that holder's checklist, worked in its written order.

## Three conventions that are ours, not OpenSpec's

- **Artifacts.** A spec names the artifacts that implement it, and a change names the
  artifacts it touches, on one line that starts with `Artifacts:` and lists each name in
  backticks. In a spec it goes in `## Purpose`; in a change, in `proposal.md`'s `## Impact`:

  ```markdown
  ## Impact
  - Artifacts: `service`, `cli`
  ```

  Each name is a directory under `artifacts/`. `python3 tools/gonk.py init` refuses a name
  with no directory. OpenSpec reads the line as ordinary prose.
- **A task names its requirement.** A task that ends in a requirement's name in parentheses,
  `- [ ] 1.2 Return the turn (Players alternate)`, says which requirement it implements (the
  gonk Book's convention). The sample's tests hold each citation to a requirement its change's
  delta adds or modifies, so a typo is caught rather than citing nothing.
- **A task names its model.** After its number a task may carry `[haiku]`, `[sonnet]` or
  `[opus]`: `- [ ] 1.1 [sonnet] Do x`, a hint to whoever applies the change about the model
  that fits the task. Nothing files it or reads it; it is a convention of `tasks.md`.
