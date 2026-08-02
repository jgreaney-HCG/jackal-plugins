# JKL-40 — Visual-reference gate, collision-scan consolidation, effort frontmatter

**Created:** 2026-08-02
**Complexity:** Complex (7 phases, breaking schema change, touches 3 plugins + global settings)
**Source research:** `docs/research/2026-08-02-cross-repo-review/` (vendored 2026-08-02)

## Problem

Three independent harness defects, all verified against HEAD:

1. **The #411 UI-fidelity mechanism.** A mockup was paraphrased into phase files instead
   of linked, and acceptance criteria certified *structure* rather than *appearance*.
   The clearest evidence: a phase file told the implementor to use
   `SectionHeader eyebrow=...` and its AC read "renders as a `Card` with a section
   eyebrow." The implementor complied exactly. Nine days later one commit touched 16
   files across 3 tabs to undo it. **The plan specified the wrong mode and the AC
   ratified it** — no amount of implementor diligence catches that.

   The enabling conditions in this repo: `planner.md:66-68` makes `**Reference:**`
   *optional*, and `implementor.md:155` degrades silently ("still render and eyeball
   your own output") when no reference exists. Every UI phase took that branch, so the
   gate became self-assessment.

2. **The branch-collision gate is inert in 4 of 5 sites.** `execute/SKILL.md:589` was
   correctly rewritten to enumerate via `git for-each-ref`. The old
   `git branch --list 'feature/*' '*/[0-9]*-*'` survives at:

   | File | Line |
   |---|---|
   | `plugins/jackal-supervisor/agents/jackal-supervisor.md` | 436 |
   | `plugins/jackal-supervisor/skills/jackal-design-plan/SKILL.md` | 47 |
   | `plugins/jackal-supervisor/skills/jackal-impl-plan/SKILL.md` | 85 |
   | `plugins/jackal-plan-and-execute/skills/plan/SKILL.md` | 80 |

   Real branch names are `feat/…` and `fix/…` — **not one matches either glob.** These
   gates return empty, which reads as "no collisions" rather than "gate did not run."

3. **No agent declares `effort:`.** All 10 agents set `model:` only. Agent `effort:`
   frontmatter overrides the user baseline (`effortLevel: medium`), so today every Opus
   agent — including `reviewer-deep` and `director` — reasons at medium.

## Non-goals

- Playwright visual snapshots (research draft 01) — ROAR repo, and must land *after*
  the visual vocabulary is canonical or baselines freeze the inconsistency.
- `roar/docs/standards/frontend-style.md` body (draft 03) — ROAR repo. Only draft 03's
  **skill-routing companion edit** is in scope here.
- All `hrcensus` / `central_distributed.py` work — ROAR repo, separate agent.
- **In-flight ROAR work is explicitly not a concern** (user decision, 2026-08-02). The
  fail-closed gate ships hard; no grace period, no compatibility shim.

## Correction to the source research

Draft 04-D calls Opus 4.8 → Opus 5 migration "the single biggest lever" at 47% of
spend. **This is already done** — `~/.claude/settings.json` pins `ANTHROPIC_MODEL` and
`ANTHROPIC_DEFAULT_OPUS_MODEL` to `us.anthropic.claude-opus-5[1m]`. Only the stale prose
in `~/.claude/rules/common/performance.md` ("Opus 4.5 / Sonnet 4.6 / Haiku 4.5") remains,
which is a docs fix, not a cost lever. Do not re-migrate models.

## Phases

Ordering is deliberate and **not** the drafts' order: the deterministic checker must
exist before prose demands compliance, and the fail-closed flip goes last.

### Phase 1 — Collision-scan consolidation

Extract the already-correct `for-each-ref` enumeration from `execute/SKILL.md:589` into
one script; repoint all 5 sites. **Do not re-derive the logic** — the existing version
already handles merged-branch exclusion, merge-base diffing, 30-day staleness, and
worktree dirt. Add `GATE-EMPTY: 0 branches enumerated` when enumeration yields nothing,
mirroring the `active|idle` distinction shipped in plan-and-execute 3.12.

**Constraint, not a solved design.** Gate scripts ship inside the plugin —
`plugins/jackal-director/scripts/conformance_prepass.py` is the precedent — and are
referenced as `${CLAUDE_PLUGIN_ROOT}/scripts/…`. But `CLAUDE_PLUGIN_ROOT` resolves to
the *invoking* plugin's root, so `jackal-supervisor`'s 3 call sites cannot reach a
script that lives only in `jackal-plan-and-execute`. Resolve this with:

- one source of truth (do not fork the logic into two maintained copies — that is the
  exact §2 "fix at the callsite, not the seam" antipattern this issue exists to fix);
- a path that actually resolves from both plugins at runtime, verified, not assumed;
- a mechanical check that a dangling script path fails CI. `trace-deps.sh` traces
  agent/skill refs, **not shell paths**, so it will not catch this. Extend it or add a
  check.

If the only single-source option is genuinely unworkable, a generated copy with a
CI-enforced identity check is acceptable — but state the reasoning.

**Verification:** fixture repo with branches `feat/x`, `fix/y`, `feature/GL-12-z`.
Assert old glob matches 1 of 3, new scan matches 3 of 3. Assert `GATE-EMPTY` prints on a
branchless fixture. **Fixtures only — never run guard tests against the live repo.**
**Validation:** `grep -rn 'git branch --list' plugins/` returns zero hits.

### Phase 2 — `check_phase_visual_reference.py`

Stdlib-only, hermetic, pure predicate + thin I/O driver — same shape as
`scripts/check-frontmatter.py`. Given an impl-plan dir, for each `phase_*.md`:

1. Classify UI vs non-UI by grepping the **Files** section for
   `.tsx|.jsx|.vue|.css|.scss`.
2. If UI: require a `## Visual reference` block; require `Artifact` to be repo-relative
   (reject absolute paths and `~`) **and** exist on disk; require `Vocabulary` to
   resolve; require at least one `[visual]`-tagged AC.
3. Reject any `Concepts used` entry absent from `VOCABULARY.md`'s concept table.
4. Exit non-zero naming the specific defect and the phase file path.

Also add `--report` mode: walk every `docs/impl-plans/*/phase_*.md`, list UI phases
missing the block, exit 0. Useful as a worklist even though ROAR backfill is out of scope.

Wire into `.github/workflows/ci.yml` and `CLAUDE.md`'s `test_cmd`.

**Verification (tests first, RED before GREEN):** fixture plan dirs for compliant; UI
phase with no block; absolute-path artifact; `~/` artifact; non-existent artifact path;
missing `[visual]` AC; concept absent from vocabulary; non-UI phase with no block (must
PASS). Negative fixtures must assert **non-zero exit and the expected message** — not
merely that the test executed.

### Phase 3 — Vocabulary artifact + phase-file schema

Files: `jackal-plan-and-execute/skills/design/SKILL.md` (~line 216, existing FE/assets
section), `jackal-plan-and-execute/agents/planner.md:56-68`,
`jackal-supervisor/skills/jackal-impl-plan/SKILL.md`.

- Add `VOCABULARY.md` emission to `design`, per draft 02-A: token crosswalk,
  concept → canonical component + mode, primitives-that-must-exist, regions table.
  State the rule: a mockup-derived epic may not be decomposed into phase files until
  `VOCABULARY.md` exists and its concept table has **one** canonical answer per concept.
- In `planner.md`, **replace** the optional `**Reference:**` line with the required
  `## Visual reference` block for UI phases. Constraints: repo-relative and resolvable
  (an absolute `/Users/…` path is invalid — that actually shipped); `Concepts used` must
  name rows from the vocabulary table; paraphrased appearance is commentary, never the
  reference.

This is the breaking schema change. Mark it as such in the changelog.

### Phase 4 — `[visual]` ACs distinct from functional ACs

Files: `design/SKILL.md` (AC authoring), `jackal-impl-plan/SKILL.md`,
`agents/reviewer.md` (~line 149), `agents/reviewer-deep.md`.

Require ≥1 `[visual]`-tagged AC per UI phase, written as comparison-against-reference
with the component **mode named in the AC text**, sourced from the vocabulary — so a
reviewer can check it without opening the mockup or exercising taste.

Reviewer wording: a `[visual]` AC cannot be discharged by a passing unit test, a present
testid, or the implementor's assertion that it looks right. A UI phase with no `[visual]`
AC is a planning defect to report, not to review around. `reviewer.md:149-154` already
rates a report silent on the visual gate as **Important** — extend that rung, do not
invent a new severity.

### Phase 5 — Fail closed + execute wiring

Files: `agents/implementor.md:155` and `:148-151`; `skills/execute/SKILL.md` (~line 507).

- Replace the silent-degradation sentence at `implementor.md:155` with hard BLOCKED:
  no block → `BLOCKED: phase file has no ## Visual reference block`; do not commit the
  done commit, do not infer a reference. Block present but unresolvable path →
  `BLOCKED: visual reference path does not resolve: <path>`.
- Extend gate step 3 to walk `Concepts used` and fail on wrong-mode-but-plausible — a
  concept built with `eyebrow` where the vocabulary says `title` is a gate failure even
  though it looks fine in isolation. Cross-tab divergence is invisible from inside one
  slice, which is why every per-tab gate passed during #411.
- `execute`: pre-dispatch check (fail as a planning defect before an implementor burns a
  session) plus an epic-level cross-cut pass after the last UI phase of a multi-tab epic.

**The pre-dispatch check must call Phase 2's script, not restate its rules in prose.**
Prose-only reproduces the exact failure mode this issue exists to fix.

### Phase 6 — Effort frontmatter + linter rule

All 10 `plugins/*/agents/*.md`, plus `scripts/check-frontmatter.py`.

| Agent | model | effort |
|---|---|---|
| `jackal-director/director` | opus | `ultracode` |
| `jackal-plan-and-execute/reviewer-deep` | opus | `ultracode` |
| `jackal-plan-and-execute/planner` | opus | `high` |
| `jackal-supervisor/jackal-supervisor` | opus | `high` |
| `jackal-plan-and-execute/reviewer` | sonnet | `medium` |
| `jackal-plan-and-execute/implementor` | sonnet | `medium` |
| `jackal-director/contract-sentinel` | haiku | `low` |
| `jackal-director/lexicon-warden` | haiku | `low` |
| `jackal-director/delta-scribe` | haiku | `low` |
| `jackal-director/registry-drift-checker` | haiku | `low` |

`ultracode` maps to xhigh and is not offered on models that cannot run it — pair only
with Opus. The four Haiku adjudicators receive a bounded evidence packet from
`conformance_prepass.py` and render a verdict; that is not reasoning-heavy work and
medium effort on it is waste.

Extend `check-frontmatter.py`: **any agent with `model: opus` must declare `effort:`,
and `effort: ultracode` requires `model: opus`.** This closes the omission class that
caused the earlier cost incident mechanically instead of by memory.

Treat the `ultracode` settings as provisional — measure one `reviewer-deep` run before
assuming the higher tier pays for itself.

### Phase 7 — Global settings (separate commit, outside version control)

`~/.claude/settings.json` and `~/.claude/rules/common/performance.md`.

- `env`: add `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH: "2"` and
  `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS: "10"`. **Depth 2, not 1** — depth 1 breaks
  `jackal-supervisor → planner/implementor/reviewer`, which is the actual topology.
  Depth 2 still denies the un-justified third tier `execute/SKILL.md` forbids in prose,
  converting that prose into a mechanism.
- `--max-budget-usd` is a **CLI flag, not a settings key** — report the exact alias line
  for the user to apply; do not fabricate a settings entry for it. Size at ~2× a heavy
  session, not a day's normal spend, or it fires constantly and gets disabled.
- `performance.md`: update the stale model table to Opus 5 / Sonnet 5 / Haiku 4.5.

**Back up `settings.json` before editing** — this is the only phase touching config
outside version control. Verify with `python3 -m json.tool`.

## Version bumps

Per `CLAUDE.md`'s ledger convention — `plugin.json` + `marketplace.json` + `CHANGELOG.md`:

- `jackal-plan-and-execute` 3.13.0 → **4.0.0** (breaking: required `## Visual reference`
  block; gate fails closed)
- `jackal-supervisor` 3.5.0 → **3.6.0**
- `jackal-director` 1.5.0 → **1.5.1**

## Validation gate

The repo's own `test_cmd` plus the new checks — all must pass before the PR:

```
bash scripts/trace-deps.sh && python3 scripts/check-version-sync.py &&
python3 scripts/check-frontmatter.py &&
python3 scripts/test-check-phase-visual-reference.py &&
(cd plugins/ed3d-hook-security-hardening/hooks && python3 test-check-bash-secrets.py && python3 test-check-sensitive-file.py) &&
(cd plugins/jackal-hook-branch-guard/hooks && python3 test-check-branch-guard.py) &&
(cd plugins/jackal-hook-credential-preflight/hooks && python3 test-check-credential-preflight.py)
```

## Completion

Branch `feat/visual-reference-gate-and-effort-frontmatter` off `main`. PR only —
never a local merge. `Closes #40`.
