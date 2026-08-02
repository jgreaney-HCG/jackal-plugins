# Cross-repo review — harness, standards, and HR Census intake
**Date:** 2026-08-02 · **Scope:** roar (301 commits/4wk), mitch-GL (107, parked 07-20), jackal-plugins (103), ~/.claude transcripts (801 sessions since 07-19)

Every claim below was re-verified against files at HEAD. Where a research lane
overstated its confidence, the correction is noted inline — two lanes did, and
one of the corrections matters.

---

## 1. The headline

Your infrastructure discipline is genuinely strong and I'd rather not bury that
under the findings: ROAR's FCIS layering, module independence, and additive-only
API contracts are mechanically enforced by lint-imports and CI gates, with zero
observed drift across five modules. The `docs/canon` system — ADRs, a registry
that the charter defers to rather than duplicating, impact statements per merged
PR, and agentic contract-check reports — is the most complete governance surface
I've seen in a repo this young. That is the reason this review can be specific:
the evidence exists because you built the systems that produce it.

The problems cluster in one place, and it is not the standards. It is that
**fixes land at the callsite instead of the seam, so the same bug walks through
your codebase one file at a time.** Every major finding below is an instance of
that single pattern.

---

## 2. The one pattern behind everything

Your own AAR (`mitch-GL/docs/reports/2026-07-11-AAR-agentic-pipeline.md`) named
this on 2026-07-11 as lesson P1: *fix at the shared-infra default layer, not the
deployed-env override.* The evidence says P1 was not adopted, and it recurred
after being written down.

- **Bedrock read_timeout** was raised three times at the same seam: GL-327, then
  GL-475 (90→180), then GL-486 (180→600) — the third bump landing *after* the AAR
  diagnosed the class.
- **Model shape-contracts** broke ~11 times in GL, then followed you into ROAR
  the week after the AAR: `d46ab0e3` (Sonnet 5 thinking API) and `8da8fed1`
  (untyped NULL bind 500-ing every Bedrock call on Postgres).
- **Silent data discard** was fixed in GL-424, and its structural twin was
  missed in GL-474 Part B — same anti-pattern, same file region, separate
  incident. AAR lesson P3 was "sweep for siblings"; it wasn't swept.
- **The branch glob** (below) is the live instance: fixed in one of four files.

The corrective isn't a new rule. It's a mechanical one: when you fix a class of
bug, grep for the pattern's other instances *in the same commit*, and where the
value is a budget or a threshold, move it to a shared default so a callsite
cannot re-declare it. Your AAR already says this. Nothing enforces it.

---

## 3. Harness: mostly closed loops, one live gap

Credit where due — the recent work is real and I'm not going to re-suggest it.
Verified fixed at HEAD:

- **Planning writes on main: RESOLVED.** `jackal-design-plan/SKILL.md:80` and
  `jackal-impl-plan/SKILL.md:136` now explicitly forbid writing to
  `docs/issue-docs/`; state moved to gitignored `.jackal/state/`. The earlier
  diagnosis (that the 07-23 fix removed the commit but kept the Write) was
  correct historically and is now stale.
- **contract-sentinel / lexicon-warden: RE-ENABLED**, no DISABLED markers,
  dispatched from `contract-check.md:38,54` on Haiku behind
  `conformance_prepass.py` with hard caps (60 files / 4000 diff lines).
- **Reviewers structurally read-only:** `reviewer.md:6` and `reviewer-deep.md:6`
  carry `disallowedTools: Agent, Edit, Write, NotebookEdit`. Bash remains
  allowed and is fenced by prose only — a real but narrow residual.
- **Credential preflight** and **active/idle stall detection** close the
  SSO-expiry and two-writer-hazard loops that the transcripts show cost you
  real cycles.

### The live gap: the branch-collision glob is fixed in 1 of 4 files

`execute/SKILL.md:589` was correctly rewritten to enumerate via
`git for-each-ref` across local + remote refs. The old broken pattern survives
in four other places:

| File | Line |
|---|---|
| `jackal-supervisor/agents/jackal-supervisor.md` | 436 |
| `jackal-supervisor/skills/jackal-design-plan/SKILL.md` | 47 |
| `jackal-supervisor/skills/jackal-impl-plan/SKILL.md` | 85 |
| `jackal-plan-and-execute/skills/plan/SKILL.md` | 80 |

All four run `git branch --list 'feature/*' '*/[0-9]*-*'`. Your actual branches
are `feat/mutation-proof-and-fixture-realism`,
`fix/harness-guardrails-fail-closed`, `feat/reviewer-3.11.0` — **not one of them
matches either glob.** These gates are inert: they return empty, which reads as
"no collisions found" rather than "gate did not run." Note the fourth file is in
`plan-and-execute`, not supervisor — a lane that reviewed only the supervisor
skills would report this as fixed. It is not.

This is also a textbook instance of §2: the seam fix landed in one file because
that's the file the bug was reported in.

**Recommendation.** Extract the enumeration to one script
(`scripts/collision_scan.sh`) and have all five sites call it. A gate that
returns empty because its filter matched nothing should print
`GATE-EMPTY: 0 branches enumerated` so a silent no-op is visually distinct from
a genuine pass. That distinction is the same one your STALLED `active|idle` fix
just made — apply it here.

Minor open loops, all documented rather than silent: `CHANGELOG.md:227`
(sentinel/warden tier reconciliation, "deferred follow-up") and
`docs/test-plans/2026-06-16-harness-coherence.md:143`.

---

## 4. Standards: strong, with one under-fenced edge

Enforced and clean: FCIS layering (ADR 0007 + 10 lint-imports contracts), module
independence, schema-per-module (ADR 0005), API additive-only (ADRs 0004/0020,
openapi-diff), test namespaces (ADR 0010), impact statements
(`check_impact_statement.py`, verified to actually fire — someone moved the
impact file aside and confirmed the gate errored, which is the right way to test
a gate).

**Glossary drift is the real divergence.** Contract-check reports flag it
repeatedly across #221, #226, #232, #241, #272, #341, #353, #651, and the flags
route to "the next director packet" rather than blocking. The concrete cost is
already visible: `role` is three-way overloaded (authorization role / role seat /
role pool), and — directly relevant to §5 — **`census` now means two different
things**: the workbench maturity lineage and the hrcensus personnel ingest. Two
senses of your module's own name inside one monorepo is the kind of ambiguity
that later shows up as a wrong join.

**Under-fenced:** composition-root slimness is asserted in the charter with no
lint rule, and no gate checks that a module's CLAUDE.md claims still match its
code (contract-check-288 asserts this *manually*, as a reviewer opinion).

**The escalation hole worth knowing about:** epic-scale branches skip the
conformance gate entirely. #651 (99 files / 12,211 lines) exceeded the pre-pass
caps, so neither sentinel nor warden ran — substitute gates covered it, and the
report says so honestly. But `packages/modules/` work is trending epic-scale, so
"escalate" is becoming the default path for your largest changes. Per-phase
checks during execution would close it.

---

## 5. HR Census: excellent spine, absent intake

This is the section that matters most for your question, and the answer is
uncomfortable: **the classify and reconcile cores are well-built, and the intake
engine you asked me to pressure-test does not exist yet.**

### Strong starts — genuinely good work

- **`core/gate.py` (248 LOC)** is a first-class implementation of
  Propose/Affirm/Derive. Generic over `ValueT`, and `derive()` accepts *only* an
  `Affirmation`, so the ordering discipline is enforced by the type system rather
  than by convention. `_provenance_must_be_a_base_band` closes the
  direct-construction bypass. Provenance locks to `CLIENT_CONFIRMED` at derive
  time with `base_provenance` preserved for lineage.
- **`core/reconcile/fte_gate.py` (895 LOC)** is the reference-engine port done
  right — 6-rung derivation ladder, 4 F-series QA checks, and real oracle
  grounding: `test_fte_gate.py` reconstructs `SYN_FTE_truth.json` and ports
  `verify_fte.py` lines 50–71 and 84–90 as explicit parity tests. This is the
  model the other ports should copy.
- **`roar_shared/taxonomy/`** is properly versioned — frozen Pydantic,
  lru_cached loader, `CURRENT_VERSION = "v1"`, data-driven version discovery.
  The GL-469 "pinned copy never drifts mid-run" lesson is fully applied.

### The intake gap (verified directly, not via subagent)

The designed Stage-01 chain is: **parse file → detect sheet/header → profile
columns → propose source→canonical mapping → validate completeness → populate
`CanonicalRecord`.** Only step 5 exists.

- `core/intake/normalize.py` (529 LOC) accepts `Sequence[str]` (header names) and
  a `Mapping[str, CanonicalField]`. **It takes no file and no bytes.**
- `grep -rln "openpyxl|pandas|read_excel|import csv" packages/modules/hrcensus/`
  → **zero hits.** Nothing in the module can open a spreadsheet.
- **`census_profiler` does not exist in `packages/`** — confirmed by direct grep
  across `packages/ apps/ services/`. It exists only as reference material at
  `docs/design-plans/assets/285-hrcensus-reference-engine/skill/lib/census_profiler.py`.
- `api/` is 34 lines total (health 18 + router stub 16). E4 persistence, E5 agent
  seam, E6 cockpit: not started. `DerivedOutput` values have nowhere to go — no
  affirmation survives a process restart.

**So: a real messy institutional file cannot be ingested today at any layer.**
Your project memory records `census_profiler` as the *primary, deterministic,
proven-on-4-institutions* path (issue #316). That is the plan of record and it is
unbuilt — and #316 doesn't appear in `docs/issues/` either. This is the single
largest plan-vs-code divergence in the module, and it sits exactly on the axis
you said you care about.

### Two silent-miswrite bugs shipped in the classifier

`central_distributed.py` merged 2026-07-29 (`d2619907`), six days after the
2026-07-23 redesign doc diagnosed both of these as "no-regret, fixable now":

1. **`central_distributed.py:439`** — `ambiguous = (n / len(specialized)) < 0.5`.
   A clean 50/50 split yields exactly `0.5`, which is **not** `< 0.5`, so a
   genuinely ambiguous unit is stamped unambiguous. Should be `<= 0.5`.
2. **`central_distributed.py:457-460`** — `_unit_org_type` uses `any()`, so a
   single contaminating row flips an entire division to `ACADEMIC`.

Both fail *silently and confidently*, which is precisely the failure mode
"0 silent fixes" exists to prevent. One-line fixes; the tie case deserves a test.

### Taxonomy built but not wired

`central_distributed.py:36-43` documents that it uses hardcoded lexicons and
"deliberately" not the taxonomy's BA→Family→Subfamily rollup. The whole
classification redesign is premised on the taxonomy supplying the allowed-answer
vocabulary. Built, correct, consumed by nothing.

### Oracle parity is uneven

`test_fte_gate.py` is properly oracle-grounded. `test_normalize.py` is entirely
self-authored — it tests the new code's own contracts with no reference to
`verify_profiler.py`. Self-referential tests pass while silently regressing
reference behavior, which is the exact risk your porting policy ("a port is not
done until it reproduces the verify_*.py output") was written to prevent. Also:
all parity is against **synthetic** fixtures. The four real institutions
(JHU/Marshall/Ohio/UNC) that validated the reference engine appear in no test —
the Arkansas/Ohio runs happened in a local worktree against anonymized xlsx that
never became fixtures.

---

## 6. What GL already solved that hrcensus intake will otherwise re-learn

GL's `gl_intake` is the closest proven prior art for "ingest any institution's
messy file," and it is unported. The specific defenses, each earned from a real
bug:

- **Manifest-first, zero interpretation.** `build_manifest()` reads every sheet
  without assuming headers exist. Loaded into the agent as ground truth.
- **Host computes column statistics** (n_rows, n_distinct, distinct_ratio,
  top_values) for every column, once per upload — the evidence the mapper reasons
  over, rather than the mapper guessing.
- **Agent proposes sheet + header row + field roles; host validates.**
  `extra="forbid"` plus `validate_untrusted()` scrubbing legacy keys. GL-471
  exists because the model hallucinated fields; the schema catches it.
- **Numeric-string sheet fallback** (commit `8ab1691`): the model emits `"0"` as
  a string; by-name lookup runs first, then positional fallback, so a sheet
  legitimately named "0" still wins. This class of bug will hit hrcensus verbatim.
- **`_document_safe()`** recursively coerces tuples/sets → lists before Bedrock,
  because Converse rejects tuples and a bare `asdict()` crashed a run.
- **Fail loud on unresolvable grain:** `AccountGrainUnresolved` raises instead of
  returning `[]` — GL-458's root-cause fix, after a broad `except` silently
  discarded a profile and made the failure unprovable.
- **One shared ingest chain** (GL-453): prod route and eval harness are both thin
  wrappers over one `ingest_profile()`. They had already drifted twice
  undetected, caught only by 30-minute live runs.
- **Profile cache keyed on structural fingerprint**, so re-uploads skip the agent.
- **Durability:** `_additive_write()` checkpoints each converged cluster
  immediately, touching only its own keys; `?resume=true` diffs the universe and
  processes only the remainder.
- **AgentSpec/GraphSpec** (GL-484) — declarative cartridge (model, budgets,
  tools, prompt) behind one `run_tool_loop`, migrated with **byte-identical
  golden tests**. Called the top lesson because four hand-rolled callers is how
  §2's drift happens in the first place. Note the migration technique itself: the
  golden test is what made a risky refactor safe.
- **An eval harness that measures whether a stage is getting better** — tier mix,
  residual %, citation validity, `restore_session.py` to replay expensive state
  across variants, scored against ratified ground truth rather than agreement
  with prior output.

That last one is the one I'd flag hardest. hrcensus has no way to tell whether a
mapping change helped or hurt. GL learned that the hard way and built the
instrument; the instrument is sitting in a parked repo.

---

## 7. Recommendations, ranked

1. **Fix the two classifier bugs** (`central_distributed.py:439`, `:457-460`).
   One line each, plus a tie-case test. They mint confidently-wrong data today.
2. **Build intake step 1–3 before anything downstream.** Port GL's
   manifest + column-stats + agent-proposes/host-validates seam. The classify and
   reconcile cores are stranded without it.
3. **Resolve the `census_profiler` question explicitly.** Either port it as the
   deterministic primary path (and file #316), or amend the design plan and your
   memory to say the agentic mapper is now primary. Right now the plan of record
   describes a path that no code implements.
4. **Consolidate the branch-collision glob across all four stale files**, and make
   an empty gate print `GATE-EMPTY` rather than passing silently.
5. **Port GL's eval harness shape to hrcensus** before the mapper exists, so the
   first mapping has a baseline. Cheap now, expensive to retrofit.
6. **Adopt AAR lesson P1 mechanically:** shared defaults for budgets/timeouts;
   when you fix a bug class, grep for siblings in the same commit.
7. **Ground `test_normalize.py` in `verify_profiler.py`**, and promote one
   anonymized real-institution file to a repo fixture. Synthetic-only parity is a
   thin oracle for a document intake engine.
8. **Disambiguate `census`** in the glossary — two senses of your own module's
   name is a latent bug.

---

## 8. Confidence notes

Directly verified by me: the classifier tie bug and `any()` at
`central_distributed.py:439/457-460`; `census_profiler` absent from `packages/`
but present in the reference lib; zero spreadsheet-parsing imports in hrcensus;
the branch glob in all four files vs. real branch names; `execute/SKILL.md:589`
correctly rewritten.

Corrected from lane reports: one lane concluded the harness had "no open loops"
(the four-file glob gap disproves it); another reported the planning-writes leak
as live when it is fixed at HEAD; a third credited `plan/SKILL.md` as fixed when
line 80 still carries the old glob.

Inferred, not proven: that the two classifier bugs were knowingly deferred rather
than missed at merge — the timing (redesign 07-23, merge 07-29) is suggestive but
I found no explicit decision record. Worth a glance at the PR discussion.
