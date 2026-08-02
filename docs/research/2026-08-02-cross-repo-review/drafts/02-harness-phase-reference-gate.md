# Draft 02 — Phase-reference gate (the actual fix)
**Target repo:** `jackal-plugins` · **Plugins touched:** `jackal-plan-and-execute` (design, execute, implementor), `jackal-supervisor` (jackal-impl-plan)

This is the change that addresses the #411 mechanism. Three parts: a required
reference block in UI phase files, a fail-closed visual gate, and a visual AC
requirement distinct from functional ACs.

---

## Part A — `design/SKILL.md`: produce a vocabulary before decomposing

**Problem it fixes.** The mockup is a prototype, not a design system: 14 terse
aliases (`--car`, `--muted`, `--ash`) whose hex values match `tokens.css` but whose
names all differ, plus ~350 abbreviated class names (`.seclbl`, `.wfp-track`,
`.oc-*`) with no counterpart in the app's component model. Every implementor
performed a silent, unverified translation. Nothing forced that translation to
happen once, centrally.

**Add a step to the design skill** — when the design input is a mockup or reference
artifact, emit a *vocabulary extraction* alongside the design plan, at
`docs/design-plans/assets/<slug>/VOCABULARY.md`:

```markdown
# Visual vocabulary — <slug>
Extracted from: docs/design-plans/assets/<slug>/index.html  (repo-relative, committed)

## Token crosswalk
| Mockup alias | Value | Canonical app token |
|---|---|---|
| --car | #5d013a | --color-aubergine-700 |
| --muted | #5c5652 | --color-muted |
| --ash | #f7f6f4 | --color-page-bg |
(every alias the mockup defines — an unmapped alias is a gap to resolve, not to guess)

## Visual concepts → canonical component + mode
| Concept | Mockup class | Canonical component | Mode/props | Applies to |
|---|---|---|---|---|
| In-tab section heading | .seclbl | SectionHeader | title | ALL tab bodies |
| Rail label | (rail eyebrow) | SectionHeader | eyebrow | EngagementRail only |
(this table is the artifact whose absence caused #411 — one row per concept, ONE
canonical answer per row, stated before any phase file is written)

## Primitives that must exist before any slice starts
- [ ] Card, SectionHeader, StatusPill, SegmentedControl  ← already merged
- [ ] <any new primitive the mockup implies>

## Regions (for per-phase reference cropping)
| Region id | Mockup selector/area | Screenshot |
|---|---|---|
| roles-benchmark-band | #roles .wfp-track region | assets/<slug>/ref-roles-benchmark.png |
```

**Rule to state in the skill:** *a mockup-derived epic may not be decomposed into
phase files until `VOCABULARY.md` exists and its concept table has one canonical
answer per concept.* Cross-cutting decisions get settled once or they get
re-decided per slice — which is what happened.

---

## Part B — required `## Visual reference` block in UI phase files

**Applies to:** `jackal-plan-and-execute/skills/design/SKILL.md` (phase-file schema)
and `jackal-supervisor/skills/jackal-impl-plan/SKILL.md` (which writes phase files).

Every phase file that touches UI must carry:

```markdown
## Visual reference
- **Artifact:** docs/design-plans/assets/workbench-ideal/index.html    # repo-relative, MUST resolve
- **Region:** roles-benchmark-band                                     # id from VOCABULARY.md regions table
- **Crop:** docs/design-plans/assets/workbench-ideal/ref-roles-benchmark.png   # optional but preferred
- **Vocabulary:** docs/design-plans/assets/workbench-ideal/VOCABULARY.md
- **Concepts used:** in-tab section heading; card frame; axis markers
```

Three hard constraints, each earned from the #411 evidence:

1. **Repo-relative and resolvable.** The one fidelity spec that *did* cite a
   reference pointed at
   `/Users/jgreaney/Downloads/IT Operating Model Workbench (standalone).html` — an
   absolute path on one machine that no agent or teammate can resolve. Absolute
   paths and `~` are invalid.
2. **`Concepts used` must name rows from the vocabulary table.** This is what stops
   a phase file inventing `eyebrow` for an in-tab heading: the concept row already
   says `title`, so the plan can be checked against it mechanically before an
   implementor ever runs.
3. **A phase file may not paraphrase appearance in place of the block.** Prose like
   "the mockup's `.seclbl` divider" is fine as *commentary*, never as the reference.

---

## Part C — make the visual gate fail closed

**File:** `jackal-plan-and-execute/agents/implementor.md`, the **Per-slice visual
gate** section (~lines 135–159).

Current wording ends:

> If no reference image exists and none can be inferred, still render and eyeball
> your own output for obvious breakage — an unrendered "green" UI phase is not
> verified.

That is the silent degradation. All 23 phase files across #415–#418 linked no
reference, so every UI phase took this branch and the gate became self-assessment.

**Proposed replacement for that sentence:**

> If the phase file has no `## Visual reference` block, **stop and report the phase
> as BLOCKED — do not commit the done commit and do not infer a reference.** A UI
> phase without a resolvable reference is a planning defect, not an implementation
> judgment call: report `BLOCKED: phase file has no ## Visual reference block` and
> return. If the block is present but the path does not resolve, report
> `BLOCKED: visual reference path does not resolve: <path>`. Reporting a missing
> capability is a surfaced gap; quietly substituting your own taste for the
> reference is how an epic ships looking nothing like its mockup.

**And extend step 3** of the same gate:

> 3. Compare your screenshot against the reference **crop** side by side. Then walk
>    the phase file's `Concepts used` list and, for each concept, confirm you used
>    the canonical component and mode from `VOCABULARY.md` — not a visually similar
>    alternative. A concept implemented with the wrong mode (e.g. `SectionHeader`
>    `eyebrow` where the vocabulary says `title`) is a gate failure even when it
>    looks plausible in isolation, because cross-tab consistency is not visible
>    from inside one slice.

That last clause is the direct antidote: the divergence was invisible from within
any single tab, which is why per-tab gates all passed.

---

## Part D — visual ACs distinct from functional ACs

**Files:** `design/SKILL.md` (AC authoring), `jackal-impl-plan/SKILL.md`,
`agents/reviewer.md` (verification).

**The evidence.** `phase_01.md` AC1.1 reads: *"Benchmark band renders as a `Card`
with a section eyebrow; the shaded 4–6% typical zone, `benchmark_pct` slider
(3.0–6.5, step 0.1), Lower/Typical/Upper presets, and the `X.X% → ~N IT FTE`
readout from #410 all still render and function."*

Every clause is structural or behavioral. An implementation satisfies it completely
while using the wrong heading mode. `jackal-ui-verify` checks AC *text* against the
live app, so it passed. Structural conformance stood in for visual fidelity.

**Rule:** a UI phase carries at least one AC tagged `[visual]`, written as a
comparison against the reference rather than a description of structure.

```markdown
- **AC1.1 [functional]** benchmark_pct slider (3.0–6.5, step 0.1) persists and the
  X.X% → ~N IT FTE readout updates.
- **AC1.2 [visual]** The band matches `ref-roles-benchmark.png` on: heading mode
  (`SectionHeader` **title**, per VOCABULARY concept "in-tab section heading"),
  card frame, and axis-marker placement. Verified by screenshot comparison, not by
  presence of a testid.
```

Note what changed: the mode is *named in the AC*, sourced from the vocabulary. A
reviewer can check it without opening the mockup or exercising taste.

**Reviewer wording to add:**

> For UI phases, verify `[visual]` ACs by opening the reference crop and the
> implementation screenshot together. A `[visual]` AC cannot be discharged by a
> passing unit test, a present testid, or the implementor's assertion that it
> looks right. If the phase has no `[visual]` AC, that is a planning defect —
> report it rather than reviewing around it.

---

## Part E — `execute/SKILL.md` wiring

Around line 507, `jackal-ui-verify` already auto-fires at finish when UI files were
touched. Two additions:

1. **Pre-dispatch check.** Before dispatching a UI phase, confirm the phase file has
   a `## Visual reference` block with a resolving path. Fail the dispatch with a
   planning defect rather than letting the implementor discover it — cheaper, and it
   puts the error where it belongs.
2. **Epic-level cross-cut pass.** After the last UI phase of a multi-tab epic,
   run one pass that renders *every* affected surface together and checks the
   vocabulary concept table for consistency across them. Per-tab gates cannot see
   cross-tab divergence by construction; #411 needed 8 fidelity commits and still
   missed section headers twice. One deliberate cross-cut pass replaces that loop.

---

## Optional Part F — a deterministic pre-check script

Mirrors your established pattern (`check_impact_statement.py`,
`check_no_external_assets.py`, `conformance_prepass.py`): stdlib-only, hermetic,
pure predicate + thin I/O driver.

`scripts/check_phase_visual_reference.py` — given an impl-plan dir:

1. For each `phase_*.md`, decide whether it touches UI (grep its **Files touched**
   section for `.tsx|.jsx|.vue|.css|.scss`).
2. If UI: assert a `## Visual reference` block exists; assert `Artifact` is
   repo-relative and the file exists on disk; assert `Vocabulary` resolves; assert
   at least one `[visual]` AC is present.
3. If `Concepts used` names a concept absent from `VOCABULARY.md`'s table → fail.
4. Exit non-zero with the specific defect and the phase file path.

Cheap, no model calls, and it moves the whole class of failure from
end-of-epic discovery to plan-review time. Also usable as a `PostToolUse` hook —
`ed3d-hook-security-hardening` is the precedent for `PostToolUse` on `Write|Edit`.

---

## Version bumps and changelog

Per `CLAUDE.md`'s ledger convention: bump `jackal-plan-and-execute` (minor — new
gate behavior, breaking for in-flight phase files lacking the block) and
`jackal-supervisor` (minor), sync `marketplace.json`, add CHANGELOG entries. Note
the in-flight-work caveat from the README: the fail-closed gate will block existing
phase files that predate the schema, so either backfill or let current work finish
on the prior plugin version.
