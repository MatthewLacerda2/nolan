---
name: issue-batch
description: Run a set of Nolan issues from board to merged — how many branches at once, which ones can safely run together, worktrees, briefs, re-reading the board, and the cleanup that finishes a batch. Use when starting work on one or more issues, when deciding what to start next, or when told to "do the issues".
---

# Working a batch of issues

The user writes many issues and asks for them in batches, leaving how many and in what
order to you. CLAUDE.md holds the rules a batch runs on (the limits per kind of agent,
one worktree per local branch, stage labels, branch names, draft on the first commit);
`coder-brief.md` holds what every coder follows; `ci-merge` holds the gates and the
merge. This skill is how the orchestrator runs a batch on top of them.

When in doubt mid-batch, write a comment on the issue and resume the work where
possible, rather than asking in the chat and spending the night waiting for an answer.
A conversation that plans issues doesn't wait: ask its questions right away.

## The board's signals

- **An assigned issue is in progress; an unassigned one is fair game.** Assign the user
  the moment work on an issue begins.
- **`planning` and `human` are the only stops**; nothing overrides them, and an
  unlabelled issue is ready. When each comes off: CLAUDE.md, *A stage label is the only
  absolute stop*.
- **How an issue reads is the writer's call**; the repo's rules about issues are
  CLAUDE.md's *Issues, labels & priority*. A bug or doc fix is filed without `planning`
  and merged like any other ready PR.

## How many coders, and why

The limits are CLAUDE.md's; the reasons are here, so they are kept, not re-argued.

- **Cloud coders ≤3**: each has a machine of its own, but they share the operator's usage
  limits, and merging is one at a time anyway.
- **Local coders ≤2**: a coder's loop is generate, render, look. Two share the GPU and
  the cores without starving each other; a third finishes nothing sooner.
- **Read-only agents** (research, review, planning) **without limit**: they run
  nothing heavy.
- **Cloud or local.** A branch goes to the cloud unless it needs what only the operator's
  machine has: the graphics card (EEVEE itself, how it draws), a timing on this machine, a
  file of the operator's (rusty's checkout, for one), or the pictures the operator
  judges by (`make samples`). A cloud session draws with Cycles on the CPU, which is enough to look
  at a shape.
- **Who runs on what.** The orchestrator runs on whatever model the operator picked;
  everything that writes or judges code runs on the model its definition pins: `coder`
  and `reviewer`, both on Opus at medium (`.claude/agents/`). Dispatch them by
  `subagent_type` and never pass `model` or `effort`, which would override the pin. A cloud
  coder gets the model from the same file (`tools/cloud/launch.py` reads it) and the effort
  from `.claude/settings.json`. The
  orchestrator's own quick read-only searches run on what it picks.
- **A small issue rides in a branch in flight** when it edits files that branch already
  edits: that branch's brief takes it, and its PR closes both (a `Closes #N` line each),
  so no second coder, conflict or CI round is paid. Otherwise it gets its own coder.
- **One worktree per local branch**, under `.claude/worktrees/`, off the latest `main`,
  removed the moment it merges. Each worktree writes its own `out/` and `.gates/`.

## What runs together: file collision, not count

Merging is serialized. A branch that conflicts with one merged ahead of it pays an
update (a merge of `main` into it) and its own CI round. Over separate files that never
happens; over shared code it is a session of conflict resolution. **Before starting a
branch, ask whether it edits the same files as one in flight.** Spread a batch across
families; within one family, run one branch at a time.

The files every branch is tempted to touch, where two at once is the case to avoid:

- everything in `core/`: every family calls it, so a change there is groundwork that
  lands first, alone, and the branches that need it are `Blocked by` it;
- `tools/generate.py` and the family contract;
- the root `README.md` (the layout, the conventions) and `CLAUDE.md`. A new kind goes in its family's
  README alone; only a new family adds its line to the root one;
- the `Makefile` and `.github/workflows/`.

Name the owner of a shared file in every sibling's brief ("stay out of `core/`").

**Split by responsibility, not by parallelism.** Sub-issues that all touch the same
module are one branch. Sub-issues are for work separable *in the code*, not merely
listable.

**An issue that crosses layers is staged when it is written.** One whose change spans
more than one of `core/`, a family's generator, and the tools with their docs is a
parent with ordered stage issues, one pull request each: a review round then re-reads
one stage, and a merged stage is never reopened.
- **Cut where the code separates**, `main` working after each stage (the core helper,
  then the family that uses it, then the tool and its docs), never at a line count.
- **Every stage is filed with the parent**, each `Blocked by` the one before and the
  parent `Blocked by` the last; the parent's body lists them in order. The parent keeps
  the whole *done when*; a stage says what it delivers.
- **Record the relationships**, not only the prose:
  `gh api -X POST repos/MatthewLacerda2/nolan/issues/<n>/dependencies/blocked_by -F
  issue_id=<the blocker's id>` (`-F`, an integer, the issue's `id`, not its number).
- **The parent is closed, never started**: once its last stage merged, the orchestrator
  closes it when its *done when* holds on `main`; what is missing is one more stage.

**A new family is piloted on one kind.** Its first pull request delivers the family's
skeleton and one kind, looked at and reviewed, before the other kinds are briefed: the
technique's faults show on the first kind and would otherwise be copied into every one.

## The brief is a comment on the issue

Its first line is `Brief`. The prompt stays a pointer, and the comment is durable for a
relaunch or a later reader. Standing rules for every coder live in
[`coder-brief.md`](coder-brief.md); change them there, once.

```text
Brief

Branch: `N-short-slug`.
Touches: <the paths and directories this branch edits; required>.
Builds on: <what merged that it must build on, as "PR #N, Seam">.
Siblings in flight: <branch/issue → the files it edits; stay out of them>.
Decisions: <anything already settled, or "none">.
```

**A `Decisions` line states facts, so check each one first.** An unchecked premise
costs a review round. Before writing a brief:
- a proportion or a count taken from the real world is looked up, not remembered;
- a decision resting on a limit (a triangle ceiling, seconds per asset, memory) writes
  out its arithmetic, so a reader can check it;
- a claim about Blender (an operator, a modifier, what the exporter writes) is verified
  in one command against the installed version;
- when a decision removes data from a sidecar or a helper from `core/`, grep its
  consumers, rusty's importer included;
- write "Builds on PR #N merged" only after `gh pr view N --json state` says `MERGED`;
- file an issue first and cite the number it got, never the one you expect.

**Launching a coder: post the `Brief`, then launch.**

**In the cloud**, `make coder ISSUE=N` (`ARGS=--dry-run` to see the routine first). It takes
the issue's newest `Brief`, refuses an issue that is closed, `planning`, `human` or blocked by
an open one, or a brief by someone who cannot push (`ARGS=--unblocked` only when the operator
has lifted the block), and prints the link its session appears under. It does not count the coders
running or see that a brief was launched before: that is yours. Nobody can talk to the
session, so the brief carries everything, and nothing in it may rest on a file that is only
on this machine. A coder that has opened no pull request after half an hour is looked at
there.

**Locally**, the `Agent` tool with
`subagent_type: coder`, no `model` argument, its prompt the issue number and the URL of
the `Brief` comment:

```text
Read `.claude/skills/issue-batch/coder-brief.md` and follow it.
Issue(s): #N. Your brief is the comment at <the brief's URL>; read it there, not the newest `Brief`.
```

**A re-brief** (a review round, a red CI, a conflict) is a new `Brief` comment on the
issue with a `Round:` line under `Brief` naming why, `Round: review | ci | conflict |
other`, that says **add commits on top, merge `origin/main` in only if the PR
conflicts, never rebase**. In the cloud it is `make coder` again, a new session. A local
coder still listed is resumed with `SendMessage`, naming
the new comment; otherwise a fresh `coder` is dispatched on it. The record of the round
is on the PR (`independent-review`, step 2), the instruction only on the issue.

**The pull request is the report.** A coder opens a draft, pushes often, readies when
its gates are green and ends. A coder that ended on a draft with no reason in the
description stalled: read its last message and brief a fresh one to finish the pushed
branch.

## The orchestrator's loop

Per pull request that turns ready:

1. Read the diff and the description; check the `Gates` and `Looked at` lines.
2. **A cloud branch that changes what a generator makes: draw its 48** (`coder-brief.md`,
   *Look at what you make*) in its worktree here, brought up to date (below), in EEVEE, grey
   first. What is plainly wrong goes back as a `Round: review` before a reviewer reads it.
3. Once CI is green on the head, run `independent-review`, or post `No review: <why>`.
4. On `Verdict: merge`, take it through `ci-merge`: update from `main` if behind, wait
   for a green CI run on that head, remove the worktree, squash-merge and delete the
   branch.
5. Re-read the board.

**A cloud branch's worktree here is brought up to date before every use**: its coder pushes
from elsewhere, and an old worktree draws the old geometry with no error. From the main
checkout:

    git fetch origin
    git worktree add .claude/worktrees/<branch> <branch>    # only when it is missing
    git -C .claude/worktrees/<branch> merge --ff-only origin/<branch>

**The operator's pictures are `make samples`'s**: after a merge that changes what a family makes, run `make
samples FAMILY=<name>` on `main`, and make no other picture for the operator. A sheet of 48 is what an agent checks its work
by: it stays in scratch and is never handed over.

What needs this machine and no coder is the orchestrator's: those samples, a comparison
across families.

## Starting, and re-reading the board

At the start: `gh issue list --state open` with labels and assignees, `gh pr list`, and
`git worktree list`; close out what is stray (a branch with no PR, an assignment nobody
works on, a bug with no `Kind:` line). Unassign an issue that turns out never started.

**After every merge, re-read the whole board**, not your list of it: coders and the
operator file mid-batch, and what the merge unblocked is startable now. Count what is
left from `gh issue list`, never from memory. A new label-priority leader is started
next. **A staged parent whose last stage merged is closed, not briefed.** **A root issue
is picked over its instances**: a bug whose `Kind:` names an open root issue is not
started on its own; the root's branch closes it.

## Filing a bug

An agent files only what someone hits (CLAUDE.md, *An agent files what someone hit*),
labelled `agent`. How a finding is classed (a case or a symptom, the fix that scales)
and the `Kind:` line every bug issue carries: `filing-a-bug.md`, beside this file.

## Hand-backs and human checks

**Save, ask, move on.** On a decision that is genuinely the user's (the design in
CLAUDE.md, a departure from the issue): push, mark the PR draft, write the reason in
the description and an issue comment, and take the next startable work. The branch
stops, never the batch. A call the issue did not foresee is not the user's when the
real world has an answer.

**A human check is never a merge hold.** How good an asset looks, a taste call: it goes
under the PR's *For a human* heading, the PR merges when green, and the batch report
gathers it; broken is a bug to file. Claude looks itself (renders) but never waits on
the operator. A judgement the issue left open: take the default, write it down, keep
going.

## Learning from the batch

A batch finds the traps in the tooling faster than anything else, and a lesson that
only reaches the chat is lost. Each one ends **fixed** (a PR removes the cause),
**enforced** (a gate), **documented** (here, `ci-merge` or CLAUDE.md, for what the repo
can't change) or **tracked** (an issue with the evidence). A lesson that blocks the
running batch, or bites twice, is infrastructure: fix it now. Prefer fixing and
enforcing to documenting; a line added here is a line every batch pays to read. A
lesson goes in as the rule, not its story, and before adding one, take out what tooling
or a better model has made unnecessary.

## Finishing and reporting

The batch is done when the main checkout runs what merged:

1. Remove what is left: `git worktree list`, then each finished worktree by its own
   path and its merged local branch. A branch with unmerged work is the user's to
   delete.
2. `git pull --ff-only` on `main`, then `make gates` there.

**The report opens with the human checks**: every unticked `- [ ]` under a *For a
human* heading in the batch's merged PRs, and the `planning` and `human` issues. Then
the issues that took more than one brief and why (`Round:`), the result, what surprised
you (not only what went wrong), and the lessons mapped to their changes. What the
operator wants to hear about above all is the agents' environment: a rule that is
unclear or contradicts another, a missing tool or check, anything that slowed an agent
down. Two things are raised even mid-batch, while they can still be overruled: a change
to the user's files outside the repo, and a decision reversed from what the issue said.
