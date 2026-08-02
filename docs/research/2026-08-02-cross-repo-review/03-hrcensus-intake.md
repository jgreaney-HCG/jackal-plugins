# Lane D + E — HR Census intake: state of play and the GL playbook
**Method:** read the module's core files directly, diffed plans against code, verified key absences by grep. Reference-engine assets inspected. GL treated as a parked prior-art source, per your instruction.

---

## 1. What exists today

Module: 24 `.py` files, ~6,674 LOC including tests. Last hrcensus commit
2026-07-29 (`d2619907`), four days before this review — **actively worked, roughly
one substantive issue per week.**

| File | LOC | State |
|---|---|---|
| `core/reconcile/fte_gate.py` | 895 | Landed, oracle-grounded |
| `core/classify/central_distributed.py` | 821 | Landed, **2 known bugs** |
| `core/intake/normalize.py` | 529 | Landed — but see §2 |
| `core/reconcile/primary_record.py` | 515 | Landed |
| `core/gate.py` | 248 | Landed, excellent |
| `core/intake/types.py` | 143 | Landed |
| `core/types.py` | 92 | Landed |
| `api/health.py` + `api/router.py` | 34 | **Stub** |

### Epic status
- **E1 Foundation/Core (#277)** — substantially landed. `core/qa/tieout.py`
  (the 12-assertion port of `census_qa.py`) is designed but absent.
- **E2 Ingest & Intake Assessor (#278)** — **contract surface only.** See §2.
- **E3 Reconciliation (#279)** — substantially landed (the two biggest files).
  Compensation reconciliation (#299) and org-tree cleaning deferred.
- **E4 Persistence & API (#280)** — not started. No ORM models, no Alembic tables
  for gate/proposal/affirmation/derived_output, no resource endpoints.
  `router.py` says so explicitly and honestly.
- **E5 Agent seam (#281)** — not started. No `api/agents/`, no AgentSpec wiring.
- **E6 Frontend cockpit (#282)** — not started.
- **E7 Shared Taxonomy (#283)** — landed in `roar_shared`, **consumed by nothing.**

---

## 2. The intake gap

Designed Stage-01 chain vs. reality:

| Step | Designed | Built |
|---|---|---|
| 1. Parse file (xlsx/csv → rows) | `api/` | ✗ |
| 2. Detect sheet + header row | `api/`/core | ✗ |
| 3. Profile columns (evidence) | `census_profiler` | ✗ |
| 4. Propose source→canonical mapping | agentic or profiler | ✗ |
| 5. Validate mapping completeness | `core/intake/normalize.py` | ✓ |
| 6. Populate `CanonicalRecord` | caller | ✗ (no caller) |

Verified directly:
- `normalize.py` accepts `Sequence[str]` (header *names*) and
  `Mapping[str, CanonicalField]`. **No file, no bytes, no DataFrame.**
- `grep -rln "openpyxl|pandas|read_excel|import csv" packages/modules/hrcensus/`
  → **zero hits.** The module cannot open a spreadsheet.
- `grep -rn "census_profiler" packages/ apps/ services/` → **no hits.** It exists
  only at
  `docs/design-plans/assets/285-hrcensus-reference-engine/skill/lib/census_profiler.py`
  (confirmed present in a 20-file reference lib alongside `census_qa.py`,
  `census_collapse.py`, `census_type_router.py`, etc.).
- Issue #316 ("census_profiler as an intake tool") does not appear in
  `docs/issues/`.

**Conclusion: no real institutional file can be ingested today at any layer.**
The classify and reconcile cores — which are good — have no route to receive data.

Note the plan-of-record divergence: your project memory records the deterministic
`census_profiler` path as PRIMARY, proven on four institutions, with agentic
mapping as a measured experiment. Neither path has code. This needs an explicit
decision rather than drift, because the two imply different work.

### What `normalize.py` does do (and does well)
19-field canonical target schema (`CANONICAL_SCHEMA`, `CanonicalRecord` frozen
Pydantic), a mapping-completeness validator returning structured `MappingGap`
entries (`MISSING_REQUIRED`, `AMBIGUOUS_DUPLICATE`), and a Station-Zero PII
header check (`assert_no_prohibited_pii`, `classify_source_columns`) enforcing the
SSN/DOB-never-ingested decision. `validate_mapping` never raises — a validation
result is *data*, which is the right shape for a Propose/Affirm flow. Extra source
columns mapping to nothing are explicitly tolerated (`normalize.py:366`), correct
for a target-schema-as-contract model.

---

## 3. Two bugs shipped in the classifier

Merged 2026-07-29, six days after the 2026-07-23 redesign doc diagnosed both as
"no-regret, fixable now." Verified at HEAD:

**Bug 1 — `central_distributed.py:439`**
```python
ambiguous = (n / len(specialized)) < 0.5 if len(specialized) > 1 else False
```
A clean 50/50 split gives exactly `0.5`, which is not `< 0.5`, so the most
ambiguous possible unit is stamped **unambiguous**. Should be `<= 0.5`. Needs a
tie-case test — the boundary is precisely where the bug lives.

**Bug 2 — `central_distributed.py:457-460`**
```python
if pcats is not None:
    houses_mission = any(pc in POPULATION_PCATS for pc in pcats)
else:
    houses_mission = any(b in POPULATION_BAS for b in bas)
```
`any()` means one contaminating row flips an entire division to `ACADEMIC`. A
threshold or majority test is what the reference intends.

Both fail silently and confidently — the exact failure mode "0 silent fixes"
exists to prevent, and the same species as GL's silent-discard class (lane C, #3).

---

## 4. Oracle parity is uneven

`test_fte_gate.py` is **properly grounded**: it reconstructs
`base_appts_by_person` for the 8 synthetic persons in `SYN_FTE_truth.json`, and
ports `verify_fte.py` lines 50–71 and the run-level invariants at lines 84–90 as
named parity tests (`test_syn_fte_per_person_parity_matches_the_oracle_truth_table`,
`test_syn_fte_invariants_from_verify_fte_lines_84_to_90`). This is the template.

`test_normalize.py` is **entirely self-authored** — it verifies the new code's own
contracts with no reference to `verify_profiler.py` or any institution fixture.
Defensible (normalize is a new contract, not a direct port) but it means the
field vocabulary can drift from the reference without any test noticing.

`test_central_distributed.py` cites `verify_org_centrality.py` and
`SYN_CENTRALITY_truth.json` in docstrings; line-level fixture grounding not
confirmed.

**All parity is synthetic.** The four real institutions (JHU/Marshall/Ohio/UNC)
that validated the 14K-LOC reference engine appear in no test. The redesign doc
records that the Arkansas and Ohio runs happened in a local worktree against
anonymized xlsx from `~/Downloads` — never promoted to fixtures. For a *document
intake* engine, where the whole difficulty is real-world file shape, synthetic-only
parity is a thin oracle. One anonymized real file as a repo fixture would change
the risk profile substantially.

---

## 5. Strong starts, stated plainly

**`core/gate.py`** — generic over `ValueT`; `derive()` accepts *only* an
`Affirmation`, so Propose→Affirm→Derive ordering is enforced by the type checker
rather than by reviewer vigilance. `_provenance_must_be_a_base_band` closes the
direct-construction bypass; `_adjustment_matches_decision` validates coherence;
provenance locks to `CLIENT_CONFIRMED` at derive with `base_provenance` kept for
lineage. This is the architecture actually implemented, not merely described.

**`core/reconcile/fte_gate.py`** — 6-rung derivation ladder, 4 F-series QA checks,
person aggregation, primary designation, `Confidence`/`DerivationMethod`/`FteFlag`
vocabularies all verified against the reference. The port done right.

**`roar_shared/taxonomy/`** — frozen Pydantic models, lru_cached `load_taxonomy()`,
`CURRENT_VERSION = "v1"`, data-driven `available_versions()` scanning packaged
JSON. The GL-469 lesson (a run's pinned copy never drifts mid-run) fully applied.

Caveat on the last one: `central_distributed.py:36-43` documents that the
classifier uses hardcoded lexicons and *deliberately* not the taxonomy's
BA→Family→Subfamily rollups. The redesign is premised on the taxonomy supplying
the allowed-answer vocabulary. Built, correct, wired to nothing.

---

## 6. GL's intake robustness playbook — what to port

Each defense below was earned from a specific production bug. This is the most
directly actionable material in the review.

**Shape discovery**
- **Manifest-first, zero interpretation.** `build_manifest()` reads every sheet
  without assuming headers exist or validating roles — raw row counts, column
  counts, a structural fingerprint. Loaded into the agent as ground truth.
- **Host-computed column statistics** — n_rows, n_distinct, distinct_ratio,
  top_values for *every* column, computed once per upload
  (`api/core/intake/column_stats.py`). This is the evidence the mapper reasons
  over instead of guessing. `build_manifest_with_rows()` reads the file once and
  hands rows to `apply_profile(prebuilt_rows=...)`, skipping a ~20s openpyxl
  re-parse.
- **Numeric-string sheet fallback** (`8ab1691`): the model emits sheet `0` as the
  string `"0"`. By-name lookup runs first (so a sheet legitimately named "0" still
  wins), then positional fallback. **This exact bug will hit hrcensus.**

**The proposal seam**
- Agent is the *sole owner* of field-role assignment; `gl_standardizer` reads
  roles via `columns_from_profile()` and never re-detects (GL-261 deleted the
  deterministic detector to kill drift).
- `submit_profile` accepts raw agent output; `ExtractionProfile.validate_untrusted()`
  scrubs legacy keys with `extra="forbid"` — GL-471 exists because the model
  invented `confidence_reasoning` and `raw_account_value_note`.
- Prompts composed from named, independently-toggleable clause builders
  (`build_grain_objective_prompt()`), so eval can toggle one clause and measure
  the effect without code changes. No magic numbers in prompts.
- `_document_safe()` recursively coerces tuples/sets → lists before Bedrock,
  because Converse rejects tuples and a bare `asdict()` crashed a run.

**Failing loud**
- `AccountGrainUnresolved` raises rather than returning `[]` — GL-458's
  root-cause fix, after a broad `except` silently discarded a profile and made the
  failure unprovable once logs rotated.
- `_validate_headers()` raises `HeaderValidationError` on malformed row widths and
  trailing empty headers. No coercion.
- **One shared ingest chain** (GL-453): prod route and eval harness are thin
  wrappers over a single `ingest_profile()`. They had already drifted twice with
  no test failure, caught only by 30-minute live runs.

**Durability**
- `gl_mapping/writer.py::_additive_write()` — checkpoints each converged cluster
  immediately, deleting only its own `(session_id, raw_account_value)` keys.
- `?resume=true` diffs the clean-table universe against existing rows and
  processes only the uncovered remainder; converged verdicts preserved byte-for-byte.
- Transient Bedrock errors (read-timeout, throttle, 5xx) retried in-loop against
  `transient_retry_budget` with explicit read/connect timeouts and adaptive retry.

**Declarative agents — GL's stated top lesson**
`AgentSpec` (GL-484) is a frozen Pydantic "model card" for one Bedrock cartridge:
model_id, thinking/effort, budgets, tools, sandbox gating, prompt source, terminal-
tool contract. `run_agent()` binds a spec to the unchanged `run_tool_loop`.
`GraphSpec` expresses multi-agent topology (N workers + Opus supervisor, partition
strategy, redispatch counts) as data. Four hand-rolled callers is how lane C's
failure mode #1 happens; this collapses them to one.

**Migrate the way GL did:** all four agents moved behind **byte-identical golden
tests**. The technique is as valuable as the abstraction — it's what makes a risky
refactor provably safe.

**Measurement — the gap I'd flag hardest**
GL can tell whether a stage got better; hrcensus cannot. GL's instruments:
`TraceCounts` (per-skill-tag Bedrock calls + tokens off the `api.llm.trace`
logger), tier mix and residual % (how many accounts resolved exact/fuzzy/embed/llm),
`citation_validity_rate` (footnote quotes grounded in source text),
`residual_explained_frac`, and `restore_session.py` to snapshot intake→map→
standardize state once and replay it across eval variants instead of re-running an
expensive pipeline. Scored against **ratified ground truth, not agreement with
prior output** — and the baseline was allowed to be honestly low.

Build this *before* the hrcensus mapper exists, so the first mapping has a
baseline. Retrofitting an eval harness after the fact means you never learn what
the first version cost you.

**Phase 0 conclusion (GL-560/GL-574), for context:** LL's agent layer should stay
module-local for the migration — LL has a multi-turn tool loop, budgets,
thinking/effort, adaptive retry, sandbox, AgentSpec/GraphSpec; ROAR has a
single-shot `BedrockClient` with spend metering. They don't overlap. Route LL's
calls through ROAR spend accounting via a thin adapter; do *not* promote
`agent_spec`/`run_agent` into `roar_shared` yet. GL-574 fixes the FCIS split as
`api/api/core/<domain>/` (pure) + `api/api/skills/<skill>/` (I/O), mapping 1:1 to
`roar_ledger_lens/{core,api}` so Phase 3 requires no re-decision.

---

## 7. Ranked risks

1. **Intake primary path unbuilt** — no file can be ingested; downstream cores
   stranded; plan of record (`census_profiler`) has no code and no filed issue.
2. **Two silent-miswrite bugs merged** in `central_distributed.py:439,457-460`.
3. **Taxonomy built but unconsumed** — classifier hardcodes lexicons.
4. **E4 persistence not started** — every affirmation is in-memory; no census run
   survives a restart, and E6's cockpit has nothing to read.
5. **Oracle is synthetic-only** — 8 fake persons standing in for 4 real
   institutions.
6. **Redesign not sequenced** — the 2026-07-23 doc proposes 8 epics (A–H) for
   review, unfiled. The path after current merged code is undefined, and the doc
   pivots from "deterministic default, agentic experiment" to "cascade for
   judgment questions behind a proof-gate spike." That pivot is what makes risk 1
   urgent to decide rather than drift.

## Sources
- `roar/packages/modules/hrcensus/**`, `roar/packages/shared/python/roar_shared/taxonomy/**`
- `roar/docs/design-plans/{2026-07-17-hr-census-module-program.md, 2026-07-17-285-hrcensus-design-plan.md, 2026-07-23-hrcensus-classification-redesign.md}`
- `roar/docs/issues/{288,289,294}-hrcensus-*.md`, `roar/docs/canon/reports/contract-check-{287,288,289,341}-*.md`
- `roar/docs/design-plans/assets/285-hrcensus-reference-engine/skill/lib/` (20 modules, 17 `verify_*.py`)
- `mitch-GL/api/api/skills/gl_intake/**`, `mitch-GL/api/api/llm/**`, `mitch-GL/api/api/skills/gl_mapping/writer.py`, `mitch-GL/docs/reports/2026-07-11-AAR-agentic-pipeline.md`
