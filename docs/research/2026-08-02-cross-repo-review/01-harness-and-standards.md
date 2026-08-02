# Lane A + B + verification — harness and ROAR standards
**Method:** git history, CHANGELOG, skill/agent frontmatter, contract-check reports. All verdicts at HEAD 2026-08-02.

---

## A. Harness (jackal-plugins, 103 commits / 4wk)

The commit history reads as a fossil record: each guardrail marks something that
broke. Four themes.

### Theme 1 — Fleet auth death
~20 dead subagents in the 07-17→07-31 window. Initial diagnosis ("implementors
aren't committing often enough") was overturned: the whole agent fleet shares one
AWS SSO token, so expiry kills every agent *and* the orchestrator simultaneously.
No code was actually lost — worktrees survive process death — but recovery
triggered near-miss two-writer hazards.

Fixes: `jackal-hook-credential-preflight` 1.0.0 (2026-08-02) warns pre-dispatch
when the token can't survive the run; reads `~/.aws/sso/cache` only, no network,
no token logging, 23 tests. Advisory by default (`JACKAL_PREFLIGHT_BLOCK=1` to
fail closed) because only the operator can run `aws sso login` — correct call.

`worktree-watcher.sh` gained a fourth `active|idle` field: HEAD SHA alone can't
distinguish a dead agent from one thinking without committing. Now fingerprints
uncommitted work (porcelain + mtime) and branches: `active` → prefer SendMessage
(avoids two writers), `idle` → cold re-dispatch permitted. **This active/idle
distinction is the best idea in the recent harness work** and generalizes — see
the GATE-EMPTY recommendation in the synthesis.

### Theme 2 — Protected-branch and collision enforcement
Verified incidents: `e487c29` pushed a substantive feature directly to main
having run `git branch --show-current`, seen `main`, and proceeded anyway — 12
edits plus an in-place conflict resolution on trunk. Fifty-five minutes later the
same session quoted the branch rule back correctly. That gap between knowing a
rule and following it is the argument for mechanical hooks over prose.

Fixes: `jackal-hook-branch-guard` 1.0.0 (82 tests on real git fixtures) resolves
branch per-target via `git symbolic-ref`, so worktrees pass while the primary
checkout on main blocks. Supervisor 3.5.0 moved bookkeeping to gitignored
`.jackal/state/` and added a named ledger-file exemption (marketplace.json,
CHANGELOG.md, lockfiles) — without it, files touched in 19 of 22 branches would
make parallel work permanently blocked.

### Theme 3 — Cost runaways
`lexicon-warden` burned ~14.6M cache-read + ~168K output tokens over 23 minutes
(84 sequential greps) despite `model: haiku` in frontmatter — **dispatch sites
omitted the `model` parameter, so agents silently inherited the parent session
model.** `registry-drift-checker` was worse: ~29 min, 95 tool calls, ~23.6M
cache-read.

Fixes: emergency disable at director 1.4.1, then a real rebuild at 1.5.0 —
`scripts/conformance_prepass.py` (stdlib-only, no model) does the heavy scanning
once and emits a bounded JSON evidence packet; sentinel and warden became
read-only adjudicators with `tools: Read` only, evidence pasted inline. Hard caps
`DEFAULT_MAX_FILES = 60`, `DEFAULT_MAX_DIFF_LINES = 4000` (lines 42–43). Every
dispatch now sets `model` explicitly. Work budgets added (drift-checker ~2 calls
per source, ≤25 total, ESCALATE rather than grind).

**The transferable lesson:** frontmatter `model:` is not binding on dispatch. If
that's still true in the current Claude Code version, an unset `model` on any
dispatch site is a latent cost bomb, and it's worth a grep-level check across all
plugins rather than trusting per-site discipline.

### Theme 4 — Artifact integrity
`.gitignore` now covers `.jackal/phase-*-report.*` (2026-08-02). Previously
`implementor.md` told agents "ensure it's ignored before writing" — prose that
got skipped, so artifacts landed in commits. Prose instruction → mechanical
ignore is the right direction and matches the pattern in Theme 2.

### Verified verdicts on contested claims

| Claim | Verdict | Evidence |
|---|---|---|
| Planning writes on main | **RESOLVED** | `jackal-design-plan/SKILL.md:80`, `jackal-impl-plan/SKILL.md:136` forbid `docs/issue-docs/`; state in gitignored `.jackal/state/` |
| sentinel/warden disabled | **RESOLVED** | No DISABLED markers; `contract-check.md:38,54` dispatch both on Haiku |
| Branch glob broken | **PARTIALLY — 1 of 5 sites fixed** | `execute/SKILL.md:589` correct; stale in `jackal-supervisor.md:436`, `jackal-design-plan:47`, `jackal-impl-plan:85`, **`plan/SKILL.md:80`** |
| Reviewers can write | **RESOLVED for Edit/Write** | `reviewer.md:6`, `reviewer-deep.md:6` → `disallowedTools: Agent, Edit, Write, NotebookEdit`. Bash allowed, fenced by prose at `:22`/`:25` |
| No open loops | **FALSE** | glob gap above; `CHANGELOG.md:227`; `docs/test-plans/2026-06-16-harness-coherence.md:143` |

Real branch names at HEAD — `feat/mutation-proof-and-fixture-realism`,
`fix/harness-guardrails-fail-closed`, `feat/reviewer-3.11.0` — match **neither**
`feature/*` nor `*/[0-9]*-*`. The four stale gates enumerate zero branches and
report no collisions.

### Current orchestration model
Planner (Opus) → Implementor (Sonnet default, Haiku for mechanical slices) →
Reviewer (Sonnet, read-only) → Reviewer-deep (Opus) → sentinel/warden (Haiku,
Read-only adjudicators) → Director (Opus, sole Agent-holder).

Flat topology is the default; a nested supervisor tier requires a written
one-sentence justification in the dispatch prompt, absent which it's a defect.
Phase fan-out is dependency-aware via optional `**Depends on:**` (absent ⇒
sequential, backward-compatible); ready phases dispatch in parallel, lowest on
warm trunk via SendMessage. Haiku tiering requires *all* of: exact file list,
concrete spec, no contract/auth/payments/crypto boundary, not the integration
phase — and is "optimization, never a floor" (stall → re-dispatch on Sonnet).

This is a sound design. The gap is enforcement coverage, not architecture.

---

## B. ROAR standards vs. practice (301 commits / 4wk)

### Enforced and clean — no drift found
- **FCIS layering** — ADR 0007 + 10 named lint-imports contracts in
  `pyproject.toml`. `grep "from roar_<m>.api"` inside every `core/` → 0 hits
  across all five modules.
- **Module independence** — `roar_gallery`, `roar_workbench`, `roar_ledger_lens`,
  `roar_hrcensus`, `roar_institutions` mutually forbidden.
- **Schema-per-module** — ADR 0005, contract-check C1.
- **API additive-only** — ADRs 0004/0020, openapi-diff + `gates.sh`.
- **Test namespaces** — ADR 0010 plus a `no_tests_namespace_import` lint rule.
- **Impact statements** — `check_impact_statement.py`, and it was
  *adversarially* verified: the impact file was moved aside, the gate errored,
  the file was restored. That is how a gate should be tested.

All five modules have `tests/`, `api/`, `core/`. Workbench alone carries 1,112
`@pytest.mark.fast` decorators.

### The real divergence: glossary drift
Flagged repeatedly in contract-check reports for #221, #226, #232, #241, #272,
#341, #353, #651. The warden raises L1/L3 flags but they route to "the next
director packet" — no merge block. Live collisions:

- **`role`** — three-way overload (authorization role / role seat / role pool).
  #651 explicitly defers it: "owner/Director call (pervasive term)."
- **`census`** — workbench maturity lineage vs. hrcensus personnel ingest.
- **`bucket`** — FTE-capacity sense vs. CCU/SOP classification sense.

Contract-check-226 flags `engagement`, `phases`, `deliverables` as HIGH-priority
gaps. The system is *detecting* drift correctly; nothing stops it landing.

### Under-fenced
- **Composition-root slimness** — asserted in charter line 61 and CLAUDE.md
  ("`services/` holds only wiring"), no lint rule.
- **Per-module CLAUDE.md accuracy** — required by
  `docs/standards/module-contract.md`, but contract-check-288 asserts "CLAUDE.md
  claims match code PASS" as a *manual reviewer opinion*. No automated check.
  Consider `scripts/ci/check_module_claude.py`.

### The escalation hole
`conformance_prepass.py` exits 2 above 60 files / 4000 lines and routes to
substitute gates. #651 (99 files / 12,211 lines): "no adjudicating agent was
dispatched — neither contract-sentinel nor lexicon-warden ran." Substitutes
(adversarial security review, Opus deep review, machine gates) all passed, and
the report is admirably honest about the swap. But the report itself notes the
gap: "if epic-scale branches are expected to be routine, the gate currently
offers no incremental path." They are becoming routine.

### One historical CRITICAL worth remembering
contract-check-226: workbench's first published `/api/v1` surface (46 models) had
*every* write endpoint 500 on first call. SELECTs ran before
`async with session.begin()`, raising `InvalidRequestError`. Only
`TX_create_engagement` worked — because it begins first — "which is exactly why
the single original repository test passed and the bug hid." Caught by deep
review; fresh-session write-path tests added.

The generalizable lesson: a test suite that only exercises the one code path
which happens to be ordered correctly will certify the other twelve as working.
Worth remembering for hrcensus persistence (E4), which will hit this exact seam.

---

## Sources
- `jackal-plugins/CHANGELOG.md`, `plugins/*/skills/*/SKILL.md`, `plugins/*/agents/*.md`, `plugins/jackal-director/scripts/conformance_prepass.py`
- `roar/CLAUDE.md`, `roar/CONTRIBUTING.md`, `roar/docs/canon/{charter.md,registry.md,glossary.md}`, `roar/docs/canon/adr/` (25 ADRs), `roar/docs/canon/reports/contract-check-*.md`, `roar/pyproject.toml`
