# UI fidelity drafts — apply set
Drafted 2026-08-02 in a read-only copy. Nothing here has been run, linted, or pushed.
Treat every file as a proposal to adapt, not a patch to apply blind.

## Why these three, in this order

The #411 failure had one mechanism: **the mockup was paraphrased into phase files
instead of linked, and the ACs certified structure rather than appearance.**

The clearest single piece of evidence is
`docs/impl-plans/2026-07-21-416-workbench-roles-redesign/phase_01.md`. It tells the
implementor to add `SectionHeader eyebrow="Phase 3 of 5 · Roles"`, and its AC1.1
reads *"renders as a `Card` with a section eyebrow."* The implementor complied
exactly. Nine days later `92cddb61` had to touch 16 files across 3 tabs to undo
eyebrow-mode-in-tab-bodies and standardize on `title` mode. **The plan specified
the wrong mode and the acceptance criterion ratified it.** No amount of implementor
diligence or smaller slicing catches that.

So the ordering is causal, not by cost:

| # | Draft | Fixes |
|---|---|---|
| 02 | Phase-reference gate (harness) | The severed reference + structural-AC substitution. **This is the actual fix.** |
| 03 | `frontend-style.md` | The "which token/mode means what" ambiguity that made divergence possible |
| 01 | Playwright visual snapshots | Regression *after* the vocabulary is settled |

**01 is deliberately last.** Snapshots lock in whatever exists when you generate
baselines. Generate them before the vocabulary is canonical and you've frozen the
inconsistency — the same trap that would have made Percy/Chromatic report green
through the entire #411 failure. Land 02 and 03, do one deliberate unification
pass, *then* snapshot.

## Apply order

1. **02** — harness edits (`jackal-plugins`). Independent of ROAR; ship first so the
   next UI issue is planned correctly.
2. **03** — `roar/docs/standards/frontend-style.md`. Needs a human decision on the
   canonical section-header modes; I've marked the spots `DECIDE:`.
3. **01** — Playwright snapshots, after 03's vocabulary is real.

## What I could not verify

Everything here is drafted against files read in a read-only mount. I have not run
`playwright test`, `npm ci`, or any linter. In particular:

- The container image tag in the baseline workflow must match your installed
  `@playwright/test` version *exactly* or baselines will mismatch. Check
  `package-lock.json` and pin accordingly — I could not resolve the installed
  version reliably.
- `snapshotPathTemplate` interacts with your `branchPort()` logic not at all, but
  it does interact with `fullyParallel` and retries; watch the first CI run.
- The `jackal-*` skill edits are shown as before/after prose blocks rather than
  diffs, because those files carry precise wording you may want to preserve.

## Sequencing note

02 changes the *planner and implementor contract*. If you have UI issues mid-flight
with phase files already written, they won't carry a `## Visual reference` block and
the fail-closed gate will stop them. Either backfill the block on in-flight phase
files or gate the new behavior behind the plugin version bump and let current work
finish on the old contract.
