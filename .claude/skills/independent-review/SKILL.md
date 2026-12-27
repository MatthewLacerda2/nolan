---
name: independent-review
description: Use before a Nolan PR gets its go-ahead to merge (a `Verdict: merge` line) when it changes what a generator makes (a family's plan or build, its kinds), touches `core/`, the family contract, a sidecar or determinism, changes CI, the gates or an agent doc, or is a refactor — and whenever the user asks for an open or merged PR to be reviewed. Dispatches a fresh, read-only reviewer that never saw the coder's reasoning, then has the coder answer its findings.
---

# Independent Review

## Why it exists

The operator does not read the code, so besides the gates a PR gets one outside read:
this one. A coder reviewing its own diff reviews what it meant to write, not what it
wrote, and the orchestrator who briefed it shares the brief's blind spots. The reviewer
is a separate agent that reads the PR the way an outsider would, and it is never told
what to think of it. **Everything below exists to keep the coder's bias out of the
reviewer.**

The review itself is Claude Code's `code-review` skill. It ships with Claude Code and
moves with every new model, so this skill only says when to run it, how to dispatch it
without bias, and what to do with what it finds; it never restates how to review.

**The reviewer answers two questions: was the intent followed (does the PR deliver what
its issue asks), and what do the tests not see (a case they miss, or claim to hold and do
not).** Whether the code works is proved before it, by the tests and CI, so a review only
reads. It does not propose improvements, and
it does not look for defects in code the PR left alone: a finding there is reported
only when this PR makes it reachable or worse.

## When

Before the go-ahead, when the PR does **work Nolan does itself**:

- **what a generator makes**: a family's plan, build or kinds;
- **the shared ground**: anything in `core/`, the family contract
  (`families/<name>/__init__.py`, `tools/generate.py`);
- **a sidecar or determinism**: what a sidecar holds, anything a plan reads that could
  carry a clock, an unseeded choice or an iteration order;
- **the development machinery**: `.github/workflows/`, the `Makefile` gate verbs, a
  hook, how a gate decides;
- **an agent doc**: any `CLAUDE.md`, `.claude/skills/**` or `.claude/agents/**`,
  whoever wrote it, since it changes how every agent works;
- **a refactor**: code moved or reshaped across modules, whatever its size.

**No review** for what is standard, mechanical, or proved by a gate alone:
documentation (a README, never an agent doc); a mechanical merge of `main`; a change
to comments only; a new kind that is a row of data beside its siblings, with its tests.
When a PR is both, the trigger wins. Such a PR gets a `No review: <why>` comment
instead of a record.

And on demand: when the user asks for a PR to be reviewed, open or merged (*Catching up
on a merged PR*).

## Dispatch

- **After CI, never before**: every part of CI is green on the head that is reviewed. A
  red or running one waits, or goes back to the coder first.
- **A fresh agent**: the `Agent` tool with `subagent_type: reviewer`, and no `model`
  argument. The definition in `.claude/agents/` pins Opus at medium whatever model
  orchestrates, and an argument would override it. **Never `"fork"`**: a fork inherits
  the orchestrator's context, and with it the bias this skill exists to avoid. The
  definition gives it its own worktree: `code-review` checks the PR out to read it, and
  in the shared main checkout that moves other agents' branches. When the Agent tool
  does not list `reviewer` (the session started before the definition existed), restart
  the session rather than fall back to another type.
- **It reads, and runs nothing of Nolan's**: no test, no seed sweep, no measuring script
  of its own, no Blender. It reads the PR, the repository and the issue with read-only
  commands, and makes no edits, commits, pushes or comments. A case it suspects and
  cannot settle by reading is reported as a blind spot, with the spec that would show it:
  the coder runs it, and adds the test.
- **The prompt carries only what an outsider would get:** the PR number, the issue it
  closes, the steering for the PR's nature, and the template below. **Not** the brief,
  a summary of the change, the coder's rationale, what was already checked, which
  differences are "known and fine", or what you expect it to find. The PR description
  is fair game (it is what the author tells every reader), and the reviewer tests its
  claims rather than trusting them.
- **One reviewer per PR**, all dispatched in the same message when there are several.
- **Every review runs at `medium`**, as every agent does. Called without a level,
  `code-review` reuses whatever was typed last in the session, so `medium` is always
  passed.

### Prompt template

```
Review PR #<n> of MatthewLacerda2/nolan. It closes issue #<i>: read it with
`gh issue view <i> --comments`; it is what the PR is meant to deliver.
Read the root CLAUDE.md and the README of every family the PR touches first:
they hold the conventions the code must follow.

The effort level is `medium`. Read `gh pr diff <n>` first. If it touches `core/`,
the family contract, a sidecar, or anything a plan reads that could break
determinism, name that path and read it hardest. Then run the `code-review` skill
on PR #<n> (pass the PR number in its arguments) at `medium`, without `--comment`
and without `--fix`, and wait for it to finish before you answer. Called without
the number, the skill reviews the checkout's own local diff, which is not this PR:
if what it reviewed is not `gh pr diff <n>`, discard its findings and review that
diff yourself. You run in your own worktree: check out or fetch what you need
there, never in the main checkout, which other agents share. Read the PR
**detached**, with no local branch name:
`git fetch origin pull/<n>/head && git checkout --detach FETCH_HEAD`.
You only read: no edits, commits, pushes or comments, and run nothing of Nolan's (no
test, no plan over seeds, no script that measures, no Blender).
Other agents share the scratchpad: work in a subfolder of your own there, and
delete nothing outside it.

CI is green on this head: whether the code works is not your question.

Your job is two questions: does this PR deliver what its issue asks, and what do
its tests not see (a spec no test covers, a test or rule that holds less than it
says, a doc that now says the wrong thing, a family the diff does not name but
breaks)? Propose no improvement, and report a defect in code the PR
left alone only when this PR makes it reachable or worse.

Look especially for: <the steering lists for the PR's nature, pasted whole>.

Start your answer with the level you ran at, in one line. Then answer with one
entry per finding: path and symbol, the defect in one sentence, a concrete
failure scenario (spec and seed, or state → wrong result or crash), and whether
it must be fixed before merge. Verify each one by reading the code before reporting it;
one that only a run can settle says so, with the spec to run. An empty list is a valid answer.
```

### Reread

A round's re-read reads the round, not the pull request again: **a reviewer survives
more than one round by reading only what changed since its last verdict.** The prompt
above, with these lines in place of its *Read `gh pr diff <n>` first* through *Your job
is two questions*:

```
This PR was reviewed at <verdict sha> and sent back with these findings, pasted
from the record: <the must-fix findings, whole>. Read only what came after:
`git diff <verdict sha>..<head>` (a merge of `main` in it is not this PR's: read
`git log --no-merges <verdict sha>..<head>` for its own commits). Your job is two
questions: does each finding above stand fixed, and did these commits make a new
problem or a blind spot in the tests? A defect in code older than <verdict sha> is reported only when these
commits make it reachable or worse; one the first read passed or dropped is not
raised again.
```

The re-read is a new `reviewer` agent, never the first one resumed: what it needs from
the earlier round is in the record, and nothing else should carry over.

### Steering, by nature

Paste every list whose trigger the PR hits.

- **What a generator makes**: the family's seed sweep (`test_every_seed_*` in
  `tests/pure_<family>.py`) plans thousands of seeds with every option forced and holds the family's
  placement rules, so read it rather than redo it: does it cover every option, range
  and part the PR adds, and does its rule hold the new part? Beyond it: a degenerate
  result only the built mesh shows (a zero-size part, a face with no area, parts that
  intersect, a mesh open or inside-out); the kind's triangle ceiling held by
  a test at the largest spec, and its suggestion still near what a typical seed takes; the sidecar still matching the mesh (dimensions, positions, names); the
  conventions (metres, front at -Y, object per material role, origin of a moved part).
- **What is seen**: the PR description carries a `Looked at` line
  (`issue-batch/coder-brief.md`) naming what was rendered before and after and what
  was seen. You do not run Blender, so you do not re-render: check only that the line
  is there and covers what the diff changes. A missing line, or one that skips a change
  the diff makes visible, is a finding.
- **Shared ground** (`core/`, the contract, `tools/generate.py`): every family that
  calls what changed, not only the one the PR is about; a default that moved; a helper
  generalised before a second family needed it.
- **Sidecar / determinism**: a choice not drawn from a seeded stream; iteration over a
  `set` or anything unordered; a float written unrounded where its siblings are rounded;
  one stream now feeding two concerns, so a `color_seed` moves geometry; the README's
  account of the sidecar still true.
- **Development machinery**: a red gate still fails `make gates` and the CI job; a
  script error inside Blender still exits non-zero; triggers still fire (drafts, pushes
  to `main`); `make gates` and CI still run the same commands.
- **Agent docs**: each rule still agrees with the root `CLAUDE.md` and the skills it
  touches; a skill still names a verb, flag or path that exists; each line states the
  rule without its history; no doc now tells an agent to do something a gate refuses.
- **Refactor**: same output for the same spec and seed (the PR shows the comparison);
  callers left on the old path; moved code still tested; dead code left behind; scope
  beyond the refactor.

## Answering the findings

**Wait for the whole report.** The reviewer can be wrong, so the orchestrator checks
every finding against the code first (by reading, as the reviewer did), then:

0. **Sort them first** (CLAUDE.md, *An agent files what someone hit*). A finding is
   **must-fix** when it is a failure someone will hit on a real path: a wrong result,
   a broken mesh, a crash, a regression, a doc that now says the wrong thing, a
   structural or tooling crack. A finding nobody would hit, a hypothetical edge, a test
   that could be stronger, a style nit: fold it in only when it costs a line, otherwise
   drop it, and don't file it. A reviewer told to look hard always finds more; most of
   it is noise for this project.
   A **blind spot**, a case that only a run can settle, is sorted by what it would be if
   it is true: a must-fix failure that a default seed or an option can reach goes back to
   the coder with its spec, to run and to test; any other is dropped. The record says
   which.
1. **Must-fix** findings go back to the coder, never to the orchestrator's own hands:
   a coder still listed is resumed with `SendMessage`; otherwise a new `Brief` comment
   with a `Round: review` line and a fresh coder (`issue-batch`, *The brief is a comment
   on the issue*). Anything declined gets its reason. A finding that needs a decision no
   rule settles goes to the user, and the PR goes to draft naming it.
2. **One PR comment, headed `Independent review`**, lists every finding and what became
   of it: fixed (with the commit), dropped (in a word), sent to the user, or filed as an
   `agent` issue (with its number) when it lies outside the branch and passes that bar.
   No findings is said too. It is the record that the review happened. **The record
   ends with one line of its own, the verdict**: `Verdict: merge on <sha>` (findings
   answered, the head reviewed), `Verdict: round on <sha>` (must-fix findings sent
   back) or `Verdict: hold on <sha>` (a decision for the user). A `merge` holds while
   the head is that sha or only merges of `main` followed it; any other commit voids
   it. The outcomes of a later round are a new comment headed `Independent review` with
   its own verdict line; the newest wins. It reports, it never instructs: "sent back to
   the coder", never "fix in this branch".
3. **Three reviews at most.** A third that does not say `merge` turns the pull request
   to draft and goes to the user with what keeps failing.
4. Then the go-ahead: the `Verdict: merge` line, on a record of the answered findings.
   The review does not replace the gates or CI (`ci-merge`).

## Catching up on a merged PR

Same dispatch, on the merged PR's number. Its fixes go in a **new PR** off `main` (or an
issue, when they are larger than a fix), whose description names the reviewed PR; the
`Independent review` comment goes on the reviewed PR and links the fix.

## Common mistakes

- Dispatching a `fork`: it is the orchestrator again, with its blind spots.
- Dispatching `general-purpose`, or passing `model`: the reviewer then runs on whatever
  model orchestrates, not the pinned one.
- Pasting the `Brief` or a summary "to save it time"; it then reviews the summary, not
  the code.
- Resuming the first reviewer for a re-read: it carries its first reading with it.
- Letting the reviewer push its own fixes. It reports; the coder fixes.
- Letting `code-review` run without the PR number: it then reviews the checkout's local
  diff, some other change entirely.
- Writing `Verdict: merge` before the outcomes are answered: a record posted while the
  coder still fixes says `Verdict: round`.
- A reviewer that checks the PR out into a named branch: the worktree goes, the branch
  stays in the shared repository. The prompt says to read it detached.
