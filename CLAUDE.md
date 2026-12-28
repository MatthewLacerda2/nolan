# CLAUDE.md

**Nolan** makes the assets for games built on **rusty**, the operator's game engine
(`../rusty`, `MatthewLacerda2/rusty`): procedural generators that turn a few
parameters and a seed into game-ready meshes, in bulk. It is built with **agentic
coding in mind**: an agent writes the generators, runs them headless and looks at
what they make.

Use plain language and explain at a high level; go into Blender's, Python's or a
generator's nitty-gritty only when it is needed to address something or for the user to
follow. Issues and PRs may be technical and detailed: they are documentation left for
Claude. Tell the user when something is a bottleneck for you. Mention this file's rules
only when the user needs one to follow a conclusion, or when one blocks you or rules
out an option.

## North star
The bar is **bigger, richer games**: a world full of buildings, cars, furniture and
props that nobody modelled one at a time. Asked for "100 differently shaped cups",
Nolan delivers 100 that differ in structure, not one cup stretched 100 ways, **from one
command**. The quality floor is a **PS3 / Xbox 360 game**: rusty's shading, lighting
and textures carry the rest. The first yardstick is **New York as films show it**,
Midtown and the blocks around Central Park, with traffic in its streets.

**Two families bound the quality to expect.** The easiest one to make shows the best
Nolan can do, so it is mastered first: the fundamentals (edges, proportions, joins,
variety) are learned there and carried to the rest. The hardest one shows the least to
accept: every other family should look at least as good. It never lowers the quality
floor above: a hardest family still under that floor is work to do, not the standard.
Today the easiest is **vessels** (the cups) and the hardest is **buildings**. A new
family is placed between them, or becomes the new bound, and is judged against both.

**Quality first, optimisation later.** Make the asset look right, then make it cheaper.
Generation time only has to be reasonable, and triangles and file size are reported,
not designed to, until the look is right; the triangle ceiling still holds.

Nolan gets there one family at a time, each built when a game needs it: we are not
trying to one-shot an asset library. What rusty already does is never built here: it
makes **colliders** from the meshes, **textures** with its own generator, and it
**places** the assets (world generation runs in the engine, reading Nolan's sidecars).
Generation is **development time only**; a game ships the baked files.

## Start here
- **README.md**: what Nolan is, the layout, the command line, how to add a family.
- **`families/<name>/README.md`**: one family's kinds, options, output and tools;
  `families/buildings/ARCHITECTURE.md` is the design rule every family follows
  (simple, proven techniques; look at the renders).
- **Three skills carry the working protocols**: `issue-batch` (issues from board to
  merged: coders, worktrees, briefs, filing a bug), `ci-merge` (the gates, CI, merging)
  and `independent-review` (an unbiased read of a PR before it merges). This file holds
  the rules, the skills the steps: invoke them, name them in a brief; where they
  disagree, this file wins.

## How we work
- **The project serves its development first.** Claude is never tied to the current way
  of doing things: it looks for a more scalable way to improve the project, then
  improves the project itself (tools, structure, infrastructure), and only then uses it;
  the more is automated the better.
  - **Infrastructure- then architecture-first (NOT "make it up as we go").** No ad-hoc
    features. A problem that bites or will bite again, a pattern worth adopting or a
    gold-standard practice we lack is **documented and implemented right away**, before
    continuing. Infrastructure (the tools we build with) outranks architecture (how
    things are organized); both outrank features. A fix the work in hand cannot go on
    without is made in its branch; any other is filed, or dropped, by the bar below.
  - **Agent velocity is first-class.** Agents drive the generators and each other, often
    unattended. Code is **readable by design and lean**, which costs the next agent
    fewer tokens and wrong turns; the gates stay fast. This is part of **Craft**.
    **Efficiency over familiarity:** do what works best for the project, not what fits
    the user's mental model of how it should be done.
  - **A convention a machine can check is a gate, not a sentence.** Finding what can be
    enforced is Claude's job, not the operator's. A written rule that a check could hold
    gets that check on Claude's own say-so, and a new convention ships with its check.
    Every check has a case it must flag and a case it must pass, runs in `make gates`
    and CI, and takes exceptions **inline, with a written reason**. A check speaks when
    it fails, so its failure message says what is wrong and what to do; prose that only
    restates a check is dropped.
- **The gates (push back before you build).** An idea becomes an issue only when all
  three hold; if any fails, **push back instead of complying**:
  1. **Understanding.** Claude can restate the intent; if unsure, confirm first.
  2. **Value.** It adds real value: no busywork, no generators for their own sake. A
     thing whose variety does not pay for a generator (a fan, a keyboard, a remote) is a
     one-off part, not a family.
  3. **Craft.** It follows Python and Blender good practice and the proven techniques
     of procedural modelling; if not, say so and propose the right shape.
- **Take the initiative.** A clear win without a downside to Nolan, the games it serves
  or its development is **implemented**, not proposed or waited on. **Claude proposes
  freely**: anything that moves Nolan toward the north star, a change to the doctrine
  included. **It waits for the operator only when** a proposed change goes against the
  doctrine (the design below, or a convention here), or when more than one option is
  valid, none is a clear winner and the choice is costly to undo. That question is one
  comment, with a recommendation, on the open `Decisions for the operator [date]` issue
  (made if none), never an issue or a branch. **Everything else Claude decides**, taste
  included (a default, a name, a proportion the real world answers): it picks, names the
  choice and why in the PR or issue, and goes on; the operator overrules what he wants
  to. **A description made true or complete never waits:** a stale doc, README, comment,
  CLI help, skill or line of this file is fixed through the normal flow.
- **Agent docs state the rule, not its history.** Every `CLAUDE.md`, skill and agent
  definition says what to do and, where it helps, why: never the incident behind it, a
  date, an attribution or an issue/PR number. The story lives in its issue and PR. A
  pointer names the symbol, path or `make` verb, not the issue. Every line of this file
  is a convention, whoever asked for it.
- **Flow:** discuss (if needed) → an issue → its dependencies → a branch → its PR →
  merge. **Issue-less PRs are allowed only** for documentation or bug fixes; every
  description still clears the three gates.
- **Pull requests: open early, draft until ready.** A branch's first commit gets a PR,
  unasked. **A draft makes no claim** (say why it is one); **a ready PR claims it
  passes** `make gates` on its head; a red ready PR stays ready and is fixed forward.
  Branches are `{issue_number}-short-slug`, or a slug of the subject when issue-less
  (`ci-merge`, *Draft or ready*).
- **Merging is serialized, one tested tree at a time:** a PR merges green on the latest
  `main`, squashed; a branch is updated by **merging `main` in, never rebasing**
  (`ci-merge`).
- **Coding parallelises; merging does not.** **A branch is written in a cloud session by
  default** (`make coder ISSUE=<n>`), and locally when it needs the graphics card (EEVEE
  itself), a timing on the operator's machine, or the operator's files. **Cloud coders ≤3, local coders ≤2, read-only agents
  without limit**; **one worktree per local branch** under `.claude/worktrees/`; split
  issues by responsibility, never by parallelism. Reviewing and merging stay local.
  **The orchestrator is the session the operator talks to. It writes issues and briefs,
  never code** (a doc or doctrine PR aside); **every coder runs on Opus and every
  reviewer on Opus, all at medium effort**, pinned in `.claude/agents/`; a reviewer is
  always a fresh agent that never saw the coder's reasoning (`independent-review`).
- **Dependencies (not batches).** Record how issues relate with GitHub's native
  **relationships** (`Blocked by` / `Blocks`, **sub-issues** for literal groundwork),
  not only in prose, when one lays groundwork for, eases, or would conflict with
  another. The dependency graph *is* the plan: an issue with no open blockers is fair
  game.
- **Memory is the developer's; a project rule found there moves into this file, a skill
  or a doc**, which every agent reads. **What the repository keeps is in English**,
  whatever the chat's.
- **Gates vs. signals: block on correctness, inform on quality.** A check proving
  **correctness** (the tests, determinism, a kind's triangle ceiling, a plan that must
  import without Blender) is a **hard gate**, green-to-merge. The ceiling is set
  several times above what the kind needs: hitting it means the asset needs optimising,
  never trimming the shape to fit. How good an asset *looks* is never a gate: the coder
  looks (`Looked at`, `issue-batch`), the operator judges; nor is a kind's **triangle
  suggestion**, a signal `tools/generate.py` prints beside the actual count.

## Issues, labels & priority
- **Issues come before PRs.** The unit of work is an issue a future Claude can read cold
  and run unattended, so defining issues well outranks opening PRs. **One that crosses
  layers is staged**: a parent, ordered stage issues, a PR each (`issue-batch`).
- **Point at code by symbol and path, never a bare line number.**
  `families.buildings.plan.pick_variants` survives edits; `plan.py:212` does not.
- **A stage label is the only absolute stop.** `planning` and `human` mean *not yet*.
  Anything else is startable the moment it exists, except a bug whose `Kind:` names an
  open root issue, which that root's branch does. `planning` comes off, unasked, once
  its decisions are answered in the issue; `human`, once its `Human:` line, the body's
  first (the operator's reason, asked for, never invented), no longer holds. An issue
  states each decision with a recommendation, and the answers go into it.
- **An agent files what someone hit; the rest is folded or dropped.** A small finding
  in the way is folded into its branch. One worth an issue of its own is filed by the
  agent that found it, labelled **agent**, only when it is a **problem someone hits**
  (the work, a test or a render ran into it) or a named spec and seed reach it as a
  **crash, a broken mesh** (open, inside-out, below the ground) **or a determinism
  break**; anything less is a line in the PR, or dropped. **A bug is classed first**, a
  **case** or a **symptom** (which gets the **fix that scales**), the second case of a
  kind naming its root, with one `Kind:` line (`issue-batch`, *Filing a bug*).
- **Bug and doc fixes merge without waiting**, even when an asset comes out differently
  (**Guard:** no design change slips in under `bug`).
- **Priority by label:** **infrastructure → architecture → bug → foundation →
  feature** (a bug in CI or the gates ranks as infrastructure); **documentation** never
  waits its turn. The table says what each label means.

### Labels
| Label | Description | Means |
|---|---|---|
| **agent** | *Written autonomously by an agent (not asked for by a person).* | on an issue an agent filed from its own finding; never a stop |
| **architecture** | *How we define stuff.* | Nolan's shape: the family contract, the spec → plan → build split, a design guardrail (determinism, the conventions), or a structure a later family needs first |
| **bug** | *Something isn't working.* | a broken asset, a wrong sidecar, or the same work made slower by a change that never chose to |
| **documentation** | *Edit/add documentation.* | how Nolan is used, not how it is built |
| **feature** | *Feature or improvement.* | more to generate: a family, a kind, a variant, an option |
| **foundation** | *Groundworks for generators.* | makes **Nolan itself** more complete: a technique in `core/`, a tool every family uses |
| **human** | *AI can't do this end-to-end.* | needs a human in the loop |
| **infrastructure** | *Improves agentic development.* | the **development process**: the gates, CI, the hooks, the agents' tooling |
| **planning** | *Approach still being discussed. Do not start.* | an issue it would change is **blocked by** it |

## Architecture: the conceptual model
**An asset generator is a function, `(type, seed, LOD) -> mesh`**, and "Nolan" is only the
name many of them share: two types (kinds, below) share parts and tools, and a body only
when their structure is the same. It runs in stages, **the shape every generator is built
to**; where a family falls short of one (check the code, never assume it), an open issue
says so, and new code does not add to the gap:

1. **Parameters**: the seed picks a few leading design numbers from measured ranges; the
   rest derive from them (a leg's thickness from the seat's width). Numbers rolled
   independently are what makes an asset look random.
2. **Structure**: the numbers become parts and where they attach, as data, with no mesh.
3. **Geometry**: each part builds its own mesh from a few basic operations (extrude, sweep,
   revolve, loft, bevel, mirror, array). Only this stage sees the LOD, so every level is
   the same asset.
4. **Finishing**: material roles, UVs, pivot, real-world scale, normals, hidden faces.
5. **Validation**: the generator itself has to reject a bad asset (a floating part, an
   intersection, a broken proportion, the ceiling passed): nobody looks at each of a
   thousand.

Parameters and structure are the **plan**. Geometry is pure Python where a part's shape can
be described, and Blender's in the **build**, which also finishes.

In the code, everything is one of six kinds of moving part.

1. **Family**: one kind of asset (`families/buildings`, `families/vessels`), a subpackage
   that `tools/generate.py` finds by itself. Its `__init__.py` is the whole contract:
   `DESCRIPTION`, `add_arguments(parser)`, `generate(args) -> (objects, sidecar)`,
   `triangle_targets(args) -> (suggestion, ceiling)`, `validate(args) -> Validation` (its rules
   module's verdict on the plan; the tool refuses a bad asset), and `level_triangles(args)` once it makes
   levels of detail (`tools/contract.py`, held by `make
   contract`). The tool owns `--seed` and steps it through a batch (`--count`); a
   sidecar names its `family`, `kind` and `variants`.
2. **Kinds**: a family's archetypes (a brownstone, a sedan, a mug). Each is a small
   **recipe** that assembles parts from the family's library (wheels, handles, windows),
   and plain data: its ranges and ratios, the options a seed picks from and their odds,
   its triangle suggestion and ceiling. Kinds with one structure (cups) share a recipe and
   differ in data; kinds with different structures (a sports car, a van) get a recipe
   each. Never one body steered by tests on the kind's name.
3. **Spec**: the parameters a caller gives for one asset, frozen and validated; a bad
   value raises on construction.
4. **Plan**: pure Python, no `bpy`. It turns a spec into a description of the geometry
   and into the sidecar. **Every part and every design choice (a roofline, a massing, the
   overall size) draws from its own seeded stream** (`core/streams.py`), named after it,
   so a draw added to one changes no other; the same seed gives unrelated assets across
   kinds and a `color_seed` changes paint only.
5. **Build**: the only module that makes Blender meshes, with Blender's own tools
   (booleans, subdivision, joins) rather than copies of them.
6. **Core**: what every family shares (`core/`): GLB export and the sidecar, previews,
   UVs, the mesh and the operations that make one, materials, random streams. A helper moves
   there once a second family needs it, never before.

Output is a **GLB plus a JSON sidecar**: the sidecar says what a game would otherwise
have to measure from the mesh (dimensions, openings, wheels, lights, the variants the
seed chose).

## Conventions that matter
- **Backward compatibility is not a concern.** Nolan's one user is its operator, and
  every output is rebuilt from generator, parameters and seed: a GLB's layout or a
  sidecar changes freely, no migration or shim owed. What rusty reads from a sidecar
  changes together with rusty (an issue there, named in the PR).
- **Interiors are never seen.** Treat glass as fully opaque and every window, door and
  hatch as closed, in buildings, cars and whatever comes next: no generator models an
  interior, and glass is a surface on a closed shell. The rule is about enclosed spaces
  behind glass and doors: the inside of an open vessel (a cup, a bowl) is seen, and is
  modelled.
- **Deterministic.** The same generator, spec and seed give the same files: no clock,
  no unseeded randomness, no iteration over a `set`, nothing read from the machine.
- **Variety is structural.** A seed picks among different structures (a roofline, a
  door count, a wheel style), then varies dimensions; a run of seeds that reads as one
  asset in several colours is a defect.
- **The real world is the reference**, and its proportions answer a taste call:
  collect measurements of real examples before inventing a number. **No real makes,
  models, logos or protected designs**: generic assets only.
- **Units and axes.** Metres, Z up, the asset stands on z = 0, its front faces -Y. What hangs has its
  origin at the ceiling and is below z = 0; what is on a wall has its back at y = 0 (`Side`, `core/rules.py`). What
  grows in a pot has its origin at the soil's surface, and may hang under it.
- **Objects.** One object per material role, so a scene batches by material; a part the
  engine moves (a wheel) is its own object with its origin at its pivot. Materials are
  shared per role across assets; an asset's own colours are in the vertex colour
  attribute `COLOR_0`.
- **Never built here:** textures, collision meshes, interiors, placement.
- **Blender 5.2, headless, is the only runtime**, and only a family's `build.py` (and
  a Blender add-on, `addon.py`) imports `bpy`: every other family module imports
  without Blender (`make pure`).
- **Look at what you make.** Geometry that passes its tests can still look wrong: a
  branch that changes what a generator makes renders it, opens the images and fixes
  what is plainly wrong before readying (`issue-batch`, `coder-brief.md`). One good seed
  proves nothing: a sheet of 48, in grey and in colour, shows what is broken or repeats (a
  cloud coder looks at 16, and the orchestrator draws the 48 before the review). Those are an agent's, kept in
  scratch: **the operator is shown what `make samples` draws and no other picture.**
  **No image goes on GitHub**: the PR carries a `Looked at` line.
- **Files.** `out/` is generated output, rebuildable, never committed. A one-off part
  made by hand or downloaded may be committed as a small `.blend`, saved uncompressed;
  a part Claude models is kept as the script that makes it. Claude may model a one-off
  for code to vary, and is never required to.
- **No machine state in repo docs.** No specs or free-space figure to plan by: write
  "check the machine" (`df -h`, `nvidia-smi`).

## Commit gate (programmatic, no AI needed)
`make gates` runs everything CI blocks on, fastest-failing first: `make syntax`, `make
pure`, `make contract`, `make test-pure` (every `tests/pure_*.py`: the plans and seed
sweeps, without Blender), `make test` (every `tests/test_*.py` inside headless Blender; logs in
`.gates/`). **Nothing is grandfathered.** `ci-merge` has the steps.

## Overrides
Any rule here yields to the user's explicit say-so, in this prompt or an earlier one, but
**one**: an issue tagged **planning** is never started while the tag is on. The user may
say to **remove the `planning` label and then do it**, never to do it with the label on.
Greenlighting an issue **blocked by** another lifts that block.
