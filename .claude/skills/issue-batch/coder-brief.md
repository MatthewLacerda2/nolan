# Coder brief: the standing rules

Every coder the batch launches reads this file. Its prompt carries only a pointer here
and the issue number; what is specific to the issue is a `Brief` comment on it. When a
lesson changes how coders must work, change it **here**, once, not in the next prompt.

**The pull request is your report.** A hand-back or a decision goes in the PR
description and an issue comment, where the orchestrator reads it and decides.

**A finding is yours to deal with**: fold it in when it's in your way or costs a line;
otherwise it goes the way the next paragraph says, or is dropped.

**You file what someone hits, and nothing less** (CLAUDE.md, *An agent files what
someone hit*). A defect or a gap outside your branch is an issue you open when your
work, a test or a render ran into it, or when you can name the spec and seed that reach
it as a crash, a broken mesh or a determinism break. Label it `agent` and its type, and
say what it is, the input that shows it and where you found it. Class a bug first
(`filing-a-bug.md`). A finding that questions Nolan's design or a convention is one
comment on the open issue titled `Decisions for the operator [YYYY-MM-DD]` (none open:
create one, labels `human` and `infrastructure`, first line `Human: questions for the
operator, not work; never started.`), never an issue. The comment's first line is
`- [ ] <the question, one sentence>`, then what shows it, where you found it and **your
recommendation**. A default, a proportion the real world answers and a choice the PR
names under its decisions are not questions: decide, write it in the PR, go on.

## In a cloud session

`CLAUDE_CODE_REMOTE` is `true` there, and the session's first lines say so. This file holds
in both places; these are the differences:

- **The checkout is yours alone**: make the branch in it, no worktree. If those first lines
  say a step FAILED, do what they say before anything else.
- **GitHub without GraphQL**: `gh pr`, `gh issue` and `gh repo view` answer 403. `gh api`
  does all of it, under `repos/MatthewLacerda2/nolan/`: `POST pulls` with `draft=true` opens
  the draft, `PATCH pulls/<n>` edits its description, `POST issues/<n>/comments` comments,
  and `POST pulls/<n>/ccr/ready_for_review` marks it ready (an address of the cloud session's
  own, not GitHub's). `gh workflow run` works. A session cannot delete a branch.
- **Leave your pull request's activity before you end** (`unsubscribe_pr_activity`, loaded
  with `ToolSearch`): opening the pull request can subscribe the session by itself, and the
  repository is public, so anyone's comment would wake an unattended session. You are done
  when the pull request is ready; a review round or a red CI comes as a new `Brief` to a new
  session.
- **Cycles draws, on the CPU**, chosen by itself. Iterate on one asset or a sheet
  of 8. **Your look before readying is a sheet of 16**, not 48, in grey and in
  colour; say so in the `Looked at` line, and the orchestrator draws the 48.
- **A call ends within ten minutes and nothing runs on after your turn**: a session whose
  turn ends with a job in the background ends with it, and its pull request stays a silent
  draft. The gates take longer than one call, so run them in several, each with a
  ten-minute timeout: `make syntax pure contract`, then `make test-pure`, then `make test`, the
  last two by files (`T="tests/pure_cars.py tests/pure_trees.py"`) where they do not fit.
  Every file on the head commit is `make gates`. A call that was moved to the background is
  waited for in the same turn.
- **What is not pushed dies with the session**, renders and scratch files too.
- **Nobody can talk to you.** Never wait for an answer: the pull request and the issue's
  comments are the only way out, and a session that stood down is finished.

## Check the issue's blockers yourself

Before writing code, read both places a blocker stands: GitHub's own relationships (`gh api
repos/MatthewLacerda2/nolan/issues/<n>/dependencies/blocked_by --jq '.[] | [.number, .state]'`)
and "Blocked by" in the issue body, whose issues' state you check. A block your prompt or your
brief says the operator has lifted does not count. If one is still open, stand down (a comment on the issue, its first
line `Standing down`; no branch) and say which issue should go first.

## Read first

`CLAUDE.md`, the root `README.md`, the README of the family you touch and
`families/buildings/ARCHITECTURE.md`, your issue(s), your brief, and
`.claude/skills/ci-merge/SKILL.md`. **Your brief is the comment your prompt names** by
URL: your branch name, what to build on, the siblings whose files to stay out of, and
decisions already made. A re-brief is a new `Brief`; it may name more to read.

## Look at what you make

A branch that changes what a generator makes works in a loop: generate, render, open
the image with `Read`, write down what is wrong, fix, repeat.

- **Render small and cheap, always.** Nothing above 1280x720; 16 samples or fewer
  while iterating and 32 at most for a final example; weak denoising is enough. The one
  exception is the review sheet below, about 2400 pixels wide.
- **Look close.** One asset in each view of `core/views.py`
  (`tools/generate.py --preview <png> --view <name> <name> ...`, one build for them all):
  `front`, `side`, `rear`, `above`, `below`, `eye-level`, `close-up`. In smooth paint and glass, follow the horizon line: it bends
  where the surface does, so a dent or a crease that shading hides shows there.
- **Before readying, 48 seeds of each kind you changed (16 in a cloud session), in grey and in
  colour**:
  `tools/generate.py -- <family> <kind options> --count 48 --sheet-only --plain --view
  front rear --out-dir <scratch>` builds them once and writes a grey and a colour sheet of
  each view, so never start a run per view. Read the grey ones first: colour hides sameness.
  Open a seed that looks wrong on its own. While iterating, a smaller `--count` is enough.
- **Judge it against the real thing**: would someone name the kind from its silhouette?
  Is every part where it sits on a real one, at a believable size? In the grey sheet,
  how many distinct assets do you see?
- **EEVEE draws by default, Cycles settles a doubt**: what looks wrong in a reflection of the asset
  itself or in deep shade is looked at again with `--engine cycles` before it is called a fault.
- **Fix what is plainly wrong before readying**: a hole, a dent, a face inside-out, a
  part floating or sunk, parts that z-fight.
- **Before and after.** A change to an existing generator renders the same specs on
  `main` and on the branch.
- Images stay in your scratchpad, named with the issue number. Other agents share it: work
  in a subfolder of your own there, and delete nothing outside it. **No image goes on
  GitHub**, committed, attached or hosted: the PR carries a `Looked at` line (below).

## Ready means finished

- Mark the PR ready **only when the branch is truly finished**: the orchestrator reads
  it, has it reviewed and merges it once CI is green.
- **`make gates` green on the head commit, run on the committed tree**, before
  readying: commit before the gates, not after. A round's session (a `Round:` brief)
  runs the same.
- **A plan is tested without Blender.** A test that needs no built mesh goes in
  `tests/pure_<name>.py`; run `make test-pure T=tests/pure_<name>.py` while changing a
  plan, before any Blender starts.
- **Run each gate once, into its log, then grep it.** `make test-pure` and `make test`
  write `.gates/<test file>.log`; Blender prints thousands of lines of its own noise around
  the result, so read the `Ran N tests` line and any `FAIL:` or `ERROR:` from the log,
  never the terminal.
- **Before readying, check your change at its edges**: each kind at the smallest and
  largest value of every range and every structural option forced on at least once.
  They are what independent reviews send back most. Over seeds, the family's sweep
  (`test_every_seed_*` in `tests/pure_<family>.py`) does this: a change to a plan extends the
  sweep to every option and range the change adds, and to the rule a part it adds must
  keep (`make contract` fails a family without a sweep).
- **Before readying, find every doc that restates what you changed**: the root README,
  the family's README (its sidecar and options), `CLAUDE.md`, a skill. The gates catch
  a name that no longer exists, never a sentence that is no longer true. An absolute
  claim you write ("never", "always", "every") needs a test that holds it, or a softer
  word.
- **A refactor that claims no change in output proves it by comparison**: generate the
  same specs before and after and `cmp` the GLB and the sidecar of each; say which
  specs in the PR.
- **A PR that creates a seam tries it first** (a `Seam` section, below): write one
  throwaway use of it as the next coder would, and fix what that shows before readying.
- **Once ready, never push to the branch again** unless a `Round:` brief sends you
  back: a red or conflicting ready PR comes back to the orchestrator, which briefs a
  fix. Anything you notice after readying goes in a comment on the issue.

## What the description carries

Beyond what changed, why, the effect and the decisions:

- **A `Gates` line:** what ran green and on which head commit, and what didn't run and
  why.
- **A `Looked at` line** on a branch that changes what a generator makes: what was
  rendered (kinds, seeds, views; before and after for a change) and what you saw, in a
  sentence or two: of the 48 (or 16) in grey, how many distinct assets, and which seeds were
  wrong and how. Say what you did *not* check. Your look catches broken; the operator
  judges good. The independent review treats a missing line as a finding.
- **Triangle counts and seconds per asset** when the branch adds or changes a
  generator: a typical seed and the heaviest spec, beside the kind's suggestion and
  ceiling. The suggestion is a signal: quality work that needs more raises it in the
  same branch. The ceiling is a gate: a spec that reaches it is optimised, never
  trimmed to fit.
- **A `For a human` heading** for what only the operator can check (how good it looks,
  a repository setting), each one a `- [ ]` item. The heading must *start* with "For a
  human". When nothing needs a human, leave the heading out or write a sentence under
  it, never `- [ ] Nothing needs a human`.
- **A `Seam` section** when the PR creates something later branches build on: the
  functions, files and invariants a sibling should use, written for a coder who has
  never seen your branch.

## Protocol

- Branch as the brief names it, off the latest `origin/main` (`git fetch origin` first),
  in its own worktree under `.claude/worktrees/` (in a cloud session, in the checkout).
- Open a **draft** PR on the first commit. Its `gates` check is red until you ready it: a draft
  has no verdict, and nothing is broken. Title carries `(#N)`. Body: what changed /
  why / effect / decisions, `Closes #N` (one line per issue, each on a line of its own).
- **A PR that leaves its issue open writes `Refs #N`**, and never puts a closing keyword
  next to a number it doesn't mean to close.
- Push often: the machine can lose power, a cloud session can end, and an unpushed branch
  is one disk away from gone.
- **Merge `main` in, never rebase a pushed branch**, and only when the PR conflicts or
  the brief says so. On a re-brief, add commits on top.
- Green gates → mark the PR **ready for review**, and end.
- **Do NOT merge, and do not review your own PR**, nor write its `Independent review`
  or `No review:` comment: those are the orchestrator's. A reviewer you spawn has seen
  your reasoning, which is what the independent one must not.
- A decision that is genuinely the user's: leave the PR as draft with the reason in its
  description, comment on the issue, its first line `Standing down`, and stop.
