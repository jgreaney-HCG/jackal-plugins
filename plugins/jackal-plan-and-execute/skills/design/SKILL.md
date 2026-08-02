---
name: design
description: Full design workflow from idea to committed design document. Gathers context, clarifies requirements, brainstorms approaches, and writes the design plan. Use for Complex issues that need architectural decisions before implementation.
user-invocable: true
argument-hint: "[issue-id-or-description]"
---

# Design

Transform a rough idea or Complex issue into a committed design document ready for implementation planning.

**Output:** `<design_plans>/YYYY-MM-DD-{slug}.md` — where `<design_plans>` is the
`design_plans` path from the project's `## Jackal Config` (defaults to
`docs/design-plans`). Use the configured value; the examples below show the default.

---

## Harness Guidance

Before starting, resolve `.jackal/harness-guidance.md` and `.jackal/design-guidance.md` by walking up
from the working directory to the repo root (nearest-wins — a module-level `.jackal/` overrides the
root one; see the `execute` skill's Harness Guidance for the resolution snippet). Read what's present
and apply project-specific constraints before step 2.

## Canon (if `docs/canon/` exists)

Read `docs/canon/charter.md` and `docs/canon/glossary.md` **before brainstorming**.
The charter's design theory and invariants constrain every approach you propose;
the glossary's terms are the only names for the concepts they define. If the
design needs a concept the glossary lacks, say so explicitly in the design doc —
never coin a term silently. If the design touches any contract model (files
under a contract source named in `docs/canon/registry.md` — its header's
contracts package or a Component Map `Contract source` path), the design doc
must include a **Contract impact** section and the plan phase must draft the
impact statement in `docs/canon/impact/` — a contract change without one will be
flagged by contract-sentinel and stall the PR.

## Delegation Rules

The design skill handles user interaction and commits the design document. Research is always delegated.

| Do directly | Delegate |
|---|---|
| Confirm DoD with user | Codebase investigation → `codebase-investigator` |
| Brainstorm approaches, write design doc | External tech research → `combined-researcher` |
| Commit design doc to git | |

Do not use Bash/Read/Grep to investigate the codebase yourself — dispatch `codebase-investigator` so its findings land in a clean subagent context and don't bloat the main conversation.

---

## Inputs

When invoked from `jackal-design-plan`, the wrapper passes:
- `WORKTREE_PATH` — absolute path to the feature worktree (already created)
- `BRANCH` — feature branch name
- `ISSUE_ID` — issue identifier
- `SLUG` — pre-determined slug

When invoked directly, accept any of:
- An issue ID (e.g., CG-14)
- An issue doc path
- A freeform description of what to build

If `WORKTREE_PATH` is provided, **all git operations in this skill run from inside `$WORKTREE_PATH`** so the design document commits land on the feature branch, not main. If not provided, the design document commits to main as a planning artifact (legacy mode).

---

## Process

### 1. Gather Context

If given an issue doc, read it. Extract: summary, ACs, scope, technical notes.

Dispatch a codebase investigator to understand current state:
```xml
<invoke name="Agent">
<parameter name="subagent_type">ed3d-research-agents:codebase-investigator</parameter>
<parameter name="model">sonnet</parameter>
<parameter name="description">Investigating codebase for [feature]</parameter>
<parameter name="prompt">
Given that we want to [summary from issue], investigate:
- Existing related functionality or patterns
- Relevant file structure and conventions
- Architectural decisions already in place
- Constraints from existing code

Working directory: [repo root]

Do not dispatch or invoke any subagents — investigate directly with your own tools.
</parameter>
</invoke>
```

Every Agent dispatch above carries an explicit `<parameter name="model">`; a
model-unspecified dispatch is a defect (see the Model Tier Table in the
`execute` skill and the `jackal-supervisor` agent).

If external technologies are involved, use `combined-researcher` instead.

If the user hasn't provided enough context, ask for what's missing. Don't ask a long checklist — ask the 1-2 most important questions.

### 2. Confirm Definition of Done

From context gathered, synthesize:
- What gets built (deliverables)
- What success looks like (testable criteria)
- What's explicitly out of scope

Present to user: "Before we explore approaches, here's what I think 'done' means: [DoD]. Correct?"

If user adjusts, incorporate and re-confirm. Don't proceed until confirmed.

### 3. Choose a Slug

The slug becomes the AC prefix (e.g., `14-cost-ledger.AC1.1`). **Pick a sensible
default that incorporates the GitHub issue number and proceed — do not stop to
confirm it.**

The default is `<issue#>-<kebab-title>`:
- Extract the issue number from the issue ID (e.g. `14` from `CG-14`).
- Follow it with a short kebab-case summary of the issue title — e.g. issue #14
  "CodeBuild infra" → `14-codebuild-infra`.
- If `SLUG` was passed in (invoked from `jackal-design-plan`) it is
  title-only; prepend the issue number unless it already begins with it.
- If there is no issue number (freeform description, no ticket), fall back to a
  short, unambiguous kebab-case slug derived from the description.

State the chosen slug in one line (e.g. "Slug: `14-codebuild-infra`") and move
on. Only pause for input if you genuinely cannot derive one — e.g. the
description is too vague to summarize. The user can always override afterward.

### 4. Brainstorm Approaches

Propose 2-3 architectural approaches with trade-offs:

```
**Option A: [Name]**
[2-3 sentences: how it works]
Trade-off: [pro] vs [con]

**Option B: [Name]**
[2-3 sentences]
Trade-off: [pro] vs [con]
```

Ask: "Which direction, or should I explore a hybrid?"

If the choice is obvious (one option clearly dominates), say so and ask for confirmation rather than forcing a false choice.

### 5. Write the Design Document

Create `docs/design-plans/YYYY-MM-DD-{slug}.md`:

```markdown
# [Feature Name] Design

## Summary
[2-3 sentences]

## Definition of Done
[Confirmed DoD from step 2]

## Acceptance Criteria

### {slug}.AC1: [Criterion Group]
- **{slug}.AC1.1 Success:** [what passing looks like]
- **{slug}.AC1.2 Failure:** [what rejection looks like]

### {slug}.AC2: [Criterion Group]
...

## Architecture
[Chosen approach from step 4, elaborated]

## Contract Impact
[Only when docs/canon/ exists and the design touches contract models:
which registry entries this creates/changes/consumes, and whether the change is
breaking (breaking → needs an ADR). Mirror this into docs/canon/impact/<slug>.md
during planning.]

## Existing Patterns
[What codebase investigation revealed — patterns to follow]

## Implementation Phases

### Phase 1: [Title]
**Goal:** [one sentence]
**Components:** [files/dirs]
**Done when:** [subset of ACs]

### Phase 2: [Title]
...

(Maximum 8 phases. If more are needed, split into multiple design docs.)

## Glossary
[Key terms, especially domain-specific ones]
```

**AC rules:**
- Generate both success and failure cases for each criterion
- Present ACs to user for validation before committing
- Use the full scoped identifier format

Commit the design doc. **Run from `$WORKTREE_PATH` if provided** so the commit lands on the feature branch:

```bash
cd "${WORKTREE_PATH:-$REPO_ROOT}"
git add docs/design-plans/
git commit -m "docs: design plan for [slug]"
```

### 5a. Capture Reference Screenshots (FE work with a static prototype)

If the feature is front-end and there is a static design prototype/packet (an HTML mockup, a
design-packet file, an exported Figma page), render it **once now** and commit reference
screenshots — implementors translate prototype source into React far more faithfully when they can
compare against a rendered target, and the alternative is discovering every visual defect at
end-of-epic.

- Open the prototype in the Playwright MCP browser (`browser_navigate` to the local file/URL) and
  screenshot each distinct view/state (`browser_take_screenshot`).
- Commit the PNGs to `docs/design-plans/assets/<slug>/` alongside the design doc, on the feature
  branch.
- In the design doc's Implementation Phases, note which reference image belongs to which view phase
  so the planner can wire a `## Visual reference` block into each FE phase file (see the `planner`
  agent's FE section).

Also **name the canonical fixture/demo dataset** the views should render, and note in the design
doc that seeding it must be scheduled *before* the view phases — never against empty data. This is
the fixture-first constraint the planner enforces.

If there is no static prototype (design is described in prose, or the UI is trivial), skip this
step — do not fabricate a prototype to screenshot. If a prototype exists but no Playwright MCP
browser tools are available in this environment, note in the design doc that reference screenshots
still need capturing (so a later pass or the implementor's own render covers it) rather than
silently dropping the fidelity target.

### 5b. Extract the Visual Vocabulary (mockup-derived FE work)

A mockup is a prototype, not a design system. It typically carries terse aliases (`--car`,
`--muted`, `--ash`) whose values match the app's tokens but whose names all differ, plus abbreviated
class names (`.seclbl`, `.wfp-track`) with no counterpart in the app's component model. Every
implementor then performs a silent, unverified translation. Nothing forces that translation to
happen **once, centrally** — so it happens per slice, differently each time.

When the design input is a mockup or reference artifact, emit a vocabulary extraction alongside the
design plan at `docs/design-plans/assets/<slug>/VOCABULARY.md`:

```markdown
# Visual vocabulary — <slug>
Extracted from: docs/design-plans/assets/<slug>/index.html   (repo-relative, committed)

## Token crosswalk
| Mockup alias | Value | Canonical app token |
|---|---|---|
| --car | #5d013a | --color-aubergine-700 |
| --muted | #5c5652 | --color-muted |
(every alias the mockup defines — an unmapped alias is a gap to resolve, not to guess)

## Visual concepts → canonical component + mode
| Concept | Mockup class | Canonical component | Mode/props | Applies to |
|---|---|---|---|---|
| In-tab section heading | .seclbl | SectionHeader | title | ALL tab bodies |
| Rail label | (rail eyebrow) | SectionHeader | eyebrow | EngagementRail only |

## Primitives that must exist before any slice starts
- [ ] Card, SectionHeader, StatusPill, SegmentedControl
- [ ] <any new primitive the mockup implies>

## Regions (for per-phase reference cropping)
| Region id | Mockup selector/area | Screenshot |
|---|---|---|
| roles-benchmark-band | #roles .wfp-track region | assets/<slug>/ref-roles-benchmark.png |
```

The concept table is the artifact whose absence lets a heading mode diverge across tabs. One row
per concept, **exactly one canonical answer per row**, stated before any phase file is written.

**The rule:** a mockup-derived epic **may not be decomposed into phase files until
`VOCABULARY.md` exists and its concept table has one canonical answer per concept.** Cross-cutting
decisions get settled once, or they get re-decided per slice — and a per-slice decision is invisible
from inside that slice, so every per-slice gate passes while the epic drifts.

`scripts/check_phase_visual_reference.py` enforces the downstream half of this mechanically: a phase
file naming a concept absent from this table fails the gate.

### 6. Hand Off

```
Design complete: docs/design-plans/[filename]
Worktree: [WORKTREE_PATH if provided, else "(none — created at plan time)"]

Next: /jackal-supervisor:jackal-impl-plan docs/design-plans/[filename]
```

No /clear needed. `jackal-impl-plan` reads the `## Worktree` block from the issue doc and reuses the existing worktree.

---

## Guidance Files

Check for `.jackal/design-guidance.md` in the project root. If found, read it before step 2 — it contains project-specific terminology, constraints, and preferences (including standing constraints ingested from Director review memos).

---

## When to Go Backward

- Brainstorming reveals DoD is unclear → re-confirm DoD
- Writing ACs reveals architectural gap → re-brainstorm
- User questions an assumption → investigate more

Don't force linear progression when backtracking gives better results.
