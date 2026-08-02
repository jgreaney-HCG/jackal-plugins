# Cost effectiveness — measured (corrected 2026-08-02)
**Window:** 2026-07-19 → 2026-08-02 (14 days) · **Source:** 800 session transcripts, `usage` blocks deduplicated by `message.id` / `requestId`, priced at published list rates

> ## Correction
> An earlier version of this file reported **~$41,700**. That was wrong. Jack's actual
> AWS bill was ~$15k, and he was right to reject the figure.
>
> **Cause:** 51.7% of `usage` blocks in the transcripts are duplicates —
> `SendMessage` bodies and replayed history re-emit the same assistant message, so a
> naive sum counts most calls twice. Deduplicating by `message.id` removes
> **$22,597** of double-counting.
>
> **Corrected estimate: ~$19,076.** The residual gap to the ~$15k actual is
> explained by Bedrock rates differing from list and by my cache-creation
> assumption (priced at 1.25× input). So the real multiplier on list is ~0.8.
>
> The lesson generalizes past this file: **any tool summing Claude Code transcript
> usage without deduplication overstates spend by roughly 2×.** If you build the
> collector in §6, dedupe by `message.id` first.

---

## 1. The corrected number

**~$19,076 over 14 days** (~$1,360/day), against an actual bill of ~$15k.

| Model | Est. spend | Share | Calls | $/call | Output Mtok |
|---|---|---|---|---|---|
| **Opus 4.8** | **$8,395** | **44.0%** | 12,405 | $0.68 | 7.7 |
| Opus 5 | $7,304 | 38.3% | 19,442 | $0.38 | 8.3 |
| Sonnet 5 | $3,370 | 17.7% | 34,834 | $0.097 | 6.0 |
| Haiku 4.5 | $7 | 0.04% | 582 | $0.012 | 0.1 |

Main sessions $13,598 (71%) · subagents $5,479 (29%).

**Opus is 82.3% of spend.** That single fact should drive every decision below.

---

## 2. What it bought

220 PR-referenced ROAR commits, 2,450 distinct files, +445K/−28K lines.

**~$87 per merged commit** — on PR-gated work with 3,943 module unit tests, ADR
governance, contract-check conformance, and per-PR impact statements. That is a good
number by any consulting-economics measure, and it's half what the erroneous figure
implied. Your instinct that the spend is justified is correct.

---

## 3. Leak 1 — Opus 4.8 is 44% of spend and strictly dominated

Opus 4.8 ($15/$60) versus Opus 5 ($10/$50, new default, 1M context). No dimension on
which 4.8 wins. At observed volume that's **~$2,000–2,800 per 14 days** saved for zero
capability change — the largest single lever available.

Note the per-call figures: Opus 5 costs **$0.38/call versus 4.8's $0.68**, despite
handling *more* calls (19,442 vs 12,405). You're already migrating; finishing it is
the whole win.

Likely cause is stale config: `.claude/rules/common/performance.md` still names
"Opus 4.5 / Sonnet 4.6 / Haiku 4.5," two generations back. Fix that table, then grep
dispatch sites for pinned `opus-4-8`.

---

## 4. Leak 2 — no mechanical spend ceiling

The warden (~14.6M cache-read / 23 min) and drift-checker (~23.6M / 29 min) runaways
were caused by dispatches omitting `model` and inheriting the parent's. You fixed the
cause. What's missing is the backstop: every current control is a rule an agent
follows.

`--max-budget-usd` now genuinely halts background subagents (changelog line 94) and
doesn't depend on agent cooperation. At ~$1,360/day, **$40–50 per session** is the
right order — high enough not to fire on normal work, low enough to catch a runaway
in minutes rather than after the fact.

---

## 5. Structural findings

**Cache hit rate 95.9%** (31,292M read vs 1,339M fresh input). Excellent — this is
what most people get wrong and you haven't. No action.

**Main sessions are 71% of spend.** Fan-out is *not* what's expensive; long
main-session context is. This is the most actionable structural fact in the analysis
and it drives the Haiku argument in `06-haiku-strategy.md`: the reason to delegate
isn't the delegate's hourly rate, it's that the delegate's context never lands in
your Opus session.

**Rework has a price.** The UI fidelity loop — 8 fidelity commits plus a 16-file
reconciliation — is roughly **$800 of avoidable spend** at $87/commit, and the fix
(drafts 02/03) costs a week once. The AAR's P1 recurrences (three read-timeout bumps
at one seam) are each a session that shouldn't have happened. The cheapest tokens are
the ones not spent rediscovering a known bug class.

---

## 6. The telemetry is dead — the meta-finding

`.claude/metrics/costs.jsonl`: **1,519 rows, every one zero** —
`model: "unknown"`, `session_id: "default"`, `estimated_cost_usd: 0`. Last write
**2026-05-05**, ~3 months ago. `stats-cache.json` last computed 2026-07-10.

The instrument for answering "are we cost-effective?" has been silently broken for a
quarter. Same failure class as the inert branch-collision glob: **a monitor returning
zeros is indistinguishable from a monitor reporting no problem.**

If you rebuild it, the dedupe-by-`message.id` step from the correction above is
mandatory — otherwise the new collector will reproduce my 2× error.

---

## 7. Recommendations, by value

| # | Action | Est. effect | Effort |
|---|---|---|---|
| 1 | Finish **Opus 4.8 → Opus 5**; update `performance.md` | ~$2–2.8K / 14 days | 30 min |
| 2 | **Fix or delete `costs.jsonl`** (dedupe by `message.id`) | Restores the instrument | 1 hr |
| 3 | **`--max-budget-usd 50`** in the dispatch wrapper | Mechanical runaway backstop | 10 min |
| 4 | **Delegate search/validation to Haiku** — see `06-haiku-strategy.md` | Context protection + throughput | 2 hrs |
| 5 | `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=2` (draft 04) | Flat topology, mechanical | 5 min |
| 6 | `effort:` frontmatter on 10 agents (draft 04) | Quality per dollar | 30 min |
| 7 | Land drafts 02/03 | Avoids the next ~$800 rework loop | 1 week |

---

## 8. On agent teams

The docs state teams "add coordination overhead and use significantly more tokens
than a single session," are experimental behind
`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, and suit work where teammates *challenge
each other*. Given main-session context is already 71% of spend, teams push that up.

Scope to one adversarial case where discussion is the product — the hrcensus
deterministic-profiler-vs-agentic-mapper question qualifies. Don't route
implementation through them, and don't replace the jackal suite, which encodes
incident-earned guardrails a general orchestrator knows nothing about.
