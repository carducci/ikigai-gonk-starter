# Explore transcript: ci-runner-env

## Intent

Give the kit a green Linux worker-boundary job again without loosening the guard that keeps
`ci-linux.sh` off real machines. Found by Pax on spec PR 93 (seed-retired) on 2026-11-30; Michael
asked for it as its own story. Questions mid-flow go to Dax, who answers from this, the proposal
and the design.

## Transcript

Michael's words are verbatim; Pax's are its text, without tool output.

**Pax** (2026-11-30 02:13Z), reporting on spec PR 93:

Its three gates jobs pass and so does the macOS worker job. The Linux worker job fails, for a
reason unrelated to this spec:
- GitHub's Linux runner now ignores `sudo -E` ("preserving the entire environment is not
  supported").
- Without that environment, `ci-linux.sh` can't tell it's on a GitHub runner and refuses to run.
- The starter's main branch hasn't had a CI run since 11-09, so main would fail the same way today.
- You may need the admin bypass to merge PR 93.

Should I spec the starter's broken Linux CI job as its own story?

**Michael** (2026-11-30):

Yes, spec it

**Pax** (2026-11-30), while writing it:

The scripts read only two variables before acting, `GITHUB_ACTIONS` and `RUNNER_ENVIRONMENT`
(`SUDO_USER`, which `worker-setup.sh` uses for the admin, is set by sudo itself). So the fix names
those two with `--preserve-env` in both jobs, keeps the guard exactly as strict, and makes its
refusal say what to pass, so the next red job explains itself.

**Pax** (2026-11-30 04:50Z), writing the builder loop that would apply this story:

Its task 1.1 edits `.github/workflows/ci.yml`. A builder's GitHub token has no Workflows
permission, on purpose (the worker README: a worker must not edit CI), so the builder can apply
2.1 and the checks but can't push 1.1, and 3.2 (both worker-boundary jobs pass) can't pass without
it. Three ways:
1. Make 1.1 your step: the builder applies the rest and opens the PR; you add the one-line
   `ci.yml` commit to its branch before you merge, and 3.2 is checked on your commit. A small spec
   amendment and a human-task item.
2. Give the builder token Workflows permission. One story applied whole, but a worker that can edit
   CI can weaken the gates that check it.
3. You make the whole change yourself, about 10 lines, outside openspec apply.

**Michael** (2026-11-30):

Option 1, open the spec PR
