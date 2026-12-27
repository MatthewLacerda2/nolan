#!/usr/bin/env bash
# Readies a cloud session and tells it where it is. What it prints is read by the session.
#
# Claude Code runs it whenever a session starts (.claude/settings.json). On the operator's machine it
# does nothing. In a cloud session (CLAUDE_CODE_REMOTE=true) it brings origin/main up to date and
# runs what is missing of tools/cloud/setup.sh. It checks before it acts, so a resumed session pays
# seconds, and it always exits 0: a step that fails says what to do.
#
# By hand: CLAUDE_CODE_REMOTE=true .claude/hooks/session-start.sh
set -uo pipefail

main() {
    [ "${CLAUDE_CODE_REMOTE:-}" = true ] || return 0
    cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}" || return 0

    fresh_main
    bash tools/cloud/setup.sh 2>&1 \
        || echo "setup FAILED: do what the line above says, then run: bash tools/cloud/setup.sh"

    cat <<'EOF'
You are in a cloud session of Nolan, not on the operator's machine. Its rules are in
.claude/skills/issue-batch/coder-brief.md, *In a cloud session*. In short:
- No graphics card: Cycles draws, on the CPU, and the tools choose it by themselves. Keep a sheet to
  8 assets while you iterate and 16 at the end.
- `gh pr` and `gh issue` are refused (GraphQL): use `gh api repos/...` for all of it.
- Unsubscribe from your pull request's activity before you end (opening it can subscribe you): anyone
  can comment on a public repository.
- Leave no background job running when your turn ends: the session ends with it.
- Commit and push often: what is not pushed dies with the session.
EOF
}

# The clone can come from an older snapshot. A clean branch with no commits of its own follows main; a
# detached HEAD was put where it is on purpose, and this runs again in mid-session, after a compaction.
fresh_main() {
    if ! git fetch --quiet origin refs/heads/main:refs/remotes/origin/main; then
        echo "origin/main could not be fetched and may be old; before you branch: git fetch origin main"
        return
    fi
    if git symbolic-ref -q HEAD >/dev/null && git diff --quiet HEAD && git merge-base --is-ancestor HEAD origin/main; then
        git merge --ff-only --quiet origin/main || echo "HEAD could not follow origin/main: git status"
    fi
    echo "origin/main is $(git rev-parse --short origin/main); HEAD is $(git rev-list --count HEAD..origin/main) commits behind it"
}

main
exit 0
