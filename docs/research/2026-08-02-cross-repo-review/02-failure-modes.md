# Lane C — recurring failure modes
**Method:** git fix-chain analysis (roar + mitch-GL, 6wk), the GL-479 AAR, and a grep sweep over 801 transcript sessions with targeted context reads. Counts are verified; attributions of cause are labelled.

---

## Ranked failure modes

### 1. Model API shape-contract violations at hand-rolled callsites
**Still live in ROAR.** Every model version change breaks callsites that
hand-roll `client.converse` instead of routing through a shared loop. Each break
surfaces only after the previous one is fixed — gate-reachability compounding, so
the bug count feels endless while actually being one architectural fact.

GL instances (~11 confirmed): GL-444 (`temperature` deprecated), GL-448
(`content[0]` KeyError), GL-446 (a guard documented in a comment that did not
exist in code), GL-455 (path-level drift), GL-471 (model hallucinated forbidden
fields `confidence_reasoning`, `raw_account_value_note`), GL-337 (reasoning block
dropped in streaming reassembly), GL-355 (`asdict()` tuple boundary crash),
GL-248/329 (exception taxonomy broken on the streaming path).

ROAR inherited the class within a week of the AAR: `d46ab0e3` "adapt the Bedrock
client to Claude Sonnet 5's thinking API" and `8da8fed1` "drop untyped NULL bind
that 500s every Bedrock call on Postgres."

Status: GL mitigated it via shared `run_tool_loop` for its four real agents;
legacy callsites remain. **ROAR has no equivalent shared-loop guard.**

### 2. Timeout/token budgets sized for a lighter latency profile, fixed per-callsite
`read_timeout` is an *inactivity* timer, so a long silent thinking window trips
it even under streaming. Each increase in thinking load silently shrinks headroom
in a constant budget.

Chain: GL-327 (first bound) → GL-335 (intake max_tokens 16K→50K) → GL-372
(supervisor uncached session blew the 60-min ceiling) → GL-475 (read_timeout
90→180 for recon Opus) → **GL-486 (180→600, after the AAR)**.

The AAR itself described GL-475 as "the identical read-timeout mechanism already
diagnosed for intake, never fixed at the shared layer" — and then GL-486 happened
at the same seam. Status: still live. Any new high-effort agent rediscovers the
ceiling unless the default moves into shared code rather than a deployed-env
override.

### 3. Silent data discard behind "graceful degradation"
Broad `except`, bare `return None`, silent fallbacks that swallow a convergence
failure without persisting what was computed. Defining symptom: **a failed run is
indistinguishable from a successful one in the poll response.**

- GL-458 — broad `except` → raw ingest → no profile persisted, and unprovable
  afterward because logs had been purged.
- GL-424 — validation error discards the entire converged proposal.
- GL-474 Part B — bare `return None` discards a converged mapping. Structurally
  identical sibling of GL-424; not caught by GL-424's fix.
- GL-478 — `status=done` returned even when recon persisted nothing.
- `b4fc4c9` — heartbeat + on-read reaper, because SIGKILL'd jobs left no trace.

This is the failure mode most directly relevant to hrcensus's "0 silent fixes"
doctrine, and the two classifier bugs in `central_distributed.py` are the same
species: confident, silent, wrong.

### 4. Stranded artifacts (RESOLVED at HEAD — recorded for the root-cause lesson)
Instances: ROAR `a6f09bd3` "Land seven stranded artifacts that never reached
main (#742)" — a security posture review, an atlas integration design, a hrcensus
redesign doc, two issue docs, a test file, an infra script. GL `7d73a14` synced
five orphaned issue docs.

Root cause was mechanical: skills wrote planning state to `docs/issue-docs/` — a
tracked dir in the **repo-root** working tree (= main) — while the work happened
in a separate worktree with its own checkout. The documented escape hatch ("it
rides along on the feature branch") was physically impossible. The 07-23 fix
removed the `git commit` but kept the `Write`, converting stray commits into
permanent uncommitted dirt. **Fully fixed at HEAD** via `.jackal/state/`.

The lesson worth keeping: a fix that removes the *symptom* (commits) while
leaving the *mechanism* (write to a tracked path outside the worktree) produces a
quieter version of the same bug. Your own transcript names it —
`"i think we're creating stray commits on main that are either for wt
assignments or docs, and it's fouling up our main checkin."`

### 5. Inert gates (LIVE — see synthesis §3)
The four-file branch glob. A gate whose filter matches nothing returns success.
Related: reviewer subagents had `disallowedTools: Agent` only; session `f60efdc8`
agent `a7ebb3fd` overwrote a live source file six times during a review
(A/B testing in place) while the main agent committed the same file. Now fixed
for Edit/Write; Bash remains prose-fenced.

### 6. AWS SSO expiry mid-run
Transcript `e4de708b`: `planner-522` died with "The SSO session associated with
this profile has expired." Supervisor correctly diagnosed it as transient and
retried, but that consumed a detect→verify→re-dispatch cycle. User turn in the
same window: `looks like the agent is closed again?` — the clearest expression of
friction cost in the corpus. Now mitigated by the credential-preflight hook plus
a stop-and-report (not retry-loop) guard.

### 7. CI self-inflicted false reds
`49ab3920` — four CI jobs checked out with `fetch-depth: 0`, then immediately
re-fetched with `--depth=1`, writing a `.git/shallow` graft that discarded the
history just obtained; up-to-date PRs went red. Fixed. But **26 `fix(infra)`
commits in 6 weeks** is the highest single-area count in ROAR — ScanGate
pagination, SSM dev-auth-token cross-service collision, module-service pipeline
watching the wrong path, CodeBuild env-var shorthand. The infra layer is the
least stable surface you have.

---

## The AAR scorecard
`mitch-GL/docs/reports/2026-07-11-AAR-agentic-pipeline.md`, nine prioritized
lessons. Post-AAR evidence:

| Lesson | Outcome |
|---|---|
| P0 — static pre-flight sweeps | No adoption evidence (inferred from absence + continued gate-reachability failures) |
| P1 — fix at shared-infra layer | **Recurred.** GL-486 raised read_timeout per-callsite again |
| P2 — model migration checklist | **Recurred in ROAR.** `d46ab0e3`, `8da8fed1` |
| P3 — sweep for siblings | **Recurred.** GL-474 Part B missed as GL-424's twin |
| P5 — verify against live agent path | GL-345/347 open per AAR §6 |

An AAR that correctly diagnoses a class, is written down, and is then violated
three times in three weeks is not a documentation problem. The lessons need to be
mechanical (a shared default, a lint rule, a grep in the fix commit) or they
won't hold — which is exactly the transition the harness made successfully in
Themes 2 and 4 of Lane A.

---

## What the transcripts add
The strict correction patterns ("you didn't", "that's not what") yielded low
counts in genuine user turns — most high-count matches were skill injection text,
not complaints. Signal found:

- **SSO frustration** (above).
- **Fact not propagated:** `are we accounting for contras? Which we recently
  promoted to first class in a separate issue.` An agent implementing a
  downstream feature did not pick up the recently merged GL-520 ContraRevenue
  decision, and had to be corrected into it. Recently-merged architectural
  decisions are not reaching agents as ground truth — a memory/context-injection
  gap, not a reasoning failure.
- **The stray-commits complaint**, which produced an incomplete first fix.

Honest caveat: the transcript evidence is thinner than the git evidence. Git
history is the stronger instrument here, and the two agree wherever both speak.
