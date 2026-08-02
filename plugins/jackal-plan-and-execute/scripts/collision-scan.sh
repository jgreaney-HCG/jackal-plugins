#!/usr/bin/env bash
# collision-scan.sh — the branch-collision gate, single source of truth.
#
# Answers one question: *what files is someone else already changing?*
#
# It enumerates **live** branches — not name-matched ones, and not dead ones.
# Branches are never filtered by name glob: `<type>/<slug>` is legal without an
# issue number, and `feat/`, `fix/`, and `chore/` are all in the convention, so
# any glob narrower than "every ref" silently under-reports and the gate never
# fires. That was the defect this script exists to eliminate — four call sites
# globbed `feature/*` and `*/[0-9]*-*`, which match no real branch name, so the
# gate returned empty and read as "no collisions."
#
# Usage: bash collision-scan.sh [--repo-root <path>]
#
# Output contract, consumed by the calling skill/agent:
#   === <branch> ===            followed by that branch's own changed files
#   --- stale (>30d, not blocking): <branch>
#   === uncommitted @ <wt> [<branch>] ===   followed by dirty paths
#   GATE-EMPTY: 0 branches enumerated       nothing to compare against
#
# GATE-EMPTY mirrors the `active|idle` distinction shipped in
# plan-and-execute 3.12: "the gate ran and found nothing" must be a distinct,
# stated outcome from "the gate did not run." Silence is never evidence.
set -uo pipefail

REPO_ROOT="."
while [ "$#" -gt 0 ]; do
  case "$1" in
    --repo-root) REPO_ROOT="$2"; shift 2 ;;
    -h|--help) sed -n '2,25p' "$0"; exit 0 ;;
    *) echo "collision-scan.sh: unknown argument '$1'" >&2; exit 2 ;;
  esac
done

cd "$REPO_ROOT" || { echo "collision-scan.sh: cannot cd to '$REPO_ROOT'" >&2; exit 2; }
git rev-parse --git-dir >/dev/null 2>&1 || {
  echo "collision-scan.sh: '$REPO_ROOT' is not a git repository" >&2; exit 2; }

BASE="$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##')"
BASE="${BASE:-main}"
git fetch --quiet origin 2>/dev/null || true
CUTOFF="$(date -v-30d +%s 2>/dev/null || date -d '30 days ago' +%s)"
WT="$(git worktree list --porcelain | sed -n 's#^branch refs/heads/##p')"

# Local + remote refs, deduped. Remote-only branches count: a collision can come
# from a branch another machine or worktree owns and you never checked out.
enumerated=0
for name in $(git for-each-ref --format='%(refname:short)' refs/heads refs/remotes/origin \
              | sed 's#^origin/##' | grep -vxE "HEAD|origin|$BASE" | sort -u); do
  ref="$name"
  git rev-parse --verify --quiet "refs/heads/$name" >/dev/null || ref="origin/$name"
  live=no; printf '%s\n' "$WT" | grep -qxF "$name" && live=yes   # checked out somewhere = always live
  if [ "$live" = no ]; then
    # Already merged into the base → finished work, not a collision source.
    git merge-base --is-ancestor "$ref" "origin/$BASE" 2>/dev/null && continue
    # Untouched for 30d → abandoned; report separately rather than blocking on it.
    [ "$(git log -1 --format=%ct "$ref")" -lt "$CUTOFF" ] \
      && { echo "--- stale (>30d, not blocking): $name"; enumerated=$((enumerated+1)); continue; }
  fi
  enumerated=$((enumerated+1))
  echo "=== $name ==="
  git diff --name-only "$(git merge-base "origin/$BASE" "$ref")" "$ref"
done

# `merge-base ... "$ref"` (two-dot against the fork point) lists only what the branch itself
# changed; `main...$branch` on a branch that has since been merged still lists its whole diff,
# which is how the old gate produced false blocks on finished work while missing live work.
# A merged branch is *dead* — excluded unless it is checked out in a worktree, in which case
# it is live with nothing new yet.

# Uncommitted work in every worktree — an in-flight edit collides before it commits.
git worktree list --porcelain | sed -n 's#^worktree ##p' | while read -r wt; do
  echo "=== uncommitted @ $wt [$(git -C "$wt" branch --show-current)] ==="
  git -C "$wt" status --porcelain=v1 --untracked-files=all | cut -c4-
done

if [ "$enumerated" -eq 0 ]; then
  echo "GATE-EMPTY: 0 branches enumerated"
fi
