---
name: ci-merge
description: Take a finished Nolan branch through to merged — the gates, CI, verifying a run happened on the head commit, updating a branch from `main` and its conflicts, and the merge itself. Use when a branch is ready, when a pull request has gone red, or when merging anything into `main`.
---

# Getting a branch merged

The steps and the traps. `CLAUDE.md` says why merging is serialized; this is how.

## Draft or ready

- **Open the PR on the branch's first commit**, unasked, so no branch is a stray with
  no documented purpose. Branch names: `{issue_number}-short-slug` for a PR that closes
  an issue (`12-car-wheel-arches`), a readable slug of the subject for an issue-less
  one (`document-sidecar`), lowercase-hyphenated.
- **Draft** while the work is in progress, or whenever it is blocked or needs the user:
  a decision you can't make, another PR or issue that must land first, human help. Say
  why in the description. **Ready for review** once the work is done and nothing more
  is needed from the user. Readying, or a push to a ready PR, starts a run.
- **A draft's `gates` check is red by design**: no test ran, its message is "a draft has no
  verdict; ready it", and nothing needs fixing. It holds the merge until the run that
  readying starts has ended and its own `gates` replaces it; until then read the parts.
  Re-running the draft's run stays red: it still sees a draft.
- **The description** says what changed, why it belongs in Nolan (the project-level
  value its label classifies, not how you got there) and the effect, and carries the
  PR↔issue link. Check the number in a closing keyword: a typo silently closes the
  wrong issue.
- **Why one tree at a time:** two PRs can each be green alone and break `main` together
  (a renamed helper in `core/`, a changed signature) with no textual conflict. A branch
  takes `main` by a merge: nothing rewritten or forced, a conflict resolved once; the
  squash keeps the branch's history off `main`.

## Before marking a pull request ready

    make gates

All green, fastest-failing first, run on the committed tree:

- `make syntax`: every Python file compiles.
- `make pure`: every family module except `build.py` and `addon.py` imports in plain
  Python, where there is no `bpy`.
- `make contract`: every family defines what `tools/generate.py` uses, declares none
  of the tool's own options, lists its kinds, validates each kind by its defaults without Blender and has a seed
  sweep, a `test_every_seed_*` test in `tests/pure_<family>.py` (`tools/contract.py`), and one that makes levels of
  detail a `test_every_level_*` one. It also fails a test that makes a temp
  folder that stays behind (`mkdtemp`, `delete=False`): `temp_dir(self)` of `tests/temp.py` is removed,
  and a module of `core/` or `families/` that uses `random` outside `core/streams.py`.
- `make test-pure`: every `tests/pure_*.py`, the tests that need no Blender (the plans
  and seed sweeps), in plain Python.
- `make test`: every `tests/test_*.py` inside headless Blender, two files at once
  (`JOBS=<n>`).

All but `make test` run on the Python version in `.python-version`, which CI reads too. The
`python:` line names the version that ran: a machine without that one runs its `python3`,
so CI may still fail what passed there.

Both test verbs write `.gates/<name>.log` per file and print one line per file (its slowest
test named) and the failing tests' names; `T=tests/test_cars.py` runs one file.

`BLENDER=<path>` names a Blender other than the one on `PATH`. The gate passes
`--python-exit-code 1`, so a script that dies on an import error fails the gate instead
of looking green.

- **CI runs the same verb in parts** (`.github/workflows/ci.yml`): each `part` job runs `make
  gates PART=2/8` on a machine that `tools/cloud/setup.sh` readied, as it does a cloud
  session, with no GPU: previews are drawn by Cycles on the CPU there, never by EEVEE. A
  test that needs a real GPU says so and goes under the PR's *For a human* heading.
  `tools/run_tests.py` deals the tests of all files out over the parts, the longest first to
  the part with the least, by the seconds in `tests/seconds.txt`. A new test needs no line there.
- **The job `gates` is the verdict**, and the check `main` requires: green only when every
  part is. On a draft it is red (*Draft or ready*); any other red one is read in the red
  part's own job, and rerun here with that part's `PART=` or the file's `T=`.
- **When the parts end far apart, `make seconds`** renews that file from CI's newest runs on
  `main`, or from a branch's own with `RUN=`. A new family is when it is due: its long tests are
  not known yet, count as ordinary ones and can meet in one part. GitHub's machines differ in
  speed, so a level deal ends somewhat uneven all the same.
- **When they all grow long, add a number to the workflow's `part` list.** That does not
  shorten a single test: one that nears a part's length is split in the test file.
- **A bug fix's test must fail without the fix.** Check it by hand before readying:
  run the new test on the merge base with only the test file laid over it.
- **Human-only checks** go under a heading that starts `For a human`, as `- [ ]` items.
  They never hold the merge.

## The merge, one tested tree at a time

The orchestrator merges, never a coder, and only a PR whose newest review record says
`Verdict: merge on <sha>` (or that has a `No review:` comment), with its head at that
sha or only merges of `main` after it.

1. **Update it if `main` moved**: in the branch's worktree (a cloud branch's is brought up
   to date first: `issue-batch`, *A cloud branch's worktree here*), `git fetch origin &&
   git merge origin/main`, push. No hand edit was needed: the verdict stands. A conflict:
   *Updating a branch from `main`*, below.
2. **Wait for the run on that head, and read it finished**:
   `gh pr checks <n> --watch`, then `gh run view <id> --json headSha,status,conclusion`
   and check `headSha` is the PR's head. **Zero checks is not green**: a head no run
   built is dispatched (`gh workflow run ci.yml --ref <branch>`) and waited for.
3. **Squash-merge and clean up**: remove the branch's worktree by its own path first
   (`git worktree remove .claude/worktrees/<branch>`: `--delete-branch` cannot delete a
   local branch a worktree holds), then `gh pr merge <n> --squash --delete-branch`, and
   re-read the board (`issue-batch`).

4. **When it changed what a family makes**, `make samples FAMILY=<name>` on the new `main`
   (`TO=<folder>` where the operator looks): the operator's pictures of it, and the only ones.

One PR at a time: the next one is updated from the new `main` and tested on it before
it merges.

## A red ready pull request stays ready

Fixed in the next commit, by its coder through a `Round: ci` brief, not sent back to
draft. Draft is for unfinished, blocked or handed-over work, with the reason in the
description.

**A red `main` outranks everything**: nothing merges onto it, and its fix is the next
branch, labelled `infrastructure` or `bug`.

## Updating a branch from `main`, and its conflicts

Expect conflicts where every branch appends: the root README's layout and *Not built
yet* lists, a family's kinds table, a test file's import block.

**Both authors being right is the common case:** keep both sides, ordered deliberately.
Mechanical resolutions (a list, an import) are the orchestrator's to do directly, in
the branch's worktree, followed by `make gates` there. Hand a conflict back to its
coder (`Round: conflict`) when resolving it needs to know *why* the code is shaped so:
two changes to one function in a plan, a helper both sides reshaped.

After an update, re-check any claim **about the base** the branch made: a `Gates` line,
a byte-identical comparison, a triangle count measured against an older `main` is
stale.
