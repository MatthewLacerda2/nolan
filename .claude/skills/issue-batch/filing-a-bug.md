# Filing a bug

The same kind of bug patched one instance at a time, each review finding the next, is
what this prevents. Whoever files a bug (CLAUDE.md, *An agent files what someone hit*:
an agent from its own finding, labelled `agent`, or the orchestrator when the operator
asks for one) takes these steps first:

0. **Checks it is worth an issue**: the work, a test or a render ran into it (a wrong
   asset, a wrong sidecar, a capability Nolan lacks), or a named spec and seed reach it
   as a crash, a broken mesh or a determinism break. An edge nobody can hit, a stronger
   test or a nit is a line in the PR, or dropped; a finding that questions a decision
   is a comment on the open `Decisions for the operator [date]` issue
   (`coder-brief.md`), never an issue.
1. **Looks for earlier cases** of its kind, open and closed, by symbol, module and
   wording (`gh search issues --repo MatthewLacerda2/nolan`).
2. **Classes it: a case or a symptom**, even the first time. A case is a discrete slip;
   a symptom is an underlying problem that will produce more.
3. **For a symptom, files the fix that scales**: a helper in `core/`, a gate, a shared
   test every family runs. The instance becomes its sub-issue
   (`gh api -X POST repos/MatthewLacerda2/nolan/issues/<root>/sub_issues -F
   sub_issue_id=<instance id>`: `-F`, an integer, and the issue's `id`, not its
   number), never its own PR. An instance of an **open** root issue is folded into it:
   a comment on the root, or a sub-issue of it, never a sibling issue.
4. **Once is a case; twice is a root.** The second case of a kind with no root issue
   triggers one, naming the root (the cause, a tool, a check). The same holds beyond
   bugs: a cause that recurs (a re-brief's, a review round's) gets its fix at the root.

Every bug issue carries one line, `Kind:`, exactly one of:

- `Kind: #N`: an instance of root issue N, which is also its sub-issue parent;
- `Kind: case — searched <terms>`: a discrete slip, with the search that found no kin;
- `Kind: root`: the root issue itself.
