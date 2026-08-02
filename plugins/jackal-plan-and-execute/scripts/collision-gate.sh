#!/usr/bin/env bash
# collision-gate.sh — resolve and RUN the branch-collision scan, from any plugin.
#
# This is the entrypoint every call site invokes. It resolves the single-sourced
# `collision-scan.sh` and execs it. One line per call site, no inlined logic.
#
# Why a resolver is needed at all: `${CLAUDE_PLUGIN_ROOT}` resolves to the
# *invoking* plugin's root, and — verified empirically on 2.1.220 — is **unset
# entirely** inside Bash-tool commands run from an agent or skill body (it is
# reliably injected only for `hooks.json` commands). So `jackal-supervisor`'s
# three call sites cannot reach a script living only in `jackal-plan-and-execute`
# by that variable alone.
#
# Why this file is shipped in BOTH plugins while `collision-scan.sh` is not:
# the *scan logic* stays single-sourced (exactly one `collision-scan.sh`, in
# jackal-plan-and-execute). Only this bootstrap is duplicated, and
# `scripts/check-script-refs.py` fails CI if the two copies are not byte-identical
# or if the canonical scan path goes dangling. Duplicating a short lookup under a
# byte-identity gate is not the same as forking the logic into two maintained
# implementations — that would be the "fix at the callsite, not the seam"
# antipattern this change exists to remove.
#
# Also note: all globbing lives here, in bash. Call sites stay glob-free on
# purpose — under zsh a non-matching glob aborts the whole command, which would
# turn a missing-plugin case into a silent gate failure at exactly the wrong moment.
#
# Usage:  bash <path>/collision-gate.sh [--repo-root <path>]
# Exit 3 = GATE-DID-NOT-RUN (resolution failed). Never treat that as "no collisions".
set -uo pipefail

LEAF="jackal-plan-and-execute/scripts/collision-scan.sh"
REL="plugins/$LEAF"
CACHE="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins"
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

candidates=()
# 1. Invoking plugin's own root, and its sibling plugin dir (supervisor-rooted call).
[ -n "${CLAUDE_PLUGIN_ROOT:-}" ] && {
  candidates+=("${CLAUDE_PLUGIN_ROOT}/scripts/collision-scan.sh")
  candidates+=("$(cd "${CLAUDE_PLUGIN_ROOT}/.." 2>/dev/null && pwd)/$LEAF")
}
# 2. Sibling walk from this file's own location. This is the candidate that makes
#    resolution work with no environment at all: whichever plugin's copy of this
#    gate ran, its parent-of-parent is the dir holding both plugins.
candidates+=("$SELF_DIR/collision-scan.sh")
candidates+=("$(cd "$SELF_DIR/../.." 2>/dev/null && pwd)/$LEAF")
# 3. Development checkout: running inside the jackal-plugins repo itself.
candidates+=("$PWD/$REL")
# 4. Installed marketplace cache. Version-pinned dirs, so prefer the highest
#    version that actually contains the script (`sort -V`, not lexical).
while IFS= read -r hit; do
  [ -n "$hit" ] && candidates+=("$hit")
done < <(ls -d "$CACHE"/cache/*/jackal-plan-and-execute/*/scripts/collision-scan.sh \
              "$CACHE"/marketplaces/*/plugins/jackal-plan-and-execute/scripts/collision-scan.sh \
           2>/dev/null | sort -V | tail -r 2>/dev/null || true)

for c in "${candidates[@]}"; do
  if [ -f "$c" ]; then
    exec bash "$c" "$@"
  fi
done

echo "collision-gate.sh: could not locate $LEAF." >&2
echo "  Searched \$CLAUDE_PLUGIN_ROOT, this file's sibling plugins, \$PWD/$REL, and $CACHE." >&2
echo "  GATE-DID-NOT-RUN — the conflict gate could not execute." >&2
echo "  Treat this as an unknown, never as 'no collisions'. Stop and report it." >&2
exit 3
