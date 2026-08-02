# Should you use Haiku more? Yes — but not for the reason it looks like
**Date:** 2026-08-02 · Grounded in 14 days of deduplicated transcript telemetry

## The short answer

Yes, and your instinct about **agentic search and validation** is the right target.
But the argument for it is not "Haiku is cheap." It's **context economics**, and that
reframing changes where you'd deploy it.

---

## 1. The number that makes the case

From the corrected telemetry:

| | Share of spend | Calls | $/call |
|---|---|---|---|
| Opus (4.8 + 5) | **82.3%** | 31,847 | $0.49 avg |
| Sonnet 5 | 17.7% | 34,834 | $0.097 |
| Haiku 4.5 | **0.04%** | 582 | $0.012 |

And: **main sessions are 71% of spend; subagents 29%.**

That last line is the whole argument. Fan-out is not what's expensive. **Long
Opus-tier main-session context is.** Which means the value of delegating a task is
mostly *not* the delegate's cheaper rate — it's that the delegate's tokens never
enter your Opus context window and never get re-read on every subsequent turn at
$1.00/Mtok cache-read.

A grep that returns 400 lines into an Opus main session doesn't cost you once. It
costs you on every turn for the rest of that session. The same grep run by a Haiku
subagent that returns a 3-line answer costs you the 3 lines.

**So Haiku's real product is context protection, not a lower unit price.** At 0.04%
of spend you have essentially a free tier sitting unused while paying Opus rates to
read files.

---

## 2. Where the work actually is

Tool-call distribution, deduplicated, across 500 recent transcripts (50,513 calls):

| Tool | Share |
|---|---|
| Bash | 66.3% |
| Read | 12.5% |
| Edit | 10.0% |
| Write | 2.3% |
| Agent | 1.0% |
| everything else | ~8% |

**79% of all tool calls are search, read, or exec.** And within 47,513 Bash calls:
**29.2% are unambiguously read-only** (`grep`, `ls`, `cat`, `find`, `wc`, `git
log/status/diff/show`, `sed -n`, `jq`) versus **8.0% mutating**. The top command is
`cd` (24,852), then `grep` (6,472).

That is an enormous volume of low-judgment, high-token-return work being done at
Opus rates inside the most expensive context you own.

---

## 3. Where Haiku genuinely fits

Ranked by value. The test for each: **does the task have a checkable answer, and does
the raw evidence dwarf the conclusion?** If yes, delegate.

### Tier 1 — do these

**(a) Agentic search / codebase location.** Your instinct is right, and this is the
biggest one. "Where is X defined, which files import Y, does Z exist anywhere" is
verifiable work whose output is a path list. The evidence-to-conclusion ratio is
enormous: hundreds of matched lines collapse to one answer. Haiku is entirely capable
of `grep`-and-report; the failure mode (missing a hit) is caught by the caller
noticing an implausible answer.

Precedent in your own repo: `conformance_prepass.py` already embodies this pattern —
do the heavy deterministic scan once, hand a *bounded evidence packet* to a Haiku
adjudicator. That design is why the lexicon-warden runaway can't recur. **Generalize
it.** Search is the same shape.

**(b) Mechanical validation with a deterministic oracle.** Anything where a script or
schema decides pass/fail and the model only reports:
- the phase-visual-reference check (draft 02, Part F)
- `noColorLiterals` / token-compliance sweeps
- "do all 4 stale branch-glob sites still carry the old pattern"
- import-linter, mypy, ruff output triage
- verifying a port reproduces the reference engine's `verify_*.py` output

The model isn't making the judgment; the oracle is. Haiku reports and formats.

**(c) Evidence gathering for review, not the review verdict.** Split your reviewer:
Haiku collects (diff stat, touched-area test results, which contracts were touched,
whether an impact statement exists), Sonnet or Opus adjudicates on the packet. This
is exactly your director's pre-pass architecture applied to code review.

### Tier 2 — plausible, verify before trusting

**(d) Structured extraction and summarization** where a schema constrains the output
— transcript triage, log-window summarization, changelog-to-table. Cheap, bounded,
and wrong answers are visible.

**(e) The four adjudicators you already run on Haiku** — contract-sentinel,
lexicon-warden, delta-scribe, registry-drift-checker. Correctly placed already. Add
`effort: low` (draft 04) since they receive a bounded packet and don't need reasoning
headroom.

### Tier 3 — don't

- **Anything where being subtly-wrong-but-plausible is expensive.** The `< 0.5`
  tie bug in `central_distributed.py:439` is the canonical example: it reads fine and
  silently mints wrong data.
- **Cross-cutting design decisions.** The UI failure came from a wrong
  `SectionHeader` mode chosen at plan time. A cheaper model would have made that
  mistake more confidently.
- **Security-sensitive review, contract/API changes, auth, payments, PII paths.**
  Your `execute/SKILL.md` gate already excludes these — correctly.
- **Implementation on ambiguous specs.** Which is why your existing Haiku implementor
  gate almost never fires (see §4).

---

## 4. Why your existing Haiku gate doesn't fire — and why that's fine

`execute/SKILL.md` permits Haiku for an implementor slice only when **all** hold:
exact file list, concrete spec (reference image for UI), no
contract/auth/payments/user-data/crypto boundary, and not the integration phase.

That conjunction is nearly empty in practice — hence 582 Haiku calls in 14 days. And
I don't think the gate is wrong. **Implementation is the wrong job for Haiku in your
setup**, because your work is monorepo-wide with contract boundaries almost
everywhere, and the cost of a plausible-but-wrong edit is a rework loop worth ~$87 a
commit.

The mistake isn't the gate's strictness. It's that **implementation was the only role
Haiku was considered for.** Search and validation are better fits and were never
wired up. So: leave the implementor gate as-is, and add Haiku where the answer is
*checkable* rather than *creative*.

---

## 5. How to wire it

**A dedicated `scout` agent** (`jackal-plan-and-execute/agents/scout.md`), Haiku,
`effort: low`, read-only tools (`Read, Grep, Glob, Bash`), `disallowedTools: Agent,
Edit, Write, NotebookEdit`. Contract: return a bounded answer — paths, counts, a
verdict — never file dumps. Cap it (~15 tool calls) and require ESCALATE over
grinding, exactly like `registry-drift-checker`.

Then in `execute/SKILL.md` and `implementor.md`: **before reading more than ~3 files
to answer a locational question, dispatch `scout` instead.** That's the behavioral
change that converts 79% read/search tool share into cheap bounded answers.

**A `validator` agent**, same posture, whose job is to run a named script or check
and report structured pass/fail. Point the draft-02 phase-reference check, token
sweeps, and lint triage at it.

Two guardrails, both from patterns you already have:
- **Bounded output contract.** A subagent returning 2,000 lines defeats the purpose —
  the point is that raw evidence dies with the delegate. Say so in the agent prompt.
- **Verify a sample early.** Run scout and your own grep on the same question a few
  times and compare. If it misses hits, tighten the prompt rather than abandoning the
  tier. Your own experience this session is the caution: two of five Haiku research
  lanes overstated their confidence ("no open loops"), so **Haiku findings need a
  cheap verification path, not blind trust** — which is precisely why the
  oracle/checkable-answer criterion in §3 matters.

---

## 6. What to expect

Honest framing: this will not dramatically cut your bill, and it shouldn't be sold
that way. Opus is 82% of spend and the important Opus work stays on Opus.

What it buys:

- **Longer useful main sessions.** Less raw evidence in context means later compaction
  and more room before the 20% danger zone your `performance.md` warns about.
- **More parallel investigation per dollar.** Fan-out on search becomes nearly free,
  which matters for exactly the kind of multi-lane review you asked for at the start
  of this session.
- **Some direct saving** — modest, from the read/search share moving off Opus rates.

The honest headline: **you're paying Opus prices to run `grep` 6,472 times.** Fixing
that is worth doing for context headroom and throughput, and the savings are a bonus
rather than the case.

---

## 7. One dissent worth recording

There's a real argument *against* expanding Haiku, and you should weigh it: every
delegation boundary is a place where context gets lost and a summary gets trusted. My
own subagent lanes this session are the evidence — two overstated resolution status,
and catching that took my own verification pass. A Haiku scout that misses a grep hit
produces a confident wrong "not found," and the caller has no signal.

That argues for the §3 discipline rather than against delegation: **only delegate
questions with a checkable answer.** "Where is X defined" is checkable — if the
subsequent edit fails, you find out immediately. "Is this design sound" is not. Keep
Haiku strictly on the first kind.
