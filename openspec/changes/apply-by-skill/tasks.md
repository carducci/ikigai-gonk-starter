# apply-by-skill: tasks

## 1. The skill here

- [x] 1.1 `openspec init --tools claude` in this repository; commit `.claude/` as written

## 2. The worker

- [x] 2.1 `APPLY_SKILL` and `apply_skill_problem`; `work_claimed` hands a story back without starting when the
  checkout has no skill. Proof: `TheApplySkill` (A story does not start without the apply skill)
- [x] 2.2 `STORY_PREAMBLE` begins `/openspec-apply-change {change}`; rule 2 says so and drops the fallback. Proof:
  `TheBrief` (A story's session begins with the apply skill)
- [x] 2.3 `worker/README.md`, "The brief"

## 3. Verify

- [x] 3.1 `scripts/gates.sh`
- [x] 3.2 `openspec validate apply-by-skill --strict`
