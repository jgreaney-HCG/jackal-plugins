#!/usr/bin/env bash
# test-collision-scan.sh — fixture tests for the branch-collision gate.
#
# EVERY test builds a throwaway git repo under `mktemp -d`. Nothing here ever
# points a guard at the live working tree, and nothing here runs a destructive
# command against a real path — a previous "let's just test it for real" cost
# untracked work in this repo.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCAN="$HERE/collision-scan.sh"
GATE="$HERE/collision-gate.sh"

pass=0; fail=0
ok()   { pass=$((pass+1)); printf '  ok   %s\n' "$1"; }
bad()  { fail=$((fail+1)); printf '  FAIL %s\n     %s\n' "$1" "${2:-}"; }

# Build a fixture repo with an origin, a base branch, and the named branches.
# Returns the worktree path on stdout.
make_fixture() {
  local d; d="$(mktemp -d)"
  local remote="$d/remote.git" work="$d/work"
  git init --quiet --bare "$remote"
  git init --quiet -b main "$work"
  git -C "$work" config user.email t@t.test
  git -C "$work" config user.name Test
  echo base > "$work/base.txt"
  git -C "$work" add -A && git -C "$work" commit --quiet -m base
  git -C "$work" remote add origin "$remote"
  git -C "$work" push --quiet -u origin main 2>/dev/null
  git -C "$work" symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/main
  for b in "$@"; do
    git -C "$work" checkout --quiet -b "$b" main
    # each branch touches a distinct file so the diff is non-empty
    printf 'x\n' > "$work/$(echo "$b" | tr '/' '_').txt"
    git -C "$work" add -A && git -C "$work" commit --quiet -m "work on $b"
  done
  git -C "$work" checkout --quiet main
  printf '%s\n' "$work"
}

# --- 1. The regression that motivated the issue: old glob vs new scan ---------
# Fixture branch names deliberately mix the real convention (feat/, fix/) with
# one legacy name (feature/GL-12-z) that the old glob happened to match.
repo="$(make_fixture feat/x fix/y feature/GL-12-z)"

old_hits="$(git -C "$repo" branch --list 'feature/*' '*/[0-9]*-*' | tr -d ' *' | grep -c . || true)"
if [ "$old_hits" -eq 1 ]; then
  ok "old glob matches 1 of 3 branches (the defect: feat/x and fix/y invisible)"
else
  bad "old glob should match exactly 1 of 3" "matched $old_hits"
fi

out="$(bash "$SCAN" --repo-root "$repo" 2>&1)"
new_hits=0
for b in feat/x fix/y feature/GL-12-z; do
  printf '%s\n' "$out" | grep -qxF "=== $b ===" && new_hits=$((new_hits+1))
done
if [ "$new_hits" -eq 3 ]; then
  ok "new scan matches 3 of 3 branches"
else
  bad "new scan should enumerate all 3 branches" "enumerated $new_hits; output: $out"
fi

# The scan must report each branch's own changed file, not the whole history.
if printf '%s\n' "$out" | grep -qxF "feat_x.txt"; then
  ok "new scan reports the branch's own changed files"
else
  bad "new scan should list feat_x.txt under === feat/x ===" "output: $out"
fi

# --- 2. GATE-EMPTY on a branchless fixture ------------------------------------
bare="$(make_fixture)"
out_empty="$(bash "$SCAN" --repo-root "$bare" 2>&1)"
if printf '%s\n' "$out_empty" | grep -qF "GATE-EMPTY: 0 branches enumerated"; then
  ok "GATE-EMPTY printed when enumeration yields nothing"
else
  bad "GATE-EMPTY must print on a branchless fixture" "output: $out_empty"
fi
# ...and must NOT print when branches exist, or it means nothing.
if printf '%s\n' "$out" | grep -qF "GATE-EMPTY"; then
  bad "GATE-EMPTY must not print when branches were enumerated" "output: $out"
else
  ok "GATE-EMPTY absent when branches were enumerated"
fi

# --- 3. Merged branches are dead, not collisions ------------------------------
merged="$(make_fixture feat/done)"
git -C "$merged" checkout --quiet main
git -C "$merged" merge --quiet --no-ff -m merge feat/done
git -C "$merged" push --quiet origin main 2>/dev/null
git -C "$merged" fetch --quiet origin 2>/dev/null
out_merged="$(bash "$SCAN" --repo-root "$merged" 2>&1)"
if printf '%s\n' "$out_merged" | grep -qxF "=== feat/done ==="; then
  bad "a branch merged into the base must be excluded" "output: $out_merged"
else
  ok "merged branch excluded from collision enumeration"
fi

# --- 4. Negative: bad --repo-root fails closed with a specific code+message ---
notrepo="$(mktemp -d)"
out_nr="$(bash "$SCAN" --repo-root "$notrepo" 2>&1)"; rc=$?
if [ "$rc" -eq 2 ] && printf '%s\n' "$out_nr" | grep -qF "is not a git repository"; then
  ok "non-repo --repo-root exits 2 with 'is not a git repository'"
else
  bad "non-repo should exit 2 and say 'is not a git repository'" "rc=$rc output: $out_nr"
fi

out_ua="$(bash "$SCAN" --bogus-flag 2>&1)"; rc=$?
if [ "$rc" -eq 2 ] && printf '%s\n' "$out_ua" | grep -qF "unknown argument"; then
  ok "unknown argument exits 2 with 'unknown argument'"
else
  bad "unknown argument should exit 2 and say 'unknown argument'" "rc=$rc output: $out_ua"
fi

# --- 5. collision-gate.sh resolves AND runs, from a foreign cwd --------------
# This is the Phase-1 design claim under test: a call site in the *other* plugin,
# with no CLAUDE_PLUGIN_ROOT set, still reaches the single-sourced scan.
elsewhere="$(mktemp -d)"

out_g="$(cd "$elsewhere" && env -u CLAUDE_PLUGIN_ROOT bash "$GATE" --repo-root "$repo" 2>&1)"; rc=$?
if [ "$rc" -eq 0 ] && printf '%s\n' "$out_g" | grep -qxF "=== feat/x ==="; then
  ok "collision-gate.sh (plan-and-execute copy) runs the scan with no env, foreign cwd"
else
  bad "gate must resolve and run the scan with no CLAUDE_PLUGIN_ROOT" "rc=$rc output: $out_g"
fi

# The supervisor's copy is the case CLAUDE_PLUGIN_ROOT alone cannot solve: its
# plugin root contains no collision-scan.sh, so it must reach the sibling plugin.
SUP_GATE="$HERE/../../jackal-supervisor/scripts/collision-gate.sh"
sup_root="$(cd "$HERE/../../jackal-supervisor" && pwd)"
if [ ! -f "$SUP_GATE" ]; then
  bad "jackal-supervisor must ship a copy of collision-gate.sh" "missing: $SUP_GATE"
else
  out_s="$(cd "$elsewhere" && CLAUDE_PLUGIN_ROOT="$sup_root" bash "$SUP_GATE" --repo-root "$repo" 2>&1)"; rc=$?
  if [ "$rc" -eq 0 ] && printf '%s\n' "$out_s" | grep -qxF "=== feat/x ==="; then
    ok "supervisor's gate reaches the sibling plugin's scan (the CLAUDE_PLUGIN_ROOT gap)"
  else
    bad "supervisor gate must run the sibling plugin's scan" "rc=$rc output: $out_s"
  fi

  # Single source of truth: the two gate copies must be byte-identical.
  if cmp -s "$GATE" "$SUP_GATE"; then
    ok "both collision-gate.sh copies are byte-identical"
  else
    bad "collision-gate.sh copies have drifted" "$GATE vs $SUP_GATE"
  fi
fi

# Negative: the gate must fail loudly (exit 3) and never silently pass as a clear.
# Copied into an isolated fixture with NO sibling plugin tree and NO cache, so
# every candidate genuinely misses. Running $GATE in place would be vacuous —
# its sibling walk always succeeds, by design.
fakeroot="$(mktemp -d)"
mkdir -p "$fakeroot/plugins/jackal-supervisor/scripts"
cp "$GATE" "$fakeroot/plugins/jackal-supervisor/scripts/collision-gate.sh"
out_fr="$(cd "$fakeroot" && env -u CLAUDE_PLUGIN_ROOT HOME="$fakeroot" CLAUDE_CONFIG_DIR="$fakeroot/.claude" \
          bash "$fakeroot/plugins/jackal-supervisor/scripts/collision-gate.sh" 2>&1)"; rc=$?
if [ "$rc" -eq 3 ] && printf '%s\n' "$out_fr" | grep -qF "GATE-DID-NOT-RUN"; then
  ok "gate exits 3 and says GATE-DID-NOT-RUN when nothing resolves"
else
  bad "gate should exit 3 with a GATE-DID-NOT-RUN message" "rc=$rc output: $out_fr"
fi

# --- 6. No call site anywhere still uses the dead glob ----------------------
# Scoped to markdown so this file's own assertion text is not a self-match.
REPO="$(cd "$HERE/../../.." && pwd)"
hits="$(grep -rn --include='*.md' "git branch --list 'feature/\*'" "$REPO/plugins" 2>/dev/null || true)"
if [ -n "$hits" ]; then
  bad "the dead glob still appears in plugins/ markdown" "$hits"
else
  ok "no call site in plugins/ still uses the dead 'feature/*' glob"
fi

echo
echo "collision-scan tests: $pass passed, $fail failed"
[ "$fail" -eq 0 ] || exit 1
