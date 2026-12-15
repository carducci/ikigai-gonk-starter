# apply-by-skill: explore

## Intent

Michael wants the team to get "the same kind of results and consistency using gonk and the swarm and the team that
I was getting when I was interactively running OpenSpec" (2026-12-14). He found out in that session that the
builders had never run OpenSpec's apply skill: they read a sentence about it. He wants:

- **The tools, not the words.** "The key thing is we actually use the tools, not just adopt the words." A story's
  session starts the way his own did: with the apply skill.
- **Determinism.** "There's a lot of determinism in the OpenSpec world and kind of scaffolding that it just doesn't
  make sense to try to either reinvent or throw tokens at trying to emulate poorly."
- **A gate, not a hope.** A repository without the skill gets no story session, and says what to run.

What he would hate: a fallback that quietly runs when the skill is missing; a rule that lives in a prompt's prose
with nothing checking it.

Standards that decided things: "a gate is code with a test, never kickoff text" (pax-explore, 2026-12-01);
[[Everything through openspec apply]].

## Transcript

This change came out of the mago-mcp epic's explore session (2026-12-09 to 2026-12-14). Its transcript is in
carducci/mago-mcp, `openspec/epics/mago-mcp/explore.md`. The part that bears on this change is the OpenSpec audit
("How deeply we were not using OpenSpec").
